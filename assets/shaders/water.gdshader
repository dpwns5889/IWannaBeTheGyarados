shader_type spatial;
render_mode cull_back, unshaded, shadows_disabled;
// 만화 물 (기획서 물 그래픽). 1 거리로 4단 색 → 2 물속 빛 무늬 → 3 밀려오는 거품 → 4 흐름대로 밀기 → 5 투명도 → 6 폭포에서 이어진 줄무늬
// 모양의 경계는 모두 crisp()로 화면 한 픽셀 폭으로 끊어 벡터 그림처럼 또렷하게 만든다

#include "res://assets/shaders/fall_streak.gdshaderinc"

// 섬 생성 때 구운 지도: R = √((물가까지 거리 + 4) / 64), G·B = 흐르는 방향 (tools/build_island.py)
uniform sampler2D shore_map : filter_linear, repeat_disable;
uniform float map_size = 1280.0;
// 4단 색: 물가부터 먼 바다까지. 단이 바뀌는 거리(m)
uniform vec3 color_1 : source_color = vec3(0.45, 0.88, 0.82);
uniform vec3 color_2 : source_color = vec3(0.22, 0.68, 0.78);
uniform vec3 color_3 : source_color = vec3(0.12, 0.45, 0.70);
uniform vec3 color_4 : source_color = vec3(0.06, 0.24, 0.50);
uniform vec3 foam_color : source_color = vec3(0.95, 0.98, 1.0);
uniform vec3 steps = vec3(2.5, 8.0, 20.0);
// 셀 무늬 두 장: 1m에 셀 몇 개
uniform float cell_scale_a = 0.11;
uniform float cell_scale_b = 0.135;
// 물결 두 겹의 진하기 (x 얕은 곳, y 깊은 곳). 위는 덜 투명하게, 아래는 더 투명하게 해 깊이를 나타낸다
uniform vec2 light_upper = vec2(0.70, 0.45);
uniform vec2 light_lower = vec2(0.18, 0.08);
uniform float lower_depth = 1.5; // 아래 물결이 있는 깊이(m)
uniform float lower_scale = 1.35; // 아래 물결은 이만큼 잘다
uniform float foam_gap = 3.5;
uniform float foam_speed = 0.3;
uniform float foam_reach = 13.0;
uniform float flow_distance = 2.4;
uniform float flow_period = 3.0;
// 투명도: 물가 → alpha_reach(m) 밖
uniform float alpha_shore = 0.5;
uniform float alpha_reach = 10.0;
uniform float alpha_deep = 1.0;
// 지도에 없는 물(웅덩이, 솟는 발판 위, 테스트 맵)의 반쪽 크기. y가 0이면 반지름 x인 원, 둘 다 0이면 지도를 쓴다
instance uniform vec2 box_half = vec2(0.0);
// 지도에서 읽을 z 범위 (폭포 위아래 물이 섞이지 않게)
instance uniform vec2 map_z = vec2(-1000.0, 1000.0);
// 이 강으로 떨어지는 폭포와 이 강이 떨어지는 폭포: x, 높이의 절반, z. 높이가 0이면 없다. 폭포는 모두 +Z를 본다
instance uniform vec3 fall_in = vec3(0.0);
instance uniform vec3 fall_out = vec3(0.0);
// 1이면 물가로 다가오는 거품 띠를 그린다. 바다만 켠다
instance uniform float waves = 0.0;
uniform float fall_half = 6.0; // 폭포 폭의 절반(m)
uniform float fall_reach = 16.0; // 줄무늬가 물결로 다 풀리는 거리(m)

varying vec3 world_pos;
varying vec3 local_pos;
varying float top_face;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	local_pos = VERTEX;
	top_face = NORMAL.y;
}

vec2 hash2(vec2 p) {
	p = mod(p, 289.0); // 먼 좌표에서도 무작위 값이 뭉개지지 않게
	p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
	return fract(sin(p) * 43758.5453);
}

// 가장 가까운 점과 두 번째 점까지의 거리 차: 셀 경계에서 0
float cell_edge(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	float f1 = 8.0;
	float f2 = 8.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 g = vec2(float(x), float(y));
			float d = length(g + hash2(i + g) - f);
			if (d < f1) {
				f2 = f1;
				f1 = d;
			} else if (d < f2) {
				f2 = d;
			}
		}
	}
	return f2 - f1;
}

// 2. 셀 경계선 2장을 다른 방향으로 흘려 곱한다. 끊는 것은 흐름까지 섞은 뒤에 한다
float cell_light(vec2 p) {
	float a = 1.0 - smoothstep(0.0, 0.26, cell_edge(p * cell_scale_a + vec2(0.08, 0.025) * TIME));
	float b = 1.0 - smoothstep(0.0, 0.26, cell_edge(p * cell_scale_b + vec2(-0.045, 0.07) * TIME));
	return a * b;
}

// 4. 흐름 방향대로 민다: 반 주기 어긋난 두 번을 섞어 되돌아가는 순간을 숨긴다. 켜짐·꺼짐 두 값으로 끊어 준다
float flowing_light(vec2 p, vec2 push) {
	float phase_a = fract(TIME / flow_period);
	float phase_b = fract(TIME / flow_period + 0.5);
	float swap = abs(phase_a * 2.0 - 1.0);
	float light = mix(cell_light(p - push * phase_a), cell_light(p - push * phase_b + vec2(17.0, 9.0)), swap);
	light /= sqrt(swap * swap + (1.0 - swap) * (1.0 - swap)); // 섞는 동안 무늬가 가늘어지지 않게
	return crisp(0.42, light, fwidth(light));
}

// 6. 폭포에서 이어진 줄무늬. run은 폭포에서 떨어진 거리, way는 1이면 폭포 아래, -1이면 폭포 위
// x 줄무늬가 덮는 곳, y 옅은 줄, z 흰 줄. 멀어질수록 가늘어지다 사라진다
vec3 fall_trail(float x, float run, float half_height, float way) {
	run = max(run, 0.0);
	float loose = max(run / fall_reach, smoothstep(fall_half - 0.5, fall_half + 1.5, abs(x) - run * 0.1));
	float down = half_height + run + run * run * 0.05; // 멀어질수록 무늬가 짧고 느려진다
	float streak = fall_streak(vec2(x, -down * way));
	float pixel = fwidth(streak);
	float splash = way > 0.0 ? 0.5 * (1.0 - smoothstep(0.0, 4.0, run)) : 0.0; // 폭포 밑의 흰 거품
	return vec3(
		crisp(mix(-0.2, 1.0, loose), streak, pixel),
		crisp(mix(0.45, 1.0, loose), streak, pixel),
		crisp(mix(0.68, 1.0, loose), streak + splash * (1.0 - loose), pixel)) * step(loose, 0.999);
}

void fragment() {
	float dist;
	vec2 flow = vec2(0.0);
	if (box_half.x > 0.0) {
		vec2 edge = box_half - abs(local_pos.xz);
		dist = box_half.y > 0.0 ? min(edge.x, edge.y) : box_half.x - length(local_pos.xz);
	} else {
		vec3 baked = texture(shore_map, vec2(world_pos.x, clamp(world_pos.z, map_z.x, map_z.y)) / map_size + 0.5).rgb;
		dist = baked.r * baked.r * 64.0 - 4.0;
		flow = baked.gb * 2.0 - 1.0;
	}
	float pixel = fwidth(dist);

	// 1. 물가까지의 거리로 4단 색
	vec3 color = mix(color_1, color_2, crisp(steps.x, dist, pixel));
	color = mix(color, color_3, crisp(steps.y, dist, pixel));
	color = mix(color, color_4, crisp(steps.z, dist, pixel));
	float depth = smoothstep(0.0, steps.z, dist);

	// 2. 물결 두 겹. 아래 물결은 시선이 물속으로 더 들어간 곳의 무늬를 읽어 수면 아래에 있는 것처럼 보인다
	vec2 push = flow * flow_distance;
	vec3 look = normalize(world_pos - CAMERA_POSITION_WORLD);
	vec2 below = world_pos.xz + look.xz / max(-look.y, 0.25) * min(lower_depth, max(dist, 0.0) * 0.3);
	float ground_pixel = max(length(dFdx(world_pos.xz)), length(dFdy(world_pos.xz)));
	float upper = flowing_light(world_pos.xz, push) * mix(light_upper.x, light_upper.y, depth);
	float lower = flowing_light(below * lower_scale + vec2(41.0, 23.0), push * lower_scale) * mix(light_lower.x, light_lower.y, depth);
	float lit = max(upper, lower);
	lit *= 1.0 - smoothstep(0.35, 1.2, ground_pixel); // 멀어서 무늬가 픽셀보다 작아지면 지운다

	// 3. 바다: 거리 등고선을 시간으로 밀어 물가로 다가오는 거품 띠. 물가에 가까울수록 굵다
	float wave = fract(dist / foam_gap + TIME * foam_speed);
	float wave_pixel = pixel / foam_gap;
	float width = 0.3 * (1.0 - clamp(dist / foam_reach, 0.0, 1.0));
	float foam = crisp(1.0 - width, wave, wave_pixel) * step(0.001, width) * waves;
	foam = max(foam, 1.0 - crisp(0.45, dist, pixel)); // 물가에 붙은 거품 줄

	// 5. 투명도만 부드럽게 바뀐다
	float alpha = mix(alpha_shore, alpha_deep, smoothstep(0.0, alpha_reach, dist));
	if (top_face < 0.5) { // 옆면은 무늬 없이 가장 짙은 색
		color = color_4;
		alpha = alpha_deep;
		lit = 0.0;
		foam = 0.0;
	}
	// 6. 폭포 가까이는 물결과 거품 대신 폭포의 줄무늬
	vec3 trail = vec3(0.0);
	if (fall_in.y > 0.0) {
		trail = fall_trail(world_pos.x - fall_in.x, world_pos.z - fall_in.z, fall_in.y, 1.0);
	}
	if (fall_out.y > 0.0) {
		trail = max(trail, fall_trail(world_pos.x - fall_out.x, fall_out.z - world_pos.z, fall_out.y, -1.0));
	}
	color = mix(color, mix(color_2, color_1, trail.y), trail.x);
	lit *= 1.0 - trail.x;
	foam = mix(foam, trail.z, trail.x);
	alpha = max(alpha, trail.x * 0.78);
	ALBEDO = mix(mix(color, foam_color, lit), foam_color, foam);
	ALPHA = max(alpha, max(lit, foam * 0.95));
}
