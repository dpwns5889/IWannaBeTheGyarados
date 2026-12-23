class_name Cave
extends Area3D
## 동굴 입구: 들어가면 화면이 어두워졌다가 짝 동굴 앞으로 나온다 (기획서 섬 구성 > 배치). 입구는 +Z 쪽

@export var exit: Cave
@export var fade_time: float = 0.4

@onready var _fade: ColorRect = $Fade/Rect


func _ready() -> void:
	body_entered.connect(_on_body_entered)


func _on_body_entered(body: Node3D) -> void:
	var player: Player = body as Player
	if player == null or not player.has_control:
		return
	player.set_control(false)
	await create_tween().tween_property(_fade, "color:a", 1.0, fade_time).finished
	var out: Marker3D = exit.get_node("ExitPoint")
	player.warp(out.global_position, out.global_rotation.y)
	await create_tween().tween_property(_fade, "color:a", 0.0, fade_time).finished
	player.set_control(true)
