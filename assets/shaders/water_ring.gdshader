shader_type spatial;
render_mode unshaded, shadows_disabled, cull_disabled;
// 수면에서 퍼지는 고리 (기획서 물 그래픽). COLOR.a = 남은 수명(1 → 0): 줄어들수록 가늘고 옅어진다

uniform vec3 foam_color : source_color = vec3(0.95, 0.98, 1.0);
uniform float thickness = 0.16;

void fragment() {
	float radius = length(UV - 0.5) * 2.0;
	float pixel = max(fwidth(radius), 1e-5);
	float half_width = thickness * COLOR.a * 0.5;
	float ring = clamp((half_width - abs(radius - 1.0 + thickness * 0.5)) / pixel + 0.5, 0.0, 1.0);
	ALBEDO = foam_color;
	ALPHA = ring * smoothstep(0.0, 0.4, COLOR.a);
}
