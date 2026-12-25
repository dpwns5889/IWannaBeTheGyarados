"""섬 설계 (기획서 섬 구성 > 배치): 고원·강·길·물체 자리와 높이 계산. numpy만 쓴다.
build_island.py(Blender 모델)와 build_level.py(레벨 씬·지도 텍스처)가 함께 읽는다.

구역마다 고원 하나다. 고원의 바깥 가장자리 높이(RIM)와 안쪽 끝 높이(FOOT)가 일정해서, 다음 구역으로 오르는 턱은 어디서나 GATE칸이다.
좌표: (x 동쪽, y 북쪽, z 위). Godot에서는 (x, z, -y). 물체 자리는 at(구역, 각도, 0 바깥 경계 ~ 1 안쪽 경계)로 적는다.
"""
import math

import numpy as np

SEA_FLOOR, SEA_LEVEL = -5.0, -0.5
MAP_HALF = 768.0
STEP = 1.5  ## 에너지 1칸으로 뛰는 높이
FLOAT_DEPTH = 0.7  ## 물에 떴을 때 발이 수면에서 내려가 있는 깊이 (player_tuning.tres)

BEACH, FOREST, CLIFF, SUMMIT = range(4)
NAMES = ["Ground", "Forest", "Cliff", "Summit"]
GATE = [0, 3, 6, 10]  ## 구역에 들어가는 데 필요한 에너지
RIM = [0.0, 6.2, 36.7, 68.7]
FOOT = [2.0, 28.0, 54.0, 90.0]
HILL = [0.0, 3.0, 2.5, 2.0]


def rise(energy):
    """에너지 energy칸으로 오르는 턱 높이"""
    return energy * STEP - 0.3


assert all(abs(RIM[i] - FOOT[i - 1] - rise(GATE[i])) < 1e-6 for i in (1, 2, 3))

## 해안선 (각도: 반지름). 움푹한 곳이 만이다. 숲은 해안에서 해변 폭만큼 안쪽, 절벽·정상은 숲을 CENTER 쪽으로 줄인 모양
SHORE = {0: 622, 15: 608, 28: 660, 45: 638, 58: 592, 75: 630, 90: 668, 105: 660, 120: 555, 135: 668, 150: 645, 164: 570, 180: 648, 195: 657, 210: 675, 225: 660, 240: 622, 250: 592, 258: 518, 264: 435, 270: 408, 277: 426, 284: 532, 292: 642, 302: 705, 315: 638, 330: 567, 345: 615}
CENTER = np.array((20.0, 60.0))
SHRINK = {CLIFF: 0.60, SUMMIT: 0.33}
BEACH_WIDTH, COVE_WIDTH = 36.0, 62.0  ## 보통 폭, 시작하는 만(남쪽)과 돌집(북쪽)의 폭
START_X = 5.0

## ---- 강 (기획서 섬 구성 > 배치 > 강): 구역마다 수면 한 장. 폭포는 모두 남쪽을 본다
FALLS = {SUMMIT: -10.0, CLIFF: -90.0, FOREST: -70.0}  ## 이 고원의 벽을 떨어지는 폭포의 x
RIVER_HALF = 6.0
CAVE_HALF, CAVE_DEPTH = 6.0, 15.0  ## 폭포 뒤 동굴
CAVE_HEIGHT = {FOREST: 3.0, CLIFF: 6.0, SUMMIT: 6.0}
LIP = 20.0  ## 동굴 지붕 위라서 얕고 평평한 폭포 앞 구간
LIP_DEPTH, RIVER_DEPTH, LAKE_DEPTH = 0.5, 1.8, 2.5
WATER_DROP = 0.3  ## 물가 땅에서 수면까지
WATER_MARGIN = 1.5  ## 수면을 물가 밖 땅속으로 넓히는 정도
BEHIND = 3.0  ## 폭포 아래 호수가 동굴 안으로 들어간 정도
## 구역: 지나는 점 (x, 위 폭포에서 아래 폭포까지의 비율), 호수 (이름, 시작, 길이, 왼쪽 반폭, 오른쪽 반폭)
RIVER = {
    SUMMIT: ([(62, 0), (58, 0.12), (40, 0.32), (-4, 0.52), (-14, 0.74), (-10, 0.88), (-10, 1)], [("LakeSpring", 0.0, 44.0, 16.0, 14.0)]),
    CLIFF: ([(-10, 0), (-10, 0.16), (14, 0.36), (4, 0.54), (-40, 0.68), (-80, 0.82), (-90, 0.91), (-90, 1)], [("LakeCliff", 0.0, 34.0, 16.0, 13.0)]),
    FOREST: ([(-90, 0), (-90, 0.12), (-93, 0.24), (-118, 0.40), (-118, 0.55), (-90, 0.69), (-72, 0.80), (-70, 0.91), (-70, 1)],
             [("LakeFall", 0.0, 40.0, 14.0, 17.0), ("LakeForest", 62.0, 60.0, 14.0, 17.0)]),
    BEACH: ([(-70, 0), (-70, 0.4), (-66, 0.7), (-62, 1)], []),
}
SPRING_Y = 62.0
SPRING_CAP = 14.0  ## 샘의 둥근 앞부분 길이

## ---- 호수: 이름, 구역, 가운데 (각도, 비율), 줄기 [(dx, dy, 반지름), ...]. 원을 차례로 이은 모양이 물가다
_LAKES = [
    ("LakeBeach", BEACH, (58, 0.5), [(-1, -13, 5), (1, 0, 7), (0, 12, 4.5)]),
    ("LakeBig", FOREST, (186, 0.58), [(-18, 26, 15), (0, 24, 17), (15, 0, 18), (4, -30, 19), (-17, -34, 15)]),
    ("LakeEast", FOREST, (2, 0.55), [(-4, -28, 14), (6, 0, 20), (-6, 30, 14)]),
    ("LakeNorth", FOREST, (78, 0.4), [(-34, -4, 10), (-6, 6, 16), (30, 0, 11)]),
    ("LakeCliffEast", CLIFF, (340, 0.5), [(-3, -16, 9), (4, 0, 13), (-3, 16, 9)]),
    ("LakeCliffNorth", CLIFF, (106, 0.5), [(-20, 3, 9), (0, -4, 13), (20, 4, 10)]),
    ("LakeSummit", SUMMIT, (172, 0.55), [(-6, 7, 9), (5, -5, 10)]),
]
LAKE_WATER = -0.3
POOL_DEPTH, POOL_WATER, POOL_RADIUS = 0.45, -0.1, 8.0

## ---- 점프 지형 (기획서 섬 구성 > 배치 > 점프 지형): 이름, 구역, 자리, 종류, 단마다 필요한 에너지, 물이 있는 단, 단 위의 물건, 놓는 방향(도)
## 종류: stones(바다 바위), stump, pillar, floating = 이어진 기둥. moss, tower = 층층이 쌓은 바위
STRUCTURES = [
    ("SeaStonesEast", BEACH, (333, -0.9), "stones", [1, 2], (), {1: "Candy03"}, 300),
    ("ShoreRocks", BEACH, (18, 0.5), "tower", [1, 1, 2], (), {2: "Star01"}, 0),
    ("SeaStonesWest", BEACH, (200, -0.9), "stones", [1, 1, 1], (), {2: "Pearl01"}, 170),
    ("StumpStairs", FOREST, (338, 0.5), "stump", [1, 1, 1], (), {2: "Candy05"}, 40),
    ("MossRock", FOREST, (24, 0.4), "moss", [2, 2, 1], (), {2: "Pearl06"}, 0),
    ("BigStumps", FOREST, (58, 0.5), "stump", [2, 2, 2, 2], (), {1: "Pearl07", 3: "Star04"}, 120),
    ("MossHill", FOREST, (158, 0.5), "moss", [2, 1, 1], (), {2: "Pearl08"}, 0),
    ("RockPillars", CLIFF, (318, 0.5), "pillar", [2, 2, 3], (), {1: "Pearl15", 2: "Candy09"}, 30),
    ("LayerTower", CLIFF, (80, 0.5), "tower", [4, 4, 3], (), {2: "Candy12"}, 0),
    ("PoolPillars", CLIFF, (192, 0.5), "pillar", [3, 3, 3, 3], (1,), {1: "Pearl16", 3: "Star07"}, 100),
    ("RockTower", CLIFF, (162, 0.5), "tower", [3, 3, 3], (), {2: "Pearl17"}, 0),
    ("HighTower", SUMMIT, (124, 0.42), "pillar", [5, 5, 6, 6], (1,), {1: "Pearl24", 3: "Pearl25"}, 10),
    ("FloatingRocks", SUMMIT, (18, 0.42), "floating", [3, 3, 3, 4], (), {3: "Candy14"}, 60),
    ("SkyTower", SUMMIT, (154, 0.36), "tower", [6, 5, 5], (), {2: "Star10"}, 0),
    ## 외딴 바위 (숨은 수집요소)
    ("StarRock", BEACH, (148, -2.6), "stones", [1], (), {0: "Star02"}, 0),
]
CHAIN_RADIUS = {"stones": 2.6, "stump": 2.4, "pillar": 2.6, "floating": 2.8}
CHAIN_GAP = {1: 0.5}  ## 다음 기둥까지의 틈. 1칸은 떠 있는 시간이 짧아 좁게, 나머지는 1.3m
LAYER_WIDTH, LAYER_TOP = 3.4, 2.4
TOPS = {"stones": "cliff_top", "stump": "wood", "pillar": "cliff_top", "floating": "summit_top", "moss": "grass", "tower": "cliff_top"}

## ---- 퍼즐 (기획서 퍼즐: 에너지 발판). 발판: 이름, 구역, 자리, 필요 에너지, 열리는 시간(0이면 계속), 연결된 물체
PLATES = [
    ("PlateBeach", BEACH, (86.5, 0.5), 3, 0, "DoorBeach"),
    ("PlateForestTimed", FOREST, (296, 0.5), 5, 14, "DoorForest"),
    ("PlateForest", FOREST, (104, 0.62), 5, 0, "LiftForest"),
    ("PlateCliffTimed", CLIFF, (24, 0.5), 8, 18, "DoorCliffTimed"),
    ("PlateCliff", CLIFF, (138, 0.5), 10, 0, "DoorCliff"),
    ("PlateSummit", SUMMIT, (92, 0.42), 12, 0, "LiftSummit"),
]
## 돌집: 이름, 구역, 자리, 안의 사탕, 문. 문은 북쪽
HUTS = [("HutBeach", BEACH, (90, 0.5), "Candy04", "DoorBeach"), ("HutForest", FOREST, (290, 0.5), "Candy06", "DoorForest"),
        ("HutCliffTimed", CLIFF, (8, 0.5), "Candy10", "DoorCliffTimed"), ("HutCliff", CLIFF, (128, 0.5), "Candy11", "DoorCliff")]
HUT_HEIGHT = 3.9
## 솟는 발판: 이름, 구역, 기둥 자리, 사탕, 기둥에 필요한 에너지, 솟는 높이, 모양
LIFTS = [("LiftForest", FOREST, (100, 0.5), "Candy07", 9, 3.7, "stump"), ("LiftSummit", SUMMIT, (66, 0.55), "Candy15", 16, 7.0, "rock")]
## 왕복 발판: 이름, 구역, 자리, 사탕, 물이 있는 바위의 에너지, 발판에서 기둥까지의 에너지, 방향(도), 한 번 오가는 시간
SHUTTLES = [("ShuttleForest", FOREST, (216, 0.5), "Candy08", 4, 8, 100, 10.0), ("ShuttleSummit", SUMMIT, (210, 0.36), "Candy13", 5, 11, 110, 13.0)]
SHUTTLE_SPAN = 18.0  ## 발판이 오가는 거리
SHUTTLE_SIZE = 3.0
PILLAR_HALF = 1.5

## 동굴: 이름, 구역, 자리, 입구가 향하는 쪽
_CAVES = [("BeachA", BEACH, (238, 0.5), (1, 0)), ("BeachB", BEACH, (118, 0.5), (1, 0)), ("ForestA", FOREST, (308, 0.55), (1, 0)), ("ForestB", FOREST, (134, 0.5), (-1, 0)),
          ("CliffA", CLIFF, (214, 0.5), (0, -1)), ("CliffB", CLIFF, (54, 0.5), (0, 1))]
## 못 오르는 봉우리: 구역, 자리, 반지름, 높이
SPIRES = [
    (FOREST, (44, 0.72), 9, 34), (FOREST, (120, 0.75), 8, 30), (FOREST, (148, 0.28), 9, 32), (FOREST, (350, 0.3), 8, 30), (CLIFF, (36, 0.5), 7, 26),
    (CLIFF, (178, 0.42), 6, 24), (CLIFF, (300, 0.55), 6, 24), (SUMMIT, (300, 0.45), 7, 24),
    (BEACH, (30, -2.6), 12, 34), (BEACH, (70, -2.4), 10, 28), (BEACH, (160, -3.4), 12, 36), (BEACH, (225, -2.8), 11, 32), (BEACH, (318, -3.0), 13, 38),
]
RESEARCHER = (FOREST, (320.5, 0.52))
## 땅에 놓는 물건: 이름, 구역, 자리
GROUND_ITEMS = [
    ("Candy01", BEACH, (276, 0.45)),
    ("Pearl02", BEACH, (106, 0.5)), ("Pearl03", BEACH, (44, 0.5)), ("Pearl04", BEACH, (222, 0.5)), ("Pearl05", BEACH, (350, 0.5)),
    ("Pearl09", FOREST, (10, 0.25)), ("Pearl10", FOREST, (128, 0.25)), ("Pearl11", FOREST, (282, 0.72)),
    ("Pearl18", CLIFF, (330, 0.25)), ("Pearl19", CLIFF, (66, 0.22)), ("Pearl20", CLIFF, (206, 0.75)),
    ("Pearl26", SUMMIT, (340, 0.4)), ("Pearl27", SUMMIT, (240, 0.45)), ("Pearl28", SUMMIT, (40, 0.25)),
]
## 호수 가운데 수면: 물건 → 호수
LAKE_ITEMS = {"Pearl12": "LakeBig", "Pearl13": "LakeNorth", "Pearl21": "LakeCliffEast", "Pearl22": "LakeCliffNorth", "Pearl29": "LakeSummit"}
## 폭포 뒤 동굴: 폭포가 떨어지는 고원 → [(물건, 가운데에서 옆으로, 벽에서 안으로)]
CAVE_ITEMS = {FOREST: [("Candy02", 0, 11)], CLIFF: [("Star05", 0, 11.5), ("Pearl14", 3.5, 9)], SUMMIT: [("Star08", 0, 11.5), ("Pearl23", -3.5, 9)]}
BRIDGE_ITEMS = {"Star03": BEACH, "Star09": CLIFF, "Star11": SUMMIT}  ## 메인 길 다리 밑
SPIRE_ITEMS = {"Star06": 1, "Star12": 7, "Pearl30": 6}  ## 봉우리 뒤(바깥쪽): SPIRES 번호

## ---- 길: 메인 길인지, 점 (구역, 각도, 비율). 메인 폭 10m, 샛길 5m
MAIN_HALF, SIDE_HALF = 5.0, 2.5
TRAILS = [
    (True, [(0, a, 0.5) for a in (271, 280, 292, 304, 316)] + [(0, 319, 0.6), (1, 319, 0.12), (1, 316, 0.3), (1, 316, 0.45)]),  ## 만 → 숲
    (True, [(0, a, 0.5) for a in (270, 262, 252, 246)]),
    (True, [(1, a, t) for a, t in ((316, 0.4), (326, 0.32), (340, 0.28), (352, 0.55), (4, 0.26), (16, 0.24), (28, 0.72), (44, 0.4), (58, 0.24), (74, 0.7), (90, 0.55),
                                   (104, 0.32), (120, 0.42), (140, 0.7), (160, 0.2), (176, 0.12), (196, 0.12), (208, 0.25), (226, 0.4), (238, 0.45), (246, 0.42),
                                   (256, 0.42), (266, 0.35), (276, 0.4), (286, 0.25), (300, 0.3), (316, 0.4))]),  ## 숲 한 바퀴
    (True, [(1, 28, 0.72), (1, 32, 0.92), (2, 34, 0.08), (2, 40, 0.24)]),  ## 숲 → 절벽
    (True, [(2, a, t) for a, t in ((40, 0.24), (54, 0.2), (72, 0.12), (90, 0.12), (112, 0.12), (130, 0.18), (150, 0.14), (170, 0.12), (190, 0.14), (210, 0.18), (228, 0.4),
                                   (242, 0.4), (250, 0.33), (258, 0.22), (267, 0.2), (282, 0.26), (298, 0.28), (318, 0.18), (338, 0.12), (354, 0.2), (10, 0.2), (26, 0.2), (40, 0.24))]),
    (True, [(2, 228, 0.4), (2, 232, 0.7), (2, 236, 0.93), (3, 236, 0.1), (3, 226, 0.22)]),  ## 절벽 → 정상
    (True, [(3, a, t) for a, t in ((226, 0.22), (206, 0.12), (180, 0.15), (150, 0.12), (118, 0.12), (90, 0.16), (60, 0.16), (30, 0.12), (4, 0.12), (340, 0.15), (318, 0.18),
                                   (296, 0.2), (276, 0.24), (262, 0.24), (248, 0.2), (226, 0.22))]),
    ## 막다른 샛길: 점프 지형·발판·물건으로
    (False, [(1, 316, 0.45), (1, 312, 0.7), (1, 304, 0.75), (1, 293, 0.65)]),
    (False, [(1, 90, 0.55), (1, 97, 0.68), (1, 103, 0.68)]),
    (False, [(2, 72, 0.12), (2, 72, 0.4)]), (False, [(2, 130, 0.18), (2, 133, 0.45)]), (False, [(2, 10, 0.2), (2, 15, 0.42), (2, 18, 0.5)]),
    (False, [(3, 90, 0.16), (3, 91, 0.35)]), (False, [(3, 30, 0.12), (3, 28, 0.35)]), (False, [(3, 206, 0.12), (3, 200, 0.32)]),
]
BRIDGE_HALF, SIDE_BRIDGE_HALF, BRIDGE_ARCH = 3.5, 2.0, 1.5
TREE_COUNT, BOULDER_COUNT, SHELF_COUNT = 620, 170, {FOREST: 70, CLIFF: 44, SUMMIT: 26}
TERRACE_COUNT = {FOREST: 26, CLIFF: 14, SUMMIT: 6}
BLEND = 18.0
WALK, RUN, GRAVITY = 6.0, 15.0, 25.0


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


_table = np.random.default_rng(11).uniform(-1.0, 1.0, (256, 256))


def noise(x, y, seed=0):
    """매끈한 격자 무작위 값 (-1~1)"""
    x, y = np.asarray(x, float) + seed * 37.3, np.asarray(y, float) + seed * 11.9
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = smooth(x - i), smooth(y - j)
    at = lambda a, b: _table[a % 256, b % 256]
    return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v


def _tiles(pts, size=32.0):
    """가까운 점끼리 묶는다: (점 번호들, 묶음 가운데, 묶음 반지름)"""
    key = np.floor(pts / size).astype(int)
    key = key[:, 0] * 100003 + key[:, 1]
    order = np.argsort(key, kind="stable")
    for at in np.split(order, np.flatnonzero(np.diff(key[order])) + 1):
        middle = pts[at].mean(0)
        yield at, middle, np.sqrt(((pts[at] - middle) ** 2).sum(1).max())


def _to_segments(pts, a, ab):
    rel = pts[:, None, :] - a[None]
    t = np.clip((rel * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return np.sqrt(((rel - t[..., None] * ab) ** 2).sum(2)), t


def line_dist(pts, line):
    """점마다 꺾은선까지의 거리와, 가장 가까운 곳의 선 위 위치(마디 번호 + 비율). 묶음마다 가까운 마디만 본다"""
    pts, line = np.asarray(pts, float), np.asarray(line, float)
    a, ab = line[:-1], np.diff(line, axis=0)
    best, where = np.zeros(len(pts)), np.zeros(len(pts))
    if len(pts):
        for at, middle, radius in _tiles(pts):
            far = _to_segments(middle[None], a, ab)[0][0]
            use = np.flatnonzero(far <= far.min() + 2 * radius + 1e-6)
            d, t = _to_segments(pts[at], a[use], ab[use])
            k = d.argmin(1)
            row = np.arange(len(at))
            best[at], where[at] = d[row, k], use[k] + t[row, k]
    return best, where


def edge_dist(pts, poly):
    return line_dist(pts, np.vstack([poly, poly[:1]]))[0]


def inside(pts, poly):
    pts = np.asarray(pts, float)
    a, b = np.asarray(poly, float), np.roll(poly, -1, axis=0)
    dy = np.where(b[:, 1] == a[:, 1], 1.0, b[:, 1] - a[:, 1])

    def test(q):
        x, y = q[:, :1], q[:, 1:]
        cross = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / dy + a[:, 0])
        return cross.sum(1) % 2 == 1

    res = np.zeros(len(pts), bool)
    if len(pts):
        for at, middle, radius in _tiles(pts):
            ## 테두리에서 먼 묶음은 가운데 점 하나로 정해진다
            alone = _to_segments(middle[None], a, b - a)[0].min() > radius
            res[at] = test(middle[None])[0] if alone else test(pts[at])
    return res


def resample(line, step, closed=False):
    """꺾은선의 모서리는 남기고 step보다 긴 마디를 나눈다"""
    line = np.asarray(line, float)
    nxt = np.roll(line, -1, axis=0) if closed else line[1:]
    out = []
    for a, b in zip(line, nxt):
        n = max(1, int(math.ceil(np.hypot(*(b - a)[:2]) / step)))
        out += [a + (b - a) * i / n for i in range(n)]
    return np.array(out if closed else out + [line[-1]])


def curve(points, step=2.0):
    """점을 부드럽게 지나는 곡선 (Catmull-Rom)"""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, int(np.hypot(*(c - b)) / step))
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


def wavy(line, main):
    """곧은 길이 없게 옆으로 굽이치게 한다. 양 끝은 그대로"""
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    way = np.gradient(line, axis=0)
    way /= np.hypot(*way.T)[:, None]
    size, length = (5.0, 72.0) if main else (2.5, 50.0)
    swing = size * np.sin(2 * math.pi * s / length) * smooth(np.minimum(s, s[-1] - s) / 25.0)
    return line + np.stack([-way[:, 1], way[:, 0]], 1) * swing[:, None]


def lake_spots(lake, step=6.0):
    """호수 줄기를 step보다 촘촘한 원 (x, y, 반지름)으로 나눈다"""
    return resample(lake[3], step)


def lake_bowl(lake):
    """호수의 (깊이, 물가에서 가장 깊은 곳까지 거리)"""
    rad = max(r for *_, r in lake[3])
    return min(3.0, rad * 0.3), min(8.0, rad * 0.75)


def lake_basin(pts, lake):
    """물가 안쪽으로 들어온 거리(어림값, 밖은 음수)"""
    pts, spine = np.asarray(pts, float), np.array(lake[3], float)
    best = np.full(len(pts), -1e9)
    for a, b in zip(spine, spine[1:]):
        d, t = _to_segments(pts, a[None, :2], (b - a)[None, :2])
        v = a[2] + (b[2] - a[2]) * t[:, 0] - d[:, 0]
        h = np.maximum(5.0 - np.abs(best - v), 0.0)  ## 이음새를 둥글게
        best = np.maximum(best, v) + h * h / 20.0
    best += 1.2 * noise(pts[:, 0] / 9, pts[:, 1] / 9, 50)
    return best


def lake_ring(lake, inset, step=2.0):
    """lake_basin이 inset인 등고선을 따라 한 바퀴 도는 점들 (반시계)"""
    value = lambda q: lake_basin(np.array(q), lake)

    def snap(p):
        for _ in range(4):
            v = value([p, p + (0.05, 0), p + (0, 0.05)])
            grad = (v[1:] - v[0]) / 0.05
            p = p + grad * (inset - v[0]) / max(grad @ grad, 0.25)
        return p, grad / max(np.hypot(*grad), 1e-6)
    spine = np.array(lake[3], float)
    x, y, _ = spine[spine[:, 1].argmin()]  ## 가장 남쪽 원의 아래에서 시작한다
    line = np.stack([np.full(400, x), y - np.arange(400) * 0.25], 1)
    p, grad = snap(line[np.argmax(value(line) < inset)])
    ring = [p]
    for _ in range(2000):
        p, grad = snap(p + step * np.array([grad[1], -grad[0]]))
        if len(ring) > 3 and np.hypot(*(p - ring[0])) < step * 0.8:
            return np.array(ring)
        ring.append(p)
    raise AssertionError("%s 물가가 한 바퀴로 이어지지 않음" % lake[0])


def air_time(energy, up):
    """energy칸으로 뛰어 up m 위의 높이로 내려올 때까지의 시간. 못 닿으면 0"""
    v2 = 2 * GRAVITY * STEP * energy
    return 0.0 if v2 < 2 * GRAVITY * up else (math.sqrt(v2) + math.sqrt(v2 - 2 * GRAVITY * up)) / GRAVITY


def blob(x, y, r, seed, n=14, rough=0.1):
    """울퉁불퉁한 원 (반시계)"""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    rr = r * (1 + rough * noise(np.cos(a) * 2.1 + seed, np.sin(a) * 2.1 + seed, 70))
    return np.stack([x + rr * np.cos(a), y + rr * np.sin(a)], 1)


def _shore():
    keys = sorted(SHORE)
    a = np.arange(0, 360, 0.5)
    r = np.zeros(len(a))
    for k, nxt in zip(keys, keys[1:] + [keys[0] + 360]):
        t = (a - k) % 360 / (nxt - k)
        r[t < 1] = SHORE[k] + (SHORE[nxt % 360] - SHORE[k]) * smooth(t[t < 1])
    return a, r * (1 + 0.24 * np.exp(-((a - 270) / 24) ** 2))  ## 남쪽 만은 얕게 메워 숲이 좁아지지 않게 한다


def _outlines():
    a, r = _shore()
    x, y = np.cos(np.radians(a)), np.sin(np.radians(a))
    wiggle = lambda seed, size: 0.7 * noise(x * size / 38, y * size / 38, seed) + 0.4 * noise(x * size / 15, y * size / 15, seed + 8)
    off = lambda c: np.abs((a - c + 180) % 360 - 180)
    width = BEACH_WIDTH * (1 + 0.25 * wiggle(3, 600)) + (COVE_WIDTH - BEACH_WIDTH) * np.maximum(np.exp(-(off(268) / 13) ** 2), np.exp(-(off(90) / 7) ** 2))
    slant = np.minimum(np.hypot(1.0, np.gradient(r, np.radians(0.5)) / r), 1.35)  ## 해안이 비스듬한 곳도 폭이 줄지 않게
    ring = lambda rr: np.stack([x * rr, y * rr], 1)
    out = [ring(r + 14.0 * wiggle(1, 600)), ring(r - width * slant)]
    ## 숲 안쪽 고원은 해안의 굴곡을 조금 편 모양에서 줄인다
    soft = r.copy()
    for _ in range(400):
        soft = (np.roll(soft, 1) + soft + np.roll(soft, -1)) / 3
    base = ring(soft - BEACH_WIDTH)
    for i, k in SHRINK.items():
        out.append(CENTER + (base - CENTER) * k * (1 + (0.09 * noise(x * 1.7, y * 1.7, 30 + i) + 0.022 * wiggle(5 + i, 600 * k))[:, None]))
    return out


def _flatten(poly, x, half, cut=False):
    """남쪽 벽을 x에서 곧게 편다. cut이면 폭포 뒤 동굴만큼 안으로 파낸다. 편 벽의 y도 준다"""
    on = (np.abs(poly[:, 0] - x) < half) & (poly[:, 1] < CENTER[1])
    start = next(i for i in range(len(poly)) if on[i] and not on[i - 1])
    poly, on = np.roll(poly, -start, axis=0), np.roll(on, -start)
    count = int(np.argmin(on))
    assert on.sum() == count, "벽이 두 군데 걸림: %s" % x
    y = float(poly[:count, 1].mean())
    face = [(x - half, y)] + ([(x - CAVE_HALF, y), (x - CAVE_HALF, y + CAVE_DEPTH), (x + CAVE_HALF, y + CAVE_DEPTH), (x + CAVE_HALF, y)] if cut else []) + [(x + half, y)]
    return np.vstack([face, poly[count:]]), y


class Island:
    def __init__(self):
        self.plain = _outlines()  ## 동굴을 파내기 전 윤곽. 높이는 이 윤곽까지의 거리로 정한다
        self.outline = list(self.plain)
        self.fall_y = {}
        for i, x in FALLS.items():
            self.outline[i], self.fall_y[i] = _flatten(self.plain[i], x, 22.0, True)
            self.plain[i], _ = _flatten(self.plain[i], x, 22.0)
        self.outline = [resample(p, 3.0, True) for p in self.outline]
        self.plain = [resample(p, 3.0, True) for p in self.plain]
        self.flats, self.levels = [], {}
        self._make_rivers()
        self._make_places()
        self._make_flats()
        self._make_trails()
        self._make_solids()
        self._make_items()
        self._make_terraces()

    ## ---- 자리
    def at(self, zone, where):
        """(각도, 비율) → (x, y). CENTER에서 본 각도, 비율은 바깥 경계 0 ~ 안쪽 경계 1. 정상은 1이 CENTER"""
        angle, t = where
        d = np.array((math.cos(math.radians(angle)), math.sin(math.radians(angle))))

        def reach(poly):
            a, b = poly - CENTER, np.roll(poly, -1, axis=0) - CENTER
            ca, cb = a[:, 0] * d[1] - a[:, 1] * d[0], b[:, 0] * d[1] - b[:, 1] * d[0]
            k = np.flatnonzero(ca * cb <= 0)
            s = (a[k] + (b[k] - a[k]) * (ca[k] / (ca[k] - cb[k] + 1e-12))[:, None]) @ d
            return float(s.max())
        far, near = reach(self.plain[zone]), reach(self.plain[zone + 1]) if zone < SUMMIT else 0.0
        return CENTER + d * (far + (near - far) * t)

    def _make_places(self):
        self.lakes = []
        for n, z, w, spine in _LAKES:
            x, y = self.at(z, w)
            self.lakes.append((n, z, w, [(x + dx, y + dy, r) for dx, dy, r in spine]))
        self.spots = {}  ## 이름 → (x, y, 구역, 평평하게 할 반지름)

        def put(name, zone, where, rad):
            self.spots[name] = (*self.at(zone, where), zone, rad)
            return self.spots[name]
        self.steps = {}  ## 점프 지형 → [(x, y, 반지름)], 기둥 사이 거리로 이어 놓는다
        self.pools = []
        for n, zone, where, kind, costs, _, _, heading in STRUCTURES:
            cx, cy = self.at(zone, where)
            if kind in CHAIN_RADIUS:
                r = CHAIN_RADIUS[kind]
                p, h, line = np.zeros(2), heading, [np.zeros(2)]
                for k in range(1, len(costs)):
                    p = p + (2 * r + CHAIN_GAP.get(costs[k], 1.3)) * np.array((math.cos(math.radians(h)), math.sin(math.radians(h))))
                    line.append(p)
                    h += 50 if kind != "stones" else (35 if k % 2 else -35)
                line = np.array(line) - np.mean(line, axis=0)
                self.steps[n] = [(cx + x, cy + y, r) for x, y in line]
                rad = float(np.hypot(*line.T).max()) + r
            else:
                rad = LAYER_TOP + LAYER_WIDTH * (len(costs) - 1)
                self.steps[n] = [(cx, cy, rad - LAYER_WIDTH * k) for k in range(len(costs))]
            put(n, zone, where, rad + 5.0)
            if zone != BEACH:
                self._pool(n, rad)
        for n, zone, where, energy, open_time, _ in PLATES:
            put(n, zone, where, 4.0)
            self._pool(n, 2.0)
        for n, zone, where, *_ in HUTS:
            put(n, zone, where, 7.0)
        for n, zone, where, *_ in LIFTS:
            put(n, zone, where, 10.0)
        for n, zone, where, _, _, _, heading, _ in SHUTTLES:
            x, y, *_ = put(n, zone, where, 20.0)
            self._pool(n, 5.0, heading + 90)
        for n, zone, where, _ in _CAVES:
            put(n, zone, where, 9.0)
        put("Researcher", *RESEARCHER, 5.0)
        for n, zone, where in GROUND_ITEMS:
            put(n, zone, where, 2.0)
        self.spires = [(*self.at(zone, where), zone, r, h) for zone, where, r, h in SPIRES]

    def _pool(self, name, rad, side=None):
        """물체 옆의 회복용 웅덩이. 정한 쪽이 없으면 고원을 따라 옆에 둔다"""
        x, y, zone, _ = self.spots[name]
        d = np.array((x, y)) - CENTER
        a = math.atan2(d[1], d[0]) - math.pi / 2 if side is None else math.radians(side)
        gap = rad + POOL_RADIUS * 1.11 + 3.0
        self.pools.append(("Pool" + name, x + math.cos(a) * gap, y + math.sin(a) * gap, POOL_RADIUS, zone))

    ## ---- 강: 구역마다 가운데 선, 좌우 반폭, 수면 높이, 깊이
    def _make_rivers(self):
        self.rivers = {}
        shore = self.plain[0]
        for zone, (points, lakes) in RIVER.items():
            top = SPRING_Y if zone == SUMMIT else self.fall_y[zone + 1]
            if zone == BEACH:
                x = points[-1][0]
                k = np.flatnonzero((np.abs(shore[:, 0] - x) < 6) & (shore[:, 1] < 0))
                end = float(shore[k, 1].mean())
            else:
                end = self.fall_y[zone]
            pts = [(x, top + (end - top) * f) for x, f in points]
            if zone != SUMMIT:
                pts[0] = (pts[0][0], top + BEHIND)
            line = resample(curve(pts, 2.0), 2.0)
            for _ in range(60):  ## 굽이를 둥글게 펴 넓은 곳이 접히지 않게
                line[6:-10] = line[6:-10] * 0.5 + (line[5:-11] + line[7:-9]) * 0.25
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            left, right = np.full(len(s), RIVER_HALF), np.full(len(s), RIVER_HALF)
            deep = np.full(len(s), RIVER_DEPTH)
            natural = self._natural(line, zone)[0]
            level_s, level_z = [0.0], [FOOT[zone] - WATER_DROP]
            for n, start, length, wl, wr in lakes:
                t = (s - start) / length
                on = smooth(np.minimum(t / 0.3, (1 - t) / 0.4)) * ((t >= 0) & (t <= 1))
                if start == 0.0 and zone == SUMMIT:  ## 샘은 둥글게 시작한다
                    on = np.where(t < 0.4, 1.0, on)
                elif start == 0.0:  ## 폭포 아래
                    on = np.where(t < 0.35, 1.0, on)
                for half, w, seed in ((left, wl, 1), (right, wr, 2)):
                    half += (w * (1 + 0.16 * noise(s / 9, np.zeros(len(s)), seed + zone * 3)) - RIVER_HALF) * on
                deep += (LAKE_DEPTH - RIVER_DEPTH) * on
                inside_lake = (s >= start) & (s <= start + length)
                even = FOOT[zone] + (RIM[zone] - FOOT[zone]) * (start + length / 2) / s[-1]  ## 고르게 내려갈 때의 높이
                z = (float(natural[inside_lake].mean()) + even) / 2 - WATER_DROP
                if start == 0.0 and zone != SUMMIT:
                    z = FOOT[zone] - WATER_DROP
                if start == 0.0:
                    level_s, level_z = [0.0], [z]
                    level_s, level_z = level_s + [start + length], level_z + [z]
                else:
                    level_s, level_z = level_s + [start, start + length], level_z + [z, z]
            if zone == SUMMIT:
                k = int(np.argmax(s >= SPRING_CAP))
                for half in (left, right):
                    half[:k] = np.sqrt(np.maximum(half[k] ** 2 - (s[k] - s[:k]) ** 2, 0.04))
            if zone == BEACH:
                level_s, level_z = [0.0, 14.0, s[-1]], [FOOT[BEACH] - WATER_DROP] * 2 + [SEA_LEVEL + 0.02]
                on = smooth((26.0 - s) / 14.0)
                left, right, deep = left + 6.0 * on, right + 8.0 * on, 0.7 + 1.0 * on
            else:
                level_s, level_z = level_s + [s[-1] - LIP, s[-1]], level_z + [RIM[zone] - WATER_DROP] * 2
                deep = np.where(s > s[-1] - LIP, LIP_DEPTH, np.minimum(deep, LIP_DEPTH + 0.12 * (s[-1] - LIP - s).clip(0)))
                deep = np.maximum(deep, LIP_DEPTH)
            assert (np.diff(level_z) <= 1e-6).all() and (np.diff(level_s) > 0).all(), "강이 거꾸로 흐름: %s %s" % (NAMES[zone], np.round(level_z, 1))
            way = np.gradient(line, axis=0)
            way /= np.hypot(*way.T)[:, None]
            self.rivers[zone] = {"line": line, "s": s, "left": left, "right": right, "deep": deep, "way": way,
                                 "z": np.interp(s, level_s, level_z), "side": np.stack([-way[:, 1], way[:, 0]], 1)}

    def river_edge(self, pts, zone, banks_only=False):
        """물가 안쪽으로 들어온 거리(밖은 음수), 그 자리의 강 위 위치(마디 번호). banks_only면 양옆 물가만 본다"""
        river = self.rivers[zone]
        pts = np.asarray(pts, float)
        d, w = line_dist(pts, river["line"])
        k = np.arange(len(river["s"]))
        side = ((pts - np.stack([np.interp(w, k, river["line"][:, c]) for c in (0, 1)], 1)) * np.stack([np.interp(w, k, river["side"][:, c]) for c in (0, 1)], 1)).sum(1)
        edge = np.where(side > 0, np.interp(w, k, river["left"]), np.interp(w, k, river["right"])) - d
        if zone == SUMMIT:  ## 샘은 반원으로 시작한다
            c = int(np.argmax(river["s"] >= SPRING_CAP))
            rel = pts - river["line"][c]
            far = np.maximum(np.hypot(*rel.T), 1e-6)
            left = 0.5 + 0.5 * (rel @ river["side"][c]) / far  ## 좌우 반지름을 각도에 따라 매끈하게 잇는다
            return np.where(w < c, river["right"][c] + (river["left"][c] - river["right"][c]) * left - far, edge), w
        if banks_only:
            return edge, w
        return np.minimum(edge, (pts - river["line"][0]) @ river["way"][0]), w  ## 폭포 뒤 동굴 안의 물가에서 시작한다

    ## ---- 땅 높이
    def _natural(self, pts, i):
        pts = np.asarray(pts, float)
        rim = np.where(inside(pts, self.plain[i]), edge_dist(pts, self.plain[i]), 0.0)
        if i == SUMMIT:
            wall = np.maximum(125.0 - rim, 0.0)
        else:
            wall = np.where(inside(pts, self.plain[i + 1]), 0.0, edge_dist(pts, self.plain[i + 1]))
        t = rim / np.maximum(rim + wall, 1e-6)
        slope = RIM[i] + (FOOT[i] - RIM[i]) * (0.6 * t + 0.4 * smooth(t) if i else smooth(t / 0.75))
        middle = smooth((np.minimum(rim, wall if i < SUMMIT else rim) - 8.0) / 22.0)
        return np.clip(slope + noise(pts[:, 0] / 30, pts[:, 1] / 30, 20 + i) * HILL[i] * middle, RIM[i], FOOT[i]), rim, wall

    def _make_flats(self):
        f = [(n, x, y, zone, rad) for n, (x, y, zone, rad) in self.spots.items() if inside([(x, y)], self.plain[0])[0]]
        f += [(lake[0] + ("~%d" % k if k else ""), x, y, lake[1], r + 5.0) for lake in self.lakes for k, (x, y, r) in enumerate(lake_spots(lake))]
        f += [(n, x, y, zone, r * 1.11 + 2.5) for n, x, y, r, zone in self.pools]
        self.flats = f
        for n, x, y, zone, _ in f:
            self.levels[n] = float(self._natural([(x, y)], zone)[0][0])
        groups = {a[0]: {a[0]} for a in f}
        for a in f:
            for b in f:
                if a[3] == b[3] and math.hypot(a[1] - b[1], a[2] - b[2]) < a[4] + b[4] + 3.0 and groups[a[0]] is not groups[b[0]]:
                    merged = groups[a[0]] | groups[b[0]]
                    for n in merged:
                        groups[n] = merged
        for group in {id(v): v for v in groups.values()}.values():
            level = float(np.mean([self.levels[n] for n in group]))
            self.levels.update({n: level for n in group})
        self.groups = groups

    @staticmethod
    def basin(pts, cx, cy, rad):
        d = pts - np.array((cx, cy))
        theta = np.arctan2(d[:, 1], d[:, 0])
        return rad * (1.0 + 0.07 * np.sin(3 * theta + cx) + 0.04 * np.sin(5 * theta + cy)) - np.hypot(d[:, 0], d[:, 1])

    def height(self, pts, i):
        """i번 고원의 윗면 높이"""
        pts = np.asarray(pts, float)
        natural, rim, wall = self._natural(pts, i)
        total, weight = natural.copy(), np.ones(len(pts))
        for n, x, y, zone, rad in self.flats:
            if zone == i:
                w = 1.0 - smooth((np.hypot(pts[:, 0] - x, pts[:, 1] - y) - rad) / BLEND)
                a = w / (1.0 - w + 1e-6)
                total += a * self.levels[n]
                weight += a
        ## 경계의 높이는 어디서나 그대로여야 턱의 필요 에너지가 같다
        z = natural + (total / weight - natural) * smooth(np.minimum(rim, wall) / (4.0 if i == BEACH else 8.0))
        for lake in self.lakes:
            if lake[1] == i:
                depth, reach = lake_bowl(lake)
                z = z - depth * smooth(lake_basin(pts, lake) / reach)
        for _, x, y, rad, zone in self.pools:
            if zone == i:
                z = z - POOL_DEPTH * smooth(self.basin(pts, x, y, rad) / 2.0)
        near = np.flatnonzero(((pts > self.rivers[i]["line"].min(0) - 60) & (pts < self.rivers[i]["line"].max(0) + 60)).all(1))
        if len(near):
            river = self.rivers[i]
            edge, w = self.river_edge(pts[near], i)
            k = np.arange(len(river["s"]))
            level, deep = np.interp(w, k, river["z"]), np.interp(w, k, river["deep"])
            rounded = lambda t: 1.0 - (1.0 - np.clip(t, 0, 1)) ** 2  ## 물가에서 바로 기울어야 수면과 만나는 선이 매끈하다
            bank = level + WATER_DROP * rounded(-edge / 1.2)
            border = smooth(np.minimum(rim, wall)[near] / 8.0)  ## 경계의 높이는 강둑 때문에 바뀌지 않는다
            mix = (1.0 - smooth((-edge - 3.0) / 26.0)) * np.maximum(border, 1.0 - smooth((-edge - 3.0) / 6.0))
            reach = 1.0 + 3.4 * deep
            z[near] = np.where(edge > 0, level - deep * rounded(edge / reach), z[near] + (bank - z[near]) * mix)
        if i == BEACH:
            z = np.where(rim > 0, z, np.minimum(z, 0.0) + SEA_FLOOR * np.clip(edge_dist(pts, self.plain[0]) / 20.0, 0, 1))
        return z

    def ground(self, pts):
        """물체를 뺀 땅에서 가장 높은 면"""
        pts = np.asarray(pts, float)
        z = self.height(pts, BEACH)
        for i in range(1, 4):
            on = np.flatnonzero(inside(pts, self.outline[i]))
            if len(on):
                z[on] = self.height(pts[on], i)
        return z

    ## ---- 길과 다리
    def _make_trails(self):
        self.trails = [(main, wavy(curve([tuple(self.at(z, (a, t))) for z, a, t in pts]), main)) for main, pts in TRAILS]
        self.bridges = []  ## 구역, 메인 길인지, 가운데 선 (x, y, 윗면 높이), 반폭
        for number, (main, line) in enumerate(self.trails):
            for zone, river in self.rivers.items():
                if zone == BEACH:
                    here = ~inside(line, self.plain[1])
                else:
                    here = inside(line, self.plain[zone]) & (~inside(line, self.plain[zone + 1]) if zone < SUMMIT else True)
                edge, w = self.river_edge(line, zone)
                wet = np.flatnonzero(here & (edge > -0.5))
                if not len(wet):
                    continue
                for run in np.split(wet, np.flatnonzero(np.diff(wet) > 3) + 1):
                    ## 강을 직각으로 건너게 놓는다
                    k = int(round(w[run].mean()))
                    side = river["side"][k]
                    if (line[run[-1]] - line[run[0]]) @ side < 0:
                        side = -side
                    half = max(river["left"][k], river["right"][k]) + 3.0
                    u = np.linspace(-half, half, 17)
                    deck = river["line"][k] + side * u[:, None]
                    z = river["z"][k] + WATER_DROP + 0.08 + BRIDGE_ARCH * (1 - (u / half) ** 2)
                    ## 다리 앞뒤 7m는 강과 강둑을 평평하게 해 다리 끝이 땅과 맞물리게 한다
                    s, z0 = river["s"], river["z"]
                    a, b = s[k] - 18.0, s[k] + 18.0
                    on = (s > a) & (s < b)
                    river["z"] = np.where(on, np.interp(s, [a, s[k] - 7, s[k] + 7, b], [np.interp(a, s, z0), z0[k], z0[k], np.interp(b, s, z0)]), z0)
                    self.bridges.append((zone, main, np.column_stack([deck, z]), BRIDGE_HALF if main else SIDE_BRIDGE_HALF))
                    ## 길은 다리 양 끝을 지난다
                    way = line[max(run[0] - 14, 0)], line[min(run[-1] + 14, len(line) - 1)]
                    lo, hi = max(run[0] - 14, 0), min(run[-1] + 14, len(line) - 1)
                    new = curve([way[0], deck[0] - side * 2, deck[0], deck[-1], deck[-1] + side * 2, way[1]])
                    line = np.vstack([line[:lo], new, line[hi + 1:]])
                    edge, w = self.river_edge(line, zone)
                    break  ## 구역마다 길 하나가 강을 한 번만 건넌다 (check가 확인한다)
            self.trails[number] = (main, line)

    ## ---- 올라설 수 있는 물체: 이름 → [(x, y, 반지름, 윗면 높이, 물이 있는지)]
    def _make_solids(self):
        self.solids = {}
        for n, zone, _, kind, costs, water, _, _ in STRUCTURES:
            z = SEA_LEVEL - FLOAT_DEPTH if kind == "stones" else self.levels[n]
            out = []
            for k, ((x, y, r), cost) in enumerate(zip(self.steps[n], costs)):
                z += rise(cost)
                out.append((x, y, r, z, k in water))
            self.solids[n] = out
        for n, *_ in HUTS:
            x, y, *_ = self.spots[n]
            self.solids[n] = [(x, y, 3.0, self.levels[n] + HUT_HEIGHT, False)]
        for n, _, _, _, energy, up, _ in LIFTS:
            x, y, *_ = self.spots[n]
            self.solids[n] = [(x - 3.5, y, 2.0, self.levels[n] + 0.5 + up, True), (x, y, PILLAR_HALF, self.levels[n] + rise(energy), False)]
        self.shuttles = {}
        for n, _, _, _, low, high, heading, _ in SHUTTLES:
            x, y, *_ = self.spots[n]
            d = np.array((math.cos(math.radians(heading)), math.sin(math.radians(heading))))
            reach = SHUTTLE_SPAN / 2
            r = CHAIN_RADIUS["pillar"]
            rock = np.array((x, y)) - d * (reach + SHUTTLE_SIZE / 2 + r + 0.3)
            pillar = np.array((x, y)) + d * (reach + SHUTTLE_SIZE / 2 + PILLAR_HALF + 0.5)
            z = self.levels[n] + rise(low)
            self.shuttles[n] = (np.array((x, y)) - d * reach, d, z)
            self.solids[n] = [(*rock, r, z, True), (x, y, reach + 2.0, z, False), (*pillar, PILLAR_HALF, z + rise(high), False)]

    def _make_items(self):
        """물건 이름 → (x, y, 높이)"""
        self.items = {n: (*self.spots[n][:2], self.levels[n] + 0.8) for n, *_ in GROUND_ITEMS}
        for n, _, _, _, _, _, items, _ in STRUCTURES:
            for k, item in items.items():
                x, y, r, z, wet = self.solids[n][k]
                self.items[item] = (x, y, z + 0.8)
        for n, _, _, candy, _ in HUTS:
            self.items[candy] = (*self.spots[n][:2], self.levels[n] + 0.8)
        for n, _, _, candy, *_ in LIFTS + SHUTTLES:
            x, y, _, z, _ = self.solids[n][-1]
            self.items[candy] = (x, y, z + 0.8)
        for item, name in LAKE_ITEMS.items():
            lake = next(k for k in self.lakes if k[0] == name)
            x, y, _ = max(lake[3], key=lambda c: c[2])
            self.items[item] = (x, y, self.levels[name] + LAKE_WATER + 0.3)
        for i, items in CAVE_ITEMS.items():
            for item, side, deep in items:
                self.items[item] = (FALLS[i] + side, self.fall_y[i] + deep, FOOT[i - 1] + 0.8)
        for item, zone in BRIDGE_ITEMS.items():
            deck = next(b[2] for b in self.bridges if b[0] == zone and b[1])
            x, y, z = deck[len(deck) // 2]
            self.items[item] = (x, y, z - BRIDGE_ARCH - 0.08)
        for item, k in SPIRE_ITEMS.items():
            x, y, zone, r, _ = self.spires[k]
            d = (np.array((x, y)) - CENTER) / np.hypot(x - CENTER[0], y - CENTER[1])
            p = np.array((x, y)) + d * (r + 2.0)
            self.items[item] = (*p, float(self.height([p], zone)[0]) + 0.8)

    ## ---- 비탈에 튀어나온 평평한 단: 위쪽에서는 걸어 올라서고 아래쪽에서는 낮은 턱이다
    def blocked(self, pts, zone, gap):
        """길·물·물체에서 gap m 안인 점"""
        pts = np.asarray(pts, float)
        bad = self.river_edge(pts, zone)[0] > -gap - 2.0
        for main, line in self.trails:
            bad |= line_dist(pts, line)[0] < (MAIN_HALF if main else SIDE_HALF) + gap
        for _, x, y, z, rad in self.flats:
            if z == zone:
                bad |= np.hypot(pts[:, 0] - x, pts[:, 1] - y) < rad + gap
        for x, y, _, r, _ in self.spires:
            bad |= np.hypot(pts[:, 0] - x, pts[:, 1] - y) < r + gap
        for x, y, _ in self.items.values():
            bad |= np.hypot(pts[:, 0] - x, pts[:, 1] - y) < 3.0 + gap
        return bad

    def _make_terraces(self):
        rng = np.random.default_rng(5)
        self.terraces = []  ## 구역, 둘레, 윗면 높이
        for zone, count in TERRACE_COUNT.items():
            p = rng.uniform(-MAP_HALF, MAP_HALF, (6000, 2))
            _, rim, wall = self._natural(p, zone)
            on = inside(p, self.plain[zone]) & (rim > 30) & (wall > (24 if zone < SUMMIT else 0))
            p = p[on]
            r = rng.uniform(10, 19, len(p))
            ok = ~self.blocked(p, zone, 14.0)
            done = []
            for q, size in zip(p[ok], r[ok]):
                if len(done) == count:
                    break
                if any(math.hypot(*(q - o)) < size + s + 16 for o, s in done):
                    continue
                ring = blob(*q, size, len(self.terraces), 16, 0.16)
                if self.blocked(ring, zone, 2.0).any():
                    continue
                z = self.height(ring, zone)
                top = float(z.max()) - 0.15
                if 1.0 < top - z.min() < rise(GATE[zone]):
                    self.terraces.append((zone, ring, top))
                    done.append((q, size))

    ## ---- 검사
    def needs(self):
        """사탕 → 필요한 에너지. 물에서 물까지 쓰는 점프의 합 가운데 가장 큰 것 (구역에 들어가는 에너지 포함)"""
        out = {"Candy01": 1, "Candy02": 1}
        for _, zone, _, _, costs, water, items, _ in STRUCTURES:
            for k, item in items.items():
                leg = best = 0
                for j in range(k + 1):
                    leg += costs[j]
                    best = max(best, leg)
                    if j in water:
                        leg = 0
                out[item] = max(best, GATE[zone])
        for _, zone, _, candy, door in HUTS:
            out[candy] = max(GATE[zone], next(p[3] for p in PLATES if p[5] == door))
        for n, zone, _, candy, energy, up, _ in LIFTS:
            out[candy] = max(GATE[zone], next(p[3] for p in PLATES if p[5] == n), math.ceil((rise(energy) - 0.5 - up) / STEP))
        for _, zone, _, candy, low, high, *_ in SHUTTLES:
            out[candy] = max(GATE[zone], low, high)
        return {n: v for n, v in out.items() if n.startswith("Candy")}

    def check(self):
        """길·물·물체가 서로 겹치지 않는지, 구역을 건너뛸 수 없는지, 사탕을 다 먹을 수 있는지. 문제 목록을 준다"""
        bad = []
        ## 물건 수
        for kind, count in (("Candy", 15), ("Pearl", 30), ("Star", 12)):
            have = sorted(n for n in self.items if n.startswith(kind))
            if have != ["%s%02d" % (kind, k + 1) for k in range(count)]:
                bad.append("%s 개수가 다름: %s" % (kind, have))
        ## 순서대로 다 먹을 수 있는지: 지금 에너지로 되는 것을 먹으면 에너지가 1 는다
        energy, left = 1, dict(self.needs())
        while any(v <= energy for v in left.values()):
            left.pop(next(n for n, v in left.items() if v <= energy))
            energy += 1
        if left:
            bad.append("에너지 %d에서 막히는 사탕 %s" % (energy, left))
        for n, zone, _, candy, energy, *_ in LIFTS:
            if energy <= (8 if zone == FOREST else 15):  ## 그 사탕을 먹기 전의 최대 에너지
                bad.append("%s 기둥이 땅에서 바로 닿음" % n)
        for n, _, _, _, open_time, door in PLATES:  ## 시간제 문: 걸어서도 닿는다
            if open_time:
                a, b = self.spots[n], self.spots[next(h[0] for h in HUTS if h[4] == door)]
                if math.hypot(a[0] - b[0], a[1] - b[1]) + 6 > 0.85 * WALK * open_time:
                    bad.append("%s 문까지 너무 멂 %.0fm" % (n, math.hypot(a[0] - b[0], a[1] - b[1])))
        ## 고원끼리의 간격, 턱 앞뒤 높이
        for i in range(3):
            if not inside(self.plain[i + 1], self.plain[i]).all():
                bad.append("%s 고원이 아래 고원 밖으로 나감" % NAMES[i + 1])
            d = edge_dist(self.plain[i + 1], self.plain[i])
            if d.min() < (14 if i == BEACH else 45):
                bad.append("%s 폭이 %.0fm까지 좁아짐 %s" % (NAMES[i], d.min(), self.plain[i + 1][d.argmin()].round()))
            ring = self.plain[i + 1]
            dry = (self.river_edge(ring, i)[0] < -2) & (self.river_edge(ring, i + 1)[0] < -2)
            foot, rim = self.height(ring, i)[dry], self.height(ring, i + 1)[dry]
            step = rim - foot
            if step.min() < GATE[i + 1] * STEP - 0.4 or step.max() > GATE[i + 1] * STEP - 0.15:
                bad.append("%s 턱 높이 %.2f~%.2f %s" % (NAMES[i + 1], step.min(), step.max(), ring[dry][step.argmax()].round()))
        ## 멀리뛰기: 물체 위에서 에너지가 하나 모자란 채 달려 뛰어도 다음 구역에 못 닿는다
        tops = [(n, *s[:4]) for n, group in self.solids.items() for s in group]
        tops += [("다리", *b[2][8, :2], 8.0, b[2][8, 2]) for b in self.bridges]
        tops += [("단", *ring.mean(0), 19.0, z) for _, ring, z in self.terraces]
        for n, x, y, r, z in tops:
            for i in (1, 2, 3):
                p = [(x, y)]
                if not inside(p, self.plain[i])[0]:
                    t = air_time(GATE[i] - 1, RIM[i] - z - 0.1)
                    gap = edge_dist(p, self.plain[i])[0] - r
                    speed = WALK if i == FOREST else RUN  ## 해변에서는 아직 달리지 못한다
                    if t > 0 and gap < speed * t + 2.0:
                        bad.append("%s 위에서 %s로 건너뜀 (거리 %.0f, %.0fm 날아감)" % (n, NAMES[i], gap, speed * t))
        ## 겹침
        spots = [(n, x, y, zone, rad - 1.5) for n, (x, y, zone, rad) in self.spots.items()]
        spots += [(lake[0], x, y, lake[1], r + 2.5) for lake in self.lakes for x, y, r in lake_spots(lake)]
        spots += [(n, x, y, zone, r * 1.11 + 1.0) for n, x, y, r, zone in self.pools]
        spots += [("Spire%d" % k, x, y, zone, r + 1.0) for k, (x, y, zone, r, _) in enumerate(self.spires)]
        seen = set()
        for k, (n, x, y, zone, r) in enumerate(spots):
            p = np.array([(x, y)])
            for m, x2, y2, _, r2 in spots[:k]:
                d = math.hypot(x - x2, y - y2) - r - r2
                if n != m and d < 0 and (n, m) not in seen and n != "Pool" + m:
                    seen.add((n, m))
                    bad.append("%s - %s 겹침 %.1f" % (n, m, d))
            for j, (main, line) in enumerate(self.trails):
                d = line_dist(p, line)[0][0] - r - (MAIN_HALF if main else SIDE_HALF)
                if d < (0.0 if main else -3.0) and (n, j) not in seen:
                    seen.add((n, j))
                    bad.append("%s - 길 %d 거리 %.1f" % (n, j, d))
            if not inside(p, self.plain[0])[0]:
                continue
            i = max(j for j in range(4) if inside(p, self.plain[j])[0])
            edge = min(edge_dist(p, self.plain[j])[0] for j in range(4)) - r
            if i != zone or edge < (0.0 if zone == BEACH else 4.0):
                bad.append("%s 경계 여유 %.1f" % (n, edge))
            d = -self.river_edge(p, zone)[0][0] - r
            if d < 3.0:
                bad.append("%s - 강 거리 %.1f" % (n, d))
        for j, (main, line) in enumerate(self.trails):
            half = MAIN_HALF if main else SIDE_HALF
            for zone in range(4):
                here = np.flatnonzero(inside(line, self.plain[zone]) & (~inside(line, self.plain[zone + 1]) if zone < SUMMIT else True))
                if not len(here):
                    continue
                edge = self.river_edge(line[here], zone)[0]
                far = np.min([np.hypot(*(line[here] - b[2][8, :2]).T) for b in self.bridges] or [np.full(len(here), 99.0)], axis=0)
                if (edge[far > 24] > -half - 1).any():
                    k = here[far > 24][edge[far > 24].argmax()]
                    bad.append("길 %d이 다리 아닌 곳에서 물에 닿음 %s" % (j, line[k].round()))
        for zone, main, deck, _ in self.bridges:
            if np.hypot(*(deck[-1] - deck[0])[:2]) > 26:
                bad.append("%s 다리가 너무 김 %.0f" % (NAMES[zone], np.hypot(*(deck[-1] - deck[0])[:2])))
        if sorted(b[0] for b in self.bridges if b[1]) != [0, 1, 2, 3]:
            bad.append("메인 길 다리 %s" % [b[:2] for b in self.bridges])
        ## 강이 접히지 않는지, 고원 안에 있는지
        for zone, river in self.rivers.items():
            way = np.unwrap(np.arctan2(river["way"][:, 1], river["way"][:, 0]))
            bend = np.gradient(way, river["s"])
            fold = np.maximum(bend * (river["left"] + WATER_MARGIN), -bend * (river["right"] + WATER_MARGIN))
            if fold.max() > 0.9:
                bad.append("%s 강이 접힘 %.2f %s" % (NAMES[zone], fold.max(), river["line"][fold.argmax()].round()))
            for half, sign in (("left", 1), ("right", -1)):
                q = (river["line"] + river["side"] * (river[half] * sign)[:, None])[20:-16]
                gap = min(edge_dist(q, self.plain[j]).min() for j in range(zone, min(zone + 2, 4)))
                if gap < 3.0:
                    bad.append("%s 강이 경계에 붙음 %.1f" % (NAMES[zone], gap))
        return bad


def start_point(island):
    """시작 장소: 만 안쪽 바닷가의 얕은 물"""
    y = np.arange(CENTER[1], -MAP_HALF, -0.1)
    line = np.stack([np.full(len(y), START_X), y], 1)
    z = island.height(line[y < island.fall_y[FOREST]], BEACH)
    k = int(np.argmax(z < SEA_LEVEL - 0.4))
    return START_X, float(y[y < island.fall_y[FOREST]][k]), float(z[k])


if __name__ == "__main__":
    made = Island()
    print("\n".join(made.check()) or "문제 없음")
    print("필요 에너지", made.needs(), "/ 단", len(made.terraces), "/ 다리", len(made.bridges), "/ 시작", start_point(made))
    print("해변 폭 중간 %.0f 최소 %.0f 최대 %.0f" % (lambda d: (np.median(d), d.min(), d.max()))(edge_dist(made.plain[1], made.plain[0])))
