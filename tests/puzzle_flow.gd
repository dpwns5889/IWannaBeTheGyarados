extends SceneTree
## 수집·퍼즐 흐름 점검: 사탕 레벨업, 에너지 발판 → 문, 저장 후 다시 불러오기 (기획서 성장, 퍼즐: 에너지 발판, 저장)

const SCENE: String = "res://assets/scenes/levels/test_movement.tscn"
const PATH: String = "user://test_puzzle_flow.json"

var _fails: int = 0
## 오토로드 이름은 --script 컴파일 때 보이지 않아 노드로 가져온다
var _save: Node
var _level: Node
var _player: Player


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _load_level() -> void:
	if _level != null:
		_level.free()
	_level = (load(SCENE) as PackedScene).instantiate()
	root.add_child(_level)
	_player = _level.get_node("Player")
	await _frames(30)


## 발판 위에 세우고 energy칸 차지 점프 후 착지까지 기다린다
func _jump_on_plate(plate: Node3D, energy: int) -> void:
	_player.global_position = plate.global_position + Vector3(0, 0.3, 0)
	_player.velocity = Vector3.ZERO
	_player.energy = energy
	await _frames(20)
	Input.action_press("jump")
	await _frames(int(_player.tuning.charge_step_time * 60.0) * (energy - 1) + 6)
	Input.action_release("jump")
	await _frames(120)


func _initialize() -> void:
	_run()


func _run() -> void:
	_save = root.get_node("SaveData")
	_save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	_save.reset()
	await _load_level()
	_check(_player.level == 5 and _player.max_energy == 1, "새 게임은 Lv5, 최대 에너지 1")

	## 사탕 A: Lv6, 최대 2, 새 칸만 +1, 바로 저장
	var candy_pos: Vector3 = _level.get_node("Candies/CandyA").global_position
	_player.energy = 1.0
	_player.global_position = candy_pos + Vector3(0, -0.7, 0)
	await _frames(10)
	_check(_player.level == 6 and _player.max_energy == 2, "사탕 먹고 Lv6, 최대 에너지 2")
	_check(_player.energy == 2.0, "사탕 먹으면 새 칸만 참 (실제 %.2f)" % _player.energy)
	_check(not _level.has_node("Candies/CandyA"), "먹은 사탕은 사라짐")
	_check(_save.has_save() and "Candies/CandyA" in _save.collected, "사탕 먹으면 저장")

	## 발판(필요 2): 에너지 1 점프로는 안 눌리고, 2로는 눌려 문이 내려간다
	var plate: EnergyPlate = _level.get_node("Plates/PlateDoor")
	var door: Node3D = _level.get_node("Door")
	var door_y: float = door.position.y
	await _jump_on_plate(plate, 1)
	_check(not plate.pressed, "에너지 1 점프로는 발판(2)이 안 눌림")
	_check(_player.last_jump_energy == 0, "착지하면 마지막 점프 에너지가 0")
	await _jump_on_plate(plate, 2)
	_check(plate.pressed, "에너지 2 점프로 발판(2)이 눌림")
	await _frames(70)
	_check(absf(door.position.y - (door_y - 1.8)) < 0.05, "문이 1.8m 내려감 (실제 %.2f)" % (door.position.y - door_y))
	_check("Plates/PlateDoor" in _save.pressed, "발판이 눌리면 저장")

	## 파일에서 다시 불러와 레벨을 새로 띄우면 상태가 그대로
	var saved_pos: Vector3 = _save.player_position
	_save.reset()
	_check(_save.load_save(), "저장 파일 불러오기")
	await _load_level()
	_check(not _level.has_node("Candies/CandyA"), "먹은 사탕은 다시 나오지 않음")
	_check((_level.get_node("Plates/PlateDoor") as EnergyPlate).pressed, "눌린 발판 복원")
	_check(absf(_level.get_node("Door").position.y - (door_y - 1.8)) < 0.05, "문은 열린 채로 복원")
	_check(_player.level == 6 and _player.max_energy == 2, "레벨·최대 에너지 복원")
	_check(Vector2(_player.global_position.x, _player.global_position.z).distance_to(
		Vector2(saved_pos.x, saved_pos.z)) < 0.5, "플레이어 위치 복원")

	## 솟는 발판(필요 3): 눌리면 2.2m 올라감
	_player.max_energy = 3
	var lift: Node3D = _level.get_node("Lift")
	var lift_y: float = lift.position.y
	await _jump_on_plate(_level.get_node("Plates/PlateLift"), 3)
	await _frames(30)
	_check(absf(lift.position.y - (lift_y + 2.2)) < 0.05, "솟는 발판이 2.2m 올라감 (실제 %.2f)" % (lift.position.y - lift_y))

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
