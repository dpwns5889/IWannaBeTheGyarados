class_name Interactable
extends Area3D
## 상호작용 영역: 플레이어가 안에서 interact를 누르면 interacted를 보낸다 (기획서 충돌 레이어, 스토리)

signal interacted

@export var prompt: String = "[E] 말 걸기"
@export var enabled: bool = true

@onready var _label: Label3D = $Prompt


func _ready() -> void:
	_label.text = prompt


func _process(_delta: float) -> void:
	_label.visible = _usable()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact") and _usable():
		get_viewport().set_input_as_handled()
		interacted.emit()


## 플레이어가 안에 있고, 장면 중이 아닐 때
func _usable() -> bool:
	return enabled and get_overlapping_bodies().any(
		func(body: Node3D) -> bool: return body is Player and (body as Player).has_control)
