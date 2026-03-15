extends CharacterBody2D
## 可操作的小人 - WASD 移动，E 键与 NPC 对话

const SPEED = 140.0

var nearest_npc: Node2D = null


func _ready() -> void:
	add_to_group("player")


func _physics_process(_delta: float) -> void:
	var direction := Vector2.ZERO
	if Input.is_action_pressed("ui_right") or Input.is_key_pressed(KEY_D):
		direction.x += 1
	if Input.is_action_pressed("ui_left") or Input.is_key_pressed(KEY_A):
		direction.x -= 1
	if Input.is_action_pressed("ui_down") or Input.is_key_pressed(KEY_S):
		direction.y += 1
	if Input.is_action_pressed("ui_up") or Input.is_key_pressed(KEY_W):
		direction.y -= 1
	
	direction = direction.normalized()
	velocity = direction * SPEED
	move_and_slide()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact") or (event is InputEventKey and event.pressed and event.keycode == KEY_E):
		_try_interact()


func _try_interact() -> void:
	if nearest_npc != null and nearest_npc.has_method("start_dialogue"):
		nearest_npc.start_dialogue()


func set_nearest_npc(npc: Node2D) -> void:
	nearest_npc = npc


func clear_nearest_npc(npc: Node2D) -> void:
	if nearest_npc == npc:
		nearest_npc = null
