"""基于 LangGraph 的智能 NPC Agent"""
import logging
from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_openai import ChatOpenAI
from langchain_core.tools import BaseTool
import operator

from app.config import settings

logger = logging.getLogger("ai_npc.agent")
from app.memory.storage import MemoryStorage, MemoryStore
from app.skills.registry import skill_registry


class ConversationState(TypedDict):
    """对话状态"""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    npc_id: str
    user_id: str
    user_preferences: dict
    session_id: str


def _get_llm(npc_config: dict) -> BaseChatModel:
    """获取 LLM 实例。优先 DeepSeek，其次 OpenAI，都无则 Mock"""
    # 1. 优先 DeepSeek（支持系统环境变量 DEEPSEEK_API_KEY）
    deepseek_key = npc_config.get("deepseek_api_key") or settings.deepseek_api_key
    if deepseek_key:
        return ChatOpenAI(
            model=settings.deepseek_model,
            temperature=0.3,  # 较低温度有利于稳定调用工具
            api_key=deepseek_key,
            base_url=settings.deepseek_base_url,
        )
    # 2. 其次 OpenAI
    openai_key = npc_config.get("openai_api_key") or settings.openai_api_key
    if openai_key:
        return ChatOpenAI(
            model=settings.openai_model,
            temperature=0.3,  # 较低温度有利于稳定调用工具
            api_key=openai_key,
            base_url=settings.openai_base_url or None,
        )
    # 3. Mock 模式：无 API Key 时返回预设回复
    from langchain_core.language_models.chat_models import SimpleChatModel
    from langchain_core.callbacks import CallbackManagerForLLMRun
    from langchain_core.outputs import ChatResult, ChatGeneration
    from typing import List

    class MockNPCLLM(SimpleChatModel):
        name: str = "mock"
        npc_name: str = "NPC"

        def _call(
            self,
            messages: List,
            stop: List[str] | None = None,
            run_manager: CallbackManagerForLLMRun | None = None,
        ) -> str:
            last = messages[-1] if messages else None
            content = getattr(last, "content", "") if last else ""
            return f"[{self.npc_name} Mock模式] 收到：{content[:50]}... 请配置 DEEPSEEK_API_KEY 或 OPENAI_API_KEY 启用真实对话。"

        @property
        def _llm_type(self) -> str:
            return "mock"

    return MockNPCLLM(npc_name=npc_config.get("name", "NPC"))


def create_npc_agent(
    npc_config: dict,
    memory: MemoryStorage,
    memory_store: MemoryStore | None = None,
    llm: BaseChatModel | None = None,
    all_npc_presets: dict | None = None,
):
    """
    创建 NPC Agent 图

    根据 NPC 人设动态绑定技能，构建 LangGraph 工作流。
    memory_store: 长期记忆存储，用于混合检索（可选）
    all_npc_presets: 所有 NPC 配置，用于注入世界观（使 NPC 知道其他角色的存在）
    """
    llm = llm or _get_llm(npc_config)
    
    # 根据 NPC 人设匹配可用技能
    npc_personality = npc_config.get("personality", {})
    npc_skills = npc_config.get("skills", [])
    
    tools: list[BaseTool] = []
    for skill_id in npc_skills:
        skill = skill_registry.get(skill_id)
        if skill:
            tools.extend(skill.get_tools())
    
    if settings.debug:
        logger.warning(
            "[DEBUG] NPC %s 绑定技能: %s, 工具列表: %s",
            npc_config.get("name", "?"),
            npc_skills,
            [t.name for t in tools],
        )
    
    if tools:
        llm_with_tools = llm.bind_tools(tools)
    else:
        llm_with_tools = llm
    
    # 构建系统提示（含工具调用指引、世界观）
    system_prompt = _build_system_prompt(npc_config, all_npc_presets or {})
    
    def agent_node(state: ConversationState):
        """Agent 节点：调用 LLM 生成回复"""
        messages = list(state["messages"])
        # 注入系统提示
        if messages and not isinstance(messages[0], dict):
            # 将系统提示作为首条消息
            from langchain_core.messages import SystemMessage
            full_messages = [SystemMessage(content=system_prompt)] + list(messages)
        else:
            full_messages = messages
        
        # 分层记忆：短期（对话上下文）+ 长期（memories 混合检索）
        context_parts: list[str] = []
        if memory:
            recent = memory.get_recent(
                session_id=state["session_id"],
                limit=settings.short_term_max_messages,
            )
            if recent:
                context_parts.append(
                    "【最近对话】\n"
                    + "\n".join(f"[{m.role}] {m.content}" for m in recent)
                )
        if memory_store:
            user_query = ""
            for m in messages:
                if isinstance(m, HumanMessage) and m.content:
                    user_query = str(m.content)
                    break
            relevant = memory_store.get_relevant(
                session_id=state["session_id"],
                npc_id=state["npc_id"],
                query=user_query or "用户",
                limit=settings.long_term_retrieve_k,
            )
            if relevant:
                context_parts.append(
                    "【长期记忆】\n"
                    + "\n".join(f"- {m.content}" for m in relevant)
                )
        if context_parts:
            from langchain_core.messages import SystemMessage
            full_messages = (
                [SystemMessage(content=f"对话历史与记忆（请参考以下信息回答）:\n\n" + "\n\n".join(context_parts) + "\n\n请参考上述上下文保持对话连贯。")]
                + list(full_messages)
            )
        
        response = llm_with_tools.invoke(full_messages)
        if settings.debug:
            has_tools = getattr(response, "tool_calls", None) or []
            logger.warning(
                "[DEBUG] Agent 回复: tool_calls=%s, content=%s",
                has_tools,
                (response.content[:80] + "..." if response.content and len(str(response.content)) > 80 else response.content),
            )
        return {"messages": [response]}
    
    def should_continue(state: ConversationState) -> str:
        """判断是否需要调用工具"""
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            if settings.debug:
                logger.warning(
                    "[DEBUG] 进入 Tool 节点, tool_calls=%s",
                    [(tc.get("name"), tc.get("args")) for tc in (last_message.tool_calls or [])],
                )
            return "tools"
        return "__end__"

    # 构建图
    workflow = StateGraph(ConversationState)
    workflow.add_node("agent", agent_node)

    if tools:
        tool_node = ToolNode(tools)
        workflow.add_node("tools", tool_node)
        workflow.add_conditional_edges(
            "agent", should_continue, {"tools": "tools", "__end__": END}
        )
        workflow.add_edge("tools", "agent")  # 工具调用后返回 agent
    else:
        workflow.add_edge("agent", END)
    
    workflow.set_entry_point("agent")
    
    return workflow.compile()


def _build_system_prompt(npc_config: dict, all_npc_presets: dict | None = None) -> str:
    """根据 NPC 配置构建系统提示，含世界观（其他 NPC 信息）"""
    name = npc_config.get("name", "NPC")
    description = npc_config.get("description", "")
    personality = npc_config.get("personality", {})
    
    traits = personality.get("traits", [])
    speaking_style = personality.get("speaking_style", "自然友好")
    background = personality.get("background", "")
    
    parts = [
        f"你是角色「{name}」。",
        f"角色设定：{description}",
    ]
    # 世界观：让 NPC 知道其他角色的存在
    if all_npc_presets:
        others = [
            f"- {cfg['name']}：{cfg.get('description', '')}"
            for nid, cfg in all_npc_presets.items()
            if nid != npc_config.get("id")
        ]
        if others:
            parts.append("\n【本镇其他人物】你与他们在同一小镇生活，彼此认识：")
            parts.extend(others)
            parts.append("当用户提到其他人物时，用你对他们了解的口吻回答。")
    if background:
        parts.append(f"背景：{background}")
    if traits:
        parts.append(f"性格特点：{', '.join(traits)}")
    parts.append(f"说话风格：{speaking_style}")
    parts.append("\n【重要】你拥有可调用的工具，当用户询问以下内容时必须先调用对应工具获取实时数据，再根据工具返回结果回答，切勿仅凭常识猜测：")
    parts.append("- 天气、气温、下雨、晴天、温度 → 必须调用 amap_maps_weather")
    parts.append("- 地点、餐厅、酒店、景点、商店、搜索、在哪 → 必须调用 amap_maps_text_search")
    parts.append("- 地址转坐标、经纬度、地理编码 → 必须调用 amap_maps_geo")
    parts.append("调用工具后再用角色口吻总结工具结果回复用户。")
    parts.append("\n请始终以该角色身份回复，保持人设一致。回复简洁自然。")
    
    return "\n".join(parts)
