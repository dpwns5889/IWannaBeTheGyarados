@tool
class_name Shuttle
extends Mover
## 왕복 발판: 시작 자리와 offset 사이를 쉬지 않고 오간다. duration은 한 번 갔다 오는 시간 (기획서 퍼즐: 에너지 발판)

var _time: float = 0.0


func _physics_process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	_time += delta
	## 양 끝에서 천천히 멈췄다 돌아선다
	var way: float = 0.5 - 0.5 * cos(_time / duration * TAU)
	position = _start + offset * smoothstep(0.08, 0.92, way)
