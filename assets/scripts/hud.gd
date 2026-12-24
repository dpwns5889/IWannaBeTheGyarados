extends CanvasLayer
## 레벨, 사탕 n/15, 에너지 칸, 진주 n/30을 보여 준다 (기획서 UI)

var _pearls: String = ""

@onready var _label: Label = $Label


## Player.stats_changed에 연결한다. ◆ 차지된 칸, ● 남은 칸, ○ 빈 칸.
func show_stats(level: int, candies: int, candy_total: int, energy: float, max_energy: int, charge: int) -> void:
	var pips: String = ""
	for i: int in max_energy:
		pips += "◆" if i < charge else ("●" if i < int(energy) else "○")
	_label.text = "Lv %d\n이상한사탕 %d/%d\n에너지 %s %d/%d%s" % [level, candies, candy_total, pips, int(energy), max_energy, _pearls]


## Level.collection_changed에 연결한다. 별의 조각과 달성률은 일시정지 화면에 보인다
func show_collection(candies: Vector2i, pearls: Vector2i, stars: Vector2i) -> void:
	_pearls = "\n진주 %d/%d" % [pearls.x, pearls.y]
	var got: Vector2i = candies + pearls + stars
	($PauseMenu/Center/Rows/Collection as Label).text = "이상한사탕 %d/%d\n진주 %d/%d\n별의 조각 %d/%d\n달성률 %d%%" % [
		candies.x, candies.y, pearls.x, pearls.y, stars.x, stars.y, floori(got.x * 100.0 / got.y)]
