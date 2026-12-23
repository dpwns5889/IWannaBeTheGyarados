class_name IpAssets
## 사용자가 assets/ip/에 넣는 원작 모델을 찾는다 (기획서 원작 에셋 연결)


## assets/ip/<model_name>.blend 또는 .glb. 없으면 null
static func instantiate(model_name: String) -> Node3D:
	for ext: String in ["blend", "glb"]:
		var path: String = "res://assets/ip/%s.%s" % [model_name, ext]
		if ResourceLoader.exists(path) and load(path) is PackedScene:
			return (load(path) as PackedScene).instantiate() as Node3D
	return null
