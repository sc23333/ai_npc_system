"""Agent Skill 模块：将 NPC 能力封装为可组合技能"""

from .base import BaseSkill, SkillResult
from .registry import skill_registry
from . import weather_skill  # noqa: F401 - 触发注册
from . import emotion_skill  # noqa: F401 - 触发注册
from . import amap_skill  # noqa: F401 - 高德 MCP 风格技能

__all__ = ["BaseSkill", "SkillResult", "skill_registry"]
