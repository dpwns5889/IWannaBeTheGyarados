shader_type spatial;
// 섬 지형: 땅에는 흙길을, 벽에는 점프 높이 가로 선을 그린다 (기획서 섬 구성 > 배치)

uniform vec3 color : source_color = vec3(0.5);
// 경사로 윗면 재질(tools/build_island.py의 trail, trail_side)과 같은 선형 색
uniform vec3 trail_color = vec3(0.50, 0.28, 0.14);
uniform vec3 side_trail_color = vec3(0.68, 0.47, 0.26);
// 길 지도: R = 메인 길까지, G = 샛길까지 거리 / 16m (tools/build_level.py)
uniform sampler2D trail_map : filter_linear, repeat_disable;
uniform float map_size = 1024.0;
uniform float main_half = 5.0;
uniform float side_half = 2.5;
// 선 굵기(m)와 진하기. 3번째마다 굵고 짙다
uniform float line_width = 0.08;
uniform float strong_width = 0.18;
uniform float line_shade = 0.62;
uniform float strong_shade = 0.22;

const float STEP = 1.5;
varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize(mat3(MODEL_MATRIX) * NORMAL);
}

float crisp(float edge, float value, float width) {
	return clamp((value - edge) / max(width, 1e-5) + 0.5, 0.0, 1.0);
}

// 땅에서 k칸 높이(1.5m 단위)에 있는 점의 어두운 정도. total은 벽 전체 높이
float wall_shade(float k, float total) {
	float last = ceil(total - 0.05); // 벽 꼭대기에 긋는 마지막 선 = 필요한 에너지
	float index = clamp(round(k), 1.0, last);
	float at = index;
	if (index > last - 0.5 || abs(k - total) < abs(k - index)) {
		index = last;
		at = total;
	}
	bool strong = mod(index, 3.0) < 0.5;
	float width = strong ? strong_width : line_width;
	float gap = abs(k - at) * STEP;
	if (at == total) {
		gap *= 0.5; // 꼭대기 선은 아래쪽 절반만 보이므로 두 배로
	}
	float pixel = fwidth(k) * STEP;
	float on = 1.0 - crisp(width * 0.5, gap, pixel);
	on *= clamp(width / max(pixel, 1e-5) * 1.5, 0.0, 1.0); // 멀면 옅어진다
	return mix(1.0, strong ? strong_shade : line_shade, on);
}

void fragment() {
	vec3 base = color;
	if (UV.x > 0.3) {
		base *= wall_shade(UV.y, UV.x);
	} else if (world_normal.y > 0.6) {
		vec2 dist = texture(trail_map, world_pos.xz / map_size + 0.5).rg * 16.0;
		vec2 pixel = max(fwidth(dist), vec2(0.02));
		base = mix(side_trail_color, base, crisp(side_half, dist.g, pixel.g));
		base = mix(trail_color, base, crisp(main_half, dist.r, pixel.r));
	}
	ALBEDO = base;
	ROUGHNESS = 0.9;
}
