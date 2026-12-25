"""섬 설계 (기획서 섬 구성 > 배치): 고원·강·길·물체 자리와 높이 계산. numpy만 쓴다.
build_island.py(Blender 모델)와 build_level.py(레벨 씬·지도 텍스처)가 함께 읽는다.

고원(단) 10개가 층층이 쌓인다: 해변 1단, 숲·절벽·정상 3단씩. 고원의 바깥 가장자리 높이(RIM)와 안쪽 끝 높이(FOOT)가 일정해서, 다음 단으로 오르는 턱은 어디서나 그 구역의 GATE칸이다.
좌표: (x 동쪽, y 북쪽, z 위). Godot에서는 (x, z, -y). 물체 자리는 at(단, (각도, 0 바깥 경계 ~ 1 안쪽 경계))로 적는다.
"""
import math

import numpy as np

SEA_FLOOR, SEA_LEVEL = -5.0, -0.5
MAP_HALF = 640.0
STEP = 3.0  ## 에너지 1칸으로 뛰는 높이
FLOAT_DEPTH = 0.7  ## 물에 떴을 때 발이 수면에서 내려가 있는 깊이 (player_tuning.tres)

## 단 번호. 구역의 첫 단이 구역 이름이고 그 바깥 턱이 구역 경계다
BEACH, FOREST, FOREST2, FOREST3, CLIFF, CLIFF2, CLIFF3, SUMMIT, SUMMIT2, PEAK = range(10)
TIERS = 10
NAMES = ["Ground", "Forest", "Forest2", "Forest3", "Cliff", "Cliff2", "Cliff3", "Summit", "Summit2", "Peak"]
ZONE = [0, 1, 1, 1, 2, 2, 2, 3, 3, 3]
GATES = (FOREST, CLIFF, SUMMIT)  ## 바깥 턱이 구역 경계인 단
GATE = [(0, 3, 6, 10)[z] for z in ZONE]  ## 그 단에 오르는 데 필요한 에너지
SLOPE = [2.0, 11.0, 13.0, 10.0, 12.0, 13.0, 9.0, 9.0, 4.0, 25.0]  ## 단 안에서 비탈로 오르는 높이
HILL = [0.0, 2.5, 2.5, 2.5, 2.0, 2.0, 2.0, 1.5, 1.0, 1.0]


def rise(energy):
    """에너지 energy칸으로 오르는 턱 높이"""
    return energy * STEP - 0.3


RIM, FOOT = [0.0], [SLOPE[0]]
for _i in range(1, TIERS):
    RIM.append(FOOT[-1] + rise(GATE[_i]))
    FOOT.append(RIM[-1] + SLOPE[_i])

## 해안선 (각도: 반지름). 움푹한 곳이 만이다. 숲은 해안에서 해변 폭만큼 안쪽, 그 위의 단은 숲을 CENTER 쪽으로 줄인 모양. 값은 SHORE_SCALE을 곱해 쓴다
SHORE = {0: 622, 15: 608, 28: 660, 45: 638, 58: 592, 75: 630, 90: 668, 105: 660, 120: 612, 135: 660, 150: 645, 164: 570, 180: 648, 195: 657, 210: 675, 225: 660, 240: 622, 250: 605, 258: 560, 264: 508, 270: 488, 277: 500, 284: 565, 292: 642, 302: 705, 315: 638, 330: 567, 345: 615}
SHORE_SCALE = 0.86
CENTER = np.array((20.0, 90.0))
SHRINK = {FOREST2: 0.868, FOREST3: 0.762, CLIFF: 0.658, CLIFF2: 0.535, CLIFF3: 0.435, SUMMIT: 0.338, SUMMIT2: 0.218, PEAK: 0.12}
BEACH_WIDTH, COVE_WIDTH = 36.0, 62.0  ## 보통 폭, 시작하는 만(남쪽)과 돌집(북쪽)의 폭
START_X = 5.0

## 네 방향 (기획서 섬 구성 > 네 방향)
EAST, NORTH, WEST, SOUTH = range(4)

## ---- 강 (기획서 섬 구성 > 배치 > 강): 단마다 수면 한 장. 폭포는 모두 남쪽을 본다. 폭포를 좌우로 번갈아 두어 강이 길고 완만하다
FALLS = {FOREST: -70.0, FOREST2: 65.0, FOREST3: -75.0, CLIFF: 70.0, CLIFF2: -70.0, CLIFF3: 75.0, SUMMIT: -55.0, SUMMIT2: 60.0, PEAK: 10.0}  ## 이 단의 벽을 떨어지는 폭포의 x
RIVER_HALF = 6.0
CAVE_HALF, CAVE_DEPTH = 6.0, 15.0  ## 구역 경계의 폭포 뒤 동굴
CAVE_HEIGHT = {FOREST: 5.0, CLIFF: 6.0, SUMMIT: 6.0}
LIP = [17.0 if i in GATES else 8.0 for i in range(TIERS)]  ## 폭포 앞의 얕고 평평한 구간. 구역 경계에서는 동굴 지붕 위다
LIP_DEPTH, RIVER_DEPTH, LAKE_DEPTH = 0.5, 1.8, 2.5
WATER_DROP = 0.3  ## 물가 땅에서 수면까지
WATER_MARGIN = 1.5  ## 수면을 물가 밖 땅속으로 넓히는 정도
BEHIND = 3.0  ## 폭포 아래 물이 벽 안으로 들어간 정도
FALL_POOL, FALL_POOL_HALF = 18.0, 9.0  ## 폭포 아래 못의 길이와 반폭
BEACH_RIVER = [(-70, 0), (-70, 0.4), (-66, 0.7), (-62, 1)]  ## (x, 폭포에서 바다까지의 비율)
SPRING_LENGTH, SPRING_CAP = 34.0, 9.0  ## 꼭대기 샘에서 첫 폭포까지, 샘의 둥근 앞부분 길이

## ---- 호수: 이름, 구역, 가운데 (각도, 비율), 줄기 [(dx, dy, 반지름), ...]. 원을 차례로 이은 모양이 물가다
_LAKES = [
    ("LakeBeach", BEACH, (58, 0.5), [(5, -9, 4), (0, 0, 5.5), (-6, 8, 4)]),
    ("LakeBig", FOREST, (201, 0.5), [(-10, 32, 11), (-3, 12, 14), (1, -8, 15), (12, -28, 12)]),
    ("LakeEast", FOREST2, (6, 0.5), [(-3, -20, 8), (2, 0, 10.5), (-2, 20, 7)]),
    ("LakeNorth", FOREST3, (80, 0.5), [(-22, 2, 7), (0, 0, 10.5), (20, -2, 7)]),
    ("LakeCliffEast", CLIFF2, (346, 0.5), [(-3, -14, 8), (1, 0, 10), (2, 13, 8)]),
    ("LakeCliffNorth", CLIFF, (112, 0.5), [(-17, -7, 9), (0, 0, 12), (17, 5, 9)]),
]
LAKE_WATER = -0.3
POOL_DEPTH, POOL_WATER, POOL_RADIUS = 0.45, -0.1, 8.0

## ---- 점프 지형 (기획서 섬 구성 > 배치 > 점프 지형): 이름, 구역, 자리, 종류, 단마다 필요한 에너지, 물이 있는 단, 단 위의 물건, 놓는 방향(도)
## 종류: stones(바다 바위), stump, pillar, floating = 이어진 기둥. moss, tower = 층층이 쌓은 바위
STRUCTURES = [
    ("SeaStonesEast", BEACH, (333, -0.9), "stones", [1, 2], (), {1: "Candy03"}, 300),
    ("ShoreRocks", BEACH, (18, 0.5), "tower", [1, 1, 2], (), {2: "Star01"}, 0),
    ("SeaStonesWest", BEACH, (200, -0.9), "stones", [1, 1, 1], (), {2: "Pearl01"}, 170),
    ("StumpStairs", FOREST2, (300, 0.5), "stump", [1, 1, 1], (), {2: "Candy05"}, 40),
    ("MossRock", FOREST2, (40, 0.5), "moss", [2, 2, 1], (), {2: "Pearl06"}, 0),
    ("BigStumps", FOREST3, (112, 0.5), "stump", [2, 2, 2, 2], (), {1: "Pearl07", 3: "Star04"}, 120),
    ("MossHill", FOREST, (152, 0.5), "moss", [2, 1, 1], (), {2: "Pearl08"}, 0),
    ("RockPillars", CLIFF, (300, 0.5), "pillar", [2, 2, 3], (), {1: "Pearl15", 2: "Candy09"}, 30),
    ("LayerTower", CLIFF, (190, 0.5), "tower", [4, 4, 3], (), {2: "Candy12"}, 0),
    ("PoolPillars", CLIFF, (152, 0.5), "pillar", [3, 3, 3, 3], (1,), {1: "Pearl16", 3: "Star07"}, 100),
    ("RockTower", CLIFF2, (22, 0.5), "tower", [3, 3, 3], (), {2: "Pearl17"}, 0),
    ("HighTower", SUMMIT2, (118, 0.5), "pillar", [5, 5, 6, 6], (1,), {1: "Pearl24", 3: "Pearl25"}, 10),
    ("FloatingRocks", SUMMIT2, (20, 0.5), "floating", [3, 3, 3, 4], (), {3: "Candy14"}, 60),
    ("SkyTower", SUMMIT, (306, 0.5), "tower", [6, 5, 5], (), {2: "Star10"}, 0),
    ## 외딴 바위 (숨은 수집요소)
    ("StarRock", BEACH, (148, -2.6), "stones", [1], (), {0: "Star02"}, 0),
]
CHAIN_RADIUS = {"stones": 2.6, "stump": 2.4, "pillar": 2.6, "floating": 2.8}
CHAIN_GAP = {1: 0.5}  ## 다음 기둥까지의 틈. 1칸은 떠 있는 시간이 짧아 좁게, 나머지는 1.3m
LAYER_WIDTH, LAYER_TOP = 3.4, 2.4

## ---- 퍼즐 (기획서 퍼즐: 에너지 발판). 발판: 이름, 구역, 자리, 필요 에너지, 열리는 시간(0이면 계속), 연결된 물체
PLATES = [
    ("PlateBeach", BEACH, (85.5, 0.5), 3, 0, "DoorBeach"),
    ("PlateForestTimed", FOREST3, (22, 0.5), 5, 14, "DoorForest"),
    ("PlateForest", FOREST, (118, 0.5), 5, 0, "LiftForest"),
    ("PlateCliffTimed", CLIFF3, (18, 0.5), 8, 18, "DoorCliffTimed"),
    ("PlateCliff", CLIFF3, (100, 0.5), 10, 0, "DoorCliff"),
    ("PlateSummit", SUMMIT2, (84, 0.5), 12, 0, "LiftSummit"),
]
## 돌집: 이름, 단, 자리, 안의 사탕, 문. 문은 북쪽
HUTS = [("HutBeach", BEACH, (90, 0.5), "Candy04", "DoorBeach"), ("HutForest", FOREST3, (14, 0.5), "Candy06", "DoorForest"),
        ("HutCliffTimed", CLIFF3, (4, 0.5), "Candy10", "DoorCliffTimed"), ("HutCliff", CLIFF3, (86, 0.5), "Candy11", "DoorCliff")]
HUT_HEIGHT = 3.9
## 솟는 발판: 이름, 구역, 기둥 자리, 사탕, 기둥에 필요한 에너지, 솟는 높이, 모양
LIFTS = [("LiftForest", FOREST, (111, 0.5), "Candy07", 9, 8.4, "stump"), ("LiftSummit", SUMMIT2, (54, 0.5), "Candy15", 16, 15.0, "rock")]
## 왕복 발판: 이름, 단, 자리, 사탕, 물이 있는 바위의 에너지, 발판에서 기둥까지의 에너지, 방향(도), 한 번 오가는 시간
SHUTTLES = [("ShuttleForest", FOREST, (166, 0.5), "Candy08", 4, 8, 74, 10.0), ("ShuttleSummit", SUMMIT2, (166, 0.5), "Candy13", 5, 11, 76, 13.0)]
SHUTTLE_SPAN = 18.0  ## 발판이 오가는 거리
SHUTTLE_SIZE = 3.0
PILLAR_HALF = 1.5

## 동굴: 이름, 구역, 자리, 입구가 향하는 쪽
_CAVES = [("BeachA", BEACH, (238, 0.5), (1, 0)), ("BeachB", BEACH, (118, 0.5), (1, 0)), ("ForestA", FOREST2, (318, 0.5), (1, 0)), ("ForestB", FOREST3, (186, 0.5), (-1, 0)),
          ("CliffA", CLIFF, (214, 0.5), (0, -1)), ("CliffB", CLIFF3, (56, 0.5), (0, 1))]
## 못 오르는 봉우리: 단, 자리, 반지름, 높이
SPIRES = [
    (FOREST, (240, 0.5), 9, 46), (FOREST2, (62, 0.55), 8, 42), (FOREST3, (134, 0.5), 9, 48), (FOREST, (306, 0.55), 8, 40), (CLIFF, (78, 0.5), 7, 38),
    (CLIFF2, (318, 0.5), 6, 36), (CLIFF, (232, 0.5), 6, 34), (SUMMIT2, (351, 0.5), 5, 30),
    (BEACH, (30, -2.6), 12, 34), (BEACH, (70, -2.4), 10, 28), (BEACH, (160, -3.2), 12, 36), (BEACH, (225, -2.4), 11, 32), (BEACH, (318, -2.4), 13, 38),
]
RESEARCHER = (FOREST, (322, 0.8))
## 땅에 놓는 물건: 이름, 단, 자리
GROUND_ITEMS = [
    ("Candy01", BEACH, (276, 0.45)),
    ("Pearl02", BEACH, (106, 0.5)), ("Pearl03", BEACH, (44, 0.5)), ("Pearl04", BEACH, (222, 0.5)), ("Pearl05", BEACH, (350, 0.5)),
    ("Pearl09", FOREST2, (74, 0.5)), ("Pearl10", FOREST3, (148, 0.5)), ("Pearl11", FOREST, (292, 0.5)),
    ("Pearl18", CLIFF2, (300, 0.5)), ("Pearl19", CLIFF3, (36, 0.5)), ("Pearl20", CLIFF2, (214, 0.5)),
    ("Pearl26", SUMMIT, (232, 0.5)), ("Pearl27", SUMMIT2, (200, 0.4)), ("Pearl28", SUMMIT2, (100, 0.2)), ("Pearl29", PEAK, (40, 0.95)),
]
## 홀로 있는 웅덩이: 메인 길이 턱을 넘는 곳 옆(다시 채우기)과 서쪽 습지
WATER_SPOTS = [
    ("GateForest2", FOREST, (97, 0.5)), ("GateForest3", FOREST2, (212, 0.5)), ("GateCliff", FOREST3, (337, 0.5)), ("GateCliff2", CLIFF, (68, 0.5)),
    ("GateCliff3", CLIFF2, (190, 0.5)), ("GateSummit", CLIFF3, (336, 0.5)), ("GateSummit2", SUMMIT, (223, 0.45)), ("GatePeak", SUMMIT2, (338, 0.5)),
    ("Swamp1", FOREST, (212, 0.35)), ("Swamp2", FOREST, (216, 0.65)), ("Swamp3", FOREST, (220, 0.35)), ("Swamp4", FOREST3, (196, 0.5)), ("Swamp5", CLIFF, (172, 0.4)),
    ("Swamp6", CLIFF, (177, 0.7)), ("Swamp7", CLIFF3, (150, 0.5)), ("Swamp8", CLIFF3, (162, 0.5)),
]
## 호수 가운데 수면: 물건 → 호수
LAKE_ITEMS = {"Pearl12": "LakeBig", "Pearl13": "LakeNorth", "Pearl21": "LakeCliffEast", "Pearl22": "LakeCliffNorth"}
## 폭포 뒤 동굴: 폭포가 떨어지는 단 → [(물건, 가운데에서 옆으로, 벽에서 안으로)]
CAVE_ITEMS = {FOREST: [("Candy02", 0, 11)], CLIFF: [("Star05", 0, 11.5), ("Pearl14", 3.5, 9)], SUMMIT: [("Star08", 0, 11.5), ("Pearl23", -3.5, 9)]}
BRIDGE_ITEMS = {"Star03": BEACH, "Star09": CLIFF3, "Star11": SUMMIT2}  ## 메인 길 다리 밑
SPIRE_ITEMS = {"Star06": 1, "Star12": 7, "Pearl30": 7}  ## 봉우리 뒤(바깥쪽): SPIRES 번호. 같은 봉우리면 양옆으로 벌린다

## ---- 길: 메인 길인지, 점 (구역, 각도, 비율). 메인 폭 10m, 샛길 5m
MAIN_HALF, SIDE_HALF = 5.0, 2.5
def _ring(tier, start, end, t=0.5):
    """한 단을 따라 도는 길의 점 (반시계). 안팎으로 조금 굽이친다"""
    n = max(2, round((end - start) / (12 if tier < SUMMIT else 20)))
    return [(tier, start + (end - start) * k / n, t + 0.07 * (-1) ** k) for k in range(n + 1)]


TRAILS = [
    (True, [(0, a, 0.5) for a in (271, 280, 292, 304, 314)] + [(0, 318, 0.6), (1, 319, 0.12), (1, 322, 0.35), (1, 328, 0.45)]),  ## 만 → 숲
    (True, [(0, a, 0.5) for a in (270, 262, 252, 246)]),
    ## 숲 한 바퀴: 단마다 약 120도씩 돌며 오른다
    (True, _ring(1, 328, 446) + [(1, 450, 0.8), (2, 451, 0.15)] + _ring(2, 455, 560) + [(2, 564, 0.8), (3, 565, 0.15)] + _ring(3, 569, 596) +
           [(3, 604, 0.72), (3, 612, 0.76), (3, 620, 0.62), (3, 628, 0.2), (3, 638, 0.17), (3, 648, 0.32)] + _ring(3, 660, 686) + [(3, 690, 0.82), (4, 691, 0.15), (4, 696, 0.45)]),
    ## 절벽 한 바퀴
    (True, _ring(4, 336, 414) + [(4, 420, 0.82), (5, 421, 0.15)] + _ring(5, 427, 535) + [(5, 540, 0.82), (6, 541, 0.15)] + _ring(6, 548, 586) +
           [(6, 598, 0.28), (6, 608, 0.2), (6, 617, 0.22), (6, 628, 0.74), (6, 640, 0.83), (6, 654, 0.72), (6, 672, 0.5), (6, 682, 0.5), (6, 687, 0.82), (7, 689, 0.15), (7, 700, 0.4)]),
    ## 정상
    (True, _ring(7, 340, 566, 0.45) + [(7, 572, 0.8), (8, 575, 0.2), (8, 590, 0.3), (8, 606, 0.24), (8, 622, 0.24), (8, 636, 0.5), (8, 652, 0.74), (8, 672, 0.6), (8, 684, 0.8), (9, 686, 0.15), (9, 720, 0.35), (9, 780, 0.6), (9, 810, 0.8)]),
]
ARCHES = [(FOREST, 340), (FOREST, 24), (CLIFF, 356), (CLIFF, 34)]  ## 동쪽 메인 길 위의 바위 아치: (단, 각도)
BRIDGE_HALF, SIDE_BRIDGE_HALF, BRIDGE_ARCH = 3.5, 2.0, 1.5
TERRACE_COUNT = [0, 10, 9, 8, 7, 6, 5, 3, 0, 0]
TREE_COUNT = [0, 190, 160, 140, 60, 45, 30, 0, 0, 0]
BOULDER_COUNT = [50, 24, 20, 18, 40, 34, 28, 22, 10, 0]
HILL_COUNT = [0, 9, 9, 8, 6, 6, 5, 4, 2, 0]
SHELF_COUNT = [0, 60, 40, 36, 30, 24, 20, 16, 10, 6]  ## 이 단의 턱 앞에 붙이는 바위
BLEND = 18.0
WALK, RUN, GRAVITY = 6.0, 15.0, 35.0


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


def theme(pts):
    """네 방향 가운데 어디인지. 경계 약 40m에서는 얼룩으로 섞인다"""
    d = np.asarray(pts, float) - CENTER
    r = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1.0)
    shift = 20.0 * np.clip(2.0 * noise(d[:, 0] / 11, d[:, 1] / 11, 90), -1, 1)
    return np.floor((np.degrees(np.arctan2(d[:, 1], d[:, 0]) + shift / r) + 45.0) / 90.0).astype(int) % 4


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
        r[t < 1] = SHORE_SCALE * (SHORE[k] + (SHORE[nxt % 360] - SHORE[k]) * smooth(t[t < 1]))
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
    ## 숲 안쪽 단은 해안의 굴곡을 조금 편 모양에서 줄인다
    soft = r.copy()
    for _ in range(700):
        soft = (np.roll(soft, 1) + soft + np.roll(soft, -1)) / 3
    base = ring(soft - BEACH_WIDTH)
    for i, k in SHRINK.items():
        out.append(CENTER + (base - CENTER) * k * (1 + (0.05 * noise(x * 1.7, y * 1.7, 30) + 0.014 * wiggle(5 + i, 600 * k))[:, None]))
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
            self.outline[i], self.fall_y[i] = _flatten(self.plain[i], x, 22.0 if i < SUMMIT2 else 14.0, i in GATES)
            self.plain[i], _ = _flatten(self.plain[i], x, 22.0 if i < SUMMIT2 else 14.0)
        self.outline = [resample(p, 3.0, True) for p in self.outline]
        self.plain = [resample(p, 3.0, True) for p in self.plain]
        self.flats, self.levels = [], {}
        self._make_rivers()
        self._make_places()
        self._make_flats()
        self._make_trails()
        self._make_solids()
        self._make_items()
        self._make_hills()
        self._make_terraces()

    ## ---- 자리
    def at(self, zone, where):
        """(각도, 비율) → (x, y). CENTER에서 본 각도, 비율은 바깥 경계 0 ~ 안쪽 경계 1. 꼭대기 단은 1이 CENTER"""
        angle, t = where
        d = np.array((math.cos(math.radians(angle)), math.sin(math.radians(angle))))

        def reach(poly):
            a, b = poly - CENTER, np.roll(poly, -1, axis=0) - CENTER
            ca, cb = a[:, 0] * d[1] - a[:, 1] * d[0], b[:, 0] * d[1] - b[:, 1] * d[0]
            k = np.flatnonzero(ca * cb <= 0)
            s = (a[k] + (b[k] - a[k]) * (ca[k] / (ca[k] - cb[k] + 1e-12))[:, None]) @ d
            return float(s.max())
        far, near = reach(self.plain[zone]), reach(self.plain[zone + 1]) if zone < PEAK else 0.0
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
            self._pool(n, 17.0, heading + 180)  ## 바위 쪽 끝 너머
        for n, zone, where, _ in _CAVES:
            put(n, zone, where, 9.0)
        put("Researcher", *RESEARCHER, 5.0)
        for n, zone, where in GROUND_ITEMS:
            put(n, zone, where, 2.0)
        for n, zone, where in WATER_SPOTS:
            self.pools.append(("Pool" + n, *self.at(zone, where), POOL_RADIUS, zone))
        self.spires = [(*self.at(zone, where), zone, r, h) for zone, where, r, h in SPIRES]

    def _pool(self, name, rad, side=None):
        """물체 옆의 회복용 웅덩이. 정한 쪽이 없으면 고원을 따라 옆에 둔다"""
        x, y, zone, _ = self.spots[name]
        d = np.array((x, y)) - CENTER
        a = math.atan2(d[1], d[0]) - math.pi / 2 if side is None else math.radians(side)
        gap = rad + POOL_RADIUS * 1.11 + 3.0
        self.pools.append(("Pool" + name, x + math.cos(a) * gap, y + math.sin(a) * gap, POOL_RADIUS, zone))

    ## ---- 강: 구역마다 가운데 선, 좌우 반폭, 수면 높이, 깊이
    def _south(self, i, x):
        """i번 단 남쪽 벽의 x에서의 y"""
        ring = self.plain[i][self.plain[i][:, 1] < CENTER[1]]
        order = np.argsort(ring[:, 0])
        return float(np.interp(x, ring[order, 0], ring[order, 1]))

    def _river_points(self, i):
        end = self.fall_y.get(i)
        if i == PEAK:
            return [(FALLS[i] + dx, end + SPRING_LENGTH * f) for dx, f in ((6, 1), (5, 0.7), (1, 0.35), (0, 0.15), (0, 0))]
        top = self.fall_y[i + 1]
        if i == BEACH:
            shore, x = self.plain[0], BEACH_RIVER[-1][0]
            end = float(shore[(np.abs(shore[:, 0] - x) < 6) & (shore[:, 1] < 0), 1].mean())
            return [(BEACH_RIVER[0][0], top + BEHIND)] + [(x, top + (end - top) * f) for x, f in BEACH_RIVER[1:]]
        a, b = FALLS[i + 1], FALLS[i]
        out = [(a, top + BEHIND)]
        for k, f in enumerate((0, 0.2, 0.4, 0.6, 0.8, 1) if i < SUMMIT2 else (0, 1)):  ## 단의 가운데를 따라 옆으로 굽이쳐 흐른다
            x = a + (b - a) * f
            inner, outer = min(self._south(i + 1, x), top + 6.0), self._south(i, x)
            t = 0.5 + (-0.025 * (-1) ** k if 0 < f < 1 else 0.0) - (0.07 * f if i in GATES else 0.0)
            out.append((x, inner + (outer - inner) * t))
        return out + [(b, end)]

    def _river_line(self, i):
        """양 끝(폭포 아래와 폭포 앞)은 곧게 두고 나머지 모서리는 둥글게 돌린다"""
        p = np.array(self._river_points(i), float)
        if i in (BEACH, PEAK):
            line = resample(curve(p, 2.0), 2.0)
        else:
            size = np.hypot(*np.diff(p, axis=0).T)
            room = size * 0.3
            room[0], room[-1] = size[0] - 9.0, size[-1] - LIP[i]
            line = [p[0]]
            for k in range(1, len(p) - 1):
                cut = min(16.0, room[k - 1], room[k])
                if k in (1, len(p) - 2):  ## 직각으로 꺾는 곳은 옆 마디를 더 쓴다
                    cut = min(16.0, room[0 if k == 1 else -1], size[k if k == 1 else k - 1] * 0.7)
                q, r = p[k] + (p[k - 1] - p[k]) * cut / size[k - 1], p[k] + (p[k + 1] - p[k]) * cut / size[k]
                line += [q * (1 - t) ** 2 + p[k] * 2 * t * (1 - t) + r * t * t for t in np.linspace(0, 1, 12)]
            line = np.array(line + [p[-1]])
            keep = np.append(True, np.hypot(*np.diff(line, axis=0).T) > 0.3)
            line = resample(line[keep], 1.0)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            at = np.linspace(0, s[-1], int(s[-1] / 2.0) + 1)
            line = np.stack([np.interp(at, s, line[:, c]) for c in (0, 1)], 1)
        for _ in range(6):
            line[2:-2] = line[2:-2] * 0.5 + (line[1:-3] + line[3:-1]) * 0.25
        return line

    def _make_rivers(self):
        self.rivers = {}
        for zone in range(TIERS):
            line = self._river_line(zone)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            left, right = np.full(len(s), RIVER_HALF), np.full(len(s), RIVER_HALF)
            deep = np.full(len(s), RIVER_DEPTH)
            if zone == BEACH:
                level_s, level_z = [0.0, 14.0, s[-1]], [FOOT[BEACH] - WATER_DROP] * 2 + [SEA_LEVEL + 0.02]
                on = smooth((26.0 - s) / 14.0)
                left, right, deep = left + 6.0 * on, right + 8.0 * on, 0.7 + 1.0 * on
            else:  ## 폭포 아래 못(꼭대기는 샘)에서 시작해 고르게 내려간다
                on = smooth((FALL_POOL - s) / (FALL_POOL * 0.6))
                for half, seed in ((left, 1), (right, 2)):
                    half += (FALL_POOL_HALF * (1 + 0.12 * noise(s / 9, np.zeros(len(s)), seed + zone * 3)) - RIVER_HALF) * on
                deep += (LAKE_DEPTH - RIVER_DEPTH) * on
                if zone == PEAK:
                    k = int(np.argmax(s >= SPRING_CAP))
                    for half in (left, right):
                        half[:k] = np.sqrt(np.maximum(half[k] ** 2 * (1 - ((s[k] - s[:k]) / s[k]) ** 2), 0.04))
                start = RIM[zone] + 1.0 if zone == PEAK else FOOT[zone]
                level_s, level_z = [0.0, FALL_POOL * 0.6, s[-1] - LIP[zone], s[-1]], [start - WATER_DROP] * 2 + [RIM[zone] - WATER_DROP] * 2
                deep = np.where(s > s[-1] - LIP[zone], LIP_DEPTH, np.minimum(deep, LIP_DEPTH + 0.12 * (s[-1] - LIP[zone] - s).clip(0)))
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
        if zone == PEAK:  ## 샘은 반원으로 시작한다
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
        if i == PEAK:
            wall = np.maximum(62.0 - rim, 0.0)
        else:
            wall = np.where(inside(pts, self.plain[i + 1]), 0.0, edge_dist(pts, self.plain[i + 1]))
        t = rim / np.maximum(rim + wall, 1e-6)
        slope = RIM[i] + (FOOT[i] - RIM[i]) * (0.6 * t + 0.4 * smooth(t) if i else smooth(t / 0.75))
        if i == PEAK:  ## 샘과 강이 있는 남쪽은 낮게 남긴다
            slope = RIM[i] + (slope - RIM[i]) * (0.1 + 0.9 * smooth((pts[:, 1] - self.fall_y[i] - 26.0) / 62.0))
        middle = smooth((np.minimum(rim, wall if i < PEAK else rim) - 8.0) / 22.0)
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
        """i번 단의 윗면 높이"""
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
        z = natural + (total / weight - natural) * smooth(np.minimum(rim, wall) / (4.0 if i == BEACH else 14.0))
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
            ## 굽이 안쪽에서는 상류와 하류의 높이가 만난다. 물가에서 멀어질수록 가까운 강의 높이를 섞어 턱이 생기지 않게 한다
            soft = level.copy()
            for at in np.array_split(np.flatnonzero((edge < 0) & (edge > -36.0)), 1 + len(near) // 20000):
                d = np.hypot(*(pts[near[at], None, :] - river["line"][None]).transpose(2, 0, 1))
                weight = np.exp(-(d - d.min(1, keepdims=True)) / 2.5)
                soft[at] = (weight * river["z"]).sum(1) / weight.sum(1)
            bank = level + (soft - level) * smooth(-edge / 3.0) + WATER_DROP * rounded(-edge / 1.2)
            ## 강둑에서 벽까지 고르게 이어진다. 벽에 닿으면 0이라 경계의 높이는 바뀌지 않는다
            away = np.maximum(-edge - 3.6, 0.0)  ## 다리 끝까지는 강둑 높이로 평평하다
            mix = 1.0 - smooth(np.maximum(away / np.maximum(away + np.minimum(rim, wall)[near], 1e-6), away / 32.0))
            reach = 1.0 + 3.4 * deep
            z[near] = np.where(edge > 0, level - deep * rounded(edge / reach), z[near] + (bank - z[near]) * mix)
        if i == BEACH:
            z = np.where(rim > 0, z, np.minimum(z, 0.0) + SEA_FLOOR * np.clip(edge_dist(pts, self.plain[0]) / 20.0, 0, 1))
        return z

    def ground(self, pts):
        """물체를 뺀 땅에서 가장 높은 면"""
        pts = np.asarray(pts, float)
        z = self.height(pts, BEACH)
        for i in range(1, TIERS):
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
                    here = inside(line, self.plain[zone]) & (~inside(line, self.plain[zone + 1]) if zone < PEAK else True)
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
            if item == "Pearl30":
                d = np.array((-d[1], d[0]))
            p = np.array((x, y)) + d * (r + 2.0)
            self.items[item] = (*p, float(self.height([p], zone)[0]) + 0.8)

    ## ---- 언덕: 한쪽은 걸어 오르는 비탈, 반대쪽은 뛰어 오르는 벽 (기획서 섬 구성 > 배치 > 언덕)
    def hill_point(self, hill, u, v):
        """언덕 윗면의 점. u: 비탈 시작 0 ~ 벽 1, v: 옆 -1 ~ 1. (x, y, 높이, 땅 높이)"""
        zone, x, y, heading, length, half, high = hill
        d = np.array((math.cos(heading), math.sin(heading)))
        u, v = np.asarray(u, float), np.asarray(v, float)
        wide = half * (0.75 + 0.25 * smooth(u / 0.4)) * np.sqrt(1 - 0.75 * np.clip((u - 0.7) / 0.3, 0, 1) ** 2)
        p = np.array((x, y)) + ((u - 0.5) * length)[:, None] * d + (v * wide)[:, None] * np.array((-d[1], d[0]))
        ground = self.height(p, zone)
        rounding = {EAST: 0.0, NORTH: 0.3, WEST: 0.15, SOUTH: 0.2}[int(theme([(x, y)])[0])]
        up = high * np.clip(u / 0.78, 0, 1) * (1 - rounding * (np.abs(v) if rounding == 0.3 else v * v))
        return np.column_stack([p, ground + up - 0.1 * (u <= 0), ground])

    def _make_hills(self):
        rng = np.random.default_rng(9)
        self.hills = []  ## (단, x, y, 오르는 방향, 길이, 반폭, 높이)
        for zone, count in enumerate(HILL_COUNT):
            done = 0
            for _ in range(700 if count else 0):
                if done == count:
                    break
                angle = rng.uniform(0, 360)
                high = rng.uniform(*((9.5, 13.0), (12.0, 18.0), (14.0, 20.0))[ZONE[zone] - 1])
                if (angle - 135) % 360 < 90:  ## 서쪽 습지는 낮은 둔덕
                    high *= 0.7
                length, half = high / 0.78 / math.tan(math.radians(rng.uniform(23, 27))), rng.uniform(7.0, 10.0)
                x, y = self.at(zone, (angle, rng.uniform(0.4, 0.6)))
                if self.blocked([(x, y)], zone, 9.0)[0]:
                    continue
                hill = (zone, x, y, math.radians(angle + rng.choice((-90, 90)) + rng.uniform(-12, 12)), length, half, high)
                u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(-1, 1, 5))
                p = self.hill_point(hill, u.ravel(), v.ravel())
                if not inside(p[:, :2], self.plain[zone]).all() or self.blocked(p[:, :2], zone, 3.0).any():
                    continue
                walls = [edge_dist(p[:, :2], self.plain[j]).min() for j in (zone, zone + 1) if j < TIERS]
                if min(walls) < 5.0 or any(math.hypot(x - o[1], y - o[2]) < (length + o[4]) / 2 + 5 for o in self.hills if o[0] == zone):
                    continue
                top = self._jump_over(p[-1:, :2].mean(0), 0.0, float(p[:, 2].max()), 0, zone)
                if top is None:
                    self.hills.append(hill)
                    done += 1

    def _jump_over(self, at, r, z, used, zone):
        """at(반지름 r, 높이 z)에서 used칸을 쓴 뒤 남은 에너지로 뛰어 다음 구역 턱을 넘을 수 있으면 (단, 거리)"""
        i = next((g for g in GATES if g > zone), None)
        if i is None or used >= GATE[i]:
            return None
        t = air_time(GATE[i] - 1 - used, RIM[i] - z - 0.1)
        gap = edge_dist([at], self.plain[i])[0] - r
        speed = WALK if i == FOREST else RUN  ## 해변에서는 아직 달리지 못한다
        return (i, gap) if t > 0 and gap < speed * t + 2.0 else None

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
        for h in self.hills:
            if h[0] == zone:
                d = np.array((math.cos(h[3]), math.sin(h[3])))
                along, across = (pts - (h[1], h[2])) @ d, (pts - (h[1], h[2])) @ np.array((-d[1], d[0]))
                bad |= (np.abs(along) < h[4] / 2 + gap) & (np.abs(across) < h[5] + gap)
        return bad

    def _make_terraces(self):
        rng = np.random.default_rng(5)
        self.terraces = []  ## 구역, 둘레, 윗면 높이
        for zone, count in enumerate(TERRACE_COUNT):
            p = rng.uniform(-MAP_HALF, MAP_HALF, (6000, 2))
            _, rim, wall = self._natural(p, zone)
            on = inside(p, self.plain[zone]) & (rim > 14) & (wall > 14)
            p = p[on]
            r = rng.uniform(6, 11, len(p))
            ok = ~self.blocked(p, zone, 8.0)
            done = []
            for q, size in zip(p[ok], r[ok]):
                if len(done) == count:
                    break
                if any(math.hypot(*(q - o)) < size + s + 10 for o, s in done):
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
            if energy <= (8 if ZONE[zone] == 1 else 15):  ## 그 사탕을 먹기 전의 최대 에너지
                bad.append("%s 기둥이 땅에서 바로 닿음" % n)
        for n, _, _, _, open_time, door in PLATES:  ## 시간제 문: 걸어서도 닿는다
            if open_time:
                a, b = self.spots[n], self.spots[next(h[0] for h in HUTS if h[4] == door)]
                if math.hypot(a[0] - b[0], a[1] - b[1]) + 6 > 0.85 * WALK * open_time:
                    bad.append("%s 문까지 너무 멂 %.0fm" % (n, math.hypot(a[0] - b[0], a[1] - b[1])))
        ## 고원끼리의 간격, 턱 앞뒤 높이
        for i in range(TIERS - 1):
            if not inside(self.plain[i + 1], self.plain[i]).all():
                bad.append("%s 고원이 아래 고원 밖으로 나감" % NAMES[i + 1])
            d = edge_dist(self.plain[i + 1], self.plain[i])
            if d.min() < (14 if i == BEACH else 28):
                bad.append("%s 폭이 %.0fm까지 좁아짐 %s" % (NAMES[i], d.min(), self.plain[i + 1][d.argmin()].round()))
            ring = self.plain[i + 1]
            dry = (self.river_edge(ring, i)[0] < -2) & (self.river_edge(ring, i + 1)[0] < -2)
            foot, rim = self.height(ring, i)[dry], self.height(ring, i + 1)[dry]
            step = rim - foot
            if step.min() < GATE[i + 1] * STEP - 0.4 or step.max() > GATE[i + 1] * STEP - 0.2:
                bad.append("%s 턱 높이 %.2f~%.2f %s" % (NAMES[i + 1], step.min(), step.max(), ring[dry][step.argmax()].round()))
        ## 멀리뛰기: 물체 위에서 에너지가 하나 모자란 채 달려 뛰어도 다음 구역에 못 닿는다
        used = {}  ## 물에서 물체 위까지 쓴 에너지 (물이 있는 단에서는 다시 찬다)
        for n, _, _, _, costs, water, *_ in STRUCTURES:
            leg = need = 0
            for k, cost in enumerate(costs):
                leg += cost
                need = max(need, leg)
                leg = 0 if k in water else leg
                used[n, k] = (need, leg)
        for n, *_ in HUTS:
            used[n, 0] = (2, 2)
        for n, zone, _, _, energy, up, _ in LIFTS:
            plate = next(p[3] for p in PLATES if p[5] == n)
            used[n, 0], used[n, 1] = (plate, 0), (max(plate, math.ceil((rise(energy) - 0.5 - up) / STEP)), 6)
        for n, zone, _, _, low, high, *_ in SHUTTLES:
            used[n, 0], used[n, 1], used[n, 2] = (low, 0), (low, 0), (max(low, high), high)
        tiers = {n: zone for n, zone, *_ in STRUCTURES + HUTS + LIFTS + SHUTTLES}
        tops = [(n, *s[:4], *used[n, k], tiers[n]) for n, group in self.solids.items() for k, s in enumerate(group)]
        tops += [("다리", *b[2][8, :2], 8.0, b[2][8, 2], 0, 0, b[0]) for b in self.bridges]
        tops += [("단", *ring.mean(0), 12.0, z, 0, 0, zone) for zone, ring, z in self.terraces]
        for n, x, y, r, z, need, leg, zone in tops:
            over = self._jump_over((x, y), r, z, leg, zone)
            if over and need < GATE[over[0]]:
                bad.append("%s 위에서 %s로 건너뜀 (거리 %.0f)" % (n, NAMES[over[0]], over[1]))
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
            i = max(j for j in range(TIERS) if inside(p, self.plain[j])[0])
            edge = min(edge_dist(p, self.plain[j])[0] for j in range(TIERS)) - r
            if i != zone or edge < (0.0 if zone == BEACH else 3.0):
                bad.append("%s 경계 여유 %.1f" % (n, edge))
            d = -self.river_edge(p, zone)[0][0] - r
            if d < 3.0:
                bad.append("%s - 강 거리 %.1f" % (n, d))
        for j, (main, line) in enumerate(self.trails):
            half = MAIN_HALF if main else SIDE_HALF
            for zone in range(TIERS):
                here = np.flatnonzero(inside(line, self.plain[zone]) & (~inside(line, self.plain[zone + 1]) if zone < PEAK else True))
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
        if sorted(b[0] for b in self.bridges if b[1]) != [BEACH, FOREST3, CLIFF3, SUMMIT2]:
            bad.append("메인 길 다리 %s" % [b[:2] for b in self.bridges])
        ## 강이 접히지 않는지, 고원 안에 있는지
        for zone, river in self.rivers.items():
            way = np.unwrap(np.arctan2(river["way"][:, 1], river["way"][:, 0]))
            bend = np.gradient(way, river["s"])
            fold = np.maximum(bend * (river["left"] + WATER_MARGIN), -bend * (river["right"] + WATER_MARGIN))
            if fold.max() > 0.9:
                bad.append("%s 강이 접힘 %.2f %s" % (NAMES[zone], fold.max(), river["line"][fold.argmax()].round()))
            grade = -np.gradient(river["z"], river["s"]).min()
            if grade > (0.1 if zone else 0.2):
                bad.append("%s 강이 가파름 %.0f%%" % (NAMES[zone], grade * 100))
            for half, sign in (("left", 1), ("right", -1)):
                q = (river["line"] + river["side"] * (river[half] * sign)[:, None])[(river["s"] > 22) & (river["s"] < river["s"][-1] - LIP[zone] - 6)]
                gap = min([edge_dist(q, self.plain[j]).min() for j in range(zone, zone + 2) if j < TIERS and len(q)], default=99.0)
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
    print("필요 에너지", made.needs(), "/ 단", len(made.terraces), "/ 언덕", len(made.hills), "/ 다리", len(made.bridges), "/ 시작", start_point(made))
    for i in range(TIERS):
        d = edge_dist(made.plain[i + 1], made.plain[i]) if i < PEAK else np.array([0.0])
        print("%-8s 높이 %5.1f → %5.1f, 폭 %3.0f~%3.0f, 강 %3.0fm" % (NAMES[i], RIM[i], FOOT[i], d.min(), d.max(), made.rivers[i]["s"][-1]))
    print("메인 길 %.0fm, 강 %.0fm" % (sum(np.hypot(*np.diff(t, axis=0).T).sum() for m, t in made.trails if m), sum(r["s"][-1] for r in made.rivers.values())))
