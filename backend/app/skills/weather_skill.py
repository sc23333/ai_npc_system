"""天气查询技能 - 示例 Agent Skill，提供 LangChain Tool"""
from typing import Any
from langchain_core.tools import tool

from .base import BaseSkill, SkillResult
from .registry import skill_registry


@tool
def query_weather(city: str = "赛博小镇") -> str:
    """查询指定城市的天气信息。当用户问天气、气温、下雨、晴天时使用。"""
    return f"{city}当前天气：晴转多云，温度 22°C，湿度 65%，微风。适合外出散步！"


class WeatherSkill(BaseSkill):
    """查询天气的技能"""

    skill_id = "weather"
    name = "天气查询"
    description = "查询当前天气信息，适用于旅行、外出等场景"

    def execute(self, city: str = "赛博小镇", **kwargs: Any) -> SkillResult:
        content = f"{city}当前天气：晴转多云，温度 22°C，湿度 65%，微风。适合外出散步！"
        return SkillResult(success=True, content=content)

    def get_tools(self):
        return [query_weather]


# 避免循环导入，在模块加载时注册
skill_registry.register(WeatherSkill())
