extends SceneTree
## 메인 길 점검: 길을 따라 끝까지 오를 수 있고, 에너지가 모자라면 다음 구역에 못 가고, 갇히는 곳이 없는지 (기획서 섬 구성 > 배치)

const SCENE: String = "res://assets/scenes/levels/level_01.tscn"
const PATH: String = "user://test_trail_flow.json"
## 구간: 이름, 지나는 점(x, z), 도착 높이. 구간 사이는 턱이다
const LEGS: Array[Array] = [
	["해변", [Vector2(20, 217), Vector2(38, 224), Vector2(70, 262), Vector2(92, 312), Vector2(130, 346), Vector2(165, 346), Vector2(195, 338), Vector2(238, 328),
		Vector2(264, 300), Vector2(258, 272), Vector2(225, 262), Vector2(176, 263)], 25.8],
	["숲 골짜기", [Vector2(165, 248), Vector2(165, 228), Vector2(152, 212), Vector2(110, 204), Vector2(76, 188), Vector2(60, 165), Vector2(58, 138),
		Vector2(40, 124), Vector2(0, 122), Vector2(-40, 128), Vector2(-70, 146), Vector2(-110, 156), Vector2(-140, 145), Vector2(-150, 122),
		Vector2(-166, 80), Vector2(-172, 30), Vector2(-166, -5), Vector2(-150, -18)], 81.3],
	["숲 호수", [Vector2(165, 228), Vector2(196, 196), Vector2(206, 130), Vector2(218, 90), Vector2(245, 40), Vector2(250, -30), Vector2(258, -100),
		Vector2(240, -145), Vector2(190, -205), Vector2(130, -245), Vector2(60, -292), Vector2(0, -296), Vector2(-60, -300), Vector2(-115, -268),
		Vector2(-180, -222), Vector2(-215, -165), Vector2(-230, -100), Vector2(-280, -80), Vector2(-297, -30), Vector2(-284, 20), Vector2(-268, 58),
		Vector2(-262, 110), Vector2(-232, 152), Vector2(-195, 162), Vector2(-160, 160), Vector2(-140, 156)], 60.0],
	["절벽", [Vector2(-130, -17), Vector2(-112, -5), Vector2(-108, 35), Vector2(-78, 58), Vector2(-62, 80), Vector2(-48, 90), Vector2(0, 90), Vector2(48, 90),
		Vector2(57, 81), Vector2(48, 72), Vector2(0, 72), Vector2(-30, 72), Vector2(-39, 63), Vector2(-30, 54), Vector2(10, 55), Vector2(36, 54),
		Vector2(46, 40), Vector2(46, 28), Vector2(75, 26), Vector2(104, 10), Vector2(130, -32), Vector2(138, -90), Vector2(124, -130), Vector2(96, -172),
		Vector2(66, -190), Vector2(20, -190), Vector2(-16, -188), Vector2(-26, -178), Vector2(-16, -168), Vector2(20, -168), Vector2(50, -168),
		Vector2(60, -158), Vector2(50, -148), Vector2(32, -146), Vector2(14, -134), Vector2(4, -132)], 145.3],
	["정상", [Vector2(0, -118), Vector2(5, -100), Vector2(6, -84), Vector2(-2, -68), Vector2(-6, -54), Vector2(10, -50)], 160.0],
]
const CELL: float = 2.0
const N: int = 480

var _fails: int = 0
var _level: Node
var _player: Player
var _heights: PackedFloat32Array


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _ground(x: float, z: float) -> float:
	var hit: Dictionary = root.world_3d.direct_space_state.intersect_ray(
		PhysicsRayQueryParameters3D.create(Vector3(x, 300, z), Vector3(x, -20, z), 1))
	return -INF if hit.is_empty() else (hit["position"] as Vector3).y


func _index(x: float, z: float) -> int:
	return int(z / CELL + N / 2.0) * N + int(x / CELL + N / 2.0)


## start에서 갈 수 있는 칸. up보다 높은 턱은 못 오르고 떨어지는 건 된다. back이면 거꾸로 start로 돌아올 수 있는 칸
func _flood(start: int, up: float, back: bool = false) -> PackedByteArray:
	var seen: PackedByteArray = []
	seen.resize(N * N)
	seen[start] = 1
	var queue: PackedInt32Array = [start]
	var at: int = 0
	var sign: float = -1.0 if back else 1.0
	while at < queue.size():
		var here: int = queue[at]
		at += 1
		var y: float = _heights[here]
		for step: int in [1, -1, N, -N]:
			var next: int = here + step
			if next < 0 or next >= N * N or seen[next] == 1 or (_heights[next] - y) * sign > up:
				continue
			seen[next] = 1
			queue.append(next)
	return seen


## 점들을 따라 달린다. 끝까지 갔으면 true
func _follow(points: Array) -> bool:
	var rig: CameraRig = _player.get_node("CameraRig")
	var ok: bool = true
	Input.action_press("move_forward")
	Input.action_press("run")
	for point: Vector2 in points:
		ok = false
		for i: int in 900:
			var to: Vector2 = point - Vector2(_player.global_position.x, _player.global_position.z)
			if to.length() < 3.0:
				ok = true
				break
			rig.yaw = atan2(-to.x, -to.y)
			_player.energy = 1.0  ## 달리기 소모는 여기서 보지 않는다
			await physics_frame
		if not ok:
			print("  %s에서 %s로 못 감" % [_player.global_position, point])
			break
	Input.action_release("run")
	Input.action_release("move_forward")
	return ok


func _initialize() -> void:
	_run()


func _run() -> void:
	var save: Node = root.get_node("SaveData")
	save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	save.reset()
	save.player_position = Vector3(5, 2.9, 214)
	_level = (load(SCENE) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	for i: int in 10:
		await physics_frame

	## 도달: 2m 격자의 땅 높이로 본다. 바다는 물에 뜨는 높이로
	_heights.resize(N * N)
	for iz: int in N:
		for ix: int in N:
			_heights[iz * N + ix] = maxf(_ground((ix - N / 2.0 + 0.5) * CELL, (iz - N / 2.0 + 0.5) * CELL), -1.0)
	var start: int = _index(5, 214)
	var open: PackedFloat32Array = _heights.duplicate()
	for name: String in ["1", "2", "3"]:  ## 닫힌 숏컷 문은 얇아 격자가 놓칠 수 있어 직접 막는다
		var door: Transform3D = (_level.get_node("Movers/DoorShortcut" + name) as Node3D).global_transform
		for x: int in range(-4, 5):
			for z: int in range(-1, 2):
				var at: Vector3 = door * Vector3(x, 0, z)
				_heights[_index(at.x, at.z)] = 1000.0
	## 구역의 최대 에너지, 그때 닿으면 안 되는 고원 높이. 멀리 뛰어도 안 되게 가장 높은 곳에서 뛴 정점으로 잰다
	for entry: Array in [[2, 30.0], [5, 90.0], [9, 160.0]]:
		var seen: PackedByteArray = _flood(start, maxf(2.0, entry[0] * 1.5 + 0.3))
		var top: float = -INF
		for i: int in N * N:
			if seen[i] == 1:
				top = maxf(top, _heights[i])
		_check(top + entry[0] * 1.5 + 0.3 < entry[1], "에너지 %d로 닿는 가장 높은 곳 %.1fm에서 뛰어도 %.0fm 고원에 못 감" % [entry[0], top, entry[1]])
	for entry: Array in [[3, Vector2(0, 122), "숲 위층"], [6, Vector2(104, 10), "절벽 위층"], [10, Vector2(56, -52), "꼭대기"],
			[1, Vector2(218, 376), "곶 언덕 위"], [1, Vector2(-276, 294), "남서쪽 언덕 위"], [3, Vector2(-266, -174), "숲 서쪽 언덕 위"], [3, Vector2(280, 32), "숲 동쪽 언덕 위"]]:
		_check(_flood(start, maxf(2.0, entry[0] * 1.5 + 0.1))[_index(entry[1].x, entry[1].y)] == 1, "에너지 %d면 %s까지 감" % [entry[0], entry[2]])
	_heights = open
	var back: PackedByteArray = _flood(start, 2.0, true)
	var stuck: Array[Vector2] = []
	for i: int in N * N:
		if back[i] == 0:
			stuck.append(Vector2((i % N - N / 2.0 + 0.5) * CELL, (floori(i / float(N)) - N / 2.0 + 0.5) * CELL))
	_check(stuck.is_empty(), "갇히는 곳 없음 (%d칸 %s)" % [stuck.size(), stuck.slice(0, 10)])

	## 메인 길을 처음부터 끝까지 뛰지 않고 달려서 오른다
	_player.has_run_skill = true
	_player.max_energy = 1
	for leg: Array in LEGS:
		var points: Array = leg[1]
		if leg[0] == "정상":
			for i: int in 41:  ## 봉우리를 감는 나선
				var angle: float = PI + TAU * 1.5 * i / 40.0
				var radius: float = 52.0 - 19.0 * i / 40.0
				points = points + [Vector2(62 + radius * cos(angle), -50 - radius * sin(angle))]
			points = points + [Vector2(93, -58), Vector2(87, -65), Vector2(78, -66), Vector2(70, -64)]
		_player.global_position = Vector3(points[0].x, _ground(points[0].x, points[0].y) + 0.1, points[0].y)
		_player.velocity = Vector3.ZERO
		var goal: float = 200.0 if leg[0] == "정상" else leg[2]
		var ok: bool = await _follow(points)
		_check(ok and absf(_player.global_position.y - goal) < 4.5, "%s 길을 끝까지 오름 (y %.1f, 목표 %.1f)" % [leg[0], _player.global_position.y, goal])

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
