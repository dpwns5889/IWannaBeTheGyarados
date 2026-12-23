@tool
class_name Water
extends Area3D
## 물 영역. 플레이어의 WaterSensor가 겹침을 보고 헤엄·에너지 재생을 한다 (기획서 이동과 에너지)

@export var size: Vector3 = Vector3(4.0, 1.0, 4.0):
	set(value):
		size = value
		if is_node_ready():
			_apply_size()
## 둥근 호수·웅덩이. 지름은 size.x
@export var is_round: bool = false:
	set(value):
		is_round = value
		if is_node_ready():
			_apply_size()
## 섬 지도(shore_map)에 구워진 물인지. 아니면 자기 테두리까지의 거리로 색을 칠한다 (기획서 물 그래픽)
@export var on_map: bool = false:
	set(value):
		on_map = value
		if is_node_ready():
			_apply_size()


func _ready() -> void:
	_apply_size()


func _apply_size() -> void:
	var mesh: PrimitiveMesh
	if is_round:
		var cylinder: CylinderShape3D = CylinderShape3D.new()
		cylinder.radius = size.x * 0.5
		cylinder.height = size.y
		$CollisionShape3D.shape = cylinder
		var round_mesh: CylinderMesh = CylinderMesh.new()
		round_mesh.top_radius = size.x * 0.5
		round_mesh.bottom_radius = size.x * 0.5
		round_mesh.height = size.y
		mesh = round_mesh
	else:
		var box: BoxShape3D = BoxShape3D.new()
		box.size = size
		$CollisionShape3D.shape = box
		var box_mesh: BoxMesh = BoxMesh.new()
		box_mesh.size = size
		mesh = box_mesh
	var view: MeshInstance3D = $Mesh
	view.mesh = mesh
	view.set_instance_shader_parameter("box_half", Vector2.ZERO if on_map else Vector2(size.x, 0.0 if is_round else size.z) * 0.5)


func surface_y() -> float:
	return global_position.y + size.y * 0.5
