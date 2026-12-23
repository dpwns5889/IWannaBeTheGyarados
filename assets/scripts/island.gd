class_name Island
extends Node3D
## 섬 모델의 재질을 흙길·벽 선을 그리는 지형 셰이더로 바꾼다. 색은 모델의 재질 색을 그대로 쓴다 (기획서 섬 구성 > 배치)

## 선과 길을 그리지 않는 재질
const PLAIN: Array[String] = ["leaves", "dark"]

@export var terrain: ShaderMaterial


func _ready() -> void:
	var made: Dictionary[String, ShaderMaterial] = {}
	for node: Node in find_children("*", "MeshInstance3D", true, false):
		var view: MeshInstance3D = node
		for i: int in view.mesh.get_surface_count():
			var source: BaseMaterial3D = view.mesh.surface_get_material(i) as BaseMaterial3D
			if source == null or source.resource_name in PLAIN:
				continue
			if not made.has(source.resource_name):
				var copy: ShaderMaterial = terrain.duplicate()
				copy.set_shader_parameter("color", source.albedo_color)
				made[source.resource_name] = copy
			view.set_surface_override_material(i, made[source.resource_name])
