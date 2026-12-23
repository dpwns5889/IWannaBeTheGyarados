shader_type spatial;
render_mode cull_back;
// 물 그래픽 (기획서 물 그래픽). 1 거리로 색 → 2 물속 빛 무늬 → 3 밀려오는 거품 → 4 흐름대로 밀기

// 섬 생성 때 구운 지도: R = 물가까지 거리, G·B = 흐르는 방향 (tools/build_island.py)
uniform sampler2D shore_map : filter_linear, repeat_disable;
uniform sampler2D cells : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float map_size = 512.0;
// 4단 색: 물가부터 먼 바다까지. 단이 바뀌는 거리(m)
uniform vec3 color_1 : source_color = vec3(0.56, 0.93, 0.87);
uniform vec3 color_2 : source_color = vec3(0.27, 0.77, 0.84);
uniform vec3 color_3 : source_color = vec3(0.13, 0.52, 0.80);
uniform vec3 color_4 : source_color = vec3(0.06, 0.28, 0.62);
uniform vec3 steps = vec3(1.6, 5.0, 11.0);
uniform vec3 light_color : source_color = vec3(0.85, 1.0, 0.97);
uniform float cell_scale = 0.045;
uniform float foam_gap = 3.2;
uniform float foam_speed = 0.22;
uniform float foam_reach = 6.5;
uniform float flow_distance = 5.0;
uniform float flow_rate = 0.22;
// 지도에 없는 물(솟는 발판 위, 테스트 맵)은 상자 반쪽 크기로 거리를 구한다. 0이면 지도를 쓴다
instance uniform vec2 box_half = vec2(0.0);

varying vec3 world_pos;
varying vec3 local_pos;
varying float top_face;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	local_pos = VERTEX;
	top_face = NORMAL.y;
}

// 2. 셀 무늬 2장을 다른 방향으로 흘려 둘 다 밝은 곳만 남긴다
float cell_light(vec2 uv) {
	float a = texture(cells, uv + TIME * vec2(0.013, 0.006)).r;
	float b = texture(cells, uv * 1.31 + vec2(0.37, 0.11) - TIME * vec2(0.007, 0.014)).r;
	return smoothstep(0.42, 0.12, a) * smoothstep(0.42, 0.12, b);
}

void fragment() {
	float dist;
	vec2 flow = vec2(0.0);
	if (box_half.x > 0.0) {
		vec2 edge = box_half - abs(local_pos.xz);
		dist = min(edge.x, edge.y);
	} else {
		vec3 baked = texture(shore_map, world_pos.xz / map_size + 0.5).rgb;
		dist = baked.r * 25.5 - 4.0;
		flow = baked.gb * 2.0 - 1.0;
	}

	// 4. 흐름 방향대로 민다: 반 박자 어긋난 두 번을 번갈아 섞어 무늬가 늘어지지 않는다
	vec2 uv = world_pos.xz * cell_scale;
	vec2 push = flow * flow_distance * cell_scale;
	float phase_a = fract(TIME * flow_rate);
	float phase_b = fract(TIME * flow_rate + 0.5);
	vec2 uv_a = uv - push * (phase_a - 0.5);
	vec2 uv_b = uv - push * (phase_b - 0.5) + 0.5;
	float swap = abs(phase_a * 2.0 - 1.0);
	float light = mix(cell_light(uv_a), cell_light(uv_b), swap);
	float grain = mix(texture(cells, uv_a * 2.3).r, texture(cells, uv_b * 2.3).r, swap);

	// 1. 물가까지의 거리로 4단 색. 경계는 무늬로 살짝 흔든다
	float d = dist + (grain - 0.5) * 0.9;
	vec3 color = d < steps.x ? color_1 : d < steps.y ? color_2 : d < steps.z ? color_3 : color_4;
	float alpha = d < steps.x ? 0.62 : d < steps.y ? 0.74 : d < steps.z ? 0.85 : 0.93;

	// 3. 거리 등고선을 시간으로 밀어 물가로 다가오는 거품 띠. 물가에 가까울수록 굵다
	float near = 1.0 - clamp(dist / foam_reach, 0.0, 1.0);
	float wave = fract(dist / foam_gap + TIME * foam_speed);
	float foam = step(wave, 0.26 * near) * step(0.24, grain);
	foam = max(foam, step(dist + (grain - 0.5) * 0.5, 0.28));

	if (top_face < 0.5) { // 옆면은 무늬 없이 가장 짙은 색
		color = color_4;
		alpha = 0.9;
		light = 0.0;
		foam = 0.0;
	}
	ALBEDO = mix(mix(color, light_color, light * 0.6), vec3(1.0), foam);
	ALPHA = max(alpha, foam * 0.95);
	ROUGHNESS = 0.35;
	SPECULAR = 0.25;
}
