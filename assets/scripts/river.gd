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
## 호수 안에서 시작하는 강: 이 거리(m)에 걸쳐 호수 물에서 강물로 서서히 바뀐다. 0이면 바로 시작한다
@export var soft_start: float = 0.0
## 강 가운데 바위 (x, 반지름, z). 모양은 섬 모델에 있고 여기서는 물결과 거품만 그린다 (기획서 물 그래픽 > 강물)
@export var rocks: PackedVector3Array = PackedVector3Array()


func _apply_size() -> void:
	if path.size() < 2:
		return
	for piece: Node in _pieces:
		piece.free()
	_pieces.clear()
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_custom_format(0, SurfaceTool.CUSTOM_RGBA_FLOAT)
	tool.set_normal(Vector3.UP)
	var before: PackedVector3Array = PackedVector3Array()
	var run: PackedFloat32Array = PackedFloat32Array([0.0])  ## 물길을 따라 잰 거리
	for i: int in range(1, path.size()):
		run.append(run[i - 1] + Vector2(path[i].x - path[i - 1].x, path[i].z - path[i - 1].z).length())
	var stones: Array[Color] = _rocks_on_path(run)
	for i: int in path.size():
		var way: Vector3 = path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]
		var side: Vector3 = Vector3(way.z, 0.0, -way.x).normalized()  ## 하류를 볼 때 왼쪽
		var a: Vector3 = path[i] + side * (left[i] + SOFT)
		var b: Vector3 = path[i] - side * (right[i] + SOFT)
		var ends: PackedVector3Array = [a, b, a + Vector3.DOWN * depth[i], b + Vector3.DOWN * depth[i]]
		if not before.is_empty():
			var stone: Color = Color(0.0, 0.0, 0.0, 0.0)
			for s: Color in stones:  ## 물결이 휘는 앞쪽부터 꼬리 끝까지. 바위끼리는 이보다 멀다 (tools/map_layout.py river_rocks)
				if run[i] > s.g - s.b * 5.0 and run[i - 1] < s.g + s.b * 7.0:
					stone = s
			tool.set_custom(0, stone)
			for corner: Array in [[before[1], i - 1, -1], [before[0], i - 1, 1], [b, i, -1], [b, i, -1], [before[0], i - 1, 1], [a, i, 1]]:
				var k: int = corner[1]
				var half: float = left[k] if corner[2] > 0 else right[k]
				tool.set_uv(Vector2((half + SOFT) * corner[2], run[k]))
				tool.set_uv2(Vector2(half, _strength(k)))
				tool.add_vertex(corner[0])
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
	view.set_instance_shader_parameter("soft_start", soft_start)
	view.set_instance_shader_parameter("fall_in", fall_in)
	view.set_instance_shader_parameter("fall_out", fall_out)


## 바위를 강 좌표로 바꾼다: 가운데에서 왼쪽으로 잰 거리, 물길을 따라 잰 거리, 반지름
func _rocks_on_path(run: PackedFloat32Array) -> Array[Color]:
	var found: Array[Color] = []
	for rock: Vector3 in rocks:
		var k: float = _nearest(rock)
		var i: int = mini(int(k), path.size() - 2)
		var way: Vector3 = path[i + 1] - path[i]
		var off: Vector3 = rock - path[i].lerp(path[i + 1], k - i)
		found.append(Color(off.dot(Vector3(way.z, 0.0, -way.x).normalized()), lerpf(run[i], run[i + 1], k - i), rock.y, 1.0))
	return found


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


## 마디의 물살 세기(0~1). 폭포 아래의 넓은 못에서는 멈춘다
func _strength(i: int) -> float:
	return clampf((9.0 - (left[i] + right[i]) * 0.5) / 2.5, 0.0, 1.0)


## 하류 방향. 길이는 물살의 세기
func flow_at(pos: Vector3) -> Vector3:
	var i: int = mini(int(_nearest(pos)), path.size() - 2)
	var way: Vector3 = path[i + 1] - path[i]
	way.y = 0.0
	return way.normalized() * _strength(i)
