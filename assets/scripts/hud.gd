extends CanvasLayer
## 레벨, 사탕 n/15, 에너지 칸을 보여 준다 (기획서 UI)

@onready var _label: Label = $Label


## Player.stats_changed에 연결한다. ◆ 차지된 칸, ● 남은 칸, ○ 빈 칸.
func show_stats(level: int, candies: int, candy_total: int, energy: float, max_energy: int, charge: int) -> void:
	var pips: String = ""
	for i: int in max_energy:
		pips += "◆" if i < charge else ("●" if i < int(energy) else "○")
	_label.text = "Lv %d\n이상한사탕 %d/%d\n에너지 %s %d/%d" % [level, candies, candy_total, pips, int(energy), max_energy]
