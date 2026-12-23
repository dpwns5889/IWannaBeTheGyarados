shader_type spatial;
render_mode cull_disabled, shadows_disabled;
// 폭포: 아래로 흐르는 줄무늬. 뒤가 희미하게 비친다 (기획서 섬 구성 > 배치)

uniform vec3 water_color : source_color = vec3(0.35, 0.62, 0.95);
uniform float speed = 0.9;
varying vec2 pos;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0)), f.x), f.y);
}

void vertex() {
	pos = VERTEX.xy;
}

void fragment() {
	float streak = noise(vec2(pos.x * 5.0, pos.y * 0.7 + TIME * speed * 4.0));
	float foam = smoothstep(0.55, 0.9, streak) + smoothstep(0.85, 1.0, UV.y) * 0.6;
	ALBEDO = mix(water_color, vec3(1.0), clamp(foam, 0.0, 1.0));
	ALPHA = clamp(0.72 + foam * 0.25, 0.0, 0.97);
	ROUGHNESS = 0.3;
}
