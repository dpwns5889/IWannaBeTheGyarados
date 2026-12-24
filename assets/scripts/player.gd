class_name Player
extends CharacterBody3D
## 플레이어(잉어킹 역할): 퍼덕 이동, 차지 점프, 에너지, 물속 헤엄·재생, 달리기 (기획서 이동과 에너지)

signal stats_changed(level: int, candies: int, candy_total: int, energy: float, max_energy: int, charge: int)
signal jumped(energy_used: int)
signal landed
## 물에 들어가며 튐. height는 튀는 높이
signal splashed(height: float)

const SPLASH: PackedScene = preload("res://assets/objects/water_splash.tscn")

@export var tuning: PlayerTuning
## 기술머신(달리기)을 받았는지 (기획서 스토리)
@export var has_run_skill: bool = false
## 이로치 모델이 없을 때 캡슐 색
@export var shiny_color: Color = Color(1.0, 0.8, 0.15)

var level: int = 0
var max_energy: int = 0
var energy: float = 0.0
## 지금 차지된 칸 수. 0이면 차지 중이 아님.
var charge: int = 0
## 마지막 점프에 쓴 에너지. 착지하면 0 (에너지 발판에서 씀)
var last_jump_energy: int = 0
var running: bool = false
## 디버그 비행 중인지 (기획서 이동과 에너지)
var flying: bool = false
## 장면(대화·연출) 중이면 false. set_control로 바꾼다
var has_control: bool = true

var _charging: bool = false
var _charge_time: float = 0.0
var _regen_time: float = 0.0
var _regen_interval: float = 0.0
var _jump_was_held: bool = false
var _air_time: float = 0.0
var _buffer_left: float = 0.0
var _was_on_floor: bool = false
var _was_in_water: bool = false
var _splash_wait: float = 0.0

@onready var _camera: CameraRig = $CameraRig
@onready var _water_sensor: Area3D = $WaterSensor
@onready var _model: Node3D = $Model


func _ready() -> void:
	level = tuning.start_level
	max_energy = tuning.start_max_energy
	energy = max_energy
	_regen_interval = tuning.water_regen_start_interval
	_splash_wait = tuning.splash_interval  ## 물에서 시작할 때는 튀지 않게
	_use_ip_model("player")


## 누른 시간과 남은 에너지로 차지 칸 수를 구한다. 누르자마자 1칸.
static func charge_count(hold_time: float, step_time: float, available: int) -> int:
	return mini(1 + int(hold_time / step_time), available)


## 칸 수만큼의 높이에 닿는 처음 속도 (v = sqrt(2gh))
static func jump_velocity(count: int, height_per_energy: float, gravity: float) -> float:
	return sqrt(2.0 * gravity * height_per_energy * count)


func is_in_water() -> bool:
	return _water_sensor.has_overlapping_areas()


## 지금 닿아 있는 물 가운데 가장 높은 수면
func water_surface() -> float:
	var top: float = -INF
	for area: Area3D in _water_sensor.get_overlapping_areas():
		top = maxf(top, (area as Water).surface_at(global_position))
	return top


## 동굴처럼 다른 곳으로 옮긴다. yaw는 옮긴 뒤 바라볼 방향
func warp(pos: Vector3, yaw: float) -> void:
	global_position = pos
	velocity = Vector3.ZERO
	_camera.yaw = yaw
	_model.rotation.y = yaw


func _physics_process(delta: float) -> void:
	var in_water: bool = is_in_water()
	_update_splash(delta, in_water)
	var input: Vector2 = Input.get_vector("move_left", "move_right", "move_forward", "move_back") if has_control else Vector2.ZERO
	var dir: Vector3 = Basis(Vector3.UP, _camera.yaw) * Vector3(input.x, 0.0, input.y)

	if OS.is_debug_build() and Input.is_action_just_pressed("debug_fly"):
		_toggle_fly()
	if flying:
		_fly(dir)
		return

	running = has_run_skill and is_on_floor() and not in_water and energy > 0.0 \
		and dir.length() > 0.1 and Input.is_action_pressed("run")
	_update_energy(delta, in_water)
	_update_charge(delta, in_water)

	var sink: float = water_surface() - tuning.float_depth - global_position.y if in_water else 0.0
	var leaping: bool = last_jump_energy > 0 and velocity.y > 0.0
	if in_water and not leaping and (sink > 0.0 or not is_on_floor()):
		## 깊은 물: 수면에 뜬다. 물에 떨어지면 에너지 발판용 점프 기록도 지운다 (기획서 이동과 에너지)
		last_jump_energy = 0
		var rise: float = clampf(sink * 6.0, -tuning.float_max_speed, tuning.float_max_speed)
		velocity.y = move_toward(velocity.y, rise, tuning.float_accel * delta)
	elif not is_on_floor():
		velocity.y -= tuning.gravity * delta

	var speed: float = tuning.swim_speed if in_water else tuning.move_speed
	if running:
		speed *= tuning.run_multiplier
	if is_on_floor() or in_water:
		velocity.x = dir.x * speed
		velocity.z = dir.z * speed
		if in_water:
			_drift()
	elif dir.length() > 0.1:
		## 공중에서는 지금 속도를 유지한 채 방향만 튼다: 달리다 뛰면 멀리 간다 (기획서 이동과 에너지)
		var h: Vector2 = Vector2(velocity.x, velocity.z)
		var target: Vector2 = Vector2(dir.x, dir.z).normalized() * maxf(h.length(), speed)
		h = h.move_toward(target, tuning.air_accel * delta)
		velocity.x = h.x
		velocity.z = h.y

	if dir.length() > 0.1:
		_model.rotation.y = lerp_angle(_model.rotation.y, atan2(-dir.x, -dir.z), tuning.turn_speed * delta)

	move_and_slide()
	if is_on_floor() and not _was_on_floor:
		_on_landed()
	_was_on_floor = is_on_floor()
	_emit_stats()


## 물살: 하류로 떠내려간다. 상류로는 물살보다 느리게만 헤엄쳐 조금씩 밀려난다 (기획서 이동과 에너지)
func _drift() -> void:
	for area: Area3D in _water_sensor.get_overlapping_areas():
		var flow: Vector3 = (area as Water).flow_at(global_position)
		if flow.length() < 0.01:
			continue
		var way: Vector3 = flow.normalized()
		var up: float = -velocity.dot(way)
		velocity += way * maxf(0.0, up - lerpf(tuning.swim_speed, tuning.river_upstream_speed, flow.length()))
		velocity += flow * tuning.river_flow_speed


## 폭포 물줄기 안: 뛰어올라도 아래로 떠밀린다. Waterfall이 부른다 (기획서 이동과 에너지)
func push_down(speed: float) -> void:
	velocity.y = minf(velocity.y, -speed)


## 물에 들어가는 순간 떨어지는 속도만큼 튄다. 물가를 오갈 때 잇달아 튀지 않게 간격을 둔다 (기획서 물 그래픽)
func _update_splash(delta: float, in_water: bool) -> void:
	_splash_wait = maxf(0.0, _splash_wait - delta)
	if in_water and not _was_in_water and _splash_wait == 0.0:
		_splash_wait = tuning.splash_interval
		var height: float = minf(tuning.splash_height_min + maxf(0.0, -velocity.y) * tuning.splash_height_per_speed, tuning.splash_height_max)
		var splash: WaterSplash = SPLASH.instantiate()
		get_parent().add_child(splash)
		splash.global_position = Vector3(global_position.x, water_surface(), global_position.z)
		splash.burst(height, height + 1.5)
		splashed.emit(height)
	_was_in_water = in_water


func _emit_stats() -> void:
	stats_changed.emit(level, level - tuning.start_level, tuning.target_level - tuning.start_level,
		energy, max_energy, charge)


## 켜고 끌 때 차지와 점프 기록을 지운다: 날다가 내려도 에너지 발판이 눌리지 않게
func _toggle_fly() -> void:
	flying = not flying
	running = false
	last_jump_energy = 0
	velocity = Vector3.ZERO
	set_control(has_control)


func _fly(dir: Vector3) -> void:
	var up: float = Input.get_axis("run", "jump") if has_control else 0.0
	velocity = (dir + Vector3.UP * up) * tuning.fly_speed
	if dir.length() > 0.1:
		_model.rotation.y = atan2(-dir.x, -dir.z)
	move_and_slide()
	_was_on_floor = false
	_emit_stats()


## 이상한사탕: 레벨·최대 에너지 +1, 새 칸만 채움 (기획서 성장)
func add_candy() -> void:
	level += 1
	max_energy += 1
	energy = minf(max_energy, energy + 1.0)


## 착지한 바닥이 에너지 발판이면 마지막 점프 에너지를 알린다. 착지하면 0으로 돌아간다 (기획서 퍼즐: 에너지 발판)
func _on_landed() -> void:
	for i: int in get_slide_collision_count():
		var plate: EnergyPlate = get_slide_collision(i).get_collider() as EnergyPlate
		if plate != null:
			plate.receive_landing(last_jump_energy)
	last_jump_energy = 0
	landed.emit()


func _update_energy(delta: float, in_water: bool) -> void:
	if running:
		energy = maxf(0.0, energy - tuning.run_drain_per_sec * delta)
		_regen_time = 0.0
	elif in_water and energy < max_energy:
		## 물속 가속 재생: 1칸 찰 때마다 다음 칸 간격이 줄어든다 (기획서 이동과 에너지)
		_regen_time += delta
		while _regen_time >= _regen_interval:
			_regen_time -= _regen_interval
			energy = minf(max_energy, energy + 1.0)
			_regen_interval = maxf(tuning.water_regen_min_interval, _regen_interval - tuning.water_regen_speedup)
	else:
		_regen_time = 0.0
		_regen_interval = tuning.water_regen_start_interval


func _update_charge(delta: float, in_water: bool) -> void:
	var held: bool = Input.is_action_pressed("jump")
	var pressed: bool = held and not _jump_was_held and has_control
	_jump_was_held = held
	## 코요테 타임: 땅을 떠난 지 coyote_time 이내면 아직 땅으로 친다 (기획서 이동과 에너지)
	_air_time = 0.0 if is_on_floor() or in_water else _air_time + delta
	var grounded: bool = _air_time <= tuning.coyote_time
	## 점프 버퍼: 착지 전 jump_buffer_time 안에 누른 입력을 착지 때 쓴다
	_buffer_left = tuning.jump_buffer_time if pressed else maxf(0.0, _buffer_left - delta)
	if _buffer_left > 0.0 and grounded and not _charging and int(energy) >= 1:
		_charging = true
		_charge_time = 0.0
		_buffer_left = 0.0
	if not _charging:
		return
	_charge_time += delta
	charge = charge_count(_charge_time, tuning.charge_step_time, int(energy))
	if held:
		return
	if grounded:
		energy -= charge
		velocity.y = jump_velocity(charge, tuning.height_per_energy, tuning.gravity)
		last_jump_energy = charge
		_air_time = INF  ## 뛰어오른 뒤에는 코요테 타임으로 한 번 더 뛰지 못하게
		jumped.emit(charge)
	_charging = false
	charge = 0


## 장면(대화·연출) 중에는 조작을 막는다. 모으던 차지는 버린다 (기획서 스토리)
func set_control(on: bool) -> void:
	has_control = on
	_charging = false
	charge = 0
	_buffer_left = 0.0
	_jump_was_held = true  ## 대화를 넘긴 jump 입력으로 바로 차지하지 않게


## 클리어 보상 외형 (기획서 스토리)
func set_shiny() -> void:
	if not _use_ip_model("player_shiny") and has_node("Model/Placeholder"):
		var mat: StandardMaterial3D = StandardMaterial3D.new()
		mat.albedo_color = shiny_color
		($Model/Placeholder as MeshInstance3D).material_override = mat


func _use_ip_model(model_name: String) -> bool:
	var ip_model: Node3D = IpAssets.instantiate(model_name)
	if ip_model == null:
		return false
	for child: Node in _model.get_children():
		child.queue_free()
	_model.add_child(ip_model)
	return true
