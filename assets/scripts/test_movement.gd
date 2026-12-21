extends Node3D
## 이동 테스트 맵 관리: 플레이 테스트용으로 최대 에너지를 올려 둔다 (기획서 마일스톤 M1)

@export var player: Player
@export var debug_max_energy: int = 4


func _ready() -> void:
	player.max_energy = debug_max_energy
	player.energy = debug_max_energy
