"""SQLite 记忆存储，支持长期记忆与短期记忆 TTL"""

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .models import Memory, MemoryType


# 对话消息简单位结构，供 Agent 使用
@dataclass
class ChatMessage:
    role: str
    content: str


def init_memory_db(db_path: Path) -> None:
    """初始化数据库表"""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_messages(session_id)"
        )
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                npc_id TEXT NOT NULL,
                content TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_session_npc ON memories(session_id, npc_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_expires ON memories(expires_at)"
        )
        conn.commit()


class MemoryStorage:
    """对话记忆存储：add_message + get_recent，供 Agent 和 API 使用"""

    def __init__(self, db_path: str | Path = "data/npc_memory.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, session_id, role, content, metadata)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    session_id,
                    role,
                    content,
                    json.dumps(metadata or {}),
                ),
            )
            conn.commit()

    def get_recent(
        self,
        session_id: str,
        limit: int = 10,
        npc_id: Optional[str] = None,
    ) -> list[ChatMessage]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT role, content FROM chat_messages
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [
            ChatMessage(role=row["role"], content=row["content"])
            for row in reversed(rows)
        ]


# 单例，供 FastAPI Depends 使用
_memory_storage: Optional[MemoryStorage] = None
_memory_store: Optional["MemoryStore"] = None


def get_memory(db_path: Optional[Path] = None) -> MemoryStorage:
    global _memory_storage
    if _memory_storage is None:
        from app.config import settings
        _memory_storage = MemoryStorage(settings.db_path)
    return _memory_storage


def get_memory_store(db_path: Optional[Path] = None) -> "MemoryStore":
    """与 MemoryStorage 共用同一 SQLite 数据库，存储长期/短期记忆"""
    global _memory_store
    if _memory_store is None:
        from app.config import settings
        _memory_store = MemoryStore(settings.db_path)
    return _memory_store


class MemoryStore:
    """基于 SQLite 的分层记忆存储（与 chat_messages 共用同一 db）"""

    def __init__(self, db_path: str | Path = "data/npc_memory.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    npc_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_session_npc ON memories(session_id, npc_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_expires ON memories(expires_at)"
            )
            conn.commit()

    def add(
        self,
        session_id: str,
        npc_id: str,
        content: str,
        memory_type: MemoryType = MemoryType.LONG_TERM,
        ttl_seconds: int | None = None,
        metadata: dict | None = None,
    ) -> Memory:
        mem_id = str(uuid.uuid4())
        now = datetime.utcnow()
        expires_at = None
        if ttl_seconds:
            expires_at = now + timedelta(seconds=ttl_seconds)
        meta = metadata or {}

        import json
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO memories (id, session_id, npc_id, content, memory_type, metadata, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mem_id,
                    session_id,
                    npc_id,
                    content,
                    memory_type.value,
                    json.dumps(meta),
                    expires_at.isoformat() if expires_at else None,
                ),
            )
            conn.commit()
        return Memory(
            id=mem_id,
            session_id=session_id,
            npc_id=npc_id,
            content=content,
            memory_type=memory_type,
            metadata=meta,
            created_at=now,
            expires_at=expires_at,
        )

    def add_short_term(
        self, session_id: str, npc_id: str, content: str, ttl_seconds: int = 3600
    ) -> Memory:
        """添加短期记忆，默认 1 小时过期"""
        return self.add(
            session_id, npc_id, content,
            memory_type=MemoryType.SHORT_TERM,
            ttl_seconds=ttl_seconds,
        )

    def add_long_term(
        self, session_id: str, npc_id: str, content: str, metadata: dict | None = None
    ) -> Memory:
        """添加长期记忆"""
        return self.add(
            session_id, npc_id, content,
            memory_type=MemoryType.LONG_TERM,
            metadata=metadata,
        )

    def _clean_expired(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "DELETE FROM memories WHERE expires_at IS NOT NULL AND expires_at < ?",
                (datetime.utcnow().isoformat(),),
            )
            conn.commit()

    def get_relevant(
        self,
        session_id: str,
        npc_id: str,
        query: str,
        limit: int = 10,
        pool_size: int = 50,
    ) -> list[Memory]:
        """混合检索：长期 + 未过期的短期记忆。从 pool_size 条中关键词匹配返回 top limit"""
        self._clean_expired()
        import json
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE session_id = ? AND npc_id = ?
                AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, npc_id, datetime.utcnow().isoformat(), pool_size),
            ).fetchall()
        results = []
        for row in rows:
            meta = {}
            try:
                meta = json.loads(row["metadata"]) if row["metadata"] else {}
            except Exception:
                pass
            exp = None
            if row["expires_at"]:
                try:
                    exp = datetime.fromisoformat(row["expires_at"])
                except Exception:
                    pass
            results.append(
                Memory(
                    id=row["id"],
                    session_id=row["session_id"],
                    npc_id=row["npc_id"],
                    content=row["content"],
                    memory_type=MemoryType(row["memory_type"]),
                    metadata=meta,
                    created_at=datetime.fromisoformat(row["created_at"]),
                    expires_at=exp,
                )
            )
        # 简单关键词匹配筛选（后续可接入向量检索如 Qdrant）
        q_lower = query.lower()
        scored = [
            (m, sum(1 for w in q_lower.split() if w in m.content.lower()))
            for m in results
        ]
        scored.sort(key=lambda x: -x[1])
        return [m for m, _ in scored[:limit]]
