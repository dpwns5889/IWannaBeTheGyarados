class_name Collectible
extends Area3D
## 돌며 떠 있다가 플레이어가 닿으면 collected를 보내고 사라지는 물건: 진주·별의 조각 (기획서 섬 구성 > 수집요소)

signal collected(item: Collectible)

@export var spin_speed: float = 1.5
@export var bob_height: float = 0.15

var _time: float = 0.0

@onready var _model: Node3D = $Model


func _ready() -> void:
	body_entered.connect(_on_body_entered)


func _process(delta: float) -> void:
	_time += delta
	_model.rotation.y = _time * spin_speed
	_model.position.y = sin(_time * 2.0) * bob_height


func _on_body_entered(body: Node3D) -> void:
	if body is Player:
		collected.emit(self)
		queue_free()
