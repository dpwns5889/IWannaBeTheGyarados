extends "res://tests/trail_flow.gd"
## 그린 지도 섬 점검: trail_flow와 같은 점검(뛰어 넘는 턱, 갇히는 곳, 길과 다리)을 level_02에서 한다 (기획서 섬 구성 > 그린 지도 섬)


func _initialize() -> void:
	scene = "res://assets/scenes/levels/level_02.tscn"
	points_path = "res://tests/map_points.json"
	save_path = "user://test_map_flow.json"  ## trail_flow와 함께 돌려도 저장이 섞이지 않게
	super()
