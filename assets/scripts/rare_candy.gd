class_name RareCandy
extends Area3D
## 이상한사탕: 플레이어가 닿으면 collected를 보내고 사라진다 (기획서 성장)

signal collected(candy: RareCandy)

## 사용자가 넣는 원작 모델 (기획서 원작 에셋 연결)
const IP_MODEL_PATHS: Array[String] = ["res://assets/ip/rare_candy.blend", "res://assets/ip/rare_candy.glb"]

@export var spin_speed: float = 1.5
@export var bob_height: float = 0.15

var _time: float = 0.0

@onready var _model: Node3D = $Model


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	for path: String in IP_MODEL_PATHS:
		if ResourceLoader.exists(path) and load(path) is PackedScene:
			$Model/Placeholder.queue_free()
			_model.add_child((load(path) as PackedScene).instantiate())
			break


func _process(delta: float) -> void:
	_time += delta
	_model.rotation.y = _time * spin_speed
	_model.position.y = sin(_time * 2.0) * bob_height


func _on_body_entered(body: Node3D) -> void:
	if body is Player:
		collected.emit(self)
		queue_free()
