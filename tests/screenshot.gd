extends SceneTree
## 화면 캡처: -- <png 경로> <대기 초> <씬 경로> (CLAUDE.md UI / 화면 확인)


func _initialize() -> void:
	_run()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if args.size() < 3:
		print("사용: -- <png 경로> <대기 초> <씬 경로>")
		quit(1)
		return
	root.add_child((load(args[2]) as PackedScene).instantiate())
	await create_timer(args[1].to_float()).timeout
	await process_frame
	var err: Error = root.get_texture().get_image().save_png(args[0])
	print("캡처: ", args[0], " (", error_string(err), ")")
	quit(err)
