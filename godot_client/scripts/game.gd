extends Node2D
## 游戏主控 - 装配 NPC 与对话界面

func _ready() -> void:
	var dialogue_ui = $DialogueLayer/DialogueUI
	for npc in $NPCs.get_children():
		if npc.has_method("start_dialogue"):
			npc.dialogue_ui = dialogue_ui
	# 设置各 NPC 的 npc_id（若场景未设置）
	if $NPCs.has_node("Merchant"):
		$NPCs/Merchant.npc_id = "merchant"
		$NPCs/Merchant.display_name = "杂货商老王"
	if $NPCs.has_node("Elder"):
		$NPCs/Elder.npc_id = "elder"
		$NPCs/Elder.display_name = "村长张老"
