@tool
class_name WaterSplash
extends Node3D
## 물 튀는 이펙트: 물방울, 퍼지는 고리, 폭포 밑의 물보라 (기획서 물 그래픽). 원점은 수면. 폭포 밑은 계속, 물에 들어갈 때는 한 번

const RING_TIME: float = 1.2
const DROP_GRAVITY: float = 14.0

@onready var _drops: CPUParticles3D = $Drops
@onready var _rings: CPUParticles3D = $Rings
@onready var _mist: CPUParticles3D = $Mist


## 폭 width에서 쉬지 않고 튄다. 물방울은 굵게 앞(+Z)으로 튀고, 고리는 물줄기에 가리지 않게 앞에서 생긴다
func pour(width: float, height: float, ring_size: float) -> void:
	_shape(height, ring_size)
	_drops.emission_box_extents = Vector3(width * 0.5, 0.0, 0.3)
	_drops.direction = Vector3(0.0, 1.0, 0.4)
	_drops.initial_velocity_max *= 1.18  ## 기울어 튀어도 정한 높이에 닿게
	_drops.initial_velocity_min = _drops.initial_velocity_max * 0.75
	_drops.scale_amount_min = 1.2
	_drops.scale_amount_max = 2.8
	_drops.amount = maxi(1, int(width * 36.0))
	_rings.position.z = 1.0
	_rings.emission_box_extents = Vector3(width * 0.5, 0.0, 0.8)
	_rings.amount = maxi(1, int(width * 0.9))
	_drops.preprocess = 1.0
	_rings.preprocess = 1.0
	## 물보라: 폭포가 클수록 크고 높게 피어오른다
	_mist.emission_box_extents = Vector3(width * 0.5, 0.1, 0.5)
	_mist.initial_velocity_min = height * 0.5
	_mist.initial_velocity_max = height * 0.9
	_mist.scale_amount_min = 0.9 + height * 0.45
	_mist.scale_amount_max = 1.4 + height * 0.8
	_mist.amount = maxi(1, int(width * 2.5))
	_mist.preprocess = 2.0
	_mist.emitting = true
	_start()


## 한 번 튀고 스스로 사라진다
func burst(height: float, ring_size: float) -> void:
	_shape(height, ring_size)
	for part: CPUParticles3D in [_drops, _rings]:
		part.one_shot = true
	_drops.explosiveness = 0.95
	_drops.amount = clampi(int(height * 20.0), 8, 48)
	_rings.amount = 2
	_start()
	get_tree().create_timer(RING_TIME * 2.0 + 0.2).timeout.connect(queue_free)


func _shape(height: float, ring_size: float) -> void:
	var speed: float = sqrt(2.0 * DROP_GRAVITY * height)
	_drops.gravity = Vector3.DOWN * DROP_GRAVITY
	_drops.initial_velocity_min = speed * 0.55
	_drops.initial_velocity_max = speed
	_drops.lifetime = 2.0 * speed / DROP_GRAVITY
	_rings.lifetime = RING_TIME
	_rings.scale_amount_min = ring_size * 0.7
	_rings.scale_amount_max = ring_size


func _start() -> void:
	_drops.emitting = true
	_rings.emitting = true
