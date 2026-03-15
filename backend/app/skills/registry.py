"""技能注册表：按 NPC 人设动态匹配可用技能"""

from typing import Any

from .base import BaseSkill, SkillResult


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.skill_id] = skill

    def get(self, skill_id: str) -> BaseSkill | None:
        return self._skills.get(skill_id)

    def get_skill(self, name: str) -> BaseSkill | None:
        return self._skills.get(name)

    def get_skills_for_npc(self, npc_id: str) -> list[BaseSkill]:
        return [s for s in self._skills.values() if s.can_use(npc_id)]

    def execute(
        self, skill_name: str, npc_id: str, **kwargs: Any
    ) -> SkillResult | None:
        skill = self.get_skill(skill_name)
        if not skill or not skill.can_use(npc_id):
            return None
        return skill.execute(**kwargs)


skill_registry = SkillRegistry()
