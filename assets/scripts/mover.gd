@tool
class_name Mover
extends AnimatableBody3D
## 문·솟는 발판: activate되면 offset만큼 움직인다 (기획서 퍼즐: 에너지 발판)

@export var offset: Vector3 = Vector3(0, 3, 0)
@export var duration: float = 1.0
@export var size: Vector3 = Vector3(2, 0.5, 2):
	set(value):
		size = value
		if is_node_ready():
			_apply_size()

var active: bool = false

@onready var _start: Vector3 = position


func _ready() -> void:
	_apply_size()


func _apply_size() -> void:
	($CollisionShape3D.shape as BoxShape3D).size = size
	($Mesh.mesh as BoxMesh).size = size


## EnergyPlate.activated에 연결한다
func activate(instant: bool) -> void:
	if active:
		return
	active = true
	if instant:
		position = _start + offset
		return
	create_tween().tween_property(self, "position", _start + offset, duration) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
