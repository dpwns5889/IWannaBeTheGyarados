@tool
class_name Mover
extends AnimatableBody3D
## 문·솟는 발판: activate되면 offset만큼 움직이고, release되면 돌아온다 (기획서 퍼즐: 에너지 발판)

@export var offset: Vector3 = Vector3(0, 3, 0)
@export var duration: float = 1.0
## 이 상자(놓인 자리 기준) 안에 플레이어가 있으면 돌아오지 않고 기다린다: 닫히는 문에 갇히지 않게
@export var guard: AABB = AABB()
@export var size: Vector3 = Vector3(2, 0.5, 2):
	set(value):
		size = value
		if is_node_ready():
			_apply_size()

var active: bool = false
var _tween: Tween

@onready var _start: Vector3 = position


func _ready() -> void:
	_apply_size()


func _apply_size() -> void:
	($CollisionShape3D.shape as BoxShape3D).size = size
	($Mesh.mesh as BoxMesh).size = size


## EnergyPlate.activated에 연결한다
func activate(instant: bool) -> void:
	if active:
		return
	active = true
	if _tween != null:
		_tween.kill()
	if instant:
		position = _start + offset
		return
	_move_to(_start + offset)


## 시간제 발판의 EnergyPlate.released에 연결한다 (기획서 퍼즐: 에너지 발판)
func release() -> void:
	active = false
	while _guarded():
		await get_tree().physics_frame
		if active:  ## 기다리는 동안 발판을 다시 눌렀다
			return
	_move_to(_start)


func _move_to(to: Vector3) -> void:
	_tween = create_tween()
	_tween.tween_property(self, "position", to, duration).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


func _guarded() -> bool:
	if not guard.has_volume():
		return false
	var box: BoxShape3D = BoxShape3D.new()
	box.size = guard.size
	var query: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	query.shape = box
	query.transform = (get_parent() as Node3D).global_transform * Transform3D(basis, _start) * Transform3D(Basis.IDENTITY, guard.get_center())
	query.collision_mask = 2  ## player
	return not get_world_3d().direct_space_state.intersect_shape(query, 1).is_empty()
