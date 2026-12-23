extends Node3D
## 레벨 관리: 사탕·발판을 처리하고 저장 상태를 복원한다 (기획서 저장, 성장)
## 사탕은 "candy", 발판은 "energy_plate" 그룹으로 찾는다.

## 저장 상태를 모두 되돌린 뒤 (스토리 시작)
signal loaded
## 사탕을 먹고 저장까지 끝난 뒤, 지금까지 먹은 수
signal candy_added(count: int)

@export var player: Player


func _ready() -> void:
	var candies: int = SaveData.collected.size()
	player.level = player.tuning.start_level + candies
	player.max_energy = player.tuning.start_max_energy + candies
	player.energy = player.max_energy
	player.has_run_skill = player.has_run_skill or SaveData.has_run_skill
	if SaveData.player_position is Vector3:
		player.global_position = SaveData.player_position

	for node: Node in get_tree().get_nodes_in_group("candy"):
		var candy: RareCandy = node
		if _id(candy) in SaveData.collected:
			candy.queue_free()
		else:
			candy.collected.connect(_on_candy_collected)
	for node: Node in get_tree().get_nodes_in_group("energy_plate"):
		var plate: EnergyPlate = node
		plate.activated.connect(_on_plate_activated.bind(plate))
		if _id(plate) in SaveData.pressed:
			plate.restore()
	loaded.emit()


## 저장용 이름: 레벨 씬 안의 노드 경로
func _id(node: Node) -> String:
	return str(get_path_to(node))


func _on_candy_collected(candy: RareCandy) -> void:
	SaveData.collected.append(_id(candy))
	player.add_candy()
	save_progress()
	candy_added.emit(SaveData.collected.size())


func _on_plate_activated(instant: bool, plate: EnergyPlate) -> void:
	if instant:
		return
	SaveData.pressed.append(_id(plate))
	save_progress()


## 스토리(기술머신·클리어)도 이 함수에 연결해 저장한다
func save_progress() -> void:
	SaveData.player_position = player.global_position
	SaveData.has_run_skill = player.has_run_skill
	SaveData.save()
