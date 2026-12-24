extends SceneTree
## 스토리 흐름 점검: 타이틀 → 오프닝 → 연구원·기술머신 → 사탕 15개 → 엔딩 → 이어하기, 일시정지 (기획서 스토리, UI, 저장)

const PATH: String = "user://test_story_flow.json"
const TITLE: String = "res://assets/scenes/title.tscn"

var _fails: int = 0
var _save: Node
var _player: Player
var _dialog: DialogBox


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _frames(n: int) -> void:
	for i: int in n:
		await physics_frame


func _tap(action: String) -> void:
	for pressed: bool in [true, false]:
		var event: InputEventAction = InputEventAction.new()
		event.action = action
		event.pressed = pressed
		Input.parse_input_event(event)
		await _frames(3)


## 지금 대화가 닫힐 때까지 넘기고, 나온 글을 모두 돌려준다
func _read() -> String:
	var text: String = ""
	for i: int in 20:
		if not _dialog.visible:
			break
		text += _dialog._label.text + "\n"
		await _tap("interact" if i % 2 == 0 else "jump")
	return text


## 씬 교체는 화면 프레임에 일어나 물리 프레임 수로는 셀 수 없다. 씬이 열릴 때까지 기다린다
func _opened(scene_name: String) -> void:
	for i: int in 600:
		if current_scene != null and current_scene.name == scene_name and current_scene.is_node_ready():
			break
		await process_frame
	await _frames(5)


func _bind_level() -> void:
	await _opened("Level01")
	await _frames(20)
	_player = current_scene.get_node("Player")
	_dialog = current_scene.get_node("Story/DialogBox")


func _can_move() -> bool:
	var before: Vector3 = _player.global_position
	Input.action_press("move_back")
	await _frames(10)
	Input.action_release("move_back")
	await _frames(2)
	return _player.global_position.distance_to(before) > 0.3


func _talk() -> String:
	_player.global_position = current_scene.get_node("Researcher").global_position + Vector3(0, 0.1, 1.2)
	_player.velocity = Vector3.ZERO
	await _frames(10)
	var prompt: Label3D = current_scene.get_node("Researcher/Interactable/Prompt")
	_check(prompt.visible, "연구원 앞이면 안내가 보임")
	await _tap("interact")
	_check(_dialog.visible and not prompt.visible, "대화 중에는 안내가 숨음")
	return await _read()


func _initialize() -> void:
	_run()


func _run() -> void:
	_save = root.get_node("SaveData")
	_save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	_save.reset()

	## 타이틀: 저장이 없으면 이어하기가 없고, 새 게임은 오프닝부터
	change_scene_to_file(TITLE)
	await _opened("Title")
	_check(not current_scene.get_node("Center/Rows/Continue").visible, "저장이 없으면 이어하기 숨김")
	current_scene.get_node("Center/Rows/NewGame").pressed.emit()
	await _bind_level()
	_check(_dialog.visible and current_scene.get_node("Story/Pack").visible, "새 게임은 오프닝으로 시작")
	_check(not await _can_move(), "오프닝 중에는 못 움직임")
	await _read()
	await _frames(30)
	_check(not _dialog.visible and not await _can_move(), "무리가 떠나는 동안에도 못 움직임")
	await _frames(240)
	_check((await _read()).contains("이상한사탕"), "무리가 떠난 뒤 대사")
	await _frames(20)
	_check(_player.charge == 0 and _player.is_on_floor(), "대화를 넘긴 Space로 뛰지 않음")
	_check(not current_scene.get_node("Story/Pack").visible, "오프닝이 끝나면 무리가 사라짐")
	_check(root.get_camera_3d() == _player.get_node("CameraRig/SpringArm3D/Camera3D"), "플레이어 카메라로 돌아옴")
	_check(await _can_move(), "오프닝이 끝나면 움직임")

	## 일시정지: 열면 멈추고 다시 누르면 풀림
	await _tap("pause")
	_check(paused and current_scene.get_node("HUD/PauseMenu").visible, "일시정지")
	await _tap("pause")
	_check(not paused, "일시정지 해제")

	## 연구원: 5개 전에는 남은 수, 5개면 기술머신과 저장, 그 뒤엔 다른 말
	_check((await _talk()).contains("5개 남았어"), "사탕 0개면 5개 남음")
	_check(not _player.has_run_skill, "사탕이 모자라면 기술머신 없음")
	for i: int in range(1, 6):
		current_scene._on_candy_collected(current_scene.get_node("Candies/Candy%02d" % i))
	_check((await _talk()).contains("기술머신을 받았다"), "사탕 5개면 기술머신")
	_check(_player.has_run_skill and _save.has_run_skill and _save.has_save(), "기술머신이 저장됨")
	_check(not (await _talk()).contains("받았다"), "기술머신은 한 번만")

	## 사탕 15개: 안내 대사와 빛기둥
	var place: Interactable = current_scene.get_node("Story/StartPlace")
	_check(not place.enabled and not place.visible, "15개 전에는 빛기둥 없음")
	for i: int in range(6, 16):
		current_scene._on_candy_collected(current_scene.get_node("Candies/Candy%02d" % i))
	_check(_player.level == 20, "Lv20 (실제 %d)" % _player.level)
	_check((await _read()).contains("돌아가 보자"), "Lv20 안내 대사")
	_check(place.enabled and place.visible, "15개면 빛기둥")

	## 엔딩: 끝까지 보면 정체가 나오고 클리어가 저장된다
	_player.global_position = place.global_position + Vector3(0.5, 0.2, 0)
	await _frames(20)
	await _tap("interact")
	await _read()
	await _frames(120)
	_check(current_scene.get_node("Story/Evolved").visible, "진화 연출 중 큰 도형")
	await _tap("interact")
	await _frames(300)
	_check((await _read()).contains("메타몽"), "정체 공개")
	await _frames(5)
	_check(_save.cleared and not place.enabled, "클리어, 빛기둥 꺼짐")
	_check((_player.get_node("Model/Placeholder") as MeshInstance3D).material_override != null \
		or IpAssets.instantiate("player_shiny") != null, "이로치 외형")
	_check(await _can_move(), "엔딩 뒤 자유 탐험")

	## 타이틀로 → 이어하기: 클리어 상태로, 오프닝 없이
	await _tap("pause")
	current_scene.get_node("HUD/PauseMenu/Center/Rows/ToTitle").pressed.emit()
	await _opened("Title")
	_check(not paused and current_scene.name == "Title", "일시정지에서 타이틀로")
	_check(current_scene.get_node("Center/Rows/Continue").visible, "저장했으면 이어하기 보임")
	current_scene.get_node("Center/Rows/NewGame").pressed.emit()
	await _frames(3)
	_check(current_scene.name == "Title" and current_scene.get_node("Confirm").visible, "저장이 있으면 새 게임 확인")
	current_scene.get_node("Confirm").hide()
	_save.reset()
	current_scene.get_node("Center/Rows/Continue").pressed.emit()
	await _bind_level()
	_check(not _dialog.visible and _player.level == 20 and _save.cleared, "이어하기는 클리어 상태, 오프닝 없음")
	_check((await _talk()).contains("반짝"), "클리어 뒤 연구원은 시작 장소 옆")

	## 건너뛰기: 연출 도중 Esc로도 끝까지 가고 결과가 같다
	_save.reset()
	change_scene_to_file("res://assets/scenes/levels/level_01.tscn")
	await _bind_level()
	await _tap("interact")
	await _frames(20)
	await _tap("pause")
	_check(not paused and not _dialog.visible and await _can_move(), "오프닝 연출 건너뛰기")
	for i: int in range(1, 16):
		_save.collected.append("Candies/Candy%02d" % i)
	current_scene.get_node("Story").play_ending()
	await _tap("interact")
	await _frames(60)
	await _tap("pause")
	_check(_save.cleared and not current_scene.get_node("Story/Evolved").visible, "엔딩 연출을 건너뛰어도 클리어")
	_check(await _can_move(), "건너뛴 뒤 움직임")

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
