class_name EnergyPlate
extends StaticBody3D
## 에너지 발판: 에너지를 required 이상 쓴 점프로 착지하면 눌린다 (기획서 퍼즐: 에너지 발판)

## instant는 저장 상태를 복원할 때 true: 연결된 물체가 애니메이션 없이 제자리로 간다
signal activated(instant: bool)

@export var required: int = 2
@export var idle_color: Color = Color(0.9, 0.75, 0.2)
@export var pressed_color: Color = Color(0.3, 0.85, 0.4)

var pressed: bool = false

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
	_refresh()
	activated.emit(false)


## 저장된 "눌림" 상태로 되돌린다
func restore() -> void:
	pressed = true
	_refresh()
	activated.emit(true)


func _refresh() -> void:
	(_mesh.material_override as StandardMaterial3D).albedo_color = pressed_color if pressed else idle_color
