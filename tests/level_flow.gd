extends SceneTree
## 섬 흐름 점검: 구역 턱과 사탕마다 정해 둔 에너지로 닿고, 하나 적으면 못 닿는지 (기획서 섬 구성 > 배치)

const SCENE: String = "res://assets/scenes/levels/level_01.tscn"
const PATH: String = "user://test_level_flow.json"

## 구역 가장자리 높이 (기획서 섬 구성 > 배치). 땅 높이는 레이로 잰다
const FOREST: float = 24.2
const CLIFF: float = 78.9
const SUMMIT: float = 117.6
## 구역 턱: 턱 앞쪽 위치(x, z. 여기서 턱을 찾아 바로 앞에 선다), 다가갈 방향, 필요 에너지, 위 구역 가장자리 높이
const GATES: Array[Array] = [
	[Vector2(44, 330), "move_forward", 3, FOREST],
	[Vector2(-20, 192), "move_forward", 6, CLIFF],
	[Vector2(-14, 112), "move_forward", 10, SUMMIT],
]
## 비탈: 구역 바깥쪽에서 안쪽 턱 앞까지 걸어 올라간다. 출발(x, z), 방향, 도착해야 하는 높이
const SLOPES: Array[Array] = [
	["해변 남쪽", Vector2(60, 400), "move_forward", 19.0], ["해변 동쪽", Vector2(400, -120), "move_left", 19.0],
	["숲 남쪽", Vector2(-20, 290), "move_forward", 69.0], ["숲 북동쪽", Vector2(130, -310), "move_back", 69.0],
	["절벽 남쪽", Vector2(10, 172), "move_forward", 101.5],
]
## 우회 면(바다 쪽·먼 구역 쪽): 이름, 출발 위치, 다가갈 방향, 정식 진입보다 하나 적은 에너지, 위 구역 바닥 높이
const BYPASSES: Array[Array] = [
	["해변 → 숲 동쪽", Vector2(365, 0), "move_left", 2, FOREST],
	["해변 → 숲 북쪽", Vector2(-40, -365), "move_back", 2, FOREST],
	["해변 → 숲 서쪽", Vector2(-365, 60), "move_right", 2, FOREST],
	["숲 → 절벽 동쪽", Vector2(215, 90), "move_left", 5, CLIFF],
	["숲 → 절벽 북쪽", Vector2(0, -215), "move_back", 5, CLIFF],
	["큰 호수 → 폭포 위", Vector2(-184, -20), "move_right", 5, CLIFF],
	["절벽 → 정상 동쪽", Vector2(122, 0), "move_left", 9, SUMMIT],
	["절벽 → 정상 북쪽", Vector2(0, -122), "move_back", 9, SUMMIT],
	["절벽 → 정상 서쪽", Vector2(-122, 10), "move_right", 9, SUMMIT],
]
## 달려서 건너뛰기: 이름, 출발 위치(받침·지붕 윗면), 방향, 거기 오르고 남는 최대 에너지, 위 구역 바닥 높이
const RUN_JUMPS: Array[Array] = [
	["절벽 돌집 지붕 → 정상", Vector2(90, -152), "move_back", 6, SUMMIT],
	["절벽 동굴 바위 → 정상", Vector2(-160, 56), "move_right", 6, SUMMIT],
]
## 받침 위 사탕: 이름, 필요 에너지 (남쪽 2.5m에서 북쪽으로 다가간다)
const PILLAR_CANDIES: Array[Array] = [
	["Candy03", 2], ["Candy05", 3], ["Candy06", 4], ["Candy08", 5], ["Candy09", 5],
	["Candy10", 6], ["Candy12", 7], ["Candy13", 8], ["Candy14", 9],
]
## 솟는 발판 옆 기둥: 사탕, 솟는 발판, 발판 위에서 필요 에너지, 땅에서(남쪽) 그 시점 최대 에너지로는 못 닿음
const LIFT_CANDIES: Array[Array] = [
	["Candy07", "Movers/LiftForest", 6, 8],
	["Candy15", "Movers/LiftSummit", 11, 15],
]
## 돌집 사탕: 사탕, 문
const HUT_CANDIES: Array[Array] = [["Candy04", "Movers/DoorBeach"], ["Candy11", "Movers/DoorCliff"]]

var _fails: int = 0
var _level: Node
var _player: Player


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _place(pos: Vector3, energy: int) -> void:
	_player.global_position = pos
	_player.velocity = Vector3.ZERO
	_player.max_energy = energy
	_player.energy = energy
	await _frames(20)


## dir로 벽에 기댄 채 energy칸 차지해서 뛴다
func _jump(dir: String, energy: int) -> void:
	Input.action_press(dir)
	Input.action_press("jump")
	await _frames(int(_player.tuning.charge_step_time * 60.0) * energy + 6)
	Input.action_release("jump")
	await _frames(150)
	Input.action_release(dir)
	await _frames(10)


func _has(path: String) -> bool:
	var node: Node = _level.get_node_or_null(path)
	return node != null and not node.is_queued_for_deletion()


## (x, z)의 땅 위 5cm. 둘레 reach m에서 가장 높은 곳을 찾을 수도 있다 (울퉁불퉁한 바위 꼭대기에 세우기)
func _ground(at: Vector2, reach: float = 0.0) -> Vector3:
	var best: Vector3 = Vector3(at.x, -INF, at.y)
	var n: int = int(reach / 0.25)
	for ix: int in range(-n, n + 1):
		for iz: int in range(-n, n + 1):
			var from: Vector3 = Vector3(at.x + ix * 0.25, 300.0, at.y + iz * 0.25)
			var hit: Dictionary = root.world_3d.direct_space_state.intersect_ray(
				PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 320.0, 1))
			if not hit.is_empty() and (hit["position"] as Vector3).y > best.y + 0.001:
				best = hit["position"]
	return best + Vector3(0, 0.05, 0)


## from에서 dir로 가며 2m 넘게 솟는 턱을 찾아 그 1m 앞의 땅을 준다
func _before_wall(from: Vector2, dir: String) -> Vector3:
	var step: Vector2 = {"move_forward": Vector2(0, -0.25), "move_back": Vector2(0, 0.25), "move_left": Vector2(-0.25, 0), "move_right": Vector2(0.25, 0)}[dir]
	var last: float = _ground(from).y
	for i: int in 400:
		var here: float = _ground(from + step * i).y
		if here > last + 2.0:
			return _ground(from + step * (i - 5))
		last = here
	_check(false, "%s에서 %s 쪽에 턱이 있음" % [from, dir])
	return _ground(from)


func _initialize() -> void:
	_run()


func _run() -> void:
	var save: Node = root.get_node("SaveData")
	save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	save.reset()
	save.player_position = Vector3(-10, 8.3, 364)  ## 시작 위치. 저장이 있는 것으로 해 오프닝을 건너뛴다
	_level = (load(SCENE) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	await _frames(60)

	## 구조: 사탕 15개(이름 고정), 발판마다 연결, 지형 충돌
	var candies: Array[Node] = get_nodes_in_group("candy")
	_check(candies.size() == 15, "사탕 15개 (실제 %d)" % candies.size())
	for i: int in range(1, 16):
		_check(_has("Candies/Candy%02d" % i), "Candy%02d 있음" % i)
	for node: Node in get_nodes_in_group("energy_plate"):
		var to_mover: bool = node.get_signal_connection_list("activated").any(
			func(c: Dictionary) -> bool: return (c["callable"] as Callable).get_object() is Mover)
		_check(to_mover, "%s가 문·솟는 발판에 연결" % node.name)
	_check(_level.find_children("*", "StaticBody3D", true, false).size() >= 20, "섬 지형에 충돌이 있음")
	_check(_player.is_on_floor() and _player.is_in_water(), "시작 장소는 얕은 물가 바닥")

	## 구역 턱: N이면 오르고 N-1이면 못 오른다
	for gate: Array in GATES:
		var pos: Vector3 = _before_wall(gate[0], gate[1])
		var need: int = gate[2]
		var top: float = gate[3]
		await _place(pos, need - 1)
		await _jump(gate[1], need - 1)
		_check(_player.global_position.y < top - 1.0, "턱 %.1fm: 에너지 %d로는 못 오름 (y %.2f)" % [top, need - 1, _player.global_position.y])
		await _place(pos, need)
		await _jump(gate[1], need)
		_check(_player.global_position.y > top - 0.2, "턱 %.1fm: 에너지 %d로 오름 (y %.2f)" % [top, need, _player.global_position.y])

	## 땅은 어디나 걸어 다닐 수 있는 기울기. 80도부터는 구역 턱으로 본다
	var steep: Array[Vector2] = []
	for x: int in range(-408, 410, 4):
		for z: int in range(-408, 410, 4):
			var from: Vector3 = Vector3(x, 300.0, z)
			var hit: Dictionary = root.world_3d.direct_space_state.intersect_ray(
				PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 320.0, 1))
			if hit.is_empty() or not String((hit["collider"] as Node).get_parent().name) in ["Ground", "Forest", "Cliff", "Summit"]:
				continue
			var angle: float = rad_to_deg((hit["normal"] as Vector3).angle_to(Vector3.UP))
			if angle > 45.0 and angle < 80.0:
				steep.append(Vector2(x, z))
	_check(steep.is_empty(), "45도를 넘는 비탈 없음 (%d곳 %s)" % [steep.size(), steep.slice(0, 12)])

	## 비탈: 걸어서 턱 앞까지 올라간다
	for entry: Array in SLOPES:
		await _place(_ground(entry[1]), 1)
		Input.action_press(entry[2])
		var climbed: float = -INF
		for i: int in 1800:
			await physics_frame
			climbed = maxf(climbed, _player.global_position.y)
		Input.action_release(entry[2])
		_check(climbed > entry[3] and climbed < entry[3] + 3.0, "%s 비탈을 걸어 오름 (y %.1f, 목표 %.1f)" % [entry[0], climbed, entry[3]])

	## 우회: 다른 면에서도 진입 에너지가 모자라면 못 오른다 (뛰긴 뛰었는지도 본다)
	for entry: Array in BYPASSES:
		## 폭포 아래 호수는 물에 떠서 다가간다
		var from: Vector3 = _ground(entry[1]) if entry[0].begins_with("큰 호수") else _before_wall(entry[1], entry[2])
		await _place(from, entry[3])
		var jumps: Array[int] = []
		var on_jump: Callable = func(used: int) -> void: jumps.append(used)
		_player.jumped.connect(on_jump)
		await _jump(entry[2], entry[3])
		_player.jumped.disconnect(on_jump)
		_check(jumps == [entry[3]], "%s: 에너지 %d로 뜀 (실제 %s)" % [entry[0], entry[3], jumps])
		_check(_player.global_position.y > from.y - 2.0, "%s: 벽을 뚫고 떨어지지 않음 (y %.2f)" % [entry[0], _player.global_position.y])
		_check(_player.global_position.y < entry[4] - 1.0, "%s: 에너지 %d로는 못 오름 (y %.2f)" % [entry[0], entry[3], _player.global_position.y])

	## 받침 위 사탕
	for entry: Array in PILLAR_CANDIES:
		var path: String = "Candies/" + entry[0]
		var candy: Node3D = _level.get_node(path)
		var start: Vector3 = _ground(Vector2(candy.global_position.x, candy.global_position.z + 2.5))
		var need: int = entry[1]
		if need > 1:
			await _place(start, need - 1)
			await _jump("move_forward", need - 1)
			_check(_has(path), "%s: 에너지 %d로는 못 닿음" % [entry[0], need - 1])
		await _place(start, need)
		await _jump("move_forward", need)
		_check(not _has(path), "%s: 에너지 %d로 닿음" % [entry[0], need])

	## 솟는 발판 옆 기둥: 땅에서는 그 시점 최대 에너지로도 못 닿고, 솟은 발판 위 물에서는 닿는다
	for entry: Array in LIFT_CANDIES:
		var path: String = "Candies/" + entry[0]
		var lift: Mover = _level.get_node(entry[1])
		var candy: Node3D = _level.get_node(path)
		var ground: Vector3 = Vector3(candy.global_position.x, lift.global_position.y - 0.15, candy.global_position.z + 2.5)
		await _place(ground, entry[3])
		await _jump("move_forward", entry[3])
		_check(_has(path), "%s: 땅에서 에너지 %d로는 못 닿음" % [entry[0], entry[3]])
		lift.activate(false)  ## activate(true) 직후의 global_position은 다음 물리 프레임까지 옛 값이라 쓰지 않는다
		await _frames(90)
		var on_lift: Vector3 = lift.global_position + Vector3(1.0, 0.3, 0)
		await _place(on_lift, entry[2] - 1)
		_check(_player.is_in_water(), "%s: 솟은 발판 위는 물" % entry[0])
		await _jump("move_right", entry[2] - 1)
		_check(_has(path), "%s: 발판 위에서 에너지 %d로는 못 닿음" % [entry[0], entry[2] - 1])
		await _place(on_lift, entry[2])
		await _jump("move_right", entry[2])
		_check(not _has(path), "%s: 발판 위에서 에너지 %d로 닿음" % [entry[0], entry[2]])

	## 돌집: 문이 닫혀 있으면 못 들어가고, 열리면 걸어 들어가 먹는다
	for entry: Array in HUT_CANDIES:
		var path: String = "Candies/" + entry[0]
		var door: Mover = _level.get_node(entry[1])
		var outside: Vector3 = door.global_position + Vector3(0, -1.0, -2.0)
		for open: bool in [false, true]:
			if open:
				door.activate(true)
			await _place(outside, 1)
			Input.action_press("move_back")
			await _frames(120)
			Input.action_release("move_back")
			_check(_has(path) != open, "%s: 문이 %s" % [entry[0], "열리면 먹음" if open else "닫혀 있으면 못 먹음"])

	## 달려서 건너뛰기: 제자리에서 차지하고 떼는 순간 달린다. 사탕·솟는 발판이 끝난 뒤라 여기서 본다
	_player.has_run_skill = true
	for entry: Array in RUN_JUMPS:
		var energy: int = entry[3]
		var top: Vector3 = _ground(entry[1], 2.0)
		await _place(top, energy + 1)
		for i: int in 60:
			if _player.is_on_floor():
				break
			await physics_frame
		_player.energy = energy + 0.9  ## 달리기 소모로 한 칸 줄지 않게 넉넉히
		_check(_player.is_on_floor(), "%s: 출발 위치에 섬" % entry[0])
		_check(absf(_player.global_position.y - top.y) < 0.5, "%s: 바닥을 뚫지 않음 (y %.2f, 바닥 %.2f)" % [entry[0], _player.global_position.y, top.y])
		Input.action_press("jump")
		await _frames(int(_player.tuning.charge_step_time * 60.0) * energy - 6)
		var charged: int = _player.charge
		Input.action_press(entry[2])
		Input.action_press("run")
		Input.action_release("jump")
		await _frames(2)
		var speed: float = Vector2(_player.velocity.x, _player.velocity.z).length()
		_check(charged == energy and speed > 11.0, "%s: 에너지 %d로 달려 뜀 (차지 %d, 속도 %.1f)" % [entry[0], energy, charged, speed])
		var over: bool = false
		for i: int in 240:
			await physics_frame
			over = over or (_player.is_on_floor() and absf(_player.global_position.y - entry[4]) < 0.2)
		Input.action_release(entry[2])
		Input.action_release("run")
		_check(not over, "%s: 달려도 못 건너뜀" % entry[0])

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
