extends SceneTree
## 플레이어 로직 점검: 차지 칸 수, 점프 속도, 수치 리소스 (기획서 이동과 에너지)

var _fails: int = 0


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _initialize() -> void:
	## 차지: 누르자마자 1칸, 0.5초마다 +1, 남은 에너지까지만
	_check(Player.charge_count(0.0, 0.5, 5) == 1, "누르자마자 1칸")
	_check(Player.charge_count(0.49, 0.5, 5) == 1, "0.5초 전까지 1칸")
	_check(Player.charge_count(0.5, 0.5, 5) == 2, "0.5초면 2칸")
	_check(Player.charge_count(10.0, 0.5, 3) == 3, "남은 에너지 3을 넘지 않음")

	## 점프: 정점 높이 = 칸 수 × 3m
	var g: float = 35.0
	for n: int in [1, 3, 16]:
		var v: float = Player.jump_velocity(n, 3.0, g)
		_check(absf(v * v / (2.0 * g) - 3.0 * n) < 0.001, "에너지 %d 정점 높이" % n)

	## 리소스가 기획서 시작값과 같은지
	var t: PlayerTuning = load("res://assets/resources/player_tuning.tres")
	_check(t.start_level == 5 and t.target_level == 20, "시작 Lv5, 목표 Lv20")
	_check(t.start_max_energy == 1, "시작 최대 에너지 1")
	_check(t.charge_step_time == 0.5 and t.height_per_energy == 3.0 and t.gravity == 35.0, "차지 0.5초, 1칸 3m, 중력 35")
	_check(t.coyote_time == 0.1 and t.jump_buffer_time == 0.1, "코요테 타임·점프 버퍼 0.1초")
	_check(t.water_regen_start_interval == 0.5 and t.water_regen_min_interval == 0.1 and t.water_regen_speedup == 0.1, "물 재생 0.5초→0.1초, 칸마다 0.1초씩")
	_check(t.move_speed == 6.0 and t.swim_speed == 12.0 and t.air_accel == 20.0, "걷기 6, 수영 12, 공중 가속 20")
	_check(t.run_multiplier == 2.5 and t.run_drain_per_sec == 1.0, "달리기 ×2.5, 초당 1")

	print("점검 실패 %d건" % _fails)
	quit(_fails)
