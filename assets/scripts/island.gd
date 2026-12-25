class_name Island
extends Node3D
## 섬 모델의 재질을 흙길·벽 선을 그리는 지형 셰이더로 바꾼다. 색은 모델의 재질 색을 그대로 쓴다 (기획서 섬 구성 > 배치)

## 선과 길을 그리지 않는 재질
const PLAIN: Array[String] = ["leaves", "dark"]

@export var terrain: ShaderMaterial
@export var environment: Environment
## 서쪽 습지의 안개: 섬 가운데(x, z), 가장 짙을 때의 정도, 걷히는 높이 (기획서 섬 구성 > 네 방향)
@export var center: Vector2 = Vector2(20.0, -90.0)
@export var fog_density: float = 0.006
@export var fog_top: float = 170.0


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


## 카메라가 서쪽 숲·절벽에 있으면 안개가 끼고, 벗어나면 서서히 걷힌다
func _process(_delta: float) -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	var at: Vector3 = camera.global_position
	var from: Vector2 = Vector2(at.x, at.z) - center
	var west: float = smoothstep(0.6, 0.85, from.normalized().dot(Vector2.LEFT)) * smoothstep(80.0, 160.0, from.length())
	environment.fog_density = fog_density * west * (1.0 - smoothstep(fog_top - 40.0, fog_top, at.y))
