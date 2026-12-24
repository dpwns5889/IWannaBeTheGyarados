shader_type spatial;
render_mode unshaded, shadows_disabled, cull_disabled;
// 발밑 그림자: 경계가 또렷한 단색 원 (기획서 이동과 에너지)

instance uniform float strength = 0.6;
instance uniform float rim = 0.0; // 1이면 흰 테두리 (물 위)

void fragment() {
	float radius = length(UV - 0.5) * 2.0;
	float pixel = max(fwidth(radius), 1e-5);
	float edge = rim * clamp((radius - 0.86) / pixel, 0.0, 1.0);
	ALBEDO = mix(vec3(0.02, 0.03, 0.06), vec3(0.95, 0.98, 1.0), edge);
	ALPHA = mix(strength, 0.9, edge) * clamp((1.0 - radius) / pixel, 0.0, 1.0);
}
