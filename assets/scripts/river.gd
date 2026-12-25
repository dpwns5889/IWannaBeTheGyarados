@tool
class_name River
extends Water
## 강: 비탈을 따라 내려가는 수면 한 장. 폭이 넓은 곳이 호수다 (기획서 섬 구성 > 배치 > 강). 노드는 원점에 둔다

const SOFT: float = 1.5  ## 물가 밖 땅속으로 넓힌 정도 (tools/island_layout.py의 WATER_MARGIN)

## 물길 가운데의 수면 점들 (상류 → 하류)과 그 자리의 왼쪽·오른쪽 반폭, 물 영역의 깊이
@export var path: PackedVector3Array = PackedVector3Array()
@export var left: PackedFloat32Array = PackedFloat32Array()
@export var right: PackedFloat32Array = PackedFloat32Array()
@export var depth: PackedFloat32Array = PackedFloat32Array()
## 이 강으로 떨어지는 폭포와 이 강이 떨어지는 폭포 (x, 높이의 절반, z). 높이가 0이면 없다 (기획서 물 그래픽)
@export var fall_in: Vector3 = Vector3.ZERO
@export var fall_out: Vector3 = Vector3.ZERO


func _apply_size() -> void:
	if path.size() < 2:
		return
	for piece: Node in _pieces:
		piece.free()
	_pieces.clear()
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	tool.set_normal(Vector3.UP)
	var before: PackedVector3Array = PackedVector3Array()
	for i: int in path.size():
		var way: Vector3 = path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]
		var side: Vector3 = Vector3(way.z, 0.0, -way.x).normalized()  ## 하류를 볼 때 왼쪽
		var a: Vector3 = path[i] + side * (left[i] + SOFT)
		var b: Vector3 = path[i] - side * (right[i] + SOFT)
		tool.add_vertex(b)
		tool.add_vertex(a)
		var ends: PackedVector3Array = [a, b, a + Vector3.DOWN * depth[i], b + Vector3.DOWN * depth[i]]
		if not before.is_empty():
			var shape: ConvexPolygonShape3D = ConvexPolygonShape3D.new()
			shape.points = before + ends
			var piece: CollisionShape3D = CollisionShape3D.new()
			piece.shape = shape
			add_child(piece)
			_pieces.append(piece)
		before = ends
	var view: MeshInstance3D = $Mesh
	view.mesh = tool.commit()
	view.set_instance_shader_parameter("map_z", map_z)
	view.set_instance_shader_parameter("box_half", Vector2.ZERO)
	view.set_instance_shader_parameter("fall_in", fall_in)
	view.set_instance_shader_parameter("fall_out", fall_out)


## 가장 가까운 물길의 (마디 번호 + 비율)
func _nearest(pos: Vector3) -> float:
	var at: Vector2 = Vector2(pos.x, pos.z)
	var best: float = INF
	var found: float = 0.0
	for i: int in path.size() - 1:
		var a: Vector2 = Vector2(path[i].x, path[i].z)
		var ab: Vector2 = Vector2(path[i + 1].x, path[i + 1].z) - a
		var t: float = clampf((at - a).dot(ab) / ab.length_squared(), 0.0, 1.0)
		var d: float = at.distance_squared_to(a + ab * t)
		if d < best:
			best = d
			found = i + t
	return found


func surface_at(pos: Vector3) -> float:
	var k: float = _nearest(pos)
	var i: int = mini(int(k), path.size() - 2)
	return lerpf(path[i].y, path[i + 1].y, k - i)


## 하류 방향. 길이는 물살의 세기(0~1)이고 폭포 아래의 넓은 못에서는 멈춘다
func flow_at(pos: Vector3) -> Vector3:
	var i: int = mini(int(_nearest(pos)), path.size() - 2)
	var way: Vector3 = path[i + 1] - path[i]
	way.y = 0.0
	return way.normalized() * clampf((9.0 - (left[i] + right[i]) * 0.5) / 2.5, 0.0, 1.0)
