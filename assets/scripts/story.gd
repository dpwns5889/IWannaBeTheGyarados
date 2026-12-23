extends Node3D
## 이야기 진행: 오프닝, 연구원·기술머신, 시작 장소 엔딩 (기획서 스토리). 노드 원점은 시작 장소다.

## 기술머신을 받거나 클리어해서 저장이 필요할 때
signal progress_changed

const OPENING_BEFORE: Array[String] = [
	"오늘은 무리 모두가 손꼽아 기다린 날. 다들 몸이 근질근질한 모양이다.",
]
const OPENING_AFTER: Array[String] = [
	"번쩍! 친구들이 하나둘 커다래지더니, 먼바다로 떠나 버렸다.",
	"……나만 그대로다. 아무리 퍼덕여 봐도 그대로다.",
	"섬 어딘가에 이상한사탕이 있을지도 몰라.",
]
const RESEARCHER_ASK: String = "연구원: 어라, 여기까지 튀어 올라온 거야? 대단한 점프력인걸!"
const RESEARCHER_NEED: String = "연구원: 이상한사탕을 %d개 먹고 오면 재미있는 걸 줄게. 앞으로 %d개 남았어."
const RESEARCHER_GIVE: Array[String] = [
	"연구원: 벌써 사탕을 이만큼이나! 좋아, 약속한 걸 줄게.",
	"테스트용 신속 기술머신을 받았다!",
	"연구원: 땅에서 Shift를 누르고 있으면 달릴 수 있어. 달리는 동안 에너지가 줄어드니 조심하고.",
]
const RESEARCHER_AFTER: Array[String] = [
	"연구원: 달리다가 뛰면 훨씬 멀리 날아가. 에너지가 떨어지면 물에 들어가서 쉬어.",
]
const RESEARCHER_CLEARED: Array[String] = [
	"연구원: 반짝반짝한 게 정말 잘 어울려. 섬은 마음껏 돌아다녀도 돼!",
]
const ALL_CANDIES: Array[String] = [
	"몸 안에서 힘이 끓어오른다. 이제 나도 할 수 있을 것 같다!",
	"무리가 있던 곳으로 돌아가 보자.",
]
const ENDING_BEFORE: Array[String] = [
	"모두가 떠나던 바로 그 자리. 이번에는 내 차례다.",
]
const ENDING_AFTER: Array[String] = [
	"……어라?",
	"연구원: 잠깐, 잠깐! 방금 그 빛, 숲에서도 다 보였어. 검사 좀 해 볼게.",
	"연구원: 음…… 아무리 기다려도 안 되는 게 당연했네.",
	"연구원: 검사해 보니 너, 메타몽이야.",
	"…………",
	"연구원: 그래도 그 점프력은 진짜잖아? 그 몸으로 섬 꼭대기까지 올라간 건 너뿐이라고.",
	"어쩐지 몸이 반짝거리기 시작했다. 뭐, 이것도 나쁘지 않다.",
]

@export var player: Player
@export var researcher: Node3D
## 기술머신을 주는 사탕 수 (기획서 스토리)
@export var skill_candies: int = 5

var _busy: bool = false
var _tween: Tween

@onready var _dialog: DialogBox = $DialogBox
@onready var _camera: Camera3D = $Camera
@onready var _pack: Node3D = $Pack
@onready var _evolved: Node3D = $Evolved
@onready var _glow: MeshInstance3D = $Glow
@onready var _start_place: Interactable = $StartPlace


func _ready() -> void:
	_pack.hide()
	_evolved.hide()
	_glow.hide()
	_replace_mesh(_evolved, "evolved")
	for fish: Node3D in _pack.get_children():
		_replace_mesh(fish, "player")


## Level.loaded에 연결한다
func start() -> void:
	_show_start_place(SaveData.collected.size())
	if SaveData.cleared:
		_apply_cleared()
	elif SaveData.player_position == null:
		_play_opening()


## Level.candy_added에 연결한다
func on_candy_added(count: int) -> void:
	_show_start_place(count)
	if _start_place.enabled:
		_begin()
		await _dialog.play(ALL_CANDIES)
		_end()


## 연구원의 Interactable.interacted에 연결한다
func talk_to_researcher() -> void:
	if _busy:
		return
	_begin()
	var candies: int = SaveData.collected.size()
	if SaveData.cleared:
		await _dialog.play(RESEARCHER_CLEARED)
	elif player.has_run_skill:
		await _dialog.play(RESEARCHER_AFTER)
	elif candies < skill_candies:
		await _dialog.play([RESEARCHER_ASK, RESEARCHER_NEED % [skill_candies, skill_candies - candies]] as Array[String])
	else:
		player.has_run_skill = true
		progress_changed.emit()
		await _dialog.play(RESEARCHER_GIVE)
	_end()


## 시작 장소의 Interactable.interacted에 연결한다
func play_ending() -> void:
	if _busy:
		return
	_begin()
	_start_place.hide()  ## 빛기둥이 연출을 가리지 않게
	if await _dialog.play(ENDING_BEFORE) and await _run_tween(_evolve_tween()):
		researcher.global_position = $ResearcherSpot.global_position
		await _dialog.play(ENDING_AFTER)
	_evolved.hide()
	_glow.hide()
	SaveData.cleared = true
	_show_start_place(SaveData.collected.size())
	_apply_cleared()
	progress_changed.emit()
	_end()


func _play_opening() -> void:
	_begin()
	_pack.show()
	_look(Vector3(0, 4, -9), Vector3(0, 1, 2))
	if await _dialog.play(OPENING_BEFORE) and await _run_tween(_pack_tween()):
		await _dialog.play(OPENING_AFTER)
	_pack.hide()
	_end()


func _begin() -> void:
	_busy = true
	player.set_control(false)


func _end() -> void:
	_busy = false
	_camera.current = false
	player.get_node("CameraRig/SpringArm3D/Camera3D").make_current()
	player.set_control(true)


func _apply_cleared() -> void:
	player.set_shiny()
	researcher.global_position = $ResearcherSpot.global_position


## 사탕을 다 모으고 아직 클리어 전이면 빛기둥을 켠다
func _show_start_place(candies: int) -> void:
	var on: bool = not SaveData.cleared and candies >= player.tuning.target_level - player.tuning.start_level
	_start_place.enabled = on
	_start_place.visible = on


func _look(from: Vector3, to: Vector3) -> void:
	_camera.look_at_from_position(to_global(from), to_global(to))
	_camera.make_current()


func _replace_mesh(holder: Node3D, model_name: String) -> void:
	var ip_model: Node3D = IpAssets.instantiate(model_name)
	if ip_model != null:
		holder.get_node("Mesh").queue_free()
		holder.add_child(ip_model)


## 연출이 끝날 때까지 기다린다. 건너뛰었으면 false
func _run_tween(tween: Tween) -> bool:
	_tween = tween
	await tween.finished
	var completed: bool = _tween != null
	_tween = null
	return completed


func _input(event: InputEvent) -> void:
	if _tween != null and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		var tween: Tween = _tween
		_tween = null
		tween.custom_step(100.0)  ## 끝까지 감아 finished를 보내게 한다


## 무리가 차례로 커지며 먼바다(+Z)로 떠난다
func _pack_tween() -> Tween:
	var tween: Tween = create_tween().set_parallel()
	var delay: float = 0.0
	for fish: Node3D in _pack.get_children():
		tween.tween_property(fish, "scale", Vector3.ONE * 3.0, 0.8).set_delay(delay)
		tween.tween_property(fish, "position", fish.position + Vector3(0, 6, 45), 1.8) \
			.set_delay(delay + 0.8).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
		delay += 0.4
	return tween


## 약 6초: 빛에 싸여 커졌다가 펑 하고 원래대로 (기획서 스토리)
func _evolve_tween() -> Tween:
	var center: Vector3 = to_local(player.global_position)
	_glow.position = center + Vector3(0, 0.6, 0)
	_evolved.position = center
	_glow.scale = Vector3.ONE * 0.01
	_evolved.scale = Vector3.ONE * 0.01
	_glow.show()
	_evolved.show()
	var tween: Tween = create_tween()
	tween.tween_property(_glow, "scale", Vector3.ONE * 2.0, 1.5)
	tween.tween_property(_evolved, "scale", Vector3.ONE, 1.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.parallel().tween_property(_glow, "scale", Vector3.ONE * 0.01, 1.5)
	tween.tween_interval(1.2)
	tween.tween_property(_evolved, "scale", Vector3.ONE * 0.01, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
	tween.tween_callback(_evolved.hide)
	tween.tween_callback(_glow.hide)
	tween.tween_interval(1.5)
	## 카메라는 같은 6초 동안 반 바퀴 돈다. 바인딩된 트윈이라 장면과 함께 사라진다
	create_tween().tween_method(func(angle: float) -> void:
		if _busy:
			_look(center + Vector3(sin(angle) * 9.0, 3.5, cos(angle) * 9.0), center + Vector3(0, 2, 0)),
		0.0, PI, 6.0)
	return tween
