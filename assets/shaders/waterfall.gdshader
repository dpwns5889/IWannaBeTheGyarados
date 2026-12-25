shader_type spatial;
render_mode cull_disabled, shadows_disabled, unshaded;
// 폭포: 아래로 흐르는 줄무늬를 물과 같은 색으로 또렷하게 끊는다. 뒤가 희미하게 비친다 (기획서 물 그래픽)

#include "res://assets/shaders/fall_streak.gdshaderinc"

uniform vec3 color_light : source_color = vec3(0.45, 0.88, 0.82);
uniform vec3 color_mid : source_color = vec3(0.22, 0.68, 0.78);
uniform vec3 foam_color : source_color = vec3(0.95, 0.98, 1.0);
varying vec2 pos;

void vertex() {
	pos = VERTEX.xy;
}

void fragment() {
	float streak = fall_streak(pos);
	float pixel = fwidth(streak);
	vec3 color = mix(color_mid, color_light, crisp(0.45, streak, pixel));
	float foam = crisp(0.68, streak + smoothstep(0.8, 1.0, UV.y) * 0.5, pixel);
	ALBEDO = mix(color, foam_color, foam);
	ALPHA = mix(0.78, 0.95, foam);
}
