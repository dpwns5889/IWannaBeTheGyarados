extends SceneTree
## SaveData 저장·불러오기 점검 (기획서 저장)

const PATH: String = "user://test_save_check.json"

var _fails: int = 0


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fails += 1
		print("실패: ", msg)


func _initialize() -> void:
	var save: Node = root.get_node("SaveData")
	save.path = PATH
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))

	_check(not save.load_save(), "파일이 없으면 false")
	_check(save.collected.is_empty() and save.player_position == null, "파일이 없으면 새 게임 상태")

	## 저장 → 비우기 → 불러오기
	save.collected.assign(["Candies/A", "Candies/B"])
	save.pearls.assign(["Pearls/A"])
	save.stars.assign(["Stars/A", "Stars/B"])
	save.pressed.assign(["Plates/P"])
	save.has_run_skill = true
	save.cleared = true
	save.player_position = Vector3(1.5, 2.0, -3.25)
	save.save()
	save.reset()
	_check(save.collected.is_empty() and not save.has_run_skill, "reset으로 비움")
	_check(save.can_continue(), "이번 실행에서 저장했으면 이어하기")
	save._saved_this_run = false
	_check(save.has_save() and not save.can_continue(), "디버그 실행은 지난 실행의 저장을 이어하지 않음")
	_check(save.load_save(), "저장 파일 불러오기")
	_check(save.collected == ["Candies/A", "Candies/B"], "먹은 사탕 복원")
	_check(save.pearls == ["Pearls/A"] and save.stars == ["Stars/A", "Stars/B"], "진주·별의 조각 복원")
	_check(save.pressed == ["Plates/P"], "눌린 발판 복원")
	_check(save.has_run_skill and save.cleared, "기술머신·클리어 복원")
	_check(save.player_position == Vector3(1.5, 2.0, -3.25), "플레이어 위치 복원")

	## 형식 번호가 없는 예전 저장은 지우고 새 게임으로
	var f: FileAccess = FileAccess.open(PATH, FileAccess.WRITE)
	f.store_string('{"collected": ["Candies/A"], "cleared": true}')
	f.close()
	_check(not save.has_save() and not save.load_save() and save.collected.is_empty(), "예전 저장은 새 게임으로")
	_check(not FileAccess.file_exists(PATH), "예전 저장 파일을 지움")

	## 깨진 파일은 새 게임으로
	f = FileAccess.open(PATH, FileAccess.WRITE)
	f.store_string("{깨짐")
	f.close()
	_check(not save.load_save(), "깨진 파일이면 false")
	_check(save.collected.is_empty() and not save.cleared, "깨진 파일이면 새 게임 상태")

	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("점검 실패 %d건" % _fails)
	quit(_fails)
