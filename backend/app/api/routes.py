"""API 路由：对话、SSE、NPC 管理"""
import json
from typing import AsyncGenerator
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import asyncio

from app.config import settings
from app.memory.storage import MemoryStorage, MemoryStore, get_memory, get_memory_store
from app.memory.extraction import extract_and_store_memories
from app.agents.npc_agent import create_npc_agent


router = APIRouter()

# 预置 NPC 配置
NPC_PRESETS = {
    "merchant": {
        "id": "merchant",
        "name": "杂货商老王",
        "description": "小镇上的杂货店老板，热情好客，熟悉镇上大小事。",
        "personality": {
            "traits": ["热情", "健谈", "精明"],
            "speaking_style": "带点市井气息，喜欢开玩笑",
            "background": "在镇上开了二十年杂货店",
        },
        "skills": ["amap", "emotion"],
    },
    "elder": {
        "id": "elder",
        "name": "村长张老",
        "description": "德高望重的老村长，见识广博，乐于助人。",
        "personality": {
            "traits": ["和蔼", "睿智", "稳重"],
            "speaking_style": "温和而有条理，喜欢讲道理",
            "background": "担任村长三十年",
        },
        "skills": ["amap", "emotion"],
    },
}


class ChatRequest(BaseModel):
    """对话请求"""
    user_id: str
    npc_id: str
    message: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    """对话响应"""
    reply: str
    npc_id: str
    session_id: str
    debug: dict | None = None  # 调试模式下的工具调用 trace


def get_npc_config(npc_id: str) -> dict:
    """获取 NPC 配置，注入 API Key（优先 DeepSeek）"""
    config = NPC_PRESETS.get(npc_id)
    if not config:
        raise HTTPException(404, f"NPC {npc_id} 不存在")
    cfg = config.copy()
    cfg["deepseek_api_key"] = settings.deepseek_api_key
    cfg["openai_api_key"] = settings.openai_api_key
    return cfg


def _mock_reply(npc_id: str, user_message: str) -> str:
    """无 API Key 时的演示回复"""
    preset = NPC_PRESETS.get(npc_id, {})
    name = preset.get("name", "NPC")
    if "天气" in user_message or "气温" in user_message:
        return f"[模拟] {name}：赛博小镇当前天气不错，晴转多云，22°C，适合出来逛逛～"
    if any(kw in user_message for kw in ["谢谢", "感谢"]):
        return f"[模拟] {name}：不客气，有事尽管找我！"
    return f"[模拟] {name}：你好呀！(提示: 配置 DEEPSEEK_API_KEY 或 OPENAI_API_KEY 可启用真实 AI 对话)"


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    memory: MemoryStorage = Depends(get_memory),
    memory_store: MemoryStore = Depends(get_memory_store),
):
    """同步对话接口"""
    from langchain_core.messages import HumanMessage, AIMessage

    npc_config = get_npc_config(req.npc_id)
    memory.add_message(
        session_id=req.session_id,
        role="user",
        content=req.message,
        metadata={"user_id": req.user_id, "npc_id": req.npc_id},
    )

    if not settings.deepseek_api_key and not settings.openai_api_key:
        reply = _mock_reply(req.npc_id, req.message)
        memory.add_message(
            session_id=req.session_id,
            role="assistant",
            content=reply,
            metadata={"user_id": req.user_id, "npc_id": req.npc_id},
        )
        return ChatResponse(reply=reply, npc_id=req.npc_id, session_id=req.session_id, debug=None)

    agent = create_npc_agent(
        npc_config, memory, memory_store=memory_store, all_npc_presets=NPC_PRESETS
    )
    debug_trace = None
    try:
        result = await agent.ainvoke(
            {
                "messages": [HumanMessage(content=req.message)],
                "npc_id": req.npc_id,
                "user_id": req.user_id,
                "user_preferences": {},
                "session_id": req.session_id,
            },
            config={"configurable": {"thread_id": req.session_id}},
        )
        reply = ""
        # 从最后一条 AIMessage 取回复（可能是工具调用后的总结）
        for msg in reversed(result["messages"]):
            if isinstance(msg, AIMessage) and msg.content:
                reply = msg.content
                break
        # 调试模式：提取工具调用轨迹
        if settings.debug:
            from langchain_core.messages import ToolMessage
            tool_calls = []
            tool_results = []
            for m in result["messages"]:
                if hasattr(m, "tool_calls") and m.tool_calls:
                    for tc in m.tool_calls:
                        n = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", "?")
                        a = tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", {})
                        tool_calls.append({"name": n, "args": a})
                if isinstance(m, ToolMessage):
                    tool_results.append({"name": getattr(m, "name", "?"), "content": (m.content or "")[:200]})
            debug_trace = {"tool_calls": tool_calls, "tool_results": tool_results}
    except Exception as e:
        reply = _mock_reply(req.npc_id, req.message) + f" (API 错误: {e})"
        if settings.debug:
            debug_trace = {"error": str(e)}

    memory.add_message(
        session_id=req.session_id,
        role="assistant",
        content=reply,
        metadata={"user_id": req.user_id, "npc_id": req.npc_id},
    )
    # 提取关键信息写入长期记忆
    if reply and (settings.deepseek_api_key or settings.openai_api_key):
        extract_and_store_memories(
            req.message, reply, req.session_id, req.npc_id, memory_store, npc_config,
        )
    return ChatResponse(
        reply=reply,
        npc_id=req.npc_id,
        session_id=req.session_id,
        debug=debug_trace if settings.debug else None,
    )


@router.get("/chat/stream")
async def chat_stream(
    user_id: str,
    npc_id: str,
    message: str,
    session_id: str = "default",
    memory: MemoryStorage = Depends(get_memory),
    memory_store: MemoryStore = Depends(get_memory_store),
):
    """SSE 流式对话接口（低延迟实时交互）"""
    return StreamingResponse(
        _stream_chat(user_id, npc_id, message, session_id, memory, memory_store),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_chat(
    user_id: str,
    npc_id: str,
    message: str,
    session_id: str,
    memory: MemoryStorage,
    memory_store: MemoryStore,
) -> AsyncGenerator[str, None]:
    """SSE 流式输出"""
    from langchain_core.messages import HumanMessage, AIMessage
    
    npc_config = get_npc_config(npc_id)
    agent = create_npc_agent(npc_config, memory, memory_store=memory_store, all_npc_presets=NPC_PRESETS)
    
    memory.add_message(
        session_id=session_id,
        role="user",
        content=message,
        metadata={"user_id": user_id, "npc_id": npc_id},
    )
    
    full_reply = ""
    
    try:
        # 使用 astream 进行流式输出
        async for chunk in agent.astream(
            {
                "messages": [HumanMessage(content=message)],
                "npc_id": npc_id,
                "user_id": user_id,
                "user_preferences": {},
                "session_id": session_id,
            },
            config={"configurable": {"thread_id": session_id}},
            stream_mode="messages",
        ):
            for msg_chunk in chunk:
                if hasattr(msg_chunk, "content") and msg_chunk.content:
                    content = (
                        msg_chunk.content
                        if isinstance(msg_chunk.content, str)
                        else str(msg_chunk.content)
                    )
                    full_reply += content
                    yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"
            
            await asyncio.sleep(0)
        
        # 发送完成事件
        yield f"data: {json.dumps({'type': 'done', 'content': full_reply})}\n\n"
        
        # 存储完整回复到记忆
        memory.add_message(
            session_id=session_id,
            role="assistant",
            content=full_reply,
            metadata={"user_id": user_id, "npc_id": npc_id},
        )
        # 提取关键信息写入长期记忆
        if full_reply and (settings.deepseek_api_key or settings.openai_api_key):
            extract_and_store_memories(
                message, full_reply, session_id, npc_id, memory_store, npc_config,
            )
        
    except Exception as e:
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"


@router.get("/npcs")
async def list_npcs():
    """获取所有 NPC 列表"""
    return {
        "npcs": [
            {
                "id": v["id"],
                "name": v["name"],
                "description": v["description"],
            }
            for v in NPC_PRESETS.values()
        ]
    }


@router.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok", "service": "ai_npc_system"}
