extends Control
## 타이틀: 새 게임 / 이어하기 / 종료 (기획서 UI, 저장)

const LEVEL: String = "res://assets/scenes/levels/level_01.tscn"

@onready var _new_game: Button = $Center/Rows/NewGame
@onready var _continue: Button = $Center/Rows/Continue
@onready var _confirm: ConfirmationDialog = $Confirm


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_continue.visible = SaveData.can_continue()
	(_continue if _continue.visible else _new_game).grab_focus()
	_new_game.pressed.connect(_on_new_game)
	_continue.pressed.connect(_on_continue)
	_confirm.confirmed.connect(_start_new)
	$Center/Rows/Quit.pressed.connect(get_tree().quit)


func _on_new_game() -> void:
	if _continue.visible:
		_confirm.popup_centered()
	else:
		_start_new()


func _start_new() -> void:
	SaveData.reset()
	get_tree().change_scene_to_file(LEVEL)


func _on_continue() -> void:
	SaveData.load_save()
	get_tree().change_scene_to_file(LEVEL)
