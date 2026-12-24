class_name EnergyPlate
extends StaticBody3D
## 에너지 발판: 에너지를 required 이상 쓴 점프로 착지하면 눌린다 (기획서 퍼즐: 에너지 발판)

## instant는 저장 상태를 복원할 때 true: 연결된 물체가 애니메이션 없이 제자리로 간다
signal activated(instant: bool)
## 시간제 발판의 시간이 끝났을 때
signal released

@export var required: int = 2
## 0보다 크면 이 시간(초)만 눌려 있다가 다시 올라온다. 저장하지 않는다
@export var open_time: float = 0.0
@export var idle_color: Color = Color(0.9, 0.75, 0.2)
@export var pressed_color: Color = Color(0.3, 0.85, 0.4)
@export var timed_color: Color = Color(0.95, 0.5, 0.2)

var pressed: bool = false
var _left: float = 0.0

@onready var _mesh: MeshInstance3D = $Mesh
@onready var _label: Label3D = $Label


func _ready() -> void:
	_label.text = str(required)
	_mesh.material_override = StandardMaterial3D.new()
	_refresh()


## Player가 이 발판에 착지할 때 부른다
func receive_landing(energy_used: int) -> void:
	if pressed or energy_used < required:
		return
	pressed = true
	_left = open_time
	_refresh()
	activated.emit(false)


## 시간제 발판: 남은 시간을 숫자로 보이고, 끝나면 올라온다
func _process(delta: float) -> void:
	if _left <= 0.0:
		return
	_left -= delta
	_label.text = str(ceili(_left))
	if _left <= 0.0:
		pressed = false
		_label.text = str(required)
		_refresh()
		released.emit()


## 저장된 "눌림" 상태로 되돌린다
func restore() -> void:
	pressed = true
	_refresh()
	activated.emit(true)


func _refresh() -> void:
	(_mesh.material_override as StandardMaterial3D).albedo_color = pressed_color if pressed else (timed_color if open_time > 0.0 else idle_color)
