class_name PlayerTuning
extends Resource
## 플레이어 조작감·성장 수치를 한 곳에 모은 데이터 (기획서 이동과 에너지, 성장)

@export_group("성장")
@export var start_level: int = 5
@export var target_level: int = 20
@export var start_max_energy: int = 1

@export_group("이동")
@export var move_speed: float = 6.0
@export var swim_speed: float = 12.0
@export var air_accel: float = 20.0
@export var turn_speed: float = 12.0
@export var gravity: float = 25.0

@export_group("차지 점프")
@export var charge_step_time: float = 0.5
@export var height_per_energy: float = 1.5
@export var coyote_time: float = 0.1
@export var jump_buffer_time: float = 0.1

@export_group("물·달리기")
## 물속 재생: 첫 칸 간격에서 칸마다 speedup만큼 줄어 min까지
@export var water_regen_start_interval: float = 0.5
@export var water_regen_min_interval: float = 0.1
@export var water_regen_speedup: float = 0.1
## 뜰 때 발이 수면에서 내려가 있는 깊이. 이보다 얕으면 바닥에 선다
@export var float_depth: float = 0.7
@export var float_max_speed: float = 4.0
@export var float_accel: float = 40.0
@export var run_multiplier: float = 2.5
@export var run_drain_per_sec: float = 1.0
## 강 물살로 떠내려가는 속도와, 상류로 헤엄칠 수 있는 속도 (물살보다 느리다)
@export var river_flow_speed: float = 4.0
@export var river_upstream_speed: float = 3.0

@export_group("물 튀기기")
## 물에 들어갈 때 튀는 높이: 걸어 들어갈 때 + 떨어지는 속도 1m/s마다, 최대 (기획서 물 그래픽)
@export var splash_height_min: float = 0.4
@export var splash_height_per_speed: float = 0.1
@export var splash_height_max: float = 2.5
@export var splash_interval: float = 0.3

@export_group("디버그")
@export var fly_speed: float = 40.0
