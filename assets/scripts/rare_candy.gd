class_name RareCandy
extends Collectible
## 이상한사탕: 원작 모델이 있으면 바꿔 넣는다 (기획서 성장)


func _ready() -> void:
	super()
	var ip_model: Node3D = IpAssets.instantiate("rare_candy")
	if ip_model != null:
		$Model/Placeholder.queue_free()
		_model.add_child(ip_model)
