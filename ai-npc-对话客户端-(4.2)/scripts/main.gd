extends Control

## AI NPC 对话客户端 - 连接 FastAPI 后端
## 支持同步对话和 SSE 流式对话（可配置）

const API_BASE = "http://127.0.0.1:8000/api/v1"
const USE_SSE = false  # 设为 true 可启用流式输出（需额外实现 SSE 解析）

@onready var npc_option: OptionButton = $VBoxContainer/NPCPanel/NPCOption
@onready var chat_display: RichTextLabel = $VBoxContainer/ChatDisplay
@onready var input_line: LineEdit = $VBoxContainer/InputPanel/InputLine
@onready var send_btn: Button = $VBoxContainer/InputPanel/SendBtn
@onready var status_label: Label = $VBoxContainer/StatusLabel

var http_request: HTTPRequest
var session_id: String = "godot_session_001"
var user_id: String = "godot_user"


func _ready() -> void:
	http_request = HTTPRequest.new()
	add_child(http_request)
	http_request.request_completed.connect(_on_request_completed)
	
	send_btn.pressed.connect(_on_send_pressed)
	input_line.text_submitted.connect(_on_text_submitted)
	
	_load_npcs()


func _load_npcs() -> void:
	var url = API_BASE + "/npcs"
	var err = http_request.request(url)
	if err != OK:
		_set_status("请求失败: %s" % error_string(err))
		chat_display.text = "[color=#ff6b6b]无法连接后端，请确保 FastAPI 服务已启动（uvicorn app.main:app）[/color]"
		return
	
	_set_status("正在加载 NPC...")
	npc_option.disabled = true


func _on_request_completed(result: int, response_code: int, headers: PackedStringArray, body: PackedByteArray) -> void:
	var json_text = body.get_string_from_utf8()
	
	if result != HTTPRequest.RESULT_SUCCESS:
		_set_status("请求失败")
		chat_display.text = "[color=#ff6b6b]连接失败，请检查后端是否运行在 http://127.0.0.1:8000[/color]"
		npc_option.clear()
		npc_option.add_item("(无)", 0)
		npc_option.disabled = false
		return
	
	var json = JSON.new()
	var parse_err = json.parse(json_text)
	
	if parse_err != OK:
		_set_status("解析失败")
		return
	
	var data = json.data
	
	# /npcs 返回 { "npcs": [...] }
	if data is Dictionary and data.has("npcs"):
		npc_option.clear()
		for npc in data.npcs:
			npc_option.add_item("%s (%s)" % [npc.name, npc.id])
			npc_option.set_item_metadata(npc_option.item_count - 1, npc.id)
		_set_status("已连接")
		if npc_option.item_count > 0:
			npc_option.selected = 0
			chat_display.text = "[center]选择 NPC 后，输入消息并点击发送开始对话。[/center]"
	
	# /chat 返回 { "reply": "...", "npc_id": "...", "session_id": "..." }
	elif data is Dictionary and data.has("reply"):
		var reply: String = data.reply
		_append_message("assistant", reply)
		_set_status("已回复")
		send_btn.disabled = false
		input_line.editable = true
	
	npc_option.disabled = false


func _get_selected_npc_id() -> String:
	var idx = npc_option.selected
	if idx < 0:
		return ""
	return npc_option.get_item_metadata(idx)


func _on_send_pressed() -> void:
	_send_message()


func _on_text_submitted(_new_text: String) -> void:
	_send_message()


func _send_message() -> void:
	var msg = input_line.text.strip_edges()
	if msg.is_empty():
		return
	
	var npc_id = _get_selected_npc_id()
	if npc_id.is_empty():
		_set_status("请先选择 NPC")
		return
	
	_append_message("user", msg)
	input_line.clear()
	send_btn.disabled = true
	input_line.editable = false
	_set_status("正在等待回复...")
	
	var url = API_BASE + "/chat"
	var headers = ["Content-Type: application/json"]
	var body = JSON.stringify({
		"user_id": user_id,
		"npc_id": npc_id,
		"message": msg,
		"session_id": session_id
	})
	
	var err = http_request.request(url, headers, HTTPClient.METHOD_POST, body)
	if err != OK:
		_set_status("发送失败")
		send_btn.disabled = false
		input_line.editable = true


func _append_message(role: String, content: String) -> void:
	var color = "#94e2d5" if role == "user" else "#89b4fa"
	var label = "你" if role == "user" else "NPC"
	var escaped = content.replace("[", "[lb]").replace("]", "[rb]")
	chat_display.append_text("\n[color=%s][b]%s:[/b][/color] %s\n" % [color, label, escaped])
	chat_display.scroll_to_line(chat_display.get_line_count() - 1)


func _set_status(text: String) -> void:
	status_label.text = text
