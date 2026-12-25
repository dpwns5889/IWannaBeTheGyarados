shader_type spatial;
render_mode cull_back, unshaded, shadows_disabled;
// 만화 강물 (기획서 물 그래픽 > 강물). 모든 계산은 강 좌표(x 가운데에서 왼쪽으로 m, y 물길을 따라 m)에서 해서 무늬가 굽이를 따라 휜다
// 좌표와 바위는 river.gd가 메시에 넣는다: UV 강 좌표, UV2 (강의 반폭, 물살 세기), CUSTOM0 가까운 바위 (x, y, 반지름, 있으면 1)

#include "res://assets/shaders/fall_streak.gdshaderinc"

// 색은 water.gdshader와 같다
uniform vec3 color_1 : source_color = vec3(0.45, 0.88, 0.82);
uniform vec3 color_2 : source_color = vec3(0.22, 0.68, 0.78);
uniform vec3 color_3 : source_color = vec3(0.12, 0.45, 0.70);
uniform vec3 foam_color : source_color = vec3(0.95, 0.98, 1.0);
uniform float flow_speed = 4.0; // 한가운데 물살(m/s). 플레이어 물살(river_flow_speed)과 같게 둔다
uniform float flow_period = 1.6; // 두 겹의 주기(초). 길면 무늬가 늘어진다
uniform float shore_inset = 0.75; // 강의 반폭에서 실제로 보이는 물가까지(m)
uniform float tail_length = 6.0; // 거품 꼬리 길이(바위 반지름의 배수)
uniform float ripple = 0.55; // 물결 줄의 진하기

instance uniform float soft_start = 0.0; // 호수에서 시작하는 강이 서서히 나타나는 거리(m)

varying flat vec4 rock;

void vertex() {
	rock = CUSTOM0;
}

// 정수 해시: 좌표가 커도 무늬 가장자리가 계단으로 깨지지 않는다
float hash_i(ivec2 p) {
	uint h = uint(p.x) * 374761393u + uint(p.y) * 668265263u;
	h = (h ^ (h >> 13u)) * 1274126177u;
	return float((h ^ (h >> 16u)) & 65535u) / 65535.0;
}

float noise_i(vec2 p) {
	ivec2 i = ivec2(floor(p));
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash_i(i), hash_i(i + ivec2(1, 0)), f.x), mix(hash_i(i + ivec2(0, 1)), hash_i(i + ivec2(1, 1)), f.x), f.y);
}

// 한 겹: x 흐르는 쪽으로 길쭉한 결, y 거품을 끊는 잔무늬. 한 주기의 가운데를 기준으로 밀어 늘어짐을 반으로 줄인다
vec2 layer(vec2 p, float speed, float t) {
	p.y -= speed * (fract(t) - 0.5) * flow_period;
	p += mod(floor(t), 64.0) * vec2(17.0, 31.0); // 주기마다 다른 자리의 무늬
	return vec2(noise_i(p * vec2(1.9, 0.26)) * 0.65 + noise_i(p * vec2(3.7, 0.5) + 40.0) * 0.35, noise_i(p * vec2(1.7, 1.1) + 90.0));
}

void fragment() {
	vec2 p = UV;
	float half_width = UV2.x;
	float dist = half_width - abs(p.x) - shore_inset;
	float across = clamp(p.x / half_width, -1.0, 1.0);
	float speed = flow_speed * UV2.y * (1.0 - 0.6 * across * across); // 물가는 느리다

	// 바위: 원기둥을 비켜 가는 흐름의 유선을 따라 무늬를 휜다. 물가 가까이에서는 뭍으로 밀리지 않게 줄인다
	float rock_dist = 1000.0;
	float tail = 0.0;
	vec2 path = p;
	if (rock.w > 0.5) {
		vec2 rel = p - rock.xy;
		float r = max(length(rel), 0.001);
		rock_dist = r - rock.z;
		float bend = min(rock.z * rock.z / (r * r), 1.0) * (1.0 - smoothstep(rock.z * 2.0, rock.z * 5.0, r)) * smoothstep(0.0, 1.2, dist);
		path.x -= rel.x * bend;
		float back = rel.y / (rock.z * tail_length);
		tail = step(0.0, rel.y) * clamp(1.0 - back, 0.0, 1.0) * (1.0 - smoothstep(0.5, 1.2 + 0.5 * back, abs(rel.x) / rock.z));
	}

	// 반 주기 어긋난 두 겹. 섞은 뒤에 끊어 반투명하게 겹쳐 보이지 않는다
	float t = TIME / flow_period;
	float swap = abs(fract(t) * 2.0 - 1.0);
	vec2 n = mix(layer(path, speed, t), layer(path + vec2(71.0, 43.0), speed, t + 0.5), swap);
	n = clamp((n - 0.5) / sqrt(swap * swap + (1.0 - swap) * (1.0 - swap)) + 0.5, 0.0, 1.0); // 섞는 동안 무늬가 흐려지지 않게
	vec2 pixel = fwidth(n);
	float ground_pixel = max(length(dFdx(p)), length(dFdy(p)));
	float near = 1.0 - smoothstep(0.25, 0.9, ground_pixel); // 멀어서 무늬가 픽셀보다 작아지면 지운다

	// 물가에서 가운데로 3단 색. 경계는 물결을 따라 흔들린다
	float dist_pixel = fwidth(dist);
	float wobble = (n.x - 0.5) * 1.2 * near;
	vec3 color = mix(color_1, color_2, crisp(1.1, dist + wobble, dist_pixel + pixel.x));
	color = mix(color, color_3, crisp(max(half_width * 0.45, 1.9), dist + wobble * 2.0, dist_pixel + pixel.x * 2.0));
	float light = crisp(0.66, n.x, pixel.x) * ripple * near;
	color = mix(color, color * 0.86, crisp(0.66, 1.0 - n.x, pixel.x) * near); // 결의 골

	// 거품: 물가 선, 그 안쪽의 끊긴 선, 바위 둘레, 바위 뒤 꼬리
	float grain = mix(0.5, n.y, near);
	float foam = 1.0 - crisp(0.2 + 0.5 * grain, dist, dist_pixel + pixel.y * 0.5);
	foam = max(foam, (1.0 - crisp(0.08, abs(dist - 1.35), dist_pixel)) * crisp(0.56, n.y, pixel.y) * near);
	foam = max(foam, 1.0 - crisp(0.12 + 0.5 * grain, rock_dist, dist_pixel + pixel.y * 0.5));
	foam = max(foam, crisp(mix(0.78, 0.12, tail), mix(n.x, n.y, 0.6), pixel.y) * step(0.01, tail));

	ALBEDO = mix(mix(color, foam_color, light), foam_color, foam);
	ALPHA = max(mix(0.62, 0.95, smoothstep(0.0, 3.0, dist)), max(light, foam * 0.95));
	if (soft_start > 0.0) { // 호수 입구에는 물가를 가려 줄 땅이 없어, 물가 밖의 거품도 지운다
		ALPHA *= smoothstep(0.0, soft_start, p.y) * max(smoothstep(-0.6, -0.1, dist), smoothstep(soft_start + 6.0, soft_start + 10.0, p.y));
	}
}
