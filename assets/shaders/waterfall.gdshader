shader_type spatial;
render_mode cull_disabled, shadows_disabled, unshaded;
// 폭포: 아래로 흐르는 줄무늬를 물과 같은 색으로 또렷하게 끊는다. 뒤가 희미하게 비친다 (기획서 물 그래픽)

uniform vec3 color_light : source_color = vec3(0.45, 0.88, 0.82);
uniform vec3 color_mid : source_color = vec3(0.22, 0.68, 0.78);
uniform vec3 foam_color : source_color = vec3(0.95, 0.98, 1.0);
uniform float speed = 0.9;
varying vec2 pos;

float hash(vec2 p) {
	return fract(sin(dot(mod(p, 289.0), vec2(12.9898, 78.233))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0)), f.x), f.y);
}

float crisp(float edge, float value, float width) {
	return clamp((value - edge) / max(width, 1e-5) + 0.5, 0.0, 1.0);
}

void vertex() {
	pos = VERTEX.xy;
}

void fragment() {
	float streak = noise(vec2(pos.x * 1.6, pos.y * 0.22 + TIME * speed * 1.6));
	float pixel = fwidth(streak);
	vec3 color = mix(color_mid, color_light, crisp(0.45, streak, pixel));
	float foam = crisp(0.68, streak + smoothstep(0.8, 1.0, UV.y) * 0.5, pixel);
	ALBEDO = mix(color, foam_color, foam);
	ALPHA = mix(0.78, 0.95, foam);
}
