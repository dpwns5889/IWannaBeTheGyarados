// 폭포 줄무늬: 폭포와 그 위아래 강이 같은 무늬를 써서 이어져 보이게 한다 (기획서 물 그래픽)

float hash(vec2 p) {
	return fract(sin(dot(mod(p, 289.0), vec2(12.9898, 78.233))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0)), f.x), f.y);
}

// value가 edge를 넘으면 1. 경계는 화면 한 픽셀(width) 폭
float crisp(float edge, float value, float width) {
	return clamp((value - edge) / max(width, 1e-5) + 0.5, 0.0, 1.0);
}

// pos: 폭포 가운데에서 잰 가로 위치와 높이(m)
float fall_streak(vec2 pos) {
	return noise(vec2(pos.x * 1.6, pos.y * 0.22 + TIME * 1.44));
}
