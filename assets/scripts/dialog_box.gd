class_name DialogBox
extends CanvasLayer
## 화면 아래 대화창. interact·jump로 한 줄씩, pause로 전부 건너뛴다 (기획서 스토리)

signal finished(skipped: bool)

var _lines: Array[String] = []

@onready var _label: Label = $Panel/Margin/Rows/Text


func _ready() -> void:
	hide()


## 대화가 끝날 때까지 기다린다. 끝까지 봤으면 true, 건너뛰었으면 false
func play(lines: Array[String]) -> bool:
	_lines = lines.duplicate()
	_label.text = _lines.pop_front()
	show()
	var skipped: bool = await finished
	return not skipped


func _input(event: InputEvent) -> void:
	if not visible:
		return
	var next: bool = event.is_action_pressed("interact") or event.is_action_pressed("jump")
	var skip: bool = event.is_action_pressed("pause")
	if not next and not skip:
		return
	get_viewport().set_input_as_handled()
	if next and not _lines.is_empty():
		_label.text = _lines.pop_front()
		return
	hide()
	finished.emit(skip)
