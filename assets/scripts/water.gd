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
## 호수 물가 모양 (x, z). 있으면 size는 y(물 높이)만 쓴다 (기획서 섬 구성 > 배치)
@export var outline: PackedVector2Array = PackedVector2Array():
	set(value):
		outline = value
		if is_node_ready():
			_apply_size()
## 섬 지도(shore_map)에 구워진 물인지. 아니면 자기 테두리까지의 거리로 색을 칠한다 (기획서 물 그래픽)
@export var on_map: bool = false:
	set(value):
		on_map = value
		if is_node_ready():
			_apply_size()

## 지도에서 읽을 z 범위. 폭포 위아래의 물이 절벽 너머 값을 섞어 읽지 않게 한다 (기획서 물 그래픽)
@export var map_z: Vector2 = Vector2(-1000.0, 1000.0):
	set(value):
		map_z = value
		if is_node_ready():
			_apply_size()

## 물가로 다가오는 거품 띠를 그릴지. 바다만 켠다 (기획서 물 그래픽)
@export var waves: bool = false:
	set(value):
		waves = value
		if is_node_ready():
			_apply_size()

## 섬마다 다른 물 지도를 쓰는 재질. 비우면 water.tscn의 재질 (기획서 섬 구성 > 그린 지도 섬)
@export var surface_material: Material

var _pieces: Array[CollisionShape3D] = []  ## 물가 모양을 볼록하게 나눈 충돌


func _ready() -> void:
	if surface_material != null:
		($Mesh as MeshInstance3D).material_override = surface_material
	_apply_size()


func _apply_size() -> void:
	var mesh: Mesh
	for piece: Node in _pieces:
		piece.free()
	_pieces.clear()
	if not outline.is_empty():
		mesh = _surface_mesh(outline)
		_add_outline_shapes()
	elif is_round:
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
	view.set_instance_shader_parameter("map_z", map_z)
	view.set_instance_shader_parameter("waves", 1.0 if waves else 0.0)
	view.set_instance_shader_parameter("box_half", Vector2.ZERO if on_map else Vector2(size.x, 0.0 if is_round else size.z) * 0.5)


## 수면만 그린다. 옆면은 땅속이라 보이지 않는다
func _surface_mesh(shape: PackedVector2Array) -> ArrayMesh:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_normal(Vector3.UP)
	var index: PackedInt32Array = Geometry2D.triangulate_polygon(shape)
	for i: int in range(0, index.size(), 3):
		var a: Vector2 = shape[index[i]]
		var b: Vector2 = shape[index[i + 1]]
		var c: Vector2 = shape[index[i + 2]]
		for p: Vector2 in ([a, b, c] if (b - a).cross(c - a) > 0.0 else [a, c, b]) as Array[Vector2]:
			tool.add_vertex(Vector3(p.x, size.y * 0.5, p.y))
	return tool.commit()


func _add_outline_shapes() -> void:
	$CollisionShape3D.shape = null
	for part: PackedVector2Array in Geometry2D.decompose_polygon_in_convex(outline):
		var points: PackedVector3Array = PackedVector3Array()
		for p: Vector2 in part:
			points.append(Vector3(p.x, size.y * 0.5, p.y))
			points.append(Vector3(p.x, -size.y * 0.5, p.y))
		var shape: ConvexPolygonShape3D = ConvexPolygonShape3D.new()
		shape.points = points
		var piece: CollisionShape3D = CollisionShape3D.new()
		piece.shape = shape
		add_child(piece)
		_pieces.append(piece)


func surface_y() -> float:
	return global_position.y + size.y * 0.5


## pos 자리의 수면 높이. 강은 자리마다 다르다
func surface_at(_pos: Vector3) -> float:
	return surface_y()


## pos 자리의 물살. 강이 아니면 없다
func flow_at(_pos: Vector3) -> Vector3:
	return Vector3.ZERO
