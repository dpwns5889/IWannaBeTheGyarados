class_name GroundShadow
extends MeshInstance3D
## 발밑 그림자: 플레이어 바로 아래 땅·발판·수면에 붙는 원 (기획서 이동과 에너지)

const REACH: float = 500.0
const LIFT: float = 0.06  ## 땅에 파묻히지 않게 띄우는 높이

@export_flags_3d_physics var ground_mask: int = 5  ## world, water
@export var strength_near: float = 0.6
@export var strength_far: float = 0.4
@export var far_height: float = 20.0

@onready var _player: Player = get_parent()


func _physics_process(_delta: float) -> void:
	var feet: Vector3 = _player.global_position
	var at: Vector3 = feet
	var normal: Vector3 = Vector3.UP
	var on_water: bool = true
	if _player.is_in_water():  ## 물 안에서는 광선이 수면을 만나지 못한다
		at.y = _player.water_surface()
		visible = true
	else:
		var ray: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(feet + Vector3.UP * 0.3, feet + Vector3.DOWN * REACH, ground_mask)
		ray.collide_with_areas = true
		var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(ray)
		visible = not hit.is_empty()
		if not visible:
			return
		at = hit["position"]
		normal = hit["normal"]
		on_water = hit["collider"] is Water
	var side: Vector3 = normal.cross(Vector3.FORWARD).normalized()  ## 땅의 법선이 정확히 앞쪽일 때는 없다
	global_transform = Transform3D(Basis(side, normal, side.cross(normal)), at + normal * LIFT)
	var far: float = clampf((feet.y - at.y) / far_height, 0.0, 1.0)
	set_instance_shader_parameter("rim", 1.0 if on_water else 0.0)
	set_instance_shader_parameter("strength", lerpf(strength_near, strength_far, far))
