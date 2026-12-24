extends SceneTree
## 테스트 맵에서 플레이어 흐름 점검: 착지, 차지 점프 높이, 물속 재생, 달리기 (기획서 이동과 에너지)

const SCENE: String = "res://assets/scenes/levels/test_movement.tscn"

var _fails: int = 0
## 오토로드 이름은 --script 컴파일 때 보이지 않아 노드로 가져온다
var _save: Node
var _player: Player


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _place(pos: Vector3, energy: float, max_energy: int) -> void:
	_player.global_position = pos
	_player.velocity = Vector3.ZERO
	_player.max_energy = max_energy
	_player.energy = energy
	await _frames(30)


func _initialize() -> void:
	_run()


func _run() -> void:
	_save = root.get_node("SaveData")
	## 실제 저장을 건드리지 않게 점검용 경로, 새 게임 상태로
	_save.path = "user://test_player_flow.json"
	_save.reset()
	var level: Node = (load(SCENE) as PackedScene).instantiate()
	root.add_child(level)
	_player = level.get_node("Player")
	await _frames(60)
	_check(_player.is_on_floor(), "시작 위치에서 바닥에 착지")

	## 에너지 3으로 길게 차지하면 3칸을 다 써서 약 4.5m 뜬다
	await _place(Vector3(-4, 0.1, -8), 3.0, 3)
	var start_y: float = _player.global_position.y
	Input.action_press("jump")
	await _frames(24)
	_check(_player.charge == 1, "0.4초 차지하면 아직 1칸 (실제 %d)" % _player.charge)
	await _frames(60)
	_check(_player.charge == 3, "1.4초 차지하면 3칸 (실제 %d)" % _player.charge)
	var used: Array[int] = [0]
	_player.jumped.connect(func(n: int) -> void: used[0] = n)
	Input.action_release("jump")
	var top: float = start_y
	var shadow: Node3D = _player.get_node("GroundShadow")
	for i: int in 90:
		await physics_frame
		_check(shadow.visible and absf(shadow.global_position.y - start_y) < 0.2, "뛰는 동안 그림자가 땅에 있음 (y %.2f)" % shadow.global_position.y)
		top = maxf(top, _player.global_position.y)
	_check(absf(top - start_y - 4.5) < 0.3, "에너지 3 점프 높이 약 4.5m (실제 %.2f)" % (top - start_y))
	_check(_player.energy == 0.0 and used[0] == 3, "점프에 에너지 3 소모")

	## 에너지가 0이면 뛰지 않는다
	Input.action_press("jump")
	await _frames(10)
	Input.action_release("jump")
	await _frames(10)
	_check(_player.global_position.y - start_y < 0.1, "에너지 0이면 점프 안 함")

	## 코요테 타임: 턱(Step3, 높이 4.2m)에서 차지하다 옆 허공으로 옮긴 뒤 0.05초 안에 떼면 뛴다
	await _place(Vector3(10, 4.3, 2), 2.0, 2)
	Input.action_press("jump")
	await _frames(5)
	_player.global_position = Vector3(13, 4.2, 2)
	await _frames(3)
	Input.action_release("jump")
	await _frames(1)
	_check(_player.velocity.y > 1.0, "땅을 떠난 지 0.05초면 코요테로 점프 (속도 %.2f)" % _player.velocity.y)

	## 0.2초 지나서 떼면 뛰지 않는다
	await _place(Vector3(10, 4.3, 2), 2.0, 2)
	Input.action_press("jump")
	await _frames(5)
	_player.global_position = Vector3(13, 4.2, 2)
	await _frames(12)
	Input.action_release("jump")
	await _frames(1)
	_check(_player.velocity.y < 0.0 and _player.energy == 2.0, "0.2초 지나면 점프 안 함")

	## 점프 버퍼: 착지 0.1초 전 안쪽에서 짧게 누르면 착지하자마자 뛴다 (0.3m 낙하는 약 0.15초)
	await _place(Vector3(-4, 0.1, -8), 2.0, 2)
	_player.global_position = Vector3(-4, 0.4, -8)
	await _frames(4)
	Input.action_press("jump")
	await _frames(1)
	Input.action_release("jump")
	var buffered: bool = false
	for i: int in 20:
		await physics_frame
		buffered = buffered or _player.velocity.y > 1.0
	_check(buffered and _player.energy == 1.0, "착지 직전 입력이 버퍼로 점프")

	## 착지 0.3초 전에 누른 입력은 버리고 뛰지 않는다 (2m 낙하는 약 0.4초)
	await _place(Vector3(-4, 0.1, -8), 2.0, 2)
	_player.global_position = Vector3(-4, 2.1, -8)
	await _frames(8)  ## 코요테 타임(0.1초)이 지난 뒤 누른다
	Input.action_press("jump")
	await _frames(1)
	Input.action_release("jump")
	await _frames(60)
	_check(_player.energy == 2.0, "오래전 입력은 버퍼로 쓰지 않음")

	## 물속 가속 재생: 칸이 0.5, 0.9, 1.2, 1.4, 1.5초에 찬다
	## 물 밖에서 재생 타이머를 비운 뒤 물로 옮긴다
	await _place(Vector3(-2, 0.1, 0), 0.0, 8)
	_player.global_position = Vector3(-8, 0.1, 0)
	await _frames(57)
	_check(_player.is_in_water(), "물웅덩이 안에서 물 감지")
	_check(_player.energy == 2.0, "물속 0.95초에 에너지 2 (실제 %.2f)" % _player.energy)
	await _frames(36)
	_check(_player.energy == 5.0, "물속 1.55초에 에너지 5 (실제 %.2f)" % _player.energy)

	## 달리기 0.5초: ×2.5 속도, 에너지 0.5 소모 (사탕 A가 없는 길로)
	await _place(Vector3(4, 0.1, 4), 3.0, 3)
	Input.action_press("move_forward")
	Input.action_press("run")
	await _frames(30)
	var speed: float = Vector2(_player.velocity.x, _player.velocity.z).length()
	_check(_player.running, "달리기 상태")
	_check(absf(speed - 15.0) < 0.1, "달리기 속도 15 (실제 %.2f)" % speed)
	_check(absf(_player.energy - 2.5) < 0.05, "달리기 0.5초에 에너지 0.5 소모 (실제 %.2f)" % _player.energy)
	Input.action_release("run")
	await _frames(2)
	speed = Vector2(_player.velocity.x, _player.velocity.z).length()
	_check(absf(speed - 6.0) < 0.1, "달리기를 떼면 퍼덕 속도 6 (실제 %.2f)" % speed)
	Input.action_release("move_forward")

	## 달리기 기술이 없으면 달리지 않는다
	_player.has_run_skill = false
	Input.action_press("move_forward")
	Input.action_press("run")
	await _frames(5)
	_check(not _player.running, "기술머신 없으면 달리기 안 됨")
	Input.action_release("run")
	Input.action_release("move_forward")

	## 디버그 비행: 켜면 에너지 없이 떠 있고, jump로 상승·run으로 하강, 끄면 떨어진다
	await _place(Vector3(-4, 0.1, -8), 2.0, 2)
	Input.action_press("debug_fly")
	await _frames(2)
	Input.action_release("debug_fly")
	Input.action_press("jump")
	await _frames(30)
	Input.action_release("jump")
	await _frames(2)
	var fly_y: float = _player.global_position.y
	_check(_player.flying and fly_y > 15.0, "비행: jump로 상승 (y %.1f)" % fly_y)
	await _frames(30)
	_check(absf(_player.global_position.y - fly_y) < 0.01, "비행: 손을 떼면 그 높이에 떠 있음")
	Input.action_press("run")
	await _frames(12)
	Input.action_release("run")
	await _frames(2)
	_check(_player.global_position.y < fly_y - 5.0 and _player.flying, "비행: run으로 하강")
	_check(_player.energy == 2.0 and _player.charge == 0, "비행: 에너지를 쓰지 않고 차지도 안 됨")
	Input.action_press("debug_fly")
	await _frames(2)
	Input.action_release("debug_fly")
	await _frames(120)
	_check(not _player.flying and _player.is_on_floor(), "비행을 끄면 떨어져 착지")

	_check(_save.collected.is_empty(), "흐름 점검 중 사탕을 먹지 않음")
	_check(not _save.has_save(), "흐름 점검이 저장 파일을 만들지 않음")
	print("점검 실패 %d건" % _fails)
	quit(_fails)
