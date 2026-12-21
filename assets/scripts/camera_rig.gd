class_name CameraRig
extends Node3D
## 플레이어를 따라가는 3인칭 카메라. 마우스·패드로 돌린다 (기획서 입력 액션)

@export var mouse_sensitivity: float = 0.003
@export var pad_speed: float = 2.5
@export var height: float = 1.0
@export var pitch_min: float = -1.2
@export var pitch_max: float = 0.3

var yaw: float = 0.0
var pitch: float = -0.35

@onready var _target: Node3D = get_parent()


func _ready() -> void:
	top_level = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var motion: InputEventMouseMotion = event
		yaw -= motion.relative.x * mouse_sensitivity
		pitch -= motion.relative.y * mouse_sensitivity
	elif event.is_action_pressed("pause"):
		## shortcut: 일시정지 메뉴가 없어 마우스 잠금만 푼다, M4 일시정지 메뉴에서 바꾼다
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _process(delta: float) -> void:
	yaw -= Input.get_axis("camera_left", "camera_right") * pad_speed * delta
	pitch -= Input.get_axis("camera_up", "camera_down") * pad_speed * delta
	pitch = clampf(pitch, pitch_min, pitch_max)
	global_position = _target.global_position + Vector3.UP * height
	rotation = Vector3(pitch, yaw, 0.0)
