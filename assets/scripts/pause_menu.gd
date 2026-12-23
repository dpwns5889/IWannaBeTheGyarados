extends CanvasLayer
## 일시정지: 계속 / 타이틀로 (기획서 UI). 장면 중의 pause는 스토리가 먼저 받아 건너뛰기로 쓴다.


func _ready() -> void:
	hide()
	$Center/Rows/Resume.pressed.connect(_set_paused.bind(false))
	$Center/Rows/ToTitle.pressed.connect(_to_title)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		_set_paused(not visible)


func _set_paused(on: bool) -> void:
	visible = on
	get_tree().paused = on
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if on else Input.MOUSE_MODE_CAPTURED
	if on:
		($Center/Rows/Resume as Button).grab_focus()


func _to_title() -> void:
	_set_paused(false)
	get_tree().change_scene_to_file("res://assets/scenes/title.tscn")
