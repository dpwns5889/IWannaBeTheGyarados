extends Node
## 오토로드: 진행 상태를 들고 있고 user://save.json에 저장·불러오기 한다 (기획서 저장, 오토로드)

const DEFAULT_PATH: String = "user://save.json"

## 점검에서 실제 저장을 건드리지 않도록 바꿀 수 있다
var path: String = DEFAULT_PATH
var collected: Array[String] = []
var pressed: Array[String] = []
var has_run_skill: bool = false
var cleared: bool = false
## 저장된 플레이어 위치, 없으면 null
var player_position: Variant = null
var _saved_this_run: bool = false


func has_save() -> bool:
	return FileAccess.file_exists(path)


## 타이틀에 이어하기를 보일지. 에디터·디버그 실행은 이번 실행에서 저장한 것만 (기획서 저장)
func can_continue() -> bool:
	return has_save() and (_saved_this_run or not OS.is_debug_build())


## 새 게임: 메모리만 비운다. 파일은 다음 저장 때 덮어쓴다.
func reset() -> void:
	collected.clear()
	pressed.clear()
	has_run_skill = false
	cleared = false
	player_position = null


func save() -> void:
	var pos: Variant = null
	if player_position is Vector3:
		var v: Vector3 = player_position
		pos = [v.x, v.y, v.z]
	var data: Dictionary = {
		"collected": collected, "pressed": pressed,
		"has_run_skill": has_run_skill, "cleared": cleared, "player_position": pos,
	}
	var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("저장 실패: %s (%s)" % [path, error_string(FileAccess.get_open_error())])
		return
	file.store_string(JSON.stringify(data))
	_saved_this_run = true


## 파일이 없거나 깨졌으면 새 게임 상태로 두고 false
func load_save() -> bool:
	reset()
	if not has_save():
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary:
		push_error("저장 파일이 깨져 새 게임으로 시작: " + path)
		return false
	var d: Dictionary = data
	collected.assign(d.get("collected", []))
	pressed.assign(d.get("pressed", []))
	has_run_skill = d.get("has_run_skill", false)
	cleared = d.get("cleared", false)
	var pos: Variant = d.get("player_position")
	if pos is Array and (pos as Array).size() == 3:
		player_position = Vector3(pos[0], pos[1], pos[2])
	return true
