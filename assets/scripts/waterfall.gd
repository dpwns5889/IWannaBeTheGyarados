@tool
class_name Waterfall
extends MeshInstance3D
## 폭포 모양만 있다. 충돌이 없어 통과할 수 있고 거슬러 오를 수 없다 (기획서 섬 구성 > 배치). 원점은 가운데, 앞은 +Z

@export var size: Vector2 = Vector2(5, 4):
	set(value):
		size = value
		(mesh as QuadMesh).size = size
