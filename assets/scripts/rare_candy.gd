class_name RareCandy
extends Area3D
## 이상한사탕: 플레이어가 닿으면 collected를 보내고 사라진다 (기획서 성장)

signal collected(candy: RareCandy)

@export var spin_speed: float = 1.5
@export var bob_height: float = 0.15

var _time: float = 0.0

@onready var _model: Node3D = $Model


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	var ip_model: Node3D = IpAssets.instantiate("rare_candy")
	if ip_model != null:
		$Model/Placeholder.queue_free()
		_model.add_child(ip_model)


func _process(delta: float) -> void:
	_time += delta
	_model.rotation.y = _time * spin_speed
	_model.position.y = sin(_time * 2.0) * bob_height


func _on_body_entered(body: Node3D) -> void:
	if body is Player:
		collected.emit(self)
		queue_free()
