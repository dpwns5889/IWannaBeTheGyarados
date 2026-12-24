@tool
class_name Waterfall
extends MeshInstance3D
## 폭포: 충돌이 없어 통과할 수 있고, 물줄기 안에서는 아래로 떠밀려 거슬러 오를 수 없다 (기획서 섬 구성 > 배치). 원점은 가운데, 앞은 +Z
## 위쪽 끝은 뒤로 BEND.x만큼 떨어진 물길 수면에서 시작해 둥글게 꺾인다 (기획서 물 그래픽)

const BEND: Vector2 = Vector2(0.3, 0.6)  ## 꺾이는 부분의 앞뒤 길이와 높이
const BEND_STEPS: int = 8

@export var size: Vector2 = Vector2(5, 4):
	set(value):
		size = value
		if is_node_ready():
			_build()
## 밑에서 튀는 물방울 높이와 고리 지름 (기획서 물 그래픽)
@export var splash_height: float = 1.5
@export var ring_size: float = 4.0
## 물줄기 안에서 아래로 떠미는 속도 (기획서 이동과 에너지)
@export var push_speed: float = 6.0

@onready var _stream: Area3D = $Stream


func _ready() -> void:
	_build()


func _build() -> void:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i: int in BEND_STEPS + 2:
		var turn: float = minf(float(i) / BEND_STEPS, 1.0) * PI * 0.5
		var down: float = BEND.y * (1.0 - cos(turn)) if i <= BEND_STEPS else size.y
		for side: float in [0.0, 1.0]:
			tool.set_uv(Vector2(side, down / size.y))
			tool.add_vertex(Vector3((side - 0.5) * size.x, size.y * 0.5 - down, BEND.x * (sin(turn) - 1.0)))
	mesh = tool.commit()
	var splash: WaterSplash = $Splash
	splash.position = Vector3(0.0, -size.y * 0.5, 0.4)
	splash.pour(size.x, splash_height, ring_size)
	## 수면 가까이는 비워 두어 물줄기를 지나 동굴로 들어갈 수 있다
	var gap: float = 1.6
	(($Stream/CollisionShape3D as CollisionShape3D).shape as BoxShape3D).size = Vector3(size.x, size.y - gap, 1.4)
	_stream.position = Vector3(0.0, gap * 0.5, 0.2)


func _physics_process(_delta: float) -> void:
	if Engine.is_editor_hint():
		return
	for body: Node3D in _stream.get_overlapping_bodies():
		if body is Player:
			(body as Player).push_down(push_speed)
