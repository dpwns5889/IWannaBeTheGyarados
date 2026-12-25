extends SceneTree
## 물·동굴 점검: 호수에서 뜨기, 강 물살, 폭포와 뒤쪽 동굴, 동굴 3쌍, 수집요소 기록 (기획서 섬 구성 > 배치, 이동과 에너지)

const SCENE: String = "res://assets/scenes/levels/level_01.tscn"
const PATH: String = "user://test_island_flow.json"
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


func _run() -> void:
	await _open()
	## 큰 호수: 높은 데서 떨어져도 수면에 뜨고, 수면에서 뛰고, 헤엄쳐 나온다
	var lake: Water = _level.get_node("Waters/LakeBig")
	var float_y: float = lake.surface_y() - 0.7
	var splashes: Array[float] = []
	_player.splashed.connect(func(height: float) -> void: splashes.append(height))
	await _place(Vector3(lake.global_position.x, float_y + 11.0, lake.global_position.z), 2)
	var shadow: Node3D = _player.get_node("GroundShadow")
	_check(shadow.visible and absf(shadow.global_position.y - lake.surface_y()) < 0.2, "공중에서 그림자가 수면에 있음 (y %.2f)" % shadow.global_position.y)
	await _frames(200)
	_check(splashes.size() == 1 and splashes[0] > 1.5, "높은 데서 떨어지면 한 번 크게 튐 (%s)" % [splashes])
	_check(absf(_player.global_position.y - float_y) < 0.1 and _player.is_in_water() and not _player.is_on_floor(), "호수 수면에 뜸 (y %.2f)" % _player.global_position.y)
	Input.action_press("jump")
	await _frames(36)
	Input.action_release("jump")
	var top: float = -INF
	for i: int in 60:
		await physics_frame
		top = maxf(top, _player.global_position.y)
	_check(absf(top - float_y - 6.0) < 0.4, "수면에서 에너지 2로 약 6m 뜀 (정점 %.2f)" % top)
	await _frames(120)
	_rig.yaw = PI / 2.0
	Input.action_press("move_forward")
	for i: int in 900:
		await physics_frame
		if _player.is_on_floor() and not _player.is_in_water():
			break
	Input.action_release("move_forward")
	_check(_player.is_on_floor() and not _player.is_in_water(), "호수에서 헤엄쳐 땅으로 나옴")
	await _frames(170)
	_check(_level.get_children().all(func(node: Node) -> bool: return not node is WaterSplash), "튄 이펙트는 스스로 사라짐")

	## 강: 가만히 있으면 떠내려가고, 상류로 헤엄쳐도 밀려나고, 옆으로는 나온다. 에너지가 찬다
	for zone: String in ["Ground", "Forest", "Forest2", "Forest3", "Cliff", "Cliff2", "Cliff3", "Summit", "Summit2"]:
		var river: River = _level.get_node("Waters/River" + zone)
		var mid: int = 0
		for i: int in range(2, river.path.size() - 8):  ## 좁은 곳 가운데 하류 쪽
			if river.left[i] + river.right[i] < 13.0:
				mid = i
				break
		var way: Vector3 = river.flow_at(river.path[mid])
		_check(mid > 0 and way.length() > 0.95, "%s 강에 물살이 있음" % zone)
		_check(range(river.path.size() - 1).all(func(i: int) -> bool: return river.path[i + 1].y <= river.path[i].y + 0.001), "%s 강은 내려가기만 함" % zone)
		for swim: bool in [false, true]:
			await _place(river.path[mid] + Vector3.DOWN * 0.5, 3)
			_player.energy = 0.0
			_check(_player.is_in_water(), "%s 강물에 닿음" % zone)
			var from: Vector3 = _player.global_position
			if swim:
				_face(from - way * 5.0)
				Input.action_press("move_forward")
			await _frames(60)
			Input.action_release("move_forward")
			var moved: float = (_player.global_position - from).dot(way)
			_check(moved > (0.5 if swim else 3.0), "%s 강에서 %s (%.1fm)" % [zone, "거슬러 헤엄쳐도 밀려남" if swim else "떠내려감", moved])
			_check(_player.energy > 0.9, "%s 강에서 에너지가 참" % zone)
		await _place(river.path[mid] + Vector3.DOWN * 0.5, 1)
		Input.action_press("move_forward")
		var out: bool = false
		for i: int in 200:
			_face(_player.global_position + way.cross(Vector3.UP) * 5.0)
			await physics_frame
			out = out or (_player.is_on_floor() and not _player.is_in_water())
		Input.action_release("move_forward")
		_check(out, "%s 강 옆으로 나옴" % zone)

	## 폭포: 위아래 수면과 이어지고, 물줄기 안에서는 뛰어도 못 오르고, 뒤쪽 동굴에 걸어 들어간다
	var shore: Image = (load("res://assets/textures/shore_map.png") as Texture2D).get_image()
	for entry: Array in [["FallForest", "Forest", "Ground", "Candies/Candy02"], ["FallCliff", "Cliff", "Forest3", "Stars/Star05"], ["FallSummit", "Summit", "Cliff3", "Stars/Star08"]]:
		var fall: Waterfall = _level.get_node("Waterfalls/" + entry[0])
		var above: River = _level.get_node("Waters/River" + entry[1])
		var below: River = _level.get_node("Waters/River" + entry[2])
		var lip: float = fall.global_position.y + fall.size.y * 0.5
		var foot: float = fall.global_position.y - fall.size.y * 0.5
		_check(absf(lip - above.path[above.path.size() - 1].y) < 0.02 and absf(foot - below.surface_at(fall.global_position)) < 0.02, "%s가 위아래 수면과 만남" % entry[0])
		var spot: Vector3 = Vector3(fall.global_position.x, fall.size.y * 0.5, fall.global_position.z)
		_check(above.fall_out.distance_to(spot) < 0.01 and below.fall_in.distance_to(spot) < 0.01, "%s 줄무늬가 위아래 강으로 이어짐" % entry[0])
		var baked: float = shore.get_pixel(int(spot.x + shore.get_width() * 0.5), int(spot.z + 2.0 + shore.get_height() * 0.5)).r
		_check(baked * baked * 64.0 - 4.0 > 8.0, "%s 앞을 가로지르는 물가 선이 없음 (%.1f)" % [entry[0], baked * baked * 64.0 - 4.0])
		await _place(Vector3(fall.global_position.x, foot - 0.5, fall.global_position.z + 0.3), 16)
		_check(_player.is_in_water(), "%s 밑은 물" % entry[0])
		Input.action_press("jump")
		await _frames(490)
		Input.action_release("jump")
		var high: float = -INF
		for i: int in 120:
			_player.global_position.x = fall.global_position.x
			_player.global_position.z = fall.global_position.z + 0.3
			await physics_frame
			high = maxf(high, _player.global_position.y)
		_check(high < lip - 1.0, "%s 물줄기 안에서는 못 오름 (%.1f < %.1f)" % [entry[0], high, lip])
		await _place(Vector3(fall.global_position.x, foot - 0.5, fall.global_position.z + 9.0), 1)
		_check(_level.has_node(entry[3]), "%s 앞에서는 아직 안 먹음" % entry[0])
		_check(await _walk_to(Vector3(fall.global_position.x, 0, fall.global_position.z - 11.5), 400), "%s 뒤 동굴로 들어감 (z %.1f)" % [entry[0], _player.global_position.z])
		_check(not _level.has_node(entry[3]), "%s 뒤 물건을 먹음" % entry[0])
		_check(_player.is_on_floor() and not _player.is_in_water(), "%s 동굴 안은 마른 땅" % entry[0])
		_check(await _walk_to(Vector3(fall.global_position.x, 0, fall.global_position.z + 6.0), 400), "%s 동굴에서 다시 나옴" % entry[0])
	_check(_save.collected.size() == 1 and _save.stars.size() == 2, "사탕과 별의 조각을 따로 저장 (%s, %s)" % [_save.collected, _save.stars])

	## 다리 밑으로 떠내려가며 지나간다
	for bridge: Dictionary in _points["bridges"]:
		var river: River = _level.get_node("Waters/River" + bridge["zone"])
		var mid: Vector3 = _vec(bridge["middle"])
		var way: Vector3 = river.flow_at(mid).normalized()
		var from: Vector3 = mid - way * 7.0
		await _place(Vector3(from.x, river.surface_at(from) - 0.6, from.z), 1)
		await _frames(260)
		_check((_player.global_position - mid).dot(way) > 4.0, "%s 다리 밑을 지나감" % bridge["zone"])
	_check(_save.stars.size() == 5, "다리 밑 별의 조각 3개 (%d)" % _save.stars.size())

	## 수집요소 표시와 저장
	var pearl: Collectible = _level.get_node("Pearls/Pearl13")
	await _place(pearl.global_position, 1)
	_check("Pearls/Pearl13" in _save.pearls and _player.level == 6, "진주는 저장만 되고 레벨은 그대로")
	_check((_level.get_node("HUD/Label") as Label).text.contains("진주 %d/30" % _save.pearls.size()), "HUD에 진주 수")
	_check((_level.get_node("HUD/PauseMenu/Center/Rows/Collection") as Label).text.contains("별의 조각 5/12"), "일시정지 화면에 별의 조각 수")

	## 안개는 서쪽 습지에서만 낀다
	var fog: Environment = (_level.get_node("WorldEnvironment") as WorldEnvironment).environment
	for entry: Array in [["Waters/LakeBig", true], ["Waters/LakeEast", false]]:
		await _place((_level.get_node(entry[0]) as Node3D).global_position, 1)
		await process_frame
		_check((fog.fog_density > 0.001) == entry[1], "%s의 안개 (%.4f)" % [entry[0], fog.fog_density])

	## 동굴: 들어가면 짝 앞으로 나오고 바로 움직일 수 있다. 바위는 옆에서 막힌다
	for cave: Cave in _level.get_node("Caves").get_children():
		await _place((cave.get_node("ExitPoint") as Node3D).global_position, 1, cave.global_rotation.y)
		Input.action_press("move_forward")
		for i: int in 120:
			await physics_frame
			if not _player.has_control:
				break
		_check(not _player.has_control, "%s에 걸어 들어감" % cave.name)
		Input.action_release("move_forward")
		await _frames(70)
		var exit_at: Vector3 = (cave.exit.get_node("ExitPoint") as Node3D).global_position
		_check(_player.global_position.distance_to(exit_at) < 1.0 and _player.has_control and cave.exit.exit == cave, "%s → %s 앞으로 나옴" % [cave.name, cave.exit.name])
		await _place(cave.to_global(Vector3(9, 0.4, -4)), 1, cave.global_rotation.y + PI / 2.0)
		Input.action_press("move_forward")
		await _frames(90)
		Input.action_release("move_forward")
		var side: float = cave.to_local(_player.global_position).x
		_check(side > 3.0 and side < 8.0, "%s 바위는 옆에서 막힘 (x %.1f)" % [cave.name, side])
	await _close()
