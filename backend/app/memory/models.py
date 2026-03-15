"""记忆数据模型"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MemoryType(str, Enum):
    """记忆类型"""
    LONG_TERM = "long_term"   # 长期记忆，持久化到 SQLite
    SHORT_TERM = "short_term"  # 短期记忆，带 TTL


@dataclass
class Memory:
    """单条记忆"""
    id: str
    session_id: str
    npc_id: str
    content: str
    memory_type: MemoryType
    metadata: dict
    created_at: datetime
    expires_at: datetime | None = None  # 短期记忆的过期时间
