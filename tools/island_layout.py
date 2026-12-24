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
    ((0, 0), {0: 415, 15: 405, 28: 440, 45: 425, 58: 395, 75: 420, 90: 445, 105: 440, 120: 370, 135: 445, 150: 430, 164: 380, 180: 432,
              195: 438, 210: 450, 225: 440, 240: 415, 250: 395, 258: 345, 264: 290, 270: 272, 277: 284, 284: 355, 292: 428, 302: 470,
              315: 425, 330: 378, 345: 410}),
    ((0, 20), {0: 345, 15: 330, 30: 352, 45: 332, 58: 322, 75: 332, 90: 345, 105: 345, 120: 285, 135: 355, 150: 350, 165: 322, 180: 348,
               195: 352, 210: 350, 225: 315, 240: 305, 253: 280, 262: 236, 270: 222, 280: 240, 290: 298, 302: 331, 308: 332, 315: 318, 330: 298, 345: 328}),
    ((0, 50), {0: 235, 15: 238, 30: 250, 45: 247, 60: 240, 75: 226, 90: 220, 105: 225, 120: 200, 135: 205, 150: 190, 165: 166, 180: 166,
               195: 195, 210: 225, 225: 265, 240: 275, 248: 254, 255: 222, 262: 197, 270: 198, 285: 222, 300: 255, 315: 245, 330: 228, 345: 232}),
    ((5, 80), {0: 206, 15: 208, 30: 212, 45: 204, 60: 184, 75: 172, 90: 165, 105: 165, 120: 160, 135: 168, 150: 155, 165: 140, 180: 142,
               195: 152, 210: 170, 225: 195, 240: 212, 255: 200, 270: 197, 285: 204, 300: 212, 315: 202, 330: 197, 345: 204}),
    ((10, 90), {0: 146, 30: 146, 45: 142, 60: 130, 90: 120, 120: 115, 150: 94, 180: 80, 210: 88, 225: 102, 240: 110, 255: 120, 270: 137, 285: 144,
                300: 154, 315: 154, 330: 156, 345: 150}),
    ((20, 60), {0: 103, 30: 92, 60: 80, 90: 72, 120: 75, 150: 80, 180: 76, 210: 86, 240: 92, 270: 92, 300: 92, 330: 100}),
    ((54, 48), {0: 24, 60: 26, 120: 23, 180: 25, 240: 26, 300: 23}),
]
WIGGLE = [16.0, 13.0, 9.0, 7.0, 6.0, 4.0, 1.0]

## 곧은 벽(턱·폭포 자리): 고원, 가운데 점, 안쪽 방향, 반폭
SMALL_FALL = (-30.0, -202.0)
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


def _hug(layer, *stops):
    """layer 고원의 벽을 따라가는 점들. stops = (각도, 벽에서 바깥으로 떨어진 거리)"""
    (cx, cy), ring = OUTLINES[layer][0], _outline(layer)
    angles, offs = zip(*stops)
    n = int(abs(angles[-1] - angles[0]) / 4) + 1
    out = []
    for t in np.linspace(0, len(stops) - 1, max(n, 2 * len(stops) - 1)):
        a, off = np.interp(t, range(len(stops)), angles), np.interp(t, range(len(stops)), offs)
        x, y = ring[int(round(a * 2)) % len(ring)]
        d = math.hypot(x - cx, y - cy)
        out.append((cx + (x - cx) * (d + off) / d, cy + (y - cy) * (d + off) / d))
    return out


def _turn(cx, cy, r, a0, a1):
    """유턴 반원 (각도 a0 → a1)"""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / 4)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / 4))) for k in range(5)]


def _ramps():
    return [
        ("Beach", True, 10, BEACH, "1", _hug(FOREST, (334, 14), (328, 9), (318, 8), (311, 12)) + [(206, -258), (192, -263), (174, -263)]),
        ("Ravine", True, 9, FOREST, FOREST_TOP, _hug(FOREST_TOP, (317, 14), (311, 8), (298, 8), (287, 7), (281, -2), (276, -14))),
        ("Lake", True, 10, FOREST, FOREST_TOP, _hug(FOREST_TOP, (203, 26), (208, 13), (215, 8), (224, 8), (236, 8), (241, -3), (245, -16))),
        ("ForestTop", True, 10, FOREST_TOP, "2", [(-135, -130)] + _hug(CLIFF, (235, 20), (226, 12), (213, 8)) + [(-147, -4), (-145, 6), (-145, 15)]),
        ("ZigSouth", True, 9, CLIFF, CLIFF_TOP, [(-34, -80), (-10, -92), (18, -88), (44, -95), *_turn(66, -84, 10, -90, 90), (44, -72), (20, -78),
                                                 *_turn(-8, -65, 10, -90, -270), (14, -59), (36, -62), (58, -54), (68, -38), (72, -28)]),
        ("ZigNorth", True, 9, CLIFF_TOP, "3", [(66, 188), (42, 194), (14, 187), *_turn(-14, 180, 10, 90, 270), (8, 174), (30, 168), *_turn(52, 162, 10, 90, -90),
                                               (36, 147), (20, 137), (6, 133)]),
        ("Spiral", True, 8, SUMMIT, PEAK, _spiral(54, 48, 57, 31, 180, 1.0) + [(27, 34), (36, 27), (47, 30)]),
    ]


## 오를 수 있는 언덕: 이름, x, y, 반지름, 고원, 높이, 샛길이 시작하는 각도
KNOLLS = [
    ("Cape", 222, -372, 12, BEACH, 9.0, 150), ("West", -262, 178, 13, FOREST, 12.0, 330), ("East", 284, -28, 12, FOREST, 11.0, 170),
    ("SouthWest", -272, -290, 13, BEACH, 10.0, 60),
]
KNOLL_PATH = 5.0
## 길 옆 비탈의 기울기(tan). 45도를 넘어 걸어서는 못 오른다: 63도
BANK, KNOLL_BANK = 2.0, 2.0

## 길 바닥에 칠하는 흙길: 메인 길인지, 점들. 메인 폭 10m, 샛길 5m
MAIN_HALF, SIDE_HALF = 5.0, 2.5
## 점 대신 ("경사로 이름", 0 또는 -1)을 쓰면 그 경사로의 시작·끝에 이어진다
TRAILS = [
    (True, [(10, -258), (40, -264), (72, -282), (100, -312), (134, -338), (176, -338), (226, -318), (268, -282), (292, -230), (298, -176), (292, -132), ("Beach", 0)]),  ## 만과 곶을 돌아
    (True, [(165, -250), (165, -228), (188, -200), (204, -168), (207, -138), ("Ravine", 0)]),  ## 숲 입구 → 갈림길
    (True, [(207, -140), (222, -90), (246, -40), (245, 30), (252, 100), (254, 150), (212, 214), (146, 262), (70, 290), (0, 288),
            (-60, 300), (-115, 268), (-180, 222), (-212, 165), (-236, 110), (-288, 88), (-323, 30), (-296, -30), (-256, -50), ("Lake", 0)]),  ## 호수 돌아가는 길
    (True, [("Ravine", -1), (0, -131), (-36, -135), (-52, -143), (-92, -171), (-122, -153), ("ForestTop", 0)]),
    (True, [("Lake", -1), (-122, -154)]),
    (True, [(-134, 17), (-112, 6), (-92, -24), (-60, -30), (-42, -52), ("ZigSouth", 0)]),
    (False, [(-112, 6), (-104, 35), (-104, 70), (-100, 130), (-84, 160), (-40, 215), (20, 224), (80, 212), (116, 194), (141, 165), (160, 130), (164, 95), (164, 60),
             (150, 0), (134, -52), (98, -94), (50, -107), (10, -107), (-24, -98), ("ZigSouth", 0)]),  ## 절벽 갈림길: 크게 돌아 다시 만난다
    (True, [("ZigSouth", -1), (84, -30), (106, -8), (132, 32), (138, 90), (128, 132), (112, 162), (92, 184), ("ZigNorth", 0)]),
    (True, [(0, 122), (5, 100), (4, 80), (-8, 66), ("Spiral", 0)]),
    ## 막다른 샛길
    (False, [(134, -338), (165, -366), ("KnollCape", 0)]), (False, [(10, -258), (-24, -262), (-62, -290), (-96, -325), (-150, -341), (-215, -335), ("KnollSouthWest", 0)]),
    (False, [("Ravine", -1), (60, -128), (100, -124), (128, -131)]),
    (False, [(-212, 165), ("KnollWest", 0)]), (False, [(246, -40), ("KnollEast", 0)]), (False, [(254, 150), (255, 168)]), (False, [(-8, 62), (-11, 10)]),
    (False, [(128, 132), (106, 134)]), (False, [(-8, 66), (-34, 70)]), (False, [(-60, 384), (0, 396), (75, 394)]), (False, [("ZigSouth", -1), (40, -39), (8, -41)]),
]

START = (5, -278.2)  ## 만 안쪽 바닷가의 얕은 물
RESEARCHER = (180, -222)
## 못 오르는 바위 봉우리: x, y, 반지름, 높이 (바다의 바위섬 포함)
SPIRES = [
    (128, -196, 7, 40), (-58, 336, 10, 48), (150, 312, 11, 56), (-150, 290, 9, 38), (304, 118, 9, 42),
    (292, -92, 6, 34), (-295, -120, 9, 46), (-185, 165, 7, 36), (-210, -215, 9, 40), (-160, 60, 7, 40), (194, -22, 8, 44),
    (-18, 258, 5, 34), (128, -90, 6, 38), (-75, 205, 6, 36), (-40, -14, 5, 32), (66, 232, 6, 36),
    (-335, -250, 9, 34), (345, 175, 11, 40), (-352, 225, 10, 44), (345, -222, 9, 36), (-105, 385, 8, 32),
    (-60, -345, 8, 26), (52, -335, 7, 22), (300, -405, 12, 34), (-420, -330, 12, 38), (465, 60, 13, 40), (-450, 90, 12, 32), (250, 400, 12, 30), (-310, 400, 13, 36),
]

## 사탕 받침: 이름, x, y, 고원, 받침 높이, 모양. 언덕 위면 고원 대신 언덕 이름
PILLARS = [
    ("Candy03", 222, -372, "Cape", 2.7, "rock"), ("Candy05", 284, -28, "East", 4.2, "stump"), ("Candy06", -262, 178, "West", 5.7, "stump"),
    ("Candy07", 250, 192, FOREST, 12.9, "stump"), ("Candy08", 140, -140, FOREST_TOP, 7.2, "stump"), ("Candy09", 104, -66, CLIFF, 7.2, "rock"),
    ("Candy10", 146, 198, CLIFF, 8.7, "rock"), ("Candy12", 98, 134, CLIFF_TOP, 10.2, "rock"), ("Candy13", -40, 70, SUMMIT, 11.7, "rock"),
    ("Candy14", -22, -2, SUMMIT, 13.2, "rock"), ("Candy15", 58, 58, PEAK, 23.7, "rock"),
]
PILLAR_HALF = 1.5
HUTS = [("HutBeach", 30, 400, BEACH), ("HutCliff", -88, 186, CLIFF)]
GROUND_CANDIES = {"Candy01": (46, -242, BEACH), "Candy02": (SMALL_FALL[0], SMALL_FALL[1] + 4.5, BEACH), "Candy04": HUTS[0][1:], "Candy11": HUTS[1][1:]}
## 호수: 이름, 고원, 줄기 [(x, y, 반지름), ...]. 원을 차례로 이은 모양이 물가다. 길에서 5m 이상 떨어져야 한다 (check)
LAKES = [
    ("LakeSmallFall", BEACH, [(-47, -212, 11), (-30, -211, 15), (-24, -222, 15), (-10, -214, 11)]),
    ("LakeBeach", BEACH, [(-380, 20, 12), (-376, 46, 18), (-372, 72, 11)]),
    ("LakeBig", FOREST, [(-271, 52, 21), (-246, 55, 23.5), (-222, 30, 25.5), (-239, -7, 25), (-271, -7, 21)]),
    ("LakeEast", FOREST, [(294, 24, 14), (304, 52, 20), (292, 82, 14)]),
    ("LakeNorth", FOREST, [(-6, 324, 9), (22, 329, 13), (52, 324, 9)]),
    ("LakeStream", FOREST, [(-34, -176, 15), (-19, -175, 14), (1, -181, 8)]),
    ("LakeFall", FOREST_TOP, [(-104, -112, 13), (-84, -112, 16), (-82, -128, 13), (-84, -112, 16), (-62, -112, 12)]),
    ("LakeCliff", CLIFF, [(-85, -82, 15), (-85, -70, 15), (-99, -58, 15), (-85, -70, 15), (-73, -60, 12)]),
    ("LakeCliffEast", CLIFF, [(184, 78, 7), (192, 94, 10), (186, 112, 7)]),
    ("LakeSummit", SUMMIT, [(-42, 40, 8), (-32, 29, 9)]),
]
## 폭포 아래 호수와 그 폭포. 작은 폭포 쪽 물은 벽에서 LAKE_BEHIND만큼 들어간 곳에서 끝나 굴 안쪽은 땅이다
FALL_LAKES = {"LakeSmallFall": SMALL_FALL, "LakeFall": BIG_FALL}
LAKE_BEHIND = 3.0
LAKE_MARGIN = 1.5  ## 물 영역을 물가 밖 땅속으로 넓히는 정도
LAKE_WATER = -0.3
## 웅덩이: 이름, x, y, 반지름, 고원. 얕아서 걸어 들어간다. 길에서 3m 이상 떨어져야 한다 (check)
POOLS = [
    ("PoolCape", 252, -340, 9, BEACH), ("PoolPlateBeach", 48, 378, 8, BEACH), ("PoolShortcut1", 122, -214, 8, FOREST), ("PoolCandy05", 272, 7, 8, FOREST),
    ("PoolCandy06", -228, 205, 8, FOREST), ("PoolPlateForest", 277, 160, 9, FOREST), ("PoolCandy08", 108, -144, 9, FOREST_TOP), ("PoolShortcut2", -87, 72, 8, CLIFF),
    ("PoolPlateCliff", -86, 118, 8, CLIFF), ("PoolCandy09", 114, -43, 8, CLIFF), ("PoolCandy10", 167, 172, 9, CLIFF), ("PoolCandy12", 88, 158, 8, CLIFF_TOP),
    ("PoolShortcut3", -28, 96, 8, SUMMIT), ("PoolCandy14", 4, -14, 8, SUMMIT), ("PoolPeak", 67, 39, 6, PEAK),
]
POOL_DEPTH, POOL_WATER = 0.45, -0.1
## 폭포로 이어지는 물길: 고원, 벽 끝 점, 호수 점, 반폭
CHANNELS = [(FOREST, SMALL_FALL, (-30, -174), 3.5), (CLIFF, BIG_FALL, (-85, -70), 7.0)]
CHANNEL_DEPTH = 0.5
CHANNEL_BANK = 0.8  ## 물길 바닥에서 땅까지 올라오는 옆 폭
PLATES = [
    ("PlateBeach", 70, 398, BEACH, 3), ("PlateForest", 254, 171, FOREST, 4), ("PlateCliff", -98, 142, CLIFF, 6), ("PlateSummit", 54, 40, PEAK, 10),
    ("PlateShortcut1", 148, -224, FOREST, 3), ("PlateShortcut2", -102, 54, CLIFF, 6), ("PlateShortcut3", 22, 110, SUMMIT, 10),
]
## 동굴: 이름, x, y, 고원, 입구가 향하는 쪽
CAVES = [
    ("BeachA", -104, -300, BEACH, (1, 0)), ("BeachB", -72, 396, BEACH, (1, 0)), ("ForestA", 120, -238, FOREST, (1, 0)), ("ForestB", -196, 118, FOREST, (-1, 0)),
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
        n = max(1, int(math.ceil(np.hypot(*(b - a)[:2]) / step)))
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


def knoll_reach(r, h):
    """언덕 밑동의 반지름 (감아 오르는 길 포함)"""
    return r + h / KNOLL_BANK + KNOLL_PATH + 0.5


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
    return resample(lake[2], step)


def lake_bowl(lake):
    """호수의 (깊이, 물가에서 가장 깊은 곳까지 거리)"""
    rad = max(r for *_, r in lake[2])
    return min(3.5, rad * 0.35), min(8.0, rad * 0.75)


def lake_basin(pts, lake):
    """물가 안쪽으로 들어온 거리(어림값, 밖은 음수)"""
    pts, spine = np.asarray(pts, float), np.array(lake[2], float)
    best = np.full(len(pts), -1e9)
    for a, b in zip(spine, spine[1:]):
        d, t = _to_segments(pts, a[None, :2], (b - a)[None, :2])
        v = a[2] + (b[2] - a[2]) * t[:, 0] - d[:, 0]
        h = np.maximum(5.0 - np.abs(best - v), 0.0)  ## 이음새를 둥글게
        best = np.maximum(best, v) + h * h / 20.0
    best += 1.2 * noise(pts[:, 0] / 9, pts[:, 1] / 9, 50)
    if lake[0] == "LakeSmallFall":
        best = np.minimum(best, SMALL_FALL[1] + LAKE_BEHIND - pts[:, 1])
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
    spine = np.array(lake[2], float)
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


def side_of(d):
    return np.array([d[1], -d[0]], float)


class Island:
    def __init__(self):
        self.plain = [_outline(i) for i in range(7)]  ## 파내기 전 윤곽. 높이는 이 윤곽까지의 거리로 정한다
        self.outline = [None] * 7
        faces = {FOREST: [(SMALL_FALL, (0, 1), 20.0, [(0.0, ALCOVE_HALF, ALCOVE_DEPTH)])], CLIFF: [(BIG_FALL, (0, 1), 27.0, None)]}
        for name, layer, p, d, _, side, length in GATES:
            faces.setdefault(layer, []).append((p, d, GATE_HALF + 3, [(side, SHORTCUT_HALF, length)]))
        for i in range(7):
            cut = self.plain[i]
            for p, d, half, notches in faces.get(i, []):
                self.plain[i] = _flatten(self.plain[i], p, d, half)
                cut = _flatten(cut, p, d, half, notches)
            for g, (x, y), _, half in CHANNELS:  ## 벽 윗모서리가 물길 단면과 똑같이 꺾이게 한다
                if g == i:
                    for at in (x - half - CHANNEL_BANK, x - half, x + half, x + half + CHANNEL_BANK):
                        a, b = cut, np.roll(cut, -1, axis=0)
                        k = np.flatnonzero((np.abs(a[:, 1] - y) < 1e-6) & (np.abs(b[:, 1] - y) < 1e-6) & ((a[:, 0] - at) * (b[:, 0] - at) < 0))
                        cut = np.insert(cut, k[0] + 1, (at, y), axis=0)
            self.outline[i] = resample(cut, 3.0, True)
            self.plain[i] = resample(self.plain[i], 3.0, True)
        self.ramps = []
        self.pads = []  ## 턱 앞 공터: 이름, 가운데, 안쪽 방향, 옆 방향, 높이
        for g in GATES:
            self.pads.append((g[0], np.array(g[2]), np.array(g[3], float), side_of(g[3]), gate_level(g)))
        self._make_flats()
        self._make_ramps()
        lines = {r[0]: r[3] for r in self.ramps}
        self.trails = [(main, wavy(curve([tuple(lines[p[0]][p[1], :2]) if isinstance(p[0], str) else p for p in pts]), main)) for main, pts in TRAILS]
        self.levels["Start"] = float(self.height(np.array([START], float), BEACH)[0])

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
        f += [(n, x, y, g, 4.0) for n, x, y, g, _ in PLATES] + [("Researcher", *RESEARCHER, FOREST, 5.0), ("Candy01", *GROUND_CANDIES["Candy01"], 3.0)]
        f += [(lake[0] + ("~%d" % k if k else ""), x, y, lake[1], r + 5.0) for lake in LAKES for k, (x, y, r) in enumerate(lake_spots(lake))]
        f += [(n, x, y, g, r * 1.11 + 2.5) for n, x, y, r, g in POOLS]
        f += [("Knoll" + n, x, y, g, knoll_reach(r, h) + 2.0) for n, x, y, r, g, h, _ in KNOLLS]
        fixed = {"LakeStream": 0.0, "LakeCliff": 0.0}
        for n, _, _, low, top, pts in _ramps():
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
        for _, _, width, line, _, _, low in self.ramps:  ## 언덕이 경사로를 뚫고 나오지 않게 깎는다
            if low == i:
                lo, hi = line[:, :2].min(0) - width - 8, line[:, :2].max(0) + width + 8
                at = np.flatnonzero(((pts > lo) & (pts < hi)).all(1))
                d, w = line_dist(pts[at], line[:, :2])
                floor = np.interp(w, np.arange(len(line)), line[:, 2]) - BASE[i] + 0.15 - 0.5 * np.clip(w / 4.0, 0, 1)
                on = w > 0.01
                at, d, floor = at[on], d[on], floor[on]
                z[at] = np.minimum(z[at], floor + 6.0 * smooth((d - width / 2 - 3.0) / 10.0))
        ## 비탈 밑동은 땅과 둥글게 잇는다. 길 바로 옆에서는 섞지 않아 길보다 솟지 않는다
        heap = self.bank(pts, i)[0] - BASE[i]
        soft = 4.0 * smooth(self.off_road / 4.0) + 1e-6
        mix = np.clip(0.5 + 0.5 * (heap - z) / soft, 0, 1)
        z = np.where(heap < -90, z, z + (heap - z) * mix + soft * mix * (1 - mix))
        for half, across, on in self._channel(pts, i):
            z = np.where(on & (across < half + 2.0), 0.0, z)
        for lake in LAKES:
            if lake[1] == i:
                depth, reach = lake_bowl(lake)
                z = z - depth * smooth(lake_basin(pts, lake) / reach)
        for _, x, y, rad, g in POOLS:
            if g == i:
                z = z - POOL_DEPTH * smooth(self.basin(pts, x, y, rad, True) / 2.0)
        for half, across, on in self._channel(pts, i):
            z = np.where(on & (across < half + CHANNEL_BANK), np.minimum(z, -CHANNEL_DEPTH * smooth((half + CHANNEL_BANK - across) / CHANNEL_BANK)), z)
        if i == BEACH:
            z = z + SEA_FLOOR * np.where(rim > 0, 0.0, np.clip(edge_dist(pts, self.plain[0]) / 20.0, 0, 1))
        return BASE[i] + z

    def ground(self, pts):
        """물체를 뺀 땅에서 가장 높은 면"""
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
        for n, main, width, low, top, pts in _ramps():
            line = curve(pts)
            if n in ("Beach", "Lake", "ForestTop"):  ## 절벽을 따라가면 곧아지기 쉬운 길
                line = wavy(line, True)
            line = relax(line)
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
            ## 비탈을 따라 감으므로 아래에서는 넓게, 위에서는 꼭대기 바로 옆으로 돈다
            r0, r1 = r + h / KNOLL_BANK + KNOLL_PATH / 2, r + KNOLL_PATH / 2
            turns = h / math.tan(math.radians(12.5)) / (math.pi * (r0 + r1))
            end = a0 + 360 * turns
            line = relax(curve(_spiral(x, y, r0, r1, a0, turns, 16) + [(x + k * math.cos(math.radians(end + a)), y + k * math.sin(math.radians(end + a)))
                                                                     for k, a in ((r - 0.5, 22), (r - 5, 48))], 1.0), 14)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            z0, z1 = self.levels["Knoll" + n], self.levels[n]
            arrive = s[np.argmax(np.hypot(line[:, 0] - x, line[:, 1] - y) < r)] - 2.5
            z = z0 - 0.15 + (z1 + 0.18 - z0) * np.clip(s / arrive, 0, 1) - 0.2 * np.clip((s - arrive - 4.0) / 2.0, 0, 1)
            ramps.append(("Knoll" + n, False, KNOLL_PATH, np.column_stack([line, z]), math.degrees(math.atan(h / arrive)), s[-1], g))

        self.ramps = ramps

    def bank(self, pts, i):
        """i번 고원 위에 쌓은 경사로·턱 앞 공터·언덕과 그 옆 비탈의 높이(없으면 -99), 길 종류(0 없음, 1 메인, 2 샛길)"""
        pts = np.asarray(pts, float)
        z, road = np.full(len(pts), -99.0), np.zeros(len(pts), int)
        exact = np.full(len(pts), np.nan)
        self.off_road = np.full(len(pts), 99.0)  ## 길·공터·언덕 꼭대기 가장자리까지의 거리
        for name, main, width, line, _, _, low in self.ramps:
            if low != i:
                continue
            steep = BANK if main else KNOLL_BANK
            limit = 40.0 if name == "Spiral" else 22.0
            reach = width / 2 + (line[:, 2].max() - BASE[i]) / steep + (limit if main else 2.0)
            at = np.flatnonzero(((pts > line[:, :2].min(0) - reach) & (pts < line[:, :2].max(0) + reach)).all(1))
            if not len(at):
                continue
            d, w = line_dist(pts[at], line[:, :2])
            near = np.interp(w, np.arange(len(line)), line[:, 2])
            at, d, w, near = (v[d < reach] for v in (at, d, w, near))
            across = d
            slope = np.full(len(at), -99.0)
            for k in range(0, len(at), 4000):  ## 위쪽 길의 비탈이 아래쪽 길 옆까지 내려오므로 가장 높은 것을 쓴다
                q = pts[at[k:k + 4000]]
                far = np.hypot(q[:, None, 0] - line[None, :, 0], q[:, None, 1] - line[None, :, 1])
                slope[k:k + 4000] = (line[:, 2] - steep * np.maximum(far - width / 2, 0)).max(1)
            if main:  ## 위 고원의 벽 쪽은 벽까지 평평하게 메워 절벽에 붙은 산길로 만든다
                wall = self.plain[i + 1]
                gap = lambda p: np.where(inside(p, wall), 0.0, edge_dist(p, wall))
                hit = np.flatnonzero(gap(line[:, :2]) == 0)
                stop = hit[0] if len(hit) else len(line)  ## 고원 안으로 들어간 끝부분은 뺀다
                d, w = line_dist(pts[at], line[:stop, :2])
                room = np.interp(w, np.arange(stop), gap(line[:stop, :2]))
                uphill = (room - gap(pts[at])) / np.maximum(d, 0.1)  ## 1이면 벽 쪽, 음수면 바깥쪽
                shelf = (uphill > 0) & (room < limit + 8.0) & (w > 0.01) & (w < stop - 1.01)
                level = np.interp(w, np.arange(len(line)), line[:, 2])
                slope[shelf] = np.maximum(slope[shelf], (level - steep * np.maximum(d - width / 2, 0) * np.maximum(smooth((room - limit) / 8.0), 1.0 - smooth(uphill / 0.4)) - steep * np.maximum(d - room - 1.0, 0) * np.maximum(smooth((gap(pts[at]) - 5.0) / 6.0), smooth((d - room - 9.0) / 5.0)))[shelf])
            z[at] = np.maximum(z[at], slope)
            on = across < width / 2 + 0.01
            self.off_road[at] = np.minimum(self.off_road[at], np.maximum(across - width / 2, 0))
            exact[at[on]] = near[on]
            road[at[on]] = 1 if main else 2
        for g, (_, p, d, t, level) in zip(GATES, self.pads):
            if g[1] - 1 == i:
                a, b = (pts - p) @ d, (pts - p) @ t
                away = np.hypot(np.maximum(np.abs(b) - GATE_HALF, 0), np.maximum(np.maximum(a - 1.0, -GATE_DEPTH - a), 0))
                z = np.maximum(z, level - BANK * away)
                on = away < 0.01
                self.off_road = np.minimum(self.off_road, away)
                road[on], exact[on] = 1, level
        for n, x, y, r, g, _, _ in KNOLLS:
            if g == i:
                away = np.maximum(np.hypot(pts[:, 0] - x, pts[:, 1] - y) - r, 0)
                z = np.maximum(z, self.levels[n] - KNOLL_BANK * away)
                on = away < 0.01
                self.off_road = np.minimum(self.off_road, away)
                road[on], exact[on] = 0, np.nan
        on = ~np.isnan(exact)
        self.buried = float(np.max(z[on] - exact[on], initial=0.0))  ## 다른 비탈이 길을 덮은 정도
        z[on] = exact[on]
        return z, road

    def check(self):
        """길·물·물체가 서로 겹치거나 고원 밖으로 나가지 않는지. 문제 목록을 준다"""
        bad = []
        roads = [("길 %d" % k, line, MAIN_HALF if main else SIDE_HALF, main) for k, (main, line) in enumerate(self.trails)]
        roads += [("경사로 " + r[0], r[3][:, :2], r[2] / 2, r[1]) for r in self.ramps]
        ends = np.array([r[3][j, :2] for r in self.ramps for j in (0, -1)] + [p for _, p, *_ in self.pads])

        def edge(p):
            d = np.min([edge_dist(p, self.outline[i]) for i in range(1, 7)], axis=0)
            beach = ~inside(p, self.outline[1])
            d[beach] = np.minimum(d[beach], edge_dist(p[beach], self.plain[0]))
            d[~inside(p, self.plain[0])] = -1
            return d
        for name, line, half, main in roads[:len(self.trails)]:
            skip = np.min([np.hypot(*(line - e).T) for e in ends], axis=0) < 20
            if name in ("길 0", "길 10"):
                skip |= np.hypot(*(line - START).T) < 25  ## 바닷가에서 시작한다
            d = np.where(skip, 99, edge(line)) - half
            if d.min() < 1.5:
                bad.append("%s 가장자리 여유 %.1f %s" % (name, d.min(), line[d.argmin()].round()))
            lay = np.max([np.where(inside(line, self.outline[i]), i, 0) for i in range(7)], axis=0)
            for i in set(lay.tolist()):
                p = line[(lay == i) & ~skip]
                if len(p):
                    over = self.bank(p, i)[0] - self._natural(p, i)[0] - BASE[i]
                    if over.max() > 0.8:
                        bad.append("%s 비탈에 묻힘 %.1f %s" % (name, over.max(), p[over.argmax()].round()))
        for r in self.ramps:
            self.bank(r[3][:, :2], r[6])
            if self.buried > 1.2:
                bad.append("경사로 %s 다른 비탈이 덮음 %.1f" % (r[0], self.buried))
        spots = [(lake[0], x, y, r + 2.0, 5.0) for lake in LAKES for x, y, r in lake_spots(lake)]
        spots += [(n, x, y, r * 1.11, 3.0) for n, x, y, r, _ in POOLS]
        spots += [(n, x, y, 2.2, 0.5) for n, x, y, *_ in PILLARS if n not in ("Candy03", "Candy05", "Candy06")] + [(n, x, y, 3.6, 0.5) for n, x, y, _ in HUTS]
        spots += [(n, x, y, 1.5, 0.0) for n, x, y, *_ in PLATES] + [(n, x, y, 6.0, 0.0) for n, x, y, *_ in CAVES]
        spots += [("Spire%d" % k, x, y, r, 1.0) for k, (x, y, r, _) in enumerate(SPIRES)]
        spots += [("Knoll" + n, x, y, knoll_reach(r, h), 0.0) for n, x, y, r, _, h, _ in KNOLLS]
        water = {n for n, *_ in LAKES + POOLS}
        falls = ("LakeSmallFall", "LakeStream", "LakeFall", "LakeCliff")
        for k, (n, x, y, r, gap) in enumerate(spots):
            p = np.array([[x, y]], float)
            for name, line, half, main in roads:
                d = line_dist(p, line)[0][0] - r - half
                if d < gap and not name.endswith(n) and (main or n in water or n.startswith(("Spire", "Cave"))):
                    bad.append("%s - %s 거리 %.1f" % (n, name, d))
            for m, x2, y2, r2, _ in spots[:k]:
                if n != m and not (n in falls and m in falls) and math.hypot(x - x2, y - y2) < r + r2 + 1.0:
                    bad.append("%s - %s 겹침 %.1f" % (n, m, math.hypot(x - x2, y - y2) - r - r2))
            if not n.startswith("Spire") and n not in FALL_LAKES:  ## 폭포 아래 호수는 절벽에 붙는다
                d = float(edge(p)[0]) - r
                if d < (0.0 if n in falls else 1.5):
                    bad.append("%s 가장자리 여유 %.1f" % (n, d))
                i = max(k for k in range(7) if inside(p, self.outline[k])[0]) if inside(p, self.plain[0])[0] else 0
                if not n.startswith("Knoll"):
                    ring = np.array([(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, 6.28, 16)])
                    over = float((self.bank(ring, i)[0] - self._natural(ring, i)[0] - BASE[i]).max())
                    if over > 1.0:
                        bad.append("%s 비탈에 묻힘 %.1f" % (n, over))
        for lake in LAKES:
            if lake[0] in FALL_LAKES:
                (fx, fy), half = FALL_LAKES[lake[0]], next(c[3] for c in CHANNELS if c[1] == FALL_LAKES[lake[0]])
                foot = np.array([(x, fy - 0.3) for x in np.linspace(fx - half, fx + half, 9)])
                deep = self.levels[lake[0]] + LAKE_WATER - self.height(foot, lake[1])
                if deep.min() < 0.5:
                    bad.append("%s 폭포 밑 물 깊이 %.2f" % (lake[0], deep.min()))
        for r in self.ramps:
            way = np.gradient(r[3][:, :2], axis=0)
            turn = np.abs(np.diff(np.unwrap(np.arctan2(way[:, 1], way[:, 0]))))
            radius = (np.hypot(*np.diff(r[3][:, :2], axis=0).T) / np.maximum(turn, 1e-9)).min()
            if radius < r[2] / 2 + (3.0 if r[1] else 1.0):
                bad.append("경사로 %s 너무 급하게 꺾임 %.1f" % (r[0], radius))
        for i in range(1, 7):
            if not inside(self.plain[i], self.plain[i - 1]).all():
                bad.append("%s 고원이 아래 고원 밖으로 나감" % NAMES[i])
        depth = SEA_LEVEL - self.levels["Start"]
        if not 0.25 < depth < 0.6:
            bad.append("시작 장소 물 깊이 %.2f" % depth)
        return bad
