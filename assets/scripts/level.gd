extends Node3D
## 레벨 관리: 사탕·발판을 처리하고 저장 상태를 복원한다 (기획서 저장, 성장)
## 사탕은 "candy", 발판은 "energy_plate" 그룹으로 찾는다.

## 저장 상태를 모두 되돌린 뒤 (스토리 시작)
signal loaded
## 사탕을 먹고 저장까지 끝난 뒤, 지금까지 먹은 수
signal candy_added(count: int)
## 진주·별의 조각을 먹었거나 저장을 되돌렸을 때: 종류마다 (먹은 수, 전체) (기획서 섬 구성 > 수집요소)
signal collection_changed(candies: Vector2i, pearls: Vector2i, stars: Vector2i)

@export var player: Player
## 이만큼 사탕을 먹은 상태로 시작한다. 사탕을 아직 놓지 않은 섬을 걸어 보는 용도 (기획서 섬 구성 > 그린 지도 섬)
@export var test_candies: int = 0

var _totals: Dictionary[String, int] = {}


func _ready() -> void:
	var candies: int = SaveData.collected.size() + test_candies
	player.level = player.tuning.start_level + candies
	player.max_energy = player.tuning.start_max_energy + candies
	player.energy = player.max_energy
	player.has_run_skill = player.has_run_skill or SaveData.has_run_skill
	if SaveData.player_position is Vector3:
		player.global_position = SaveData.player_position

	for group: String in ["candy", "pearl", "star"]:
		_totals[group] = get_tree().get_nodes_in_group(group).size()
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
	for entry: Array in [["pearl", SaveData.pearls], ["star", SaveData.stars]]:
		var got: Array[String] = entry[1]
		for node: Node in get_tree().get_nodes_in_group(entry[0]):
			var item: Collectible = node
			if _id(item) in got:
				item.queue_free()
			else:
				item.collected.connect(_on_item_collected.bind(got))
	_emit_collection()
	loaded.emit()


## 저장용 이름: 레벨 씬 안의 노드 경로
func _id(node: Node) -> String:
	return str(get_path_to(node))


func _on_candy_collected(candy: Collectible) -> void:
	SaveData.collected.append(_id(candy))
	player.add_candy()
	save_progress()
	_emit_collection()
	candy_added.emit(SaveData.collected.size())


## 진주·별의 조각: 기능 없이 기록만 한다
func _on_item_collected(item: Collectible, got: Array[String]) -> void:
	got.append(_id(item))
	save_progress()
	_emit_collection()


func _emit_collection() -> void:
	collection_changed.emit(Vector2i(SaveData.collected.size(), _totals["candy"]),
		Vector2i(SaveData.pearls.size(), _totals["pearl"]), Vector2i(SaveData.stars.size(), _totals["star"]))


func _on_plate_activated(instant: bool, plate: EnergyPlate) -> void:
	if instant or plate.open_time > 0.0:  ## 시간제 발판은 저장하지 않는다
		return
	SaveData.pressed.append(_id(plate))
	save_progress()


## 스토리(기술머신·클리어)도 이 함수에 연결해 저장한다
func save_progress() -> void:
	SaveData.player_position = player.global_position
	SaveData.has_run_skill = player.has_run_skill
	SaveData.save()
