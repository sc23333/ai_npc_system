"""Agent Skill 基类与 Tool calling 结构"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from langchain_core.tools import BaseTool


@dataclass
class SkillResult:
    """技能执行结果"""
    success: bool
    content: str
    data: dict | None = None


class BaseSkill(ABC):
    """技能基类，供不同 NPC 按人设组合使用。可提供 LangChain Tool 供 LLM 调用"""

    skill_id: str = ""
    name: str = ""
    description: str = ""
    npc_ids: list[str] | None = None  # None 表示所有 NPC 可用

    @abstractmethod
    def execute(self, **kwargs: Any) -> SkillResult:
        """执行技能逻辑"""
        pass

    def can_use(self, npc_id: str) -> bool:
        if self.npc_ids is None:
            return True
        return npc_id in self.npc_ids

    def get_tools(self) -> list[BaseTool]:
        """返回该技能暴露的 LangChain Tools，供 LLM Tool calling 使用"""
        return []
