extends PanelContainer
## 侧边对话界面 - 连接 FastAPI 进行 AI 对话

const API_BASE = "http://127.0.0.1:8000/api/v1"

@onready var title_label: Label = $VBox/Title
@onready var chat_display: RichTextLabel = $VBox/ChatDisplay
@onready var input_line: LineEdit = $VBox/InputRow/InputLine
@onready var send_btn: Button = $VBox/InputRow/SendBtn
@onready var hint_label: Label = $VBox/Hint

var http_request: HTTPRequest
var current_npc_id: String = ""
var current_npc_name: String = ""
var session_id: String = "godot_%d" % randi()
var user_id: String = "godot_user"


func _ready() -> void:
	http_request = HTTPRequest.new()
	add_child(http_request)
	http_request.request_completed.connect(_on_request_completed)
	
	send_btn.pressed.connect(_send_message)
	input_line.text_submitted.connect(func(_t): _send_message())
	
	visible = false


func open_for_npc(npc_id: String, npc_name: String) -> void:
	current_npc_id = npc_id
	current_npc_name = npc_name
	title_label.text = "与 %s 对话" % npc_name
	chat_display.text = "[center][color=#888]走近 %s，开始聊天吧～[/color][/center]\n" % npc_name
	input_line.clear()
	input_line.placeholder_text = "输入消息与 %s 对话..." % npc_name
	visible = true
	input_line.grab_focus()
	hint_label.text = "按 Esc 关闭 | Enter 发送"


func close_panel() -> void:
	visible = false
	current_npc_id = ""


func _input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") and visible:
		close_panel()
		get_viewport().set_input_as_handled()


func _send_message() -> void:
	var msg = input_line.text.strip_edges()
	if msg.is_empty() or current_npc_id.is_empty():
		return
	
	_append_message("user", msg)
	input_line.clear()
	send_btn.disabled = true
	input_line.editable = false
	hint_label.text = "正在等待回复..."
	
	var url = API_BASE + "/chat"
	var headers = ["Content-Type: application/json"]
	var body = JSON.stringify({
		"user_id": user_id,
		"npc_id": current_npc_id,
		"message": msg,
		"session_id": session_id
	})
	
	var err = http_request.request(url, headers, HTTPClient.METHOD_POST, body)
	if err != OK:
		_append_message("assistant", "[color=#ff6b6b]连接失败，请确保后端已启动[/color]")
		send_btn.disabled = false
		input_line.editable = true
		hint_label.text = "按 Esc 关闭 | Enter 发送"


func _on_request_completed(result: int, _response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	send_btn.disabled = false
	input_line.editable = true
	hint_label.text = "按 Esc 关闭 | Enter 发送"
	
	if result != HTTPRequest.RESULT_SUCCESS:
		_append_message("assistant", "[color=#ff6b6b]请求失败[/color]")
		return
	
	var json = JSON.new()
	if json.parse(body.get_string_from_utf8()) != OK:
		_append_message("assistant", "[color=#ff6b6b]解析失败[/color]")
		return
	
	var data = json.data
	if data is Dictionary and data.has("reply"):
		_append_message("assistant", data.reply)
	else:
		_append_message("assistant", "[color=#ff6b6b]未知响应[/color]")


func _append_message(role: String, content: String) -> void:
	var color = "#94e2d5" if role == "user" else "#89b4fa"
	var label_text = "你" if role == "user" else current_npc_name
	var escaped = content.replace("[", "[lb]").replace("]", "[rb]")
	chat_display.append_text("\n[color=%s][b]%s:[/b][/color] %s\n" % [color, label_text, escaped])
	chat_display.scroll_to_line(chat_display.get_line_count() - 1)
