"""情绪反应技能 - 示例 Agent Skill，提供 LangChain Tool"""
from langchain_core.tools import tool
from typing import Any

from .base import BaseSkill, SkillResult
from .registry import skill_registry


@tool
def express_emotion(emotion_type: str = "neutral") -> str:
    """根据用户情绪表达反应：happy开心、sad难过、thanks感谢、encourage鼓励。"""
    reactions = {
        "happy": "(*^▽^*) 听到你开心我也很高兴！",
        "sad": "(*´･д･)？ 别难过，一切都会好起来的～",
        "thanks": "不客气！能帮到你我就很开心啦～",
        "encourage": "加油！我相信你一定能做到！",
    }
    return reactions.get(emotion_type, "嗯，我明白了。")


class EmotionSkill(BaseSkill):
    """根据用户输入做出情绪化反应的技能"""

    skill_id = "emotion"
    name = "情绪反应"
    description = "根据对话内容表达情绪反应：开心、安慰、鼓励等"

    def execute(self, emotion_type: str = "neutral", **kwargs: Any) -> SkillResult:
        reactions = {
            "happy": "(*^▽^*) 听到你开心我也很高兴！",
            "sad": "(*´･д･)？ 别难过，一切都会好起来的～",
            "thanks": "不客气！能帮到你我就很开心啦～",
            "encourage": "加油！我相信你一定能做到！",
        }
        content = reactions.get(emotion_type, "嗯，我明白了。")
        return SkillResult(success=True, content=content)

    def get_tools(self):
        return [express_emotion]


skill_registry.register(EmotionSkill())
