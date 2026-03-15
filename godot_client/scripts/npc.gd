extends Area2D
## NPC - 玩家靠近时可交互，按 E 触发侧边对话
## 需在场景中设置 npc_id 和 display_name

@export var npc_id: String = "merchant"
@export var display_name: String = "杂货商老王"

var dialogue_ui: Control = null  # 主对话界面，由 Game 注入
var in_range: bool = false


func _ready() -> void:
	if has_node("Label"):
		get_node("Label").text = display_name
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node2D) -> void:
	if body.is_in_group("player"):
		in_range = true
		if body.has_method("set_nearest_npc"):
			body.set_nearest_npc(self)


func _on_body_exited(body: Node2D) -> void:
	if body.is_in_group("player"):
		in_range = false
		if body.has_method("clear_nearest_npc"):
			body.clear_nearest_npc(self)


func start_dialogue() -> void:
	if dialogue_ui != null and dialogue_ui.has_method("open_for_npc"):
		dialogue_ui.open_for_npc(npc_id, display_name)
	else:
		push_warning("NPC %s: dialogue_ui 未注入" % npc_id)
