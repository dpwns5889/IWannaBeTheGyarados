"""섬 설계 (기획서 섬 구성 > 배치): 고원·길·물체 자리와 높이 계산. numpy만 쓴다.
build_island.py(Blender 모델)와 build_level.py(레벨 씬·지도 텍스처)가 함께 읽는다.

섬은 구불구불한 고원을 쌓은 모양이다. 고원 사이 벽은 WALL_MIN 이상이라 점프로 못 오르고, 경사로(RAMPS)만 위로 이어진다.
좌표: (x 동쪽, y 북쪽, z 위). Godot에서는 (x, z, -y).
"""
import math

import numpy as np

SEA_FLOOR, SEA_LEVEL = -5.0, -0.5
MAP_HALF = 512.0
WALL_MIN = 25.5  ## 최대 에너지 16칸(24m)으로도 못 오르는 높이

BEACH, FOREST, FOREST_TOP, CLIFF, CLIFF_TOP, SUMMIT, PEAK = range(7)
NAMES = ["Ground", "Forest", "ForestTop", "Cliff", "CliffTop", "Summit", "Peak"]
## 고원 가장자리 높이와, 안쪽으로 가며 더 오르는 정도(언덕 포함 최대)
BASE = [0.0, 30.0, 60.0, 90.0, 120.0, 160.0, 200.0]
RISE = [4.0, 4.0, 4.0, 3.0, 3.0, 2.5, 0.0]
HILL = [2.0, 3.5, 3.0, 2.5, 2.0, 1.5, 0.0]

## 고원 윤곽: 중심, {각도: 반지름}. 각도는 동쪽 0도에서 반시계. 해안의 움푹한 곳이 만이다
OUTLINES = [
    ((0, 0), {0: 405, 15: 385, 28: 435, 45: 415, 58: 372, 75: 385, 90: 420, 105: 430, 120: 365, 135: 430, 150: 415, 164: 355, 180: 400,
              195: 415, 210: 450, 225: 435, 240: 415, 250: 385, 258: 330, 264: 262, 270: 240, 277: 252, 284: 330, 292: 410, 302: 470,
              315: 410, 330: 335, 345: 385}),
    ((0, 20), {0: 335, 15: 310, 30: 350, 45: 330, 58: 302, 75: 318, 90: 330, 105: 345, 120: 280, 135: 340, 150: 330, 165: 306, 180: 334,
               195: 342, 210: 350, 225: 315, 240: 300, 253: 255, 262: 200, 270: 190, 280: 200, 290: 270, 302: 320, 315: 318, 330: 285, 345: 312}),
    ((0, 50), {0: 225, 15: 215, 30: 235, 45: 228, 60: 222, 75: 215, 90: 220, 105: 225, 120: 200, 135: 205, 150: 190, 165: 185, 180: 190,
               195: 200, 210: 225, 225: 265, 240: 275, 255: 225, 270: 185, 285: 215, 300: 255, 315: 245, 330: 226, 345: 232}),
    ((5, 80), {0: 195, 15: 190, 30: 200, 45: 188, 60: 176, 75: 165, 90: 160, 105: 165, 120: 160, 135: 168, 150: 155, 165: 140, 180: 142,
               195: 160, 210: 185, 225: 200, 240: 212, 255: 200, 270: 190, 285: 198, 300: 210, 315: 200, 330: 196, 345: 204}),
    ((10, 90), {0: 140, 30: 145, 60: 128, 90: 120, 120: 115, 150: 100, 180: 88, 210: 100, 240: 125, 255: 135, 270: 135, 285: 138, 300: 146, 315: 152, 330: 156, 345: 150}),
    ((20, 60), {0: 101, 30: 92, 60: 80, 90: 72, 120: 75, 150: 80, 180: 76, 210: 88, 240: 96, 270: 84, 300: 90, 330: 100}),
    ((62, 50), {0: 24, 60: 26, 120: 23, 180: 25, 240: 26, 300: 23}),
]
WIGGLE = [16.0, 13.0, 9.0, 7.0, 6.0, 4.0, 1.0]

## 곧은 벽(턱·폭포 자리): 고원, 가운데 점, 안쪽 방향, 반폭
SMALL_FALL = (-30.0, -170.0)
BIG_FALL = (-85.0, -100.0)
## 구역 턱: 고원, 벽 가운데, 안쪽 방향, 필요 에너지, 숏컷 비탈길의 벽 위 자리(가운데에서 옆으로), 숏컷 길이
GATES = [
    ("1", FOREST, (165.0, -255.0), (0, 1), 3, 11.0, 18.0),
    ("2", CLIFF, (-137.0, 20.0), (1, 0), 6, -11.0, 26.0),
    ("3", SUMMIT, (0.0, 126.0), (0, -1), 10, 11.0, 40.0),
]
GATE_HALF, GATE_DEPTH = 17.0, 15.0  ## 턱 앞 공터의 반폭과 깊이
SHORTCUT_HALF = 3.0
SHORTCUT_DOOR = 3.2
ALCOVE_DEPTH, ALCOVE_CEILING, ALCOVE_HALF = 6.0, 2.6, 2.5


def gate_drop(energy):
    return energy * 1.5 - 0.3


def gate_level(gate):
    return BASE[gate[1]] - gate_drop(gate[4])


## 경사로: 이름, 메인 길인지, 폭, 아래 고원, 위(고원 번호 또는 턱 이름), 지나는 점. 양 끝은 고원 위에 놓인다
def _spiral(cx, cy, r0, r1, a0, turns, n=40):
    return [(cx + (r0 + (r1 - r0) * i / n) * math.cos(math.radians(a0 + 360 * turns * i / n)),
             cy + (r0 + (r1 - r0) * i / n) * math.sin(math.radians(a0 + 360 * turns * i / n))) for i in range(n + 1)]


def _turn(cx, cy, r, a0, a1):
    """유턴 반원 (각도 a0 → a1)"""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / 4)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / 4))) for k in range(5)]


RAMPS = [
    ("Beach", True, 10, BEACH, "1", [(195, -338), (238, -328), (264, -300), (258, -272), (225, -262), (192, -263), (176, -263)]),
    ("Ravine", True, 9, FOREST, FOREST_TOP, [(152, -212), (110, -204), (76, -188), (60, -165), (58, -138)]),
    ("Lake", True, 10, FOREST, FOREST_TOP, [(-268, -58), (-262, -110), (-232, -152), (-195, -162), (-160, -160)]),
    ("ForestTop", True, 10, FOREST_TOP, "2", [(-150, -122), (-166, -80), (-172, -30), (-166, 5), (-150, 18)]),
    ("ZigSouth", True, 9, CLIFF, CLIFF_TOP, [(-48, -90), (0, -90), *_turn(48, -81, 9, -90, 90), (0, -72), *_turn(-30, -63, 9, -90, -270), (10, -55),
                                             (36, -54), (46, -40), (46, -28)]),
    ("ZigNorth", True, 9, CLIFF_TOP, "3", [(66, 190), (20, 189), *_turn(-16, 178, 10, 90, 270), (20, 168), *_turn(50, 158, 10, 90, -90), (32, 146), (14, 134), (4, 132)]),
    ("Spiral", True, 8, SUMMIT, PEAK, _spiral(62, 50, 52, 33, 180, 1.5) + [(93, 58), (87, 65), (78, 66), (70, 64)]),
]
## 오를 수 있는 언덕: 이름, x, y, 반지름, 고원, 높이, 샛길이 시작하는 각도
KNOLLS = [
    ("Cape", 222, -372, 12, BEACH, 9.0, 150), ("West", -262, 178, 13, FOREST, 12.0, 200), ("East", 284, -28, 12, FOREST, 11.0, 170),
    ("SouthWest", -272, -290, 13, BEACH, 10.0, 60),
]
KNOLL_PATH = 5.0

## 길 바닥에 칠하는 흙길: 메인 길인지, 점들. 메인 폭 10m, 샛길 5m
MAIN_HALF, SIDE_HALF = 5.0, 2.5
TRAILS = [
    (True, [(5, -214), (38, -224), (70, -262), (92, -312), (130, -346), (165, -346), (197, -338)]),  ## 만을 따라
    (True, [(165, -250), (165, -228), (154, -213)]),  ## 숲 입구 → 갈림길
    (True, [(165, -228), (196, -196), (206, -130), (218, -90), (245, -40), (250, 30), (258, 100), (240, 145), (190, 205), (130, 245), (60, 292), (0, 296),
            (-60, 300), (-115, 268), (-180, 222), (-215, 165), (-230, 100), (-280, 80), (-297, 30), (-284, -20), (-268, -56)]),  ## 호수 돌아가는 길
    (True, [(58, -140), (40, -124), (0, -122), (-40, -128), (-70, -146), (-110, -156), (-140, -145), (-150, -124)]),
    (True, [(-162, -160), (-140, -156), (-128, -152)]),
    (True, [(-134, 17), (-112, 5), (-108, -35), (-78, -58), (-62, -80), (-50, -90)]),
    (False, [(-112, 5), (-103, 35), (-104, 70), (-100, 130), (-84, 160), (-40, 215), (20, 224), (80, 216), (135, 195), (170, 130), (172, 60), (150, -10), (118, -52),
             (84, -86), (50, -102), (0, -102), (-48, -96), (-56, -90)]),  ## 절벽 갈림길: 크게 돌아 다시 만난다
    (True, [(46, -30), (75, -26), (104, -10), (130, 32), (138, 90), (124, 130), (96, 172), (68, 190)]),
    (True, [(0, 122), (5, 100), (6, 84), (-2, 68), (-6, 54), (12, 50)]),
    ## 막다른 샛길
    (False, [(150, -348), (185, -362), (205, -366)]), (False, [(5, -214), (-34, -222), (-68, -262), (-92, -312), (-150, -345), (-215, -325), (-250, -306)]),
    (False, [(-10, -205), (-26, -196)]), (False, [(75, -138), (105, -140), (128, -140)]),
    (False, [(-215, 165), (-236, 172)]), (False, [(245, -40), (268, -32)]), (False, [(232, 156), (246, 165)]), (False, [(-6, 52), (-16, 10)]),
    (False, [(124, 130), (102, 138)]), (False, [(-2, 68), (-34, 70)]), (False, [(-60, 370), (0, 384), (75, 380)]), (False, [(46, -30), (0, -36), (-40, -22)]),
]

START = (5, -214)
RESEARCHER = (180, -222)
## 못 오르는 바위 봉우리: x, y, 반지름, 높이 (바다의 바위섬 포함)
SPIRES = [
    (112, -224, 8, 34), (128, -190, 7, 40), (-20, 322, 10, 48), (150, 285, 11, 56), (-150, 290, 9, 38), (300, 120, 9, 42),
    (292, -88, 6, 34), (-295, -120, 9, 46), (-185, 165, 7, 36), (-210, -215, 9, 40), (-160, 60, 7, 40), (190, -20, 8, 44), (170, 160, 8, 38),
    (-20, 252, 6, 34), (95, -130, 7, 36), (128, -70, 7, 38), (160, 176, 6, 42), (-75, 205, 6, 36), (-62, -10, 5, 32), (66, 226, 6, 36),
    (-335, -250, 9, 34), (330, 170, 11, 40), (-345, 210, 10, 44), (310, -215, 9, 36), (-105, 385, 8, 32),
    (-60, -345, 8, 26), (52, -330, 7, 22), (300, -405, 12, 34), (-420, -330, 12, 38), (455, 60, 13, 40), (-440, 90, 12, 32), (250, 380, 12, 30), (-300, 400, 13, 36),
]

## 사탕 받침: 이름, x, y, 고원, 받침 높이, 모양. 언덕 위면 고원 대신 언덕 이름
PILLARS = [
    ("Candy03", 222, -372, "Cape", 2.7, "rock"), ("Candy05", 284, -28, "East", 4.2, "stump"), ("Candy06", -262, 178, "West", 5.7, "stump"),
    ("Candy07", 250, 192, FOREST, 12.9, "stump"), ("Candy08", 140, -140, FOREST_TOP, 7.2, "stump"), ("Candy09", 100, -70, CLIFF, 7.2, "rock"),
    ("Candy10", 122, 200, CLIFF, 8.7, "rock"), ("Candy12", 94, 140, CLIFF_TOP, 10.2, "rock"), ("Candy13", -40, 70, SUMMIT, 11.7, "rock"),
    ("Candy14", -16, 0, SUMMIT, 13.2, "rock"), ("Candy15", 56, 60, PEAK, 23.7, "rock"),
]
PILLAR_HALF = 1.5
HUTS = [("HutBeach", 30, 386, BEACH), ("HutCliff", -88, 186, CLIFF)]
GROUND_CANDIES = {"Candy01": (62, -232, BEACH), "Candy02": (SMALL_FALL[0], SMALL_FALL[1] + 3, BEACH), "Candy04": HUTS[0][1:], "Candy11": HUTS[1][1:]}
LAKES = [
    ("LakeSmallFall", -30, -182, 11, BEACH), ("LakeBeach", -362, 40, 13, BEACH), ("LakeBig", -244, 30, 36, FOREST), ("LakeEast", 296, 60, 18, FOREST),
    ("LakeNorth", 40, 324, 12, FOREST), ("LakeStream", -30, -157, 6, FOREST), ("LakeFall", -85, -118, 16, FOREST_TOP), ("LakeCliff", -85, -82, 8, CLIFF),
    ("LakeCliffEast", 176, 92, 9, CLIFF), ("LakeSummit", -36, 32, 8, SUMMIT),
]
LAKE_WATER = -0.3
POOLS = [
    ("PoolStart", *START, 5, BEACH), ("PoolCape", 196, -376, 3.5, BEACH), ("PoolPlateBeach", 58, 370, 3.5, BEACH), ("PoolSouthWest", -238, -300, 3.5, BEACH),
    ("PoolShortcut1", 140, -232, 3.5, FOREST), ("PoolCandy05", 262, -8, 3.5, FOREST), ("PoolCandy06", -240, 192, 3.5, FOREST), ("PoolPlateForest", 266, 152, 3.5, FOREST),
    ("PoolCandy08", 118, -150, 3.5, FOREST_TOP), ("PoolForestTop", -140, -118, 3.5, FOREST_TOP), ("PoolShortcut2", -112, 66, 3.5, CLIFF),
    ("PoolCandy09", 112, -86, 3.5, CLIFF), ("PoolCandy10", 100, 214, 3.5, CLIFF), ("PoolPlateCliff", -106, 128, 3.5, CLIFF),
    ("PoolCandy12", 124, 158, 3.5, CLIFF_TOP), ("PoolZigNorth", 84, 160, 3.5, CLIFF_TOP), ("PoolShortcut3", -30, 98, 3.5, SUMMIT), ("PoolCandy13", -24, 58, 3.5, SUMMIT),
    ("PoolCandy14", 4, 4, 3.5, SUMMIT), ("PoolPeak", 66, 36, 3.5, PEAK),
]
POOL_DEPTH, POOL_WATER = 0.45, -0.1
## 폭포로 이어지는 물길: 고원, 벽 끝 점, 호수 점, 반폭
CHANNELS = [(FOREST, SMALL_FALL, (-30, -157), 2.5), (CLIFF, BIG_FALL, (-85, -82), 5.0)]
CHANNEL_DEPTH = 0.5
PLATES = [
    ("PlateBeach", 70, 384, BEACH, 3), ("PlateForest", 250, 168, FOREST, 4), ("PlateCliff", -98, 142, CLIFF, 6), ("PlateSummit", 50, 42, PEAK, 10),
    ("PlateShortcut1", 148, -224, FOREST, 3), ("PlateShortcut2", -102, 54, CLIFF, 6), ("PlateShortcut3", 22, 110, SUMMIT, 10),
]
## 동굴: 이름, x, y, 고원, 입구가 향하는 쪽
CAVES = [
    ("BeachA", -112, -318, BEACH, (1, 0)), ("BeachB", -72, 386, BEACH, (1, 0)), ("ForestA", 224, -172, FOREST, (-1, 0)), ("ForestB", -196, 118, FOREST, (-1, 0)),
    ("CliffA", -112, 92, CLIFF, (0, -1)), ("CliffB", 176, 40, CLIFF, (0, 1)),
]
TREE_COUNT, BOULDER_COUNT = 300, 130
BLEND = 12.0
MAX_SLOPE = 0.6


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
        n = max(1, int(math.ceil(np.hypot(*(b - a)) / step)))
        out += [a + (b - a) * i / n for i in range(n)]
    return np.array(out if closed else out + [line[-1]])


def relax(line, passes=12):
    """급한 꺾임을 둥글게 편다. 경사로 안쪽 가장자리가 접히지 않게 (양 끝은 그대로)"""
    line = line.copy()
    for _ in range(passes):
        line[1:-1] = line[1:-1] * 0.5 + (line[:-2] + line[2:]) * 0.25
    return line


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


def _outline(layer):
    (cx, cy), radii = OUTLINES[layer]
    keys = sorted(radii)
    a = np.arange(0, 360, 0.5)
    r = np.zeros(len(a))
    for k, nxt in zip(keys, keys[1:] + [keys[0] + 360]):
        t = (a - k) % 360 / (nxt - k)
        on = t < 1
        r[on] = radii[k] + (radii[nxt % 360] - radii[k]) * smooth(t[on])
    x, y = np.cos(np.radians(a)), np.sin(np.radians(a))
    size = r.mean()
    r += WIGGLE[layer] * (0.7 * noise(x * size / 38, y * size / 38, layer + 1) + 0.4 * noise(x * size / 15, y * size / 15, layer + 9))
    return np.stack([cx + x * r, cy + y * r], 1)


def _flatten(poly, p, d, half, cut=None):
    """벽을 p에서 안쪽 방향 d에 수직인 곧은 면으로 편다. cut=(옆 위치, 반폭, 깊이) 목록만큼 안으로 파낸다"""
    p, d = np.array(p, float), np.array(d, float)
    t = np.array([d[1], -d[0]])  ## 반시계 윤곽을 따라가는 방향의 반대
    rel = poly - p
    on = (np.abs(rel @ t) < half + 4) & (np.abs(rel @ d) < 45)
    assert on.any(), "곧게 펼 벽이 없음: %s" % (p,)
    start = next(i for i in range(len(poly)) if on[i] and not on[i - 1])
    poly, on = np.roll(poly, -start, axis=0), np.roll(on, -start)
    count = int(np.argmin(on))
    assert on.sum() == count, "벽이 두 군데 걸림: %s" % (p,)
    way = 1 if (poly[count] - poly[-1]) @ t > 0 else -1
    face = [p - way * half * t]
    for side, w, depth in sorted(cut or [], key=lambda c: c[0] * way):
        face += [p + (side - way * w) * t, p + (side - way * w) * t + depth * d, p + (side + way * w) * t + depth * d, p + (side + way * w) * t]
    return np.vstack([face, [p + way * half * t], poly[count:]])


def side_of(d):
    return np.array([d[1], -d[0]], float)


class Island:
    def __init__(self):
        self.plain = [_outline(i) for i in range(7)]  ## 파내기 전 윤곽. 높이는 이 윤곽까지의 거리로 정한다
        self.outline = [None] * 7
        faces = {FOREST: [(SMALL_FALL, (0, 1), 9.0, [(0.0, ALCOVE_HALF, ALCOVE_DEPTH)])], CLIFF: [(BIG_FALL, (0, 1), 9.0, None)]}
        for name, layer, p, d, _, side, length in GATES:
            faces.setdefault(layer, []).append((p, d, GATE_HALF + 3, [(side, SHORTCUT_HALF, length)]))
        for i in range(7):
            cut = self.plain[i]
            for p, d, half, notches in faces.get(i, []):
                self.plain[i] = _flatten(self.plain[i], p, d, half)
                cut = _flatten(cut, p, d, half, notches)
            self.outline[i] = resample(cut, 3.0, True)
            self.plain[i] = resample(self.plain[i], 3.0, True)
        self.pads = []  ## 턱 앞 공터: 이름, 가운데, 안쪽 방향, 옆 방향, 높이
        for g in GATES:
            self.pads.append((g[0], np.array(g[2]), np.array(g[3], float), side_of(g[3]), gate_level(g)))
        self._make_flats()
        self._make_ramps()

    ## ---- 땅 높이
    def _natural(self, pts, i):
        rim = np.where(inside(pts, self.plain[i]), edge_dist(pts, self.plain[i]), 0.0)
        if i == PEAK:
            return np.zeros(len(pts)), rim
        wall = np.where(inside(pts, self.plain[i + 1]), 0.0, edge_dist(pts, self.plain[i + 1]))
        if i == BEACH:
            slope = RISE[0] * smooth(rim / np.maximum(rim + wall, 1e-6) / 0.75)
        else:
            slope = np.full(len(pts), 0.5)
        middle = smooth((np.minimum(rim, wall) - 5.0) / 14.0)
        hill = (noise(pts[:, 0] / 26, pts[:, 1] / 26, 20 + i) * 0.7 + 0.5) * HILL[i]
        return np.clip(slope + hill * middle, 0.0, RISE[i]), rim

    def _make_flats(self):
        f = [(n, x, y, g, 12.0) for n, x, y, g, _, _ in PILLARS if not isinstance(g, str)]
        f += [(n, x, y, g, 7.0) for n, x, y, g in HUTS] + [(n, x, y, g, 9.0) for n, x, y, g, _ in CAVES]
        f += [(n, x, y, g, 4.0) for n, x, y, g, _ in PLATES] + [("Researcher", *RESEARCHER, FOREST, 5.0), ("Start", *START, BEACH, 9.0), ("Candy01", *GROUND_CANDIES["Candy01"], 3.0)]
        f += [(n, x, y, g, r * 1.11 + 3.0) for n, x, y, r, g in LAKES] + [(n, x, y, g, r + 2.5) for n, x, y, r, g in POOLS]
        f += [("Knoll" + n, x, y, g, r + KNOLL_PATH + 4.0) for n, x, y, r, g, _, _ in KNOLLS]
        fixed = {"LakeStream": 0.0, "LakeCliff": 0.0}
        for n, _, _, low, top, pts in RAMPS:
            f.append(("Low" + n, *pts[0], low, 7.0))
            if not isinstance(top, str):
                f.append(("Top" + n, *pts[-1], top, 9.0))
                fixed["Top" + n] = 0.0
        for n, layer, p, d, _, side, length in GATES:
            q = np.array(p) + side_of(d) * side + np.array(d) * (length + 3)
            f.append(("Shortcut" + n, *q, layer, 6.0))
            fixed["Shortcut" + n] = 0.0
        self.flats, self.levels, self.fixed = f, {}, fixed
        for n, x, y, g, _ in f:
            self.levels[n] = float(self._natural(np.array([[x, y]], float), g)[0][0])
        groups = {a[0]: {a[0]} for a in f}
        for a in f:
            for b in f:
                if a[3] == b[3] and math.hypot(a[1] - b[1], a[2] - b[2]) < a[4] + b[4] + 3.0 and groups[a[0]] is not groups[b[0]]:
                    merged = groups[a[0]] | groups[b[0]]
                    for n in merged:
                        groups[n] = merged
        for group in {id(v): v for v in groups.values()}.values():
            want = [fixed[n] for n in group if n in fixed]
            level = want[0] if want else min(self.levels[n] for n in group)
            self.levels.update({n: level for n in group})
        self.levels = {n: v + BASE[next(a[3] for a in f if a[0] == n)] for n, v in self.levels.items()}
        for n, x, y, _, g, h, _ in KNOLLS:
            self.levels[n] = self.levels["Knoll" + n] + h
        for n, _, _, g, _, _ in PILLARS:
            if isinstance(g, str):
                self.levels[n] = self.levels[g]
        for name, *_ , level in self.pads:
            self.levels["Pad" + name] = level

    def _channel(self, pts, i):
        for g, a, b, half in CHANNELS:
            if g == i:
                a, b = np.array(a, float), np.array(b, float)
                u = (b - a) / np.hypot(*(b - a))
                along = (pts - a) @ u
                yield half, np.abs((pts - a) @ np.array([-u[1], u[0]])), (along > -0.01) & (along < np.hypot(*(b - a)))

    @staticmethod
    def lake_radius(cx, cy, rad, theta):
        return rad * (1.0 + 0.07 * np.sin(3 * theta + cx) + 0.04 * np.sin(5 * theta + cy))

    def basin(self, pts, cx, cy, rad, wobble):
        d = pts - np.array((cx, cy))
        edge = self.lake_radius(cx, cy, rad, np.arctan2(d[:, 1], d[:, 0])) if wobble else rad
        return edge - np.hypot(d[:, 0], d[:, 1])

    def height(self, pts, i):
        """i번 고원의 윗면 높이"""
        pts = np.asarray(pts, float)
        slope, rim = self._natural(pts, i)
        total, weight = slope.copy(), np.ones(len(pts))
        for n, x, y, g, rad in self.flats:
            if g == i:
                w = 1.0 - smooth((np.hypot(pts[:, 0] - x, pts[:, 1] - y) - rad) / BLEND)
                a = w / (1.0 - w + 1e-6)
                total += a * (self.levels[n] - BASE[i])
                weight += a
        z = total / weight * smooth(rim / 6.0)
        for _, _, width, line, _, _, low in getattr(self, "ramps", []):  ## 언덕이 경사로를 뚫고 나오지 않게 깎는다
            if low == i:
                lo, hi = line[:, :2].min(0) - width - 8, line[:, :2].max(0) + width + 8
                at = np.flatnonzero(((pts > lo) & (pts < hi)).all(1))
                d, w = line_dist(pts[at], line[:, :2])
                floor = np.interp(w, np.arange(len(line)), line[:, 2]) - BASE[i] + 0.15 - 0.5 * np.clip(w / 4.0, 0, 1)
                on = w > 0.01
                at, d, floor = at[on], d[on], floor[on]
                z[at] = np.minimum(z[at], floor + 6.0 * smooth((d - width / 2 - 3.0) / 10.0))
        for half, across, on in self._channel(pts, i):
            z = np.where(on & (across < half + 2.0), 0.0, z)
        for _, x, y, rad, g in LAKES:
            if g == i:
                z = z - min(3.5, rad * 0.35) * smooth(self.basin(pts, x, y, rad, True) / min(8.0, rad * 0.6))
        for _, x, y, rad, g in POOLS:
            if g == i:
                z = z - POOL_DEPTH * smooth(self.basin(pts, x, y, rad, False) / 1.5)
        for half, across, on in self._channel(pts, i):
            z = np.where(on & (across < half + 0.8), np.minimum(z, -CHANNEL_DEPTH * smooth((half + 0.8 - across) / 0.8)), z)
        if i == BEACH:
            z = z + SEA_FLOOR * np.where(rim > 0, 0.0, np.clip(edge_dist(pts, self.plain[0]) / 20.0, 0, 1))
        return BASE[i] + z

    def ground(self, pts):
        """경사로와 물체를 뺀 땅에서 가장 높은 면"""
        pts = np.asarray(pts, float)
        z = self.height(pts, BEACH)
        for i in range(1, 7):
            on = np.flatnonzero(inside(pts, self.outline[i]))
            if len(on):
                z[on] = self.height(pts[on], i)
        return z

    ## ---- 경사로: 가운데 선 (x, y, z), 폭
    def _make_ramps(self):
        ramps = []
        for n, main, width, low, top, pts in RAMPS:
            line = relax(curve(pts))
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            z0 = self.levels["Low" + n]
            if isinstance(top, str):
                _, p, d, t, z1 = next(q for q in self.pads if q[0] == top)
                rel = line - p
                arrive = s[np.argmax((np.abs(rel @ t) < GATE_HALF) & (rel @ d > -GATE_DEPTH))] - width * 0.5
            else:
                z1 = BASE[top]
                arrive = s[np.argmax(inside(line, self.plain[top]))] - width * 0.6
            ## 끝에서는 미리 평평해져 벽 끝에 걸리지 않는다. 고원 안쪽 끝은 살짝 묻는다
            z = z0 - 0.15 + (z1 + 0.18 - z0) * np.clip(s / arrive, 0, 1) - 0.2 * np.clip((s - arrive - width * 1.1) / 4.0, 0, 1)
            ramps.append((n, main, float(width), np.column_stack([line, z]), math.degrees(math.atan((z1 - z0) / arrive)), s[-1], low))
        for n, x, y, r, g, h, a0 in KNOLLS:
            turns = h / math.tan(math.radians(13)) / (2 * math.pi * (r + KNOLL_PATH / 2))
            line = relax(curve(_spiral(x, y, r + KNOLL_PATH / 2 - 0.1, r + KNOLL_PATH / 2 - 0.3, a0, turns, 16)
                         + [(x + (r - 3) * math.cos(math.radians(a0 + 360 * turns + 45)), y + (r - 3) * math.sin(math.radians(a0 + 360 * turns + 45)))], 1.0), 14)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            z0, z1 = self.levels["Knoll" + n], self.levels[n]
            arrive = s[np.argmax(np.hypot(line[:, 0] - x, line[:, 1] - y) < r)] - 2.5
            z = z0 - 0.15 + (z1 + 0.18 - z0) * np.clip(s / arrive, 0, 1) - 0.2 * np.clip((s - arrive - 4.0) / 2.0, 0, 1)
            ramps.append(("Knoll" + n, False, KNOLL_PATH, np.column_stack([line, z]), math.degrees(math.atan(h / arrive)), s[-1], g))

        self.ramps = ramps

    def built(self, pts):
        """경사로·턱 앞 공터·언덕의 윗면 (없으면 -99)"""
        pts = np.asarray(pts, float)
        z = np.full(len(pts), -99.0)
        for _, _, width, line, *_ in self.ramps:
            lo, hi = line[:, :2].min(0) - width, line[:, :2].max(0) + width
            at = np.flatnonzero(((pts > lo) & (pts < hi)).all(1))
            if len(at):
                d, w = line_dist(pts[at], line[:, :2])
                on = d < width / 2
                z[at[on]] = np.maximum(z[at[on]], np.interp(w[on], np.arange(len(line)), line[:, 2]))
        for _, p, d, t, level in self.pads:
            rel = pts - p
            on = (np.abs(rel @ t) < GATE_HALF) & (rel @ d <= 0.01) & (rel @ d > -GATE_DEPTH)
            z[on] = np.maximum(z[on], level)
        for n, x, y, r, _, _, _ in KNOLLS:
            on = np.hypot(pts[:, 0] - x, pts[:, 1] - y) < r
            z[on] = np.maximum(z[on], self.levels[n])
        return z

    def surface(self, pts):
        return np.maximum(self.ground(pts), self.built(pts))
