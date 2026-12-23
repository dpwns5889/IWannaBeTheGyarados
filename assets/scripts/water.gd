@tool
class_name Water
extends Area3D
## 물 영역. 플레이어의 WaterSensor가 겹침을 보고 헤엄·에너지 재생을 한다 (기획서 이동과 에너지)

@export var size: Vector3 = Vector3(4.0, 1.0, 4.0):
	set(value):
		size = value
		if is_node_ready():
			_apply_size()


func _ready() -> void:
	_apply_size()


func _apply_size() -> void:
	($CollisionShape3D.shape as BoxShape3D).size = size
	($Mesh.mesh as BoxMesh).size = size


func surface_y() -> float:
	return global_position.y + size.y * 0.5
