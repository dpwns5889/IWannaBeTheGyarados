extends SceneTree
## 섬 흐름 점검: 구역 턱, 점프 지형의 단, 퍼즐이 정한 에너지로 되고 하나 적으면 안 되는지 (기획서 섬 구성 > 배치)

const SCENE: String = "res://assets/scenes/levels/level_01.tscn"
const PATH: String = "user://test_level_flow.json"
## 섬 설계에서 뽑은 자리. tools/build_level.py가 만든다
const POINTS_PATH: String = "res://tests/island_points.json"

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
	_points = JSON.parse_string(FileAccess.get_file_as_string(POINTS_PATH))
	_save = root.get_node("SaveData")
	_save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	_save.reset()
	_save.player_position = _vec(_points["start"]) + Vector3(0, 0.05, 0)  ## 저장이 있는 것으로 해 오프닝을 건너뛴다
	_level = (load(SCENE) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	_rig = _player.get_node("CameraRig")
	await _frames(30)


func _close() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)


func _initialize() -> void:
	_run()


## 한자리에서 energy칸을 모아 to 쪽으로 뛴다. 닿은 뒤의 높이를 준다
func _hop(to: Vector3, energy: int) -> float:
	_face(to)
	Input.action_press("jump")
	await _frames(int(_player.tuning.charge_step_time * 60.0) * (energy - 1) + 6)
	return await _leap(to)


## 모으던 점프를 놓고 to 쪽으로 난다
func _leap(to: Vector3) -> float:
	_face(to)
	Input.action_release("jump")
	Input.action_press("move_forward")
	for i: int in 240:
		await physics_frame
		var left: Vector2 = Vector2(to.x - _player.global_position.x, to.z - _player.global_position.z)
		if left.length() < 0.6:
			Input.action_release("move_forward")
		else:
			_face(to)
		if i > 15 and (_player.is_on_floor() or _player.is_in_water()):
			break
	await _frames(10)
	Input.action_release("move_forward")
	return _player.global_position.y


## at으로 걸어간다
func _walk_to(at: Vector3, frames: int = 900) -> bool:
	Input.action_press("move_forward")
	var ok: bool = false
	for i: int in frames:
		if Vector2(at.x - _player.global_position.x, at.z - _player.global_position.z).length() < 0.7:
			ok = true
			break
		_face(at)
		await physics_frame
	Input.action_release("move_forward")
	await _frames(3)
	return ok


func _has(path: String) -> bool:
	var node: Node = _level.get_node_or_null(path)
	return node != null and not node.is_queued_for_deletion()


func _ground(at: Vector3) -> float:
	var hit: Dictionary = root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(at.x, 300, at.z), Vector3(at.x, -20, at.z), 1))
	return -INF if hit.is_empty() else (hit["position"] as Vector3).y


## 발판 위에서 energy칸으로 뛰어 다시 착지한다
func _stamp(plate: EnergyPlate, energy: int) -> void:
	await _place(plate.global_position + Vector3(0, 0.3, 0), energy)
	Input.action_press("jump")
	await _frames(int(_player.tuning.charge_step_time * 60.0) * (energy - 1) + 6)
	Input.action_release("jump")
	await _frames(10)
	for i: int in 240:
		await physics_frame
		if _player.is_on_floor():
			break
	await _frames(3)


func _run() -> void:
	await _open()
	## 구조: 물건 수, 발판 연결
	for entry: Array in [["candy", 15], ["pearl", 30], ["star", 12]]:
		_check(get_nodes_in_group(entry[0]).size() == entry[1], "%s %d개" % entry)
	for node: Node in get_nodes_in_group("energy_plate"):
		_check(node.get_signal_connection_list("activated").any(func(c: Dictionary) -> bool: return (c["callable"] as Callable).get_object() is Mover), "%s가 문·솟는 발판에 연결" % node.name)
	_check(_player.is_on_floor() and _player.is_in_water(), "시작 장소는 얕은 물가 바닥 (y %.2f)" % _player.global_position.y)

	## 구역 턱: 둘레 여러 곳에서 N이면 넘고 N-1이면 못 넘는다. 바위가 있는 곳은 건너뛴다
	var tested: Dictionary[int, int] = {}
	for gate: Dictionary in _points["gates"]:
		var from: Vector3 = _vec(gate["from"])
		var need: int = int(gate["energy"])
		if absf(_ground(from) - from.y) > 0.4:
			continue
		tested[need] = tested.get(need, 0) + 1
		var to: Vector3 = from + _vec(gate["dir"]) * 4.0
		for energy: int in [need - 1, need]:
			await _place(from + Vector3(0, 0.3, 0), energy)
			var y: float = await _hop(to, energy)
			_check((y > gate["top"] - 0.3) == (energy == need), "턱 %.1fm %s: 에너지 %d (y %.2f)" % [gate["top"], from.round(), energy, y])
	for need: int in [3, 6, 10]:
		_check(tested.get(need, 0) >= 8, "턱 %d칸을 8곳 넘게 점검 (%d)" % [need, tested.get(need, 0)])

	## 점프 지형: 단마다
	for jump: Dictionary in _points["jumps"]:
		var to: Vector3 = _vec(jump["to"])
		for energy: int in [int(jump["energy"]) - 1, int(jump["energy"])]:
			if energy == 0:
				continue
			await _place(_vec(jump["from"]) + Vector3(0, 0.15, 0), energy)
			var y: float = await _hop(to, energy)
			_check((y > to.y - 0.3) == (energy == int(jump["energy"])), "%s: 에너지 %d (y %.2f, 단 %.2f)" % [jump["name"], energy, y, to.y])

	## 왕복 발판: 바위 → 발판 → 기둥
	for entry: Array in [["ShuttleForest", "Candy08", 8], ["ShuttleSummit", "Candy13", 11]]:
		var shuttle: Shuttle = _level.get_node("Movers/" + entry[0])
		var candy: Vector3 = (_level.get_node("Candies/" + entry[1]) as Node3D).global_position
		for energy: int in [entry[2] - 1, entry[2]]:
			while shuttle.global_position.distance_to(shuttle._start) > 0.05:
				await physics_frame
			await _place(shuttle.global_position + Vector3(0, 0.3, 0), energy)
			Input.action_press("jump")  ## 타고 가며 모은다
			while shuttle.global_position.distance_to(shuttle._start + shuttle.offset) > 0.05 or _player.charge < energy:
				await physics_frame
				if not _player.is_on_floor():
					break
			_check(_player.is_on_floor() and _player.global_position.distance_to(shuttle.global_position) < 1.0, "%s를 타고 건넘" % entry[0])
			await _leap(candy)
			_check(_has("Candies/" + entry[1]) != (energy == entry[2]), "%s: 발판에서 에너지 %d" % [entry[1], energy])

	## 솟는 발판: 땅에서는 그 시점 최대 에너지로 못 닿고, 솟은 발판 위 물에서는 닿는다
	for entry: Array in [["LiftForest", "Candy07", "PlateForest", 6, 8], ["LiftSummit", "Candy15", "PlateSummit", 11, 15]]:
		var lift: Mover = _level.get_node("Movers/" + entry[0])
		var candy: Vector3 = (_level.get_node("Candies/" + entry[1]) as Node3D).global_position
		await _place(Vector3(candy.x, lift.global_position.y, candy.z + 2.5), entry[4])
		await _hop(candy, entry[4])
		_check(_has("Candies/" + entry[1]), "%s: 땅에서 에너지 %d로는 못 닿음" % [entry[1], entry[4]])
		var plate: EnergyPlate = _level.get_node("Plates/" + entry[2])
		await _stamp(plate, plate.required - 1)
		_check(not plate.pressed, "%s: 하나 모자라면 안 눌림" % entry[2])
		await _stamp(plate, plate.required)
		_check(plate.pressed and "Plates/" + entry[2] in _save.pressed, "%s: 눌리고 저장됨" % entry[2])
		await _frames(90)
		for energy: int in [entry[3] - 1, entry[3]]:
			await _place(lift.global_position + Vector3(0.5, 0.4, 0), energy)
			_check(_player.is_in_water(), "%s 위는 물" % entry[0])
			await _hop(candy, energy)
			_check(_has("Candies/" + entry[1]) != (energy == entry[3]), "%s: 발판 위에서 에너지 %d" % [entry[1], energy])

	## 돌집: 발판을 누르고 걸어가 문으로 들어가 먹는다
	for entry: Array in [["DoorBeach", "Candy04", "PlateBeach"], ["DoorForest", "Candy06", "PlateForestTimed"], ["DoorCliffTimed", "Candy10", "PlateCliffTimed"], ["DoorCliff", "Candy11", "PlateCliff"]]:
		var door: Mover = _level.get_node("Movers/" + entry[0])
		var plate: EnergyPlate = _level.get_node("Plates/" + entry[2])
		var inside: Vector3 = (_level.get_node("Candies/" + entry[1]) as Node3D).global_position
		var front: Vector3 = Vector3(inside.x, inside.y - 0.6, inside.z - 5.0)
		await _place(front, 1)
		await _walk_to(inside, 120)
		_check(_has("Candies/" + entry[1]), "%s: 닫혀 있으면 못 들어감" % entry[0])
		await _stamp(plate, plate.required)
		_check(plate.pressed, "%s 눌림" % entry[2])
		_check(await _walk_to(front, 1300) and await _walk_to(inside, 200), "%s: 걸어서 들어감 (%s, 문 %s)" % [entry[0], _player.global_position.round(), front.round()])
		_check(not _has("Candies/" + entry[1]), "%s 먹음" % entry[1])
		if plate.open_time > 0.0:
			while plate.pressed:
				await physics_frame
			await _frames(120)
			_check(door.position.distance_to(door._start) > 2.0, "%s: 안에 있으면 닫히지 않음" % entry[0])
			_check(await _walk_to(front, 200), "%s에서 걸어 나옴" % entry[0])
			await _frames(120)
			_check(door.position.distance_to(door._start) < 0.05, "%s: 나오면 닫힘" % entry[0])
			_check(not "Plates/" + entry[2] in _save.pressed, "시간제 발판은 저장하지 않음")
	await _close()
