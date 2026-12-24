extends SceneTree
## 큰 섬 흐름 점검: 호수에서 뜨기, 동굴 3쌍, 숏컷 3개, 작은 폭포 뒤 사탕 (기획서 섬 구성 > 배치, 이동과 에너지)

const SCENE: String = "res://assets/scenes/levels/level_01.tscn"
const PATH: String = "user://test_island_flow.json"
## 숏컷: 번호, 비탈 끝(위 고원) 높이
const SHORTCUTS: Array[Array] = [["1", 30.0], ["2", 90.0], ["3", 160.0]]

var _fails: int = 0
var _save: Node
var _level: Node
var _player: Player
var _rig: CameraRig


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _place(pos: Vector3, energy: int, yaw: float = 0.0) -> void:
	_player.warp(pos, yaw)
	_player.max_energy = energy
	_player.energy = energy
	await _frames(20)


func _walk(n: int) -> void:
	Input.action_press("move_forward")
	await _frames(n)
	Input.action_release("move_forward")
	await _frames(5)


func _jump(energy: int) -> void:
	Input.action_press("jump")
	await _frames(int(_player.tuning.charge_step_time * 60.0) * (energy - 1) + 6)
	Input.action_release("jump")


func _initialize() -> void:
	_run()


func _run() -> void:
	_save = root.get_node("SaveData")
	_save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	_save.reset()
	_save.player_position = Vector3(5, -0.8, 278.2)
	_level = (load(SCENE) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	_rig = _player.get_node("CameraRig")
	await _frames(30)

	## 큰 호수: 높은 데서 떨어져도 수면에 뜨고, 수면에서 뛰고, 헤엄쳐 나온다
	var lake: Water = _level.get_node("Waters/LakeBig")
	var float_y: float = lake.global_position.y + lake.size.y / 2.0 - 0.7  ## 떠 있을 때 발 높이
	var splashes: Array[float] = []
	_player.splashed.connect(func(height: float) -> void: splashes.append(height))
	await _place(Vector3(lake.global_position.x, float_y + 11.0, lake.global_position.z), 2)
	var shadow: Node3D = _player.get_node("GroundShadow")
	_check(shadow.visible and absf(shadow.global_position.y - lake.surface_y()) < 0.2, "공중에서 그림자가 수면에 있음 (y %.2f)" % shadow.global_position.y)
	await _frames(200)
	_check(splashes.size() == 1 and splashes[0] > 1.5, "높은 데서 떨어지면 한 번 크게 튐 (%s)" % [splashes])
	_check(absf(_player.global_position.y - float_y) < 0.1 and _player.is_in_water(), "호수 수면에 뜸 (y %.2f)" % _player.global_position.y)
	_check(not _player.is_on_floor(), "호수 바닥에 서 있지 않음")
	await _jump(2)
	var top: float = -INF
	for i: int in 60:
		await physics_frame
		top = maxf(top, _player.global_position.y)
	_check(absf(top - float_y - 3.0) < 0.3, "수면에서 에너지 2로 약 3m 뜀 (정점 %.2f)" % top)
	await _frames(120)
	_check(absf(_player.global_position.y - float_y) < 0.1, "뛴 뒤 다시 뜸 (y %.2f)" % _player.global_position.y)
	_rig.yaw = PI  ## 남쪽 물가로
	await _walk(480)
	_check(_player.is_on_floor() and not _player.is_in_water(), "호수에서 헤엄쳐 땅으로 나옴 (y %.2f)" % _player.global_position.y)

	_check(_level.get_children().all(func(node: Node) -> bool: return not node is WaterSplash), "튄 이펙트는 스스로 사라짐")
	splashes.clear()
	_rig.yaw = 0.0
	Input.action_press("move_forward")
	for i: int in 600:
		await physics_frame
		if _player.is_in_water():
			break
	Input.action_release("move_forward")
	await _frames(40)
	_check(_player.is_in_water(), "다시 호수로 걸어 들어감 (z %.1f)" % _player.global_position.z)
	_check(splashes.size() == 1 and splashes[0] < 0.8, "걸어 들어가면 한 번 작게 튐 (%s)" % [splashes])

	## 동굴: 양쪽 모두 들어가면 짝 앞으로 나오고 바로 움직일 수 있다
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
		var out: Vector3 = (cave.exit.get_node("ExitPoint") as Node3D).global_position
		_check(_player.global_position.distance_to(out) < 1.0, "%s → %s 앞으로 나옴" % [cave.name, cave.exit.name])
		_check(_player.has_control and _player.is_on_floor(), "%s에서 나온 뒤 움직일 수 있음" % cave.name)
		## 바위 옆(+X)에서 부딪치면 막혀야 한다 (면이 뒤집히면 뚫린다)
		await _place(cave.to_global(Vector3(9, 0.2, -4)), 1, cave.global_rotation.y + PI / 2.0)
		await _walk(90)
		var side: float = cave.to_local(_player.global_position).x
		_check(side > 3.0 and side < 8.0, "%s 바위는 옆에서 막힘 (x %.1f)" % [cave.name, side])
		_check(cave.exit.exit == cave, "%s는 서로 이어짐" % cave.name)

	## 숏컷: 닫혀 있으면 막히고, 필요 에너지 점프로만 열리고, 열리면 걸어 올라간다
	for entry: Array in SHORTCUTS:
		var plate: EnergyPlate = _level.get_node("Plates/PlateShortcut" + entry[0])
		var door: Mover = _level.get_node("Movers/DoorShortcut" + entry[0])
		var gate: Transform3D = door.global_transform  ## 문의 -Z가 비탈 안쪽
		var bottom: Vector3 = gate * Vector3(0, -1.3, 3)
		await _place(bottom, 1, gate.basis.get_euler().y)
		await _walk(120)
		_check(absf((gate.affine_inverse() * _player.global_position).z - 1.5) < 1.5, "숏컷 %s: 문이 닫혀 있으면 막힘" % entry[0])
		for energy: int in [plate.required - 1, plate.required]:
			await _place(plate.global_position + Vector3(0, 0.3, 0), energy)
			await _jump(energy)
			await _frames(150)
			_check(plate.pressed == (energy == plate.required), "숏컷 %s: 에너지 %d로 %s" % [entry[0], energy, "눌림" if energy == plate.required else "안 눌림"])
		await _frames(70)
		await _place(bottom, 1, gate.basis.get_euler().y)
		var reached: bool = false
		Input.action_press("move_forward")
		for i: int in 480:
			await physics_frame
			reached = reached or (_player.is_on_floor() and _player.global_position.y > entry[1] - 0.15)
		Input.action_release("move_forward")
		_check(reached, "숏컷 %s: 열리면 걸어서 위 구역으로 (y %.2f)" % [entry[0], _player.global_position.y])
		_check("Plates/PlateShortcut" + entry[0] in _save.pressed, "숏컷 %s: 저장됨" % entry[0])

	## 작은 폭포: 물줄기를 지나 뒤쪽 굴의 사탕을 먹는다
	for entry: Array in [["SmallFall", "LakeSmallFall", "LakeStream", "Stream1"], ["BigFall", "LakeFall", "LakeCliff", "Stream2"]]:
		var fall: Waterfall = _level.get_node("Waterfalls/" + entry[0])
		var below: Water = _level.get_node("Waters/" + entry[1])
		## 폭포 위쪽 끝은 물길 수면, 아래쪽 끝은 호수 수면과 만난다. 물길은 호수가 함께 그려 숨겨도 물로 남는다
		var above: Water = _level.get_node("Waters/" + entry[2])
		var stream: Water = _level.get_node("Waters/" + entry[3])
		_check(absf(fall.global_position.y + fall.size.y * 0.5 - above.surface_y()) < 0.01, "%s 위쪽 끝이 물길 수면과 만남" % entry[0])
		_check(absf(fall.global_position.y - fall.size.y * 0.5 - below.surface_y()) < 0.01, "%s 아래쪽 끝이 호수 수면과 만남" % entry[0])
		_check(not above.surface.is_empty() and not stream.visible, "%s 물길 수면이 한 장" % entry[0])
		await _place(stream.global_position, 1)
		_check(_player.is_in_water(), "%s 물길에서도 물에 닿음" % entry[0])
		for side: float in [-0.4, 0.0, 0.4]:
			await _place(Vector3(fall.global_position.x + fall.size.x * side, below.surface_y() + 0.5, fall.global_position.z + 0.8), 1)
			await _frames(60)
			_check(_player.is_in_water() and not _player.is_on_floor(), "%s 물줄기가 호수 물에 떨어짐 (y %.2f)" % [entry[0], _player.global_position.y])
	await _place(Vector3(-30, 3.0, 216), 1)
	_check(_level.has_node("Candies/Candy02"), "폭포 앞에서는 아직 안 먹음")
	await _walk(200)
	_check(not _level.has_node("Candies/Candy02"), "폭포 뒤 사탕을 먹음 (z %.1f)" % _player.global_position.z)
	_check(_player.is_on_floor() and not _player.is_in_water(), "굴 안은 마른 땅 (y %.2f)" % _player.global_position.y)
	_rig.yaw = PI
	await _walk(120)
	_check(_player.global_position.z > 206.0, "굴에서 다시 나옴 (z %.1f)" % _player.global_position.z)

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
