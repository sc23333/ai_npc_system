"""从对话中提取关键信息写入长期记忆"""
import logging
import re
from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings
from app.memory.storage import MemoryStore

logger = logging.getLogger("ai_npc.memory")


def extract_and_store_memories(
    user_message: str,
    assistant_reply: str,
    session_id: str,
    npc_id: str,
    memory_store: MemoryStore,
    npc_config: dict | None = None,
) -> int:
    """
    使用 LLM 从对话中提取用户希望 NPC 记住的长期信息，写入 memories 表。
    返回写入的记忆条数。
    """
    # 无 API Key 时跳过（Mock 模式无法做提取）
    if not settings.deepseek_api_key and not settings.openai_api_key:
        return 0

    try:
        cfg = npc_config or {}
        api_key = cfg.get("deepseek_api_key") or settings.deepseek_api_key
        base_url = settings.deepseek_base_url
        model = settings.deepseek_model
        if not api_key:
            api_key = cfg.get("openai_api_key") or settings.openai_api_key
            base_url = settings.openai_base_url or None
            model = settings.openai_model
        if not api_key:
            return 0
        llm = ChatOpenAI(model=model, temperature=0.2, api_key=api_key, base_url=base_url)

        prompt = (
            "从以下对话中提取用户希望 NPC 长期记住的信息（如姓名、偏好、重要约定等）。"
            "每行一条简洁陈述，格式如「用户名叫张三」「用户喜欢喝茶」。"
            "若无此类信息则只返回「无」。仅输出提取结果，不要其它解释。\n\n"
            f"用户：{user_message}\nNPC：{assistant_reply[:500]}\n\n提取结果："
        )
        resp = llm.invoke([SystemMessage(content=prompt)])
        text = (resp.content or "").strip()
        if not text or text == "无" or text.lower() in ("无", "none", "无。", "没有"):
            return 0

        lines = [ln.strip() for ln in re.split(r"[\n;；]", text) if ln.strip()]
        count = 0
        for line in lines:
            if len(line) < 3 or line in ("无", "none", "无。", "没有"):
                continue
            try:
                memory_store.add_long_term(session_id, npc_id, line)
                count += 1
                if settings.debug:
                    logger.info("[记忆] 写入长期: %s", line[:80])
            except Exception as e:
                logger.warning("[记忆] 写入失败 %s: %s", line[:50], e)
        return count
    except Exception as e:
        logger.warning("[记忆] 提取失败: %s", e)
        return 0
