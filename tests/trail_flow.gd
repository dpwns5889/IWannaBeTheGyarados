extends SceneTree
## 섬 전체 점검: 에너지가 모자라면 다음 구역에 못 가고, 갇히는 곳이 없고, 메인 길을 끝까지 달릴 수 있는지 (기획서 섬 구성 > 배치)

var scene: String = "res://assets/scenes/levels/level_01.tscn"
var save_path: String = "user://test_trail_flow.json"
## 섬 설계에서 뽑은 자리. tools/build_level.py가 만든다
var points_path: String = "res://tests/island_points.json"

var _fails: int = 0
var _save: Node
var _level: Node
var _player: Player
var _rig: CameraRig
var _points: Dictionary


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _vec(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _place(pos: Vector3, energy: int, yaw: float = 0.0) -> void:
	_player.warp(pos, yaw)
	_player.max_energy = energy
	_player.energy = energy
	await _frames(20)


func _face(to: Vector3) -> void:
	var d: Vector3 = to - _player.global_position
	_rig.yaw = atan2(-d.x, -d.z)


func _open() -> void:
	_points = JSON.parse_string(FileAccess.get_file_as_string(points_path))
	_save = root.get_node("SaveData")
	_save.path = save_path
	DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_save.reset()
	_save.player_position = _vec(_points["start"]) + Vector3(0, 0.05, 0)  ## 저장이 있는 것으로 해 오프닝을 건너뛴다
	_level = (load(scene) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	_rig = _player.get_node("CameraRig")
	await _frames(30)


func _close() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	print("점검 실패 %d건" % _fails)
	quit(_fails)


func _initialize() -> void:
	_run()


const CELL: float = 2.0
const N: int = 640

var _heights: PackedFloat32Array
var _wet: PackedByteArray


func _index(at: Vector3) -> int:
	return int(at.z / CELL + N / 2.0) * N + int(at.x / CELL + N / 2.0)


## 물을 떠난 뒤 쓴 에너지의 합이 energy 이하로 갈 수 있는 칸. 물에 닿으면 다시 찬다
func _reach(start: int, energy: int) -> PackedByteArray:
	var used: PackedByteArray = []
	used.resize(N * N)
	used.fill(255)
	used[start] = 0
	var lists: Array[PackedInt32Array] = []
	for i: int in energy + 1:
		lists.append(PackedInt32Array())
	lists[0].append(start)
	var level: int = 0
	while level <= energy:
		if lists[level].is_empty():
			level += 1
			continue
		var here: int = lists[level][lists[level].size() - 1]
		lists[level].resize(lists[level].size() - 1)
		if used[here] != level:
			continue
		for step: int in [1, -1, N, -N]:
			var next: int = here + step
			if next < 0 or next >= N * N:
				continue
			var up: float = _heights[next] - _heights[here]
			var cost: int = level + (0 if up <= 1.1 else ceili((up - 0.05) / 3.0))
			if cost > energy:
				continue
			if _wet[next] == 1:
				cost = 0
			if cost < used[next]:
				used[next] = cost
				lists[cost].append(next)
				level = mini(level, cost)
	return used


## 뛰지 않고 start로 돌아올 수 있는 칸
func _return(start: int) -> PackedByteArray:
	var seen: PackedByteArray = []
	seen.resize(N * N)
	seen[start] = 1
	var queue: PackedInt32Array = [start]
	var at: int = 0
	while at < queue.size():
		var here: int = queue[at]
		at += 1
		for step: int in [1, -1, N, -N]:
			var next: int = here + step
			if next >= 0 and next < N * N and seen[next] == 0 and _heights[here] - _heights[next] <= 2.0:
				seen[next] = 1
				queue.append(next)
	return seen


## 점들을 따라 달린다. 끝까지 갔으면 true
func _follow(points: Array) -> bool:
	var ok: bool = true
	Input.action_press("move_forward")
	Input.action_press("run")
	for p: Array in points:
		var point: Vector2 = Vector2(p[0], p[2])
		ok = false
		for i: int in 300:
			var to: Vector2 = point - Vector2(_player.global_position.x, _player.global_position.z)
			if to.length() < 3.0:
				ok = true
				break
			_rig.yaw = atan2(-to.x, -to.y)
			_player.energy = 1.0  ## 달리기 소모는 여기서 보지 않는다
			await physics_frame
		if not ok:
			print("  %s에서 %s로 못 감" % [_player.global_position, point])
			break
	Input.action_release("run")
	Input.action_release("move_forward")
	return ok


func _run() -> void:
	await _open()
	for water: Node in root.find_children("*", "Water", true, false):  ## 다가오는 물결은 바다에만 (기획서 물 그래픽)
		_check((water as Water).waves == (water.name == "Sea"), "%s의 다가오는 물결" % water.name)
		if water is River:  ## 거품을 그리는 자리에 바위가 물 위로 나와 있는지 (기획서 물 그래픽 > 강물)
			for rock: Vector3 in (water as River).rocks:
				var top: float = (water as River).surface_at(rock)
				var ray: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(Vector3(rock.x, top + 8.0, rock.z), Vector3(rock.x, top - 4.0, rock.z), 1)
				var hit: Dictionary = (water as River).get_world_3d().direct_space_state.intersect_ray(ray)
				_check(not hit.is_empty() and hit["position"].y > top + 0.2, "%s 바위 %s" % [water.name, rock.round()])
	## 2m 격자의 높이. 물은 떠 있을 때 발 높이로
	_heights.resize(N * N)
	_wet.resize(N * N)
	var space: PhysicsDirectSpaceState3D = root.world_3d.direct_space_state
	var ray: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.new()
	ray.collide_with_areas = true
	for i: int in N * N:
		var x: float = (i % N - N / 2.0 + 0.5) * CELL
		var z: float = (floori(i / float(N)) - N / 2.0 + 0.5) * CELL
		ray.from = Vector3(x, 600, z)
		ray.to = Vector3(x, -20, z)
		ray.collision_mask = 5
		var hit: Dictionary = space.intersect_ray(ray)
		var y: float = -20.0 if hit.is_empty() else (hit["position"] as Vector3).y
		if not hit.is_empty() and hit["collider"] is Water:
			_wet[i] = 1
			ray.collision_mask = 1
			var bed: Dictionary = space.intersect_ray(ray)
			y = maxf(y - 0.7, -20.0 if bed.is_empty() else (bed["position"] as Vector3).y)
		_heights[i] = y

	var start: int = _index(_vec(_points["start"]))
	for need: int in [3, 6, 10]:
		var less: PackedByteArray = _reach(start, need - 1)
		var enough: PackedByteArray = _reach(start, need)
		var total: int = 0
		var early: int = 0
		var late: int = 0
		for gate: Dictionary in _points["gates"]:
			if int(gate["energy"]) == need:
				total += 1
				var at: int = _index(_vec(gate["from"]) + _vec(gate["dir"]) * 8.0)
				early += int(less[at] != 255)
				late += int(enough[at] != 255)
		_check(early == 0, "에너지 %d로는 다음 구역에 못 감 (%d곳)" % [need - 1, early])
		_check(late == total, "에너지 %d면 어디서든 다음 구역에 감 (%d/%d)" % [need, late, total])
	var back: PackedByteArray = _return(start)
	var stuck: Array[Vector2] = []
	for i: int in N * N:
		if back[i] == 0:
			stuck.append(Vector2((i % N - N / 2.0 + 0.5) * CELL, (floori(i / float(N)) - N / 2.0 + 0.5) * CELL))
	_check(stuck.is_empty(), "갇히는 곳 없음 (%d칸 %s)" % [stuck.size(), stuck.slice(0, 10)])

	## 메인 길: 구역마다 뛰지 않고 달려서 끝까지 간다. 강은 다리로 건넌다
	_player.has_run_skill = true
	for trail: Dictionary in _points["trails"]:
		var points: Array = trail["points"]
		var first: Vector3 = _vec(points[0])
		await _place(Vector3(first.x, _heights[_index(first)] + 1.0, first.z), 1)
		_check(await _follow(points), "%s을 끝까지 달림" % trail["name"])
	await _close()
