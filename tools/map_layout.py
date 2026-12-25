"""두 번째 섬 설계 (기획서 섬 구성 > 그린 지도 섬): 사용자가 그린 docs/map/island_template_2.png의 선을 따라 땅 높이를 계산한다. numpy, pillow 필요.
build_island_02.py(Blender 모델)와 build_level_02.py(레벨 씬·지도 텍스처)가 함께 읽는다.

검은 선은 절벽이다. 아래 점들은 어느 선인지 고르는 길잡이이고, 실제 모양은 그림의 획을 따라간다(trace).
땅 높이는 길·강·HEIGHTS의 높이를 절벽을 넘지 않게 번지게 해 채운다. 그래서 절벽 선이 끝나는 곳은 비탈이 된다.
좌표: (x 동쪽, y 북쪽, z 위). Godot에서는 (x, z, -y).
"""
import hashlib
import heapq
import math
import os
import tempfile

import numpy as np
try:
    from PIL import Image
except ImportError:  ## Blender의 파이썬에는 없다. 계산해 둔 결과만 읽는다
    Image = None

import island_layout as L

MAP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "map", "island_template_2.png")
HALF, CELL = 640, 2.0
N = int(2 * HALF / CELL)
WALL = 0.35  ## 절벽 선에서 윗모서리·아랫모서리까지의 가로 거리
RIVER_DEPTH, WATER_DROP = 1.8, 0.3
RIVER_HALF = {"Outlet": (8.5, 8.5), "Main": (8.5, 3.0), "Creek": (3.5, 3.5)}  ## 강의 반폭 (상류, 하류). 내려올수록 좁아진다
PATH_HALF = 5.0
LAKE_DEPTH = 3.0

## ---- 높이 기준 (구역 경계의 턱은 에너지 3, 6, 10)
BEACH_Z = 2.0
LAND_GATE = BEACH_Z + L.rise(3)
PLATEAU_FOOT = 74.3
PLATEAU = PLATEAU_FOOT + L.rise(6)
SUMMIT = PLATEAU + L.rise(10)
LAKE_Z, CRATER_Z = 90.0, 26.0
SPRING_Z, MOUTH_Z, CREEK_MOUTH_Z = 70.0, 11.5, 12.0  ## 큰 강의 폭포 밑과 바다로 떨어지기 직전, 북쪽 개울의 끝

## ---- 절벽 (검은 선)
WALLS = {
    "CoastEast": [(402, 370), (456, 300), (512, 128), (504, 0), (464, -168), (432, -248), (366, -360), (292, -440)],
    "CoastWest": [(-472, -202), (-484, -148), (-500, -136), (-498, -88), (-484, -40), (-458, -26), (-464, 8), (-400, 28), (-356, 20), (-342, 4), (-228, 2), (-229, -16), (-192, -10), (-96, 16)],
    "GiantFall": [(-109, -14), (-80, 20), (-48, 88), (-28, 166)],
    "CoastNorth": [(-38, 158), (-116, 234), (-118, 250), (-106, 258), (-154, 269), (-240, 356), (-288, 404), (-294, 488), (-276, 524), (-240, 546), (-112, 560), (-24, 554), (96, 534)],
    "SouthCliff": [(-472, -202), (-448, -256), (-424, -288), (-408, -292), (-384, -336), (-256, -408), (-80, -450), (104, -472), (224, -460), (292, -440)],
    "NorthCliff": [(96, 534), (160, 516), (304, 456), (360, 412), (402, 370)],
    "RingGate": [(-435, -232), (-428, -205), (-408, -228), (-406, -256), (-410, -288)],
    "Ledge": [(-484, -150), (-472, -124), (-436, -110), (-392, -140), (-364, -188), (-336, -228)],
    "RingWest": [(-458, -26), (-376, -58), (-352, -40), (-342, 4)],
    "ValleyWest": [(-342, 4), (-312, -60), (-288, -112), (-256, -132), (-246, -224), (-214, -274)],
    "HalfRing": [(-310, -62), (-276, -64), (-244, -40), (-227, 0)],
    "ValleyEast": [(-192, -10), (-162, -56), (-162, -94), (-168, -120), (-179, -158), (-186, -192), (-172, -236), (-118, -294)],
    "PlateauSouth": [(-190, -13), (-152, -68), (-80, -120), (16, -144), (104, -132), (192, -96), (228, -56), (236, -30)],
    "Strip": [(-312, -246), (-306, -296), (-264, -352), (-192, -372), (-80, -386), (-32, -404), (-8, -444), (-24, -456)],
    "HillSouth": [(68, -389), (152, -394), (200, -408), (221, -436), (208, -462)],
    "HillEast": [(366, -360), (312, -370), (286, -332), (312, -288), (372, -236), (388, -184), (400, -108), (430, -102), (462, -144), (464, -184)],
    "RingEast": [(362, -241), (344, -244), (318, -224), (332, -184), (360, -174), (382, -184)],
    "Mound": [(-36, -157), (-70, -168), (-75, -200), (-56, -226), (-24, -232), (-10, -192), (-24, -160), (-36, -157)],
    "MoundEast": [(224, -102), (168, -116), (144, -160), (160, -184), (208, -188), (256, -148), (256, -112), (224, -102)],
    "Summit": [(124, 140), (72, 112), (46, 80), (80, 40), (160, -40), (192, -52), (256, -28), (300, 16), (308, 56), (288, 112), (248, 138), (184, 142), (124, 140)],
    "StepEast": [(298, 81), (328, 78), (350, 44), (332, 12), (302, 10)],
    "Peak": [(184, 114), (136, 92), (132, 56), (160, 0), (208, -12), (256, 4), (268, 48), (252, 96), (224, 112), (184, 114)],
    "PlateauNorth": [(-106, 258), (-52, 260), (40, 256), (128, 232), (192, 192), (226, 139)],
    "Hook": [(262, 266), (168, 288), (112, 308), (94, 336), (128, 368), (232, 376), (304, 340), (384, 248), (428, 128), (442, 0), (430, -102)],
    "CraterOut": [(-188, 557), (-220, 504), (-218, 452), (-184, 392), (-116, 346), (-46, 342)],
    "CraterIn": [(-130, 533), (-168, 520), (-186, 472), (-144, 404), (-64, 386), (0, 416), (-6, 464)],
    "CraterEast": [(44, 506), (48, 440), (36, 388), (14, 362)],
    "RingNorth": [(-252, 534), (-284, 496), (-276, 468), (-248, 457), (-230, 504), (-236, 528), (-252, 534)],
}
## 걸어서 바다로 들어가는 모래밭의 물가
BEACHES = {
    "South": [(292, -440), (294, -472), (224, -524), (144, -530), (0, -516), (-176, -496), (-360, -432), (-456, -344), (-490, -280), (-472, -202)],
    "North": [(96, 534), (96, 548), (140, 555), (232, 532), (336, 492), (424, 408), (402, 370)],
}
RIVERS = {  ## 파란 선 (상류 → 하류)
    "Outlet": [(-50, -70), (-76, -124)],
    "Main": [(-76, -124), (-102, -200), (-88, -240), (0, -296), (104, -306), (208, -288), (280, -232), (344, -136), (366, 0), (344, 136), (264, 236), (192, 268), (80, 300), (74, 344), (128, 384), (208, 388), (320, 332), (408, 224), (444, 96), (446, -24), (472, -88), (488, -104)],
    "Creek": [(-76, 496), (-40, 498), (-16, 524), (-27, 555)],
}
LAKES = {  ## 파란 면의 테두리
    "Lake": [(-12, 176), (56, 174), (124, 141), (72, 112), (48, 80), (80, 44), (136, -30), (92, -76), (24, -90), (-48, -72), (-96, -40), (-102, -14), (-80, 20), (-48, 88), (-26, 168), (-12, 176)],
    "Crater": [(-120, 507), (-146, 480), (-120, 444), (-48, 422), (-28, 452), (-64, 492), (-120, 507)],
}
## 길 (연두 선)과 다리(보라 선). 점마다 높이, None이면 앞뒤에서 이어 채운다
PATHS = {
    "Beach": [((100, -499), 1.6), ((-80, -476), None), ((-256, -428), None), ((-360, -400), None), ((-448, -336), None), ((-464, -280), None), ((-458, -242), BEACH_Z)],
    "Ledge": [((-451, -237), LAND_GATE), ((-452, -176), 16), ((-420, -152), 20), ((-376, -184), 25), ((-348, -254), 28), ((-340, -302), 24)],
    "West": [((-348, -254), 28), ((-308, -212), 32), ((-304, -204), 33), ((-300, -176), 32), ((-320, -128), 29), ((-354, -98), 25)],
    "South": [((-304, -204), 33), ((-272, -236), 35), ((-248, -280), 38), ((-192, -312), 42), ((-80, -340), 50), ((-20, -364), 56), ((24, -404), 61), ((88, -436), 66), ((160, -440), 69), ((204, -426), 70)],
    "Middle": [((-20, -364), 56), ((24, -340), 60), ((42, -320), "Main"), ((52, -274), "Main"), ((56, -232), None), ((92, -198), None), ((208, -206), None), ((280, -176), None), ((308, -112), None), ((328, -56), None), ((352, -34), "Main"),
               ((384, -26), "Main"), ((408, 32), None), ((412, 96), None), ((384, 192), None), ((344, 240), None), ((298, 234), "Main"), ((254, 219), "Main"), ((160, 248), None), ((80, 280), None), ((16, 308), 68), ((-36, 312), 72), ((-52, 288), 73.5), ((-52, 265), PLATEAU_FOOT)],
    "North": [((16, 308), 68), ((28, 348), 62), ((64, 408), 52), ((120, 434), None), ((224, 434), None), ((342, 398), 11.5), ((358, 410), LAND_GATE)],
    "PlateauNorth": [((-50, 254), PLATEAU), ((-48, 248), None), ((0, 224), None), ((80, 204), None), ((136, 180), None), ((162, 158), None), ((178, 148), PLATEAU)],
    "Summit": [((178, 136), SUMMIT), ((164, 130), 122.5), ((112, 100), 127), ((108, 76), 130), ((132, 48), 134), ((152, 50), 137.5)],
    "SummitWest": [((132, 48), 134), ((116, 52), 132), ((116, 24), 129), ((144, -12), 124), ((160, -30), SUMMIT), ((166, -37), SUMMIT)],
    "PlateauSouth": [((160, -48), PLATEAU), ((156, -60), PLATEAU), ((128, -82), None), ((40, -104), None), ((-26, -106), 92), ((-46, -102), "Outlet"), ((-86, -78), "Outlet"), ((-120, -58), 92)],
    "East": [((302, -356), 70), ((352, -312), 71), ((392, -264), 72), ((412, -200), 73)],
}
BRIDGES = [("Middle", "Main"), ("PlateauSouth", "Outlet")]  ## 이 길이 이 강을 건너는 곳마다 다리
LONG_BRIDGE = ((202, -425), (304, -358))
GATES = [  ## 뛰어 넘는 자리 (주황 선): 에너지, 아래, 위
    (3, (-461, -244), (-448, -235)), (3, (366, 421), (355, 407)), (6, (-52, 268), (-50, 252)), (10, (178, 150), (178, 134)), (10, (158, -50), (168, -38)),
]
START = (160, -500)

## 선과 화살표를 보고 정한 땅 높이. 화살표가 가리키는 쪽이 높다
HEIGHTS = [
    ((240, -496), 1.8), ((80, -496), 1.8), ((264, -460), 2.0), ((160, 540), 1.8), ((280, 492), 2.0), ((372, 430), 2.0), ((410, 394), 1.5),
    ((-422, -250), 33), ((-396, -254), 20), ((-380, -256), 24), ((-488, -92), 12), ((-470, -64), 12.5), ((-460, -108), 14), ((-400, -80), 19), ((-364, -128), 24), ((-400, -12), 40), ((-432, -8), 38),
    ((-316, -104), 30), ((-280, -160), 33), ((-240, -84), 19), ((-280, -84), 20), ((-204, -160), 24), ((-204, -224), 31), ((-208, -30), 13), ((-276, -32), 11),
    ((-142, -128), 66), ((-152, -208), 62), ((-88, -296), 57), ((0, -168), 68), ((104, -160), 63), ((240, -84), 52), ((288, -40), 48), ((-42, -192), 80), ((200, -148), 77),
    ((-240, -388), 22), ((-80, -428), 26), ((-28, -436), 28), ((-240, -332), 39), ((-32, -388), 54), ((28, -452), 58), ((80, -458), 66), ((192, -448), 70),
    ((240, -392), 44), ((160, -352), 54), ((248, -436), 36), ((304, -408), 34), ((256, -320), 50),
    ((336, -344), 70), ((424, -160), 75), ((432, -124), 73), ((352, -208), 58), ((296, -216), 47), ((392, -132), 44), ((476, -148), 22),
    ((200, 52), 160), ((240, 80), 150), ((200, 8), 150), ((288, 56), 127), ((256, 124), 125), ((240, -20), 125), ((328, 44), 84), ((364, 88), 47),
    ((68, 80), 124), ((100, 96), 125), ((108, 20), 123),
    ((0, -128), 94.5), ((104, -112), 94.5), ((200, -74), 95), ((-144, -54), 95), ((-88, 240), 95), ((40, 236), 95), ((160, 192), 95), ((208, 154), 95), ((-80, 208), 95), ((216, -56), 95),
    ((40, 276), 65), ((208, 216), 44), ((256, 160), 45), ((272, 120), 46), ((-120, 288), 69), ((-160, 296), 63), ((-240, 380), 61), ((-270, 432), 58), ((-256, 496), 74), ((-220, 536), 56),
    ((-203, 480), 42), ((-160, 384), 42), ((-80, 364), 44), ((-16, 364), 52), ((-16, 332), 65), ((24, 440), 40), ((28, 496), 34), ((60, 440), 52), ((80, 496), 44),
    ((160, 500), 34), ((280, 450), 24), ((-166, 460), 30), ((-40, 400), 30), ((-136, 512), 29), ((-80, 540), 27), ((16, 536), 27), ((-152, 544), 33),
    ((128, 340), 49), ((200, 336), 53), ((320, 280), 53), ((392, 160), 46), ((424, -16), 47), ((480, 120), 21), ((492, 0), 18), ((440, 288), 25),
]


## 언덕: 가운데, 반지름, 높이. 절벽에 닿지 않게 둔다 (기획서 섬 구성 > 그린 지도 섬)
HILLS = [
    ((116, 424), 56, 17), ((240, 412), 40, 13), ((-137, 309), 41, 17), ((-195, 355), 33, 13), ((-243, 405), 33, 13), ((50, 320), 46, 13),  ## 북
    ((158, 331), 40, 16), ((240, 321), 46, 20), ((307, 273), 38, 14),
    ((-315, -161), 50, 19), ((-375, -99), 38, 14), ((-449, -75), 35, 5), ((-257, -281), 38, 13), ((-353, -300), 40, 12), ((-387, -15), 34, 12),  ## 서
    ((43, -195), 49, 20), ((151, -221), 36, 14), ((110, -270), 44, 16), ((-125, -171), 50, 17), ((-95, -258), 40, 14), ((-180, -322), 48, 14), ((-29, -320), 54, 17),  ## 남
    ((223, -262), 54, 19), ((150, -330), 38, 6), ((33, -423), 40, 14), ((105, -435), 34, 11),
    ((286, 158), 38, 16), ((300, -90), 40, 17), ((335, 195), 45, 15), ((297, -161), 38, 14), ((385, 90), 42, 13),  ## 동
    ((415, 290), 38, 14), ((462, 211), 34, 13), ((480, 130), 30, 12), ((480, 55), 32, 12), ((427, -159), 33, 12), ((345, -317), 38, 12),
    ((-29, 213), 37, 11), ((67, 213), 34, 9), ((151, -77), 30, 8),  ## 고원
]
## 골짜기: 가운데 선, 반폭, 깊이
VALLEYS = [
    ([(-220, -55), (-222, -100), (-214, -165), (-198, -222), (-194, -238)], 30, 11),
    ([(70, 490), (140, 487), (215, 465), (285, 432)], 28, 13),
    ([(140, -368), (195, -372), (250, -385), (280, -402)], 36, 16),
    ([(-300, -345), (-200, -385), (-110, -404)], 22, 9),
]


def _masks():
    """그림의 획을 색마다 나눈다 (1m 한 칸, [행 = 북쪽부터])"""
    a = np.asarray(Image.open(MAP).convert("RGB")).astype(int)[:2560, :2560]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    blue = (b > 180) & (r < 90) & (g < 150)
    wall = (a.max(2) < 100) | ((r > 190) & (g < 180) & (b < 90) & (r - g > 60))  ## 검정, 빨강, 주황
    lime = (g > 170) & (r > 80) & (r < 170) & (b < 90)
    small = lambda m: m.reshape(1280, 2, 1280, 2).any(3).any(1)
    blue, wall, lime = small(blue), small(wall), small(lime)
    near = blue.copy()
    for ax in (0, 1):
        for k in (-1, 1):
            near &= np.roll(blue, k, ax)
    return {"wall": wall, "blue": blue, "lime": lime, "shore": blue & ~near}


def _trace(mask, points):
    """점들을 차례로 잇는 획을 따라간다. 획이 끊긴 곳은 곧게 건넌다"""
    ## 획의 가운데일수록 싸다
    full = mask.astype(float)
    core = full.copy()
    for ax in (0, 1):
        core = (np.roll(core, 1, ax) + core + np.roll(core, -1, ax)) / 3
    cost = np.where(mask, 1.6 - core, 9.0)
    grid = [(int(np.clip(HALF - y, 0, 1279)), int(np.clip(x + HALF, 0, 1279))) for x, y in points]
    line = []
    for k, (a, b) in enumerate(zip(grid, grid[1:])):
        for near in ([a] if k == 0 else []) + [b]:  ## 길잡이 점을 가까운 획 위로 옮긴다
            r0, c0 = max(near[0] - 9, 0), max(near[1] - 9, 0)
            hit = np.argwhere(mask[r0:near[0] + 10, c0:near[1] + 10])
            if len(hit):
                h = hit[((hit + (r0, c0) - near) ** 2).sum(1).argmin()] + (r0, c0)
                if near is a:
                    a = tuple(map(int, h))
                else:
                    b = tuple(map(int, h))
        if line:
            a = line[-1]
        best, back, heap = {a: 0.0}, {}, [(0.0, a)]
        while heap:
            d, at = heapq.heappop(heap)
            if at == b:
                break
            if d > best[at]:
                continue
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    n = (at[0] + dr, at[1] + dc)
                    if (dr or dc) and 0 <= n[0] < 1280 and 0 <= n[1] < 1280:
                        e = d + cost[n] * (1.4142 if dr and dc else 1.0)
                        if e < best.get(n, 1e18):
                            best[n], back[n] = e, at
                            heapq.heappush(heap, (e, n))
        part = [b]
        while part[-1] != a:
            part.append(back[part[-1]])
        line += part[::-1][1 if line else 0:]
    ## 조금 비켜 놓는다. 절벽이 격자 칸의 한가운데를 정확히 지나면 막았는지 알 수 없다
    return np.array([(c + 0.5137 - HALF, HALF - r - 0.4929) for r, c in line], float)


def _smooth_line(line, step, sigma=4.0, closed=False):
    """1m 간격 점을 부드럽게 하고 step 간격으로 다시 나눈다. 열린 선의 끝은 그대로"""
    k = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
    w = np.exp(-0.5 * (k / sigma) ** 2)
    w /= w.sum()
    p = line[:-1] if closed else line
    if closed:
        big = np.vstack([p[-len(k):], p, p[:len(k)]])
        out = np.stack([np.convolve(big[:, c], w, "same") for c in (0, 1)], 1)[len(k):-len(k)]
        out = np.vstack([out, out[:1]])
    else:
        m = min(len(k), len(p) - 1)
        big = np.vstack([2 * p[0] - p[m:0:-1], p, 2 * p[-1] - p[-2:-m - 2:-1]])
        out = np.stack([np.convolve(big[:, c], w, "same") for c in (0, 1)], 1)[m:m + len(p)]
    s = length(out)
    t = np.linspace(0, s[-1], max(3, int(round(s[-1] / step)) + 1))
    out = np.stack([np.interp(t, s, out[:, c]) for c in (0, 1)], 1)
    if closed:
        out[-1] = out[0]
    return out


def length(line):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])


def near_dist(pts, line, far):
    """line_dist와 같지만 far보다 먼 점은 재지 않고 1e6으로 둔다"""
    d, k = np.full(len(pts), 1e6), np.zeros(len(pts))
    on = np.flatnonzero(((pts > line.min(0) - far) & (pts < line.max(0) + far)).all(1))
    d[on], k[on] = L.line_dist(pts[on], line)
    return d, k


def normals(line, closed=False):
    """선의 왼쪽"""
    if closed:
        way = np.roll(line[:-1], -1, 0) - np.roll(line[:-1], 1, 0)
        way = np.vstack([way, way[:1]])
    else:
        way = np.gradient(line, axis=0)
    return np.stack([-way[:, 1], way[:, 0]], 1) / np.maximum(np.hypot(*way.T), 1e-9)[:, None]


def lake_side(line, back=8.0):
    """강이 시작하는 점에서 호수 안쪽으로 back(m) 들어간 점들"""
    way = line[0] - line[1]
    return line[0] + way / np.hypot(*way) * np.linspace(back, 1.0, 8)[:, None]


def crosses(p, q, a, b):
    """선분 p-q와 a-b가 만나는지 (서로 곱해지는 배열)"""
    side = lambda o, u, v: (u[..., 0] - o[..., 0]) * (v[..., 1] - o[..., 1]) - (u[..., 1] - o[..., 1]) * (v[..., 0] - o[..., 0])
    return (side(a, b, p) * side(a, b, q) < 0) & (side(p, q, a) * side(p, q, b) < 0)


def _spread(value, fixed, open_x, open_y, rounds):
    """fixed 칸의 높이를 절벽(open이 False인 이웃 사이)을 넘지 않게 번지게 한다"""
    right = np.pad(open_x, ((0, 0), (0, 1))).astype(float)
    left = np.pad(open_x, ((0, 0), (1, 0))).astype(float)
    down = np.pad(open_y, ((0, 1), (0, 0))).astype(float)
    up = np.pad(open_y, ((1, 0), (0, 0))).astype(float)
    total = np.maximum(right + left + up + down, 1e-9)
    alone = (right + left + up + down) == 0
    free = ~fixed & ~alone
    rows, cols = np.indices(value.shape)
    colors = [free & ((rows + cols) % 2 == k) for k in (0, 1)]
    big = np.zeros((value.shape[0] + 2, value.shape[1] + 2))
    big[1:-1, 1:-1] = value
    mid = big[1:-1, 1:-1]
    for _ in range(rounds):
        for on in colors:
            new = (big[1:-1, 2:] * right + big[1:-1, :-2] * left + big[2:, 1:-1] * down + big[:-2, 1:-1] * up) / total
            mid[on] += 1.85 * (new - mid)[on]
    return mid.copy()


class Island:
    def __init__(self):
        masks = _masks()
        self.masks = masks
        closed = lambda pts: pts[0] == pts[-1]
        self.walls = {n: _smooth_line(_trace(masks["wall"], pts), 3.0, 3.0, closed(pts)) for n, pts in WALLS.items()}
        self.beaches = {n: _smooth_line(_trace(masks["wall"], pts), 4.0, 5.0) for n, pts in BEACHES.items()}
        self._join()
        self.lakes = {n: _smooth_line(_trace(masks["shore"], pts), 3.0, 4.0, True) for n, pts in LAKES.items()}
        self._fit_lake()
        self._make_rivers()
        self._make_paths()
        self._open_peak()
        self._make_height()
        self._make_bridges()

    ## ---- 선
    def _join(self):
        """맞닿는 선의 끝을 정확히 잇는다"""
        w, b = self.walls, self.beaches
        def pin(line, end, to):
            shift = np.array(to) - line[end]
            s = length(line)
            fade = np.clip(1 - (s if end == 0 else s[-1] - s) / 20.0, 0, 1)
            line += shift * fade[:, None]
        pin(w["GiantFall"], 0, w["CoastWest"][-1] + (w["GiantFall"][0] - w["CoastWest"][-1]) * 0.5)
        pin(w["CoastWest"], -1, w["GiantFall"][0])
        pin(w["CoastNorth"], 0, w["GiantFall"][-1])
        for k, end, to in (("SouthCliff", 0, w["CoastWest"][0]), ("SouthCliff", -1, w["CoastEast"][-1]), ("NorthCliff", 0, w["CoastNorth"][-1]), ("NorthCliff", -1, w["CoastEast"][0])):
            pin(w[k], end, to)
        pin(b["South"], 0, w["CoastEast"][-1]); pin(b["South"], -1, w["CoastWest"][0])
        pin(b["North"], 0, w["CoastNorth"][-1]); pin(b["North"], -1, w["CoastEast"][0])
        ## 다른 선에 닿는 끝은 그 선까지 늘인다
        for n, line in w.items():
            if n in ("CoastEast", "CoastWest", "GiantFall", "CoastNorth", "SouthCliff", "NorthCliff") or np.allclose(line[0], line[-1]):
                continue
            for end in (0, -1):
                others = np.vstack([o[:, :2] for m, o in w.items() if m != n])
                d = np.hypot(*(others - line[end]).T)
                if d.min() < 11.0:
                    pin(line, end, others[d.argmin()])
        ring = [w["CoastEast"], b["South"], w["CoastWest"], w["GiantFall"], w["CoastNorth"], b["North"]]
        self.coast = np.vstack([r[:-1] for r in ring])[::-1]  ## 반시계

    def _fit_lake(self):
        """큰 호수의 물가를 초대형 폭포 선과 정상 절벽에 붙인다"""
        lake, fall, summit = self.lakes["Lake"][:-1], self.walls["GiantFall"], self.walls["Summit"]
        near = L.line_dist(lake, fall)[0] < 26.0
        first = np.flatnonzero(near & ~np.roll(near, 1))
        assert len(first) == 1, "호수가 폭포 선에 한 번만 닿아야 함"
        lake = np.roll(lake, -first[0], 0)
        rest = lake[near.sum():]
        d, k = L.line_dist(rest, summit)
        i = np.minimum(k.astype(int), len(summit) - 2)
        foot = summit[i] + (summit[i + 1] - summit[i]) * (k - i)[:, None]
        middle = np.array((-10.0, 20.0))
        inward = (middle - foot) / np.hypot(*(middle - foot).T)[:, None]
        rest = np.where((d < 10.0)[:, None], foot + inward * 0.6, rest)
        if np.hypot(*(rest[-1] - fall[0])) > np.hypot(*(rest[-1] - fall[-1])):
            fall = fall[::-1]
        self.lakes["Lake"] = np.vstack([fall, rest, fall[:1]])

    def in_lake(self, n, pts):
        """호수 안인지. 물가가 정상 절벽에 붙어 있어 절벽 안쪽은 뺀다"""
        return L.inside(pts, self.lakes[n][:-1]) & ~L.inside(pts, self.walls["Summit"][:-1])

    def _segments(self):
        self.seg_a = np.vstack([w[:-1] for w in self.walls.values()])
        self.seg_b = np.vstack([w[1:] for w in self.walls.values()])

    def wall_dist(self, pts):
        return np.min([near_dist(pts, w, 25.0)[0] for w in self.walls.values()], axis=0)

    def _make_rivers(self):
        self.rivers = {}
        land = [w for n, w in self.walls.items()]
        for n, pts in RIVERS.items():
            line = _smooth_line(_trace(self.masks["blue"], pts), 3.0, 8.0)
            ## 절벽에 붙은 곳은 강 폭만큼 비켜 놓는다. 절벽을 넘는 양 끝은 그대로 둔다
            half = lambda s: np.interp(s / s[-1], (0, 1), RIVER_HALF[n])
            for _ in range(40):
                s = length(line)
                hold = np.clip((np.minimum(s, s[-1] - s) - 12.0) / 25.0, 0, 1)
                push = np.zeros_like(line)
                for w in land:
                    d, at = L.line_dist(line, w)
                    k = np.minimum(at.astype(int), len(w) - 2)
                    foot = w[k] + (w[k + 1] - w[k]) * (at - k)[:, None]
                    push += (line - foot) / np.maximum(d, 0.5)[:, None] * np.maximum(half(s) + 5.0 - d, 0)[:, None]
                line = line + push * hold[:, None] * 0.5
                line[1:-1] = line[1:-1] * 0.5 + (line[2:] + line[:-2]) * 0.25
            line = _smooth_line(L.resample(line, 1.0), 3.0, 3.0)
            self.rivers[n] = {"line": line}
        ## 호수 물가에서 시작해 절벽 끝까지
        def cut(line, wall, lake=None):
            if lake is not None:
                line = line[np.argmax(~L.inside(line, lake[:-1])):]
            hit = [k for k in range(len(line) - 1) if crosses(line[k], line[k + 1], wall[:-1], wall[1:]).any()]
            return line[:hit[-1] + 1] if hit else line
        extend = lambda line: np.vstack([line, line[-1] + (line[-1] - line[-3]) / np.hypot(*(line[-1] - line[-3])) * np.arange(3, 25, 3)[:, None]])
        r = self.rivers
        south = self.walls["PlateauSouth"]
        r["Outlet"]["line"] = cut(extend(r["Outlet"]["line"]), south, self.lakes["Lake"])
        r["Creek"]["line"] = cut(extend(r["Creek"]["line"]), self.walls["CoastNorth"], self.lakes["Crater"])
        main = cut(extend(r["Main"]["line"]), self.walls["CoastEast"])
        hit = [k for k in range(20) if crosses(main[k], main[k + 1], south[:-1], south[1:]).any()]
        r["Main"]["line"] = main[(hit[-1] + 1 if hit else 0):]
        for n, top, low in (("Outlet", LAKE_Z - 0.03, LAKE_Z - 0.5), ("Main", SPRING_Z, MOUTH_Z), ("Creek", CRATER_Z - 0.03, CREEK_MOUTH_Z)):
            s = length(r[n]["line"])
            flat = 0.0 if n == "Main" else 8.0  ## 호수를 나서는 곳은 호수 높이. 바로 낮아지면 호수 가장자리가 강둑 위로 드러난다
            r[n].update(s=s, z=top + (low - top) * np.maximum(s - flat, 0) / (s[-1] - flat), half=np.interp(s / s[-1], (0, 1), RIVER_HALF[n]))

    def _make_paths(self):
        self.paths = {}
        for n, nodes in PATHS.items():
            pts = [p for p, _ in nodes]
            line = _smooth_line(_trace(self.masks["lime"], pts), 3.0, 5.0)
            s = length(line)
            know_s, know_z = [], []
            for p, z in nodes:
                if z is None:
                    continue
                k = int(np.hypot(*(line - p).T).argmin())
                if isinstance(z, str):  ## 다리: 강가 높이
                    river = self.rivers[z]
                    z = float(np.interp(L.line_dist(line[k:k + 1], river["line"])[1][0], np.arange(len(river["z"])), river["z"])) + 1.0
                know_s.append(s[k])
                know_z.append(z)
            z = np.interp(s, know_s, know_z)
            w = np.exp(-0.5 * (np.arange(-8, 9) / 3.5) ** 2)
            z = np.convolve(np.pad(z, 8, "edge"), w / w.sum(), "valid")
            z[0], z[-1] = know_z[0], know_z[-1]
            self.paths[n] = np.column_stack([line, z])

    def _open_peak(self):
        """그림에서 길이 넘어가는 꼭대기 선은 그 자리만 틔워 걸어 오르게 한다"""
        peak, path = self.walls["Peak"][:-1], self.paths["Summit"][:, :2]
        d = L.line_dist(peak, path)[0]
        k = int(d.argmin())
        peak = np.roll(peak, -k, 0)
        away = L.line_dist(peak, path)[0] > 9.0
        self.walls["Peak"] = peak[np.argmax(away):len(peak) - np.argmax(away[::-1])]
        self._segments()

    ## ---- 높이
    def _make_height(self):
        axis = (np.arange(N) + 0.5) * CELL - HALF
        gx, gy = np.meshgrid(axis, -axis)
        pts = np.stack([gx.ravel(), gy.ravel()], 1)
        self.grid = pts
        at = pts.reshape(N, N, 2)
        open_x, open_y = np.ones((N, N - 1), bool), np.ones((N - 1, N), bool)
        for a, b in zip(self.seg_a, self.seg_b):  ## 절벽 조각마다 둘레의 칸 사이를 막는다
            lo, hi = np.minimum(a, b) - 3, np.maximum(a, b) + 3
            c0, c1 = int((lo[0] + HALF) / CELL), int((hi[0] + HALF) / CELL) + 1
            r0, r1 = int((HALF - hi[1]) / CELL), int((HALF - lo[1]) / CELL) + 1
            q = at[r0:r1, c0:c1]
            open_x[r0:r1, c0:c1 - 1] &= ~crosses(q[:, :-1], q[:, 1:], a, b)
            open_y[r0:r1 - 1, c0:c1] &= ~crosses(q[:-1], q[1:], a, b)
        self.open = (open_x, open_y)
        value, fixed = np.zeros(N * N), np.zeros(N * N, bool)

        def put(on, z):
            value[on] = z if np.isscalar(z) else z
            fixed[on] = True
        self.land = L.inside(pts, self.coast)
        beach = np.min([near_dist(pts, b, 30.0)[0] for b in self.beaches.values()], axis=0)
        for (x, y), z in HEIGHTS:
            put(self._near((x, y), 7.0), z)
        for n, path in self.paths.items():
            d, w = near_dist(pts, path[:, :2], 6.0)
            on = np.flatnonzero((d < 5.0) & ~fixed)
            on = on[[self._clear(pts[i], path[:, :2], w[i]) for i in on]] if len(on) else on
            put(on, np.interp(w[on], np.arange(len(path)), path[:, 2]))
        for n, r in self.rivers.items():
            d, w = near_dist(pts, r["line"], 12.0)
            on = np.flatnonzero(d < np.interp(w, np.arange(len(r["half"])), r["half"]) + 3.0)
            on = on[[self._clear(pts[i], r["line"], w[i]) for i in on]]
            put(on, np.interp(w[on], np.arange(len(r["z"])), r["z"]) + WATER_DROP)
        for n, z in (("Lake", LAKE_Z), ("Crater", CRATER_Z)):
            put(np.flatnonzero(self.in_lake(n, pts)), z + WATER_DROP)
        for energy, low, high in GATES:
            z = {3: BEACH_Z, 6: PLATEAU_FOOT, 10: PLATEAU}[energy]
            put(self._near(low, 5.0), z)
            put(self._near(high, 5.0), z + L.rise(energy))
        put(np.flatnonzero(~self.land & (beach > 24.0)), L.SEA_FLOOR)
        put(np.flatnonzero((beach < 1.5) & (self.wall_dist(pts) > 4.0)), L.SEA_LEVEL)

        ## 성긴 격자부터 풀어 처음 값을 만든다
        value, fixed = value.reshape(N, N), fixed.reshape(N, N)
        start = np.full((N // 4, N // 4), 30.0)
        for k, rounds in ((4, 400), (2, 400), (1, 300)):
            m = N // k
            count = fixed.reshape(m, k, m, k).sum((1, 3))
            mean = (value * fixed).reshape(m, k, m, k).sum((1, 3)) / np.maximum(count, 1)
            ox = np.ones((m, m - 1), bool); oy = np.ones((m - 1, m), bool)
            for c in range(m - 1):
                ox[:, c] = open_x[:, k * c + k // 2:k * (c + 1) + k // 2].reshape(m, k, -1).all((1, 2))
            for c in range(m - 1):
                oy[c] = open_y[k * c + k // 2:k * (c + 1) + k // 2].reshape(-1, m, k).all((0, 2))
            start = _spread(np.where(count > 0, mean, start), count > 0, ox, oy, rounds)
            if k > 1:
                start = start.repeat(2, 0).repeat(2, 1)
        for _ in range(3):  ## 길·강 둘레의 꺾인 곳을 고르게
            start = _spread(start, np.zeros_like(fixed) | ~self.land.reshape(N, N), open_x, open_y, 0) * 0.5 + 0.5 * self._blur(start, open_x, open_y)
        ## 절벽 사이에 갇혀 정한 높이가 하나도 닿지 않는 칸은 둘레에서 가장 낮은 땅에 맞춘다
        known = fixed.copy()
        while True:
            more = known.copy()
            more[:, 1:] |= known[:, :-1] & open_x; more[:, :-1] |= known[:, 1:] & open_x
            more[1:] |= known[:-1] & open_y; more[:-1] |= known[1:] & open_y
            if (more == known).all():
                break
            known = more
        for r, c in np.argwhere(~known):
            box = (slice(max(r - 4, 0), r + 5), slice(max(c - 4, 0), c + 5))
            start[r, c] = np.where(known[box], start[box], 1e6).min()
        self.value = start
        ## 큰 강은 되돌아 흘러서 절벽 너머의 다른 토막이 더 가까울 수 있다. 토막마다 따로 잰다
        self.banks = {}
        for n, r in self.rivers.items():
            cuts = np.linspace(0, len(r["z"]) - 1, max(2, int(r["s"][-1] / 250) + 1)).round().astype(int)
            for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
                self.banks["%s %d" % (n, k)] = (r["line"][a:b + 1], r["z"][a:b + 1], r["half"][a:b + 1])
        self.reach = {n: self._walk(line) for n, line in [(n, b[0]) for n, b in self.banks.items()] + [(n, p[:, :2]) for n, p in self.paths.items()]
                      + [(n, lake) for n, lake in self.lakes.items()]}

    @staticmethod
    def _blur(v, open_x, open_y):
        total, count = v.copy(), np.ones_like(v)
        total[:, :-1] += np.where(open_x, v[:, 1:], 0); count[:, :-1] += open_x
        total[:, 1:] += np.where(open_x, v[:, :-1], 0); count[:, 1:] += open_x
        total[:-1] += np.where(open_y, v[1:], 0); count[:-1] += open_y
        total[1:] += np.where(open_y, v[:-1], 0); count[1:] += open_y
        return total / count

    def _near(self, p, radius):
        """p에서 절벽을 건너지 않고 보이는 둘레의 칸"""
        on = np.flatnonzero(np.hypot(*(self.grid - p).T) < radius)
        use = np.hypot(*((self.seg_a + self.seg_b) / 2 - p).T) < radius + 5
        a, b = self.seg_a[use], self.seg_b[use]
        return on[~crosses(np.array(p, float)[None, None], self.grid[on][:, None], a[None], b[None]).any(1)] if len(a) else on

    def _clear(self, p, line, where):
        """선의 가장 가까운 곳까지 절벽이 없는지"""
        k = min(int(where), len(line) - 2)
        q = line[k] + (line[k + 1] - line[k]) * (where - k)
        use = np.hypot(*((self.seg_a + self.seg_b) / 2 - p).T) < 20
        return not crosses(p, q, self.seg_a[use], self.seg_b[use]).any()

    def _walk(self, line, far=110.0):
        """선에서 절벽을 돌아서 잰 거리 (칸마다)"""
        dist = np.full((N, N), 1e6)
        d, k = near_dist(self.grid, line, 4.0)
        if np.allclose(line[0], line[-1]):  ## 호수는 물속에서 잰다. 물가는 절벽에 붙어 있어 절벽 너머로 샌다
            dist.flat[L.inside(self.grid, line[:-1]) & ~L.inside(self.grid, self.walls["Summit"][:-1]) & (d > 1.5)] = 0.0
        else:
            for i in np.flatnonzero(d < 3.0):
                if self._clear(self.grid[i], line, k[i]):
                    dist.flat[i] = d[i]
        ox, oy = self.open
        for _ in range(int(far / CELL)):
            dist[:, 1:] = np.minimum(dist[:, 1:], np.where(ox, dist[:, :-1] + CELL, 1e6))
            dist[:, :-1] = np.minimum(dist[:, :-1], np.where(ox, dist[:, 1:] + CELL, 1e6))
            dist[1:] = np.minimum(dist[1:], np.where(oy, dist[:-1] + CELL, 1e6))
            dist[:-1] = np.minimum(dist[:-1], np.where(oy, dist[1:] + CELL, 1e6))
        return dist

    def _sample(self, pts):
        """점마다 같은 쪽에 있는 칸들과 무게. 절벽 가까이에서는 절벽 너머의 칸을 뺀다"""
        u, v = (pts[:, 0] + HALF) / CELL - 0.5, (HALF - pts[:, 1]) / CELL - 0.5
        c, r = np.floor(u).astype(int), np.floor(v).astype(int)
        dc, dr = np.meshgrid(np.arange(-1, 3), np.arange(-1, 3))
        cols = np.clip(c[:, None] + dc.ravel(), 0, N - 1)
        rows = np.clip(r[:, None] + dr.ravel(), 0, N - 1)
        du, dv = np.abs(cols - u[:, None]), np.abs(rows - v[:, None])
        flat = np.clip(1 - du, 0, 1) * np.clip(1 - dv, 0, 1)
        close = np.flatnonzero(self.wall_dist(pts) < 4.5)
        mid = (self.seg_a + self.seg_b) / 2
        for at, middle, radius in L._tiles(pts[close], 12.0) if len(close) else ():
            use = np.hypot(*(mid - middle).T) < radius + 8
            idx = close[at]
            cell = self.grid[(rows[idx] * N + cols[idx])]
            seen = ~crosses(pts[idx][:, None, None], cell[:, :, None], self.seg_a[use][None, None], self.seg_b[use][None, None]).any(2)
            soft = np.clip(1.7 - np.hypot(du[idx], dv[idx]), 0.001, None) * seen
            flat[idx] = np.where((flat[idx] * ~seen).sum(1)[:, None] > 1e-6, soft, flat[idx])
        total = flat.sum(1)
        self.lost = int((total < 1e-9).sum())
        flat[total < 1e-9, 5] = 1.0
        return rows * N + cols, flat / flat.sum(1)[:, None]

    def height(self, pts):
        pts = np.asarray(pts, float)
        cells, w = self._sample(pts)
        look = lambda grid: (grid.ravel()[cells] * w).sum(1)
        h = look(self.value)
        nearest = lambda grid: np.where(w > 1e-6, grid.ravel()[cells], 1e6).min(1)
        land = L.inside(pts, self.coast)
        calm = np.full(len(pts), 1e6)
        found = {}
        for n, line in [(n, p[:, :2]) for n, p in self.paths.items()] + [(n, b[0]) for n, b in self.banks.items()]:
            way = nearest(self.reach[n])
            near = np.flatnonzero(way < 100.0)
            d, k = L.line_dist(pts[near], line)
            found[n] = (near, d, k, np.maximum(d, way[near] * 0.9 - 5.0))
            calm[near] = np.minimum(calm[near], d)
        ## 잔 굴곡: 길과 물에서 떨어진 땅에만
        bump = 1.6 * L.noise(pts[:, 0] / 34, pts[:, 1] / 34, 5) + 0.6 * L.noise(pts[:, 0] / 13, pts[:, 1] / 13, 6)
        shore = np.min([near_dist(pts, v, 60.0)[0] for v in self.lakes.values()], axis=0)
        inlake = np.any([self.in_lake(n, pts) for n in self.lakes], axis=0)
        h = h + bump * L.smooth((np.minimum(calm, shore) - 9.0) / 25.0) * (land & ~inlake & (h > 6.0))
        ## 언덕과 골짜기. 길과 강이 지나는 곳은 아래에서 다시 깎는다
        bell = lambda d, size: 0.5 + 0.5 * np.cos(math.pi * np.clip(d / size, 0, 1))
        dry = land & ~inlake
        for at, size, tall in HILLS:
            h = h + tall * bell(np.hypot(*(pts - at).T), size) * dry
        for line, size, deep in VALLEYS:
            h = h - deep * bell(near_dist(pts, L.curve(line), size + 5.0)[0], size) * dry
        for n, path in self.paths.items():
            near, d, k, far = found[n]
            z = np.interp(k, np.arange(len(path)), path[:, 2])
            room = 0.7 * np.maximum(far - PATH_HALF - 0.5, 0.0)
            h[near] = z + np.clip(h[near] - z, -room, room)
        for n, lake in self.lakes.items():
            z = LAKE_Z if n == "Lake" else CRATER_Z
            inner = self.in_lake(n, pts)
            d = near_dist(pts, lake, 60.0)[0]
            way = nearest(self.reach[n])
            bank = np.flatnonzero(~inner & (way < 100.0) & land)
            room = 0.55 * np.maximum(np.maximum(d[bank], way[bank] * 0.9 - 5.0) - 1.0, 0)
            h[bank] = z + WATER_DROP + np.clip(h[bank] - z - WATER_DROP, 0, room)
            if n == "Lake":  ## 폭포로 넘치는 쪽은 물가가 아니다
                d = near_dist(pts, lake[len(self.walls["GiantFall"]) - 1:], 60.0)[0]
            h[inner] = z + WATER_DROP - LAKE_DEPTH * L.smooth(d[inner] / 7.0)
        for n, (line, level, half) in self.banks.items():
            near, d, k, far = found[n]
            z = np.interp(k, np.arange(len(level)), level) + WATER_DROP
            half = np.interp(k, np.arange(len(level)), half)
            room = 0.6 * np.maximum(far - half - 1.0, 0.0)
            on = ~inlake[near]
            h[near[on]] = (z + np.clip(h[near] - z, -room, room))[on]
        for n, (line, level, half) in self.banks.items():
            near, d, k, far = found[n]
            half = np.interp(k, np.arange(len(level)), half)
            on = ~inlake[near] & (d < half) & (far < half + 4.0)
            z = np.interp(k, np.arange(len(level)), level) + WATER_DROP
            bed = z - np.minimum(RIVER_DEPTH, half * 0.35) * L.smooth((half - d) / np.minimum(3.2, half * 0.7))
            h[near[on]] = np.minimum(h[near], bed)[on]  ## 토막이 만나는 곳에서는 깊은 쪽
        for n in ("Outlet", "Creek"):  ## 호수에서 강으로 나가는 입구: 물가의 턱을 강바닥 깊이로 판다
            r = self.rivers[n]
            d = near_dist(pts, np.vstack([lake_side(r["line"]), r["line"][:1]]), 20.0)[0]
            half = r["half"][0]
            bed = r["z"][0] + WATER_DROP - min(RIVER_DEPTH, half * 0.35) * L.smooth((half - d) / min(3.2, half * 0.7))
            on = inlake & (d < half)
            h[on] = np.minimum(h, bed)[on]
        return h

    def _make_bridges(self):
        self.bridges = []
        for path_name, river_name in BRIDGES:
            path, river = self.paths[path_name], self.rivers[river_name]
            d, k = L.line_dist(path[:, :2], river["line"])
            close = np.flatnonzero(d < np.interp(k, np.arange(len(river["half"])), river["half"]) + 3.5)
            for run in np.split(close, np.flatnonzero(np.diff(close) > 1) + 1):
                if d[run].min() < 2.5:
                    self.bridges.append(self._deck(path[run[0], :2], path[run[-1], :2], 3.5, 0.8))
        a, b = np.array(LONG_BRIDGE)
        self.bridges.append(self._deck(a, b, 3.0, -2.5))

    def _deck(self, a, b, half, arch):
        n = max(8, int(np.hypot(*(b - a)) / 1.6))
        t = np.linspace(0, 1, n + 1)
        za, zb = self.height(np.array([a, b])) + 0.06
        return np.column_stack([a + (b - a) * t[:, None], za + (zb - za) * t + arch * np.sin(math.pi * t)]), half

    def start(self):
        return (*START, float(self.height([START])[0]))


def river_rocks(island):
    """강 가운데 바위: 강마다 (x, y, 반지름, 수면 높이). 다리·폭포 가까이는 비운다 (기획서 물 그래픽 > 강물)"""
    rng, found = np.random.default_rng(11), {}
    decks = np.vstack([np.asarray(b[0], float)[:, :2] for b in island.bridges])
    for n, r in island.rivers.items():
        run = np.append(0.0, np.cumsum(np.hypot(*np.diff(r["line"], axis=0).T)))
        side, at, found[n] = normals(r["line"]), 18.0, []
        while at < run[-1] - 18.0:
            half, line, way = (np.array([np.interp(at, run, c) for c in np.atleast_2d(v.T)]) for v in (r["half"], r["line"], side))
            size = float(np.clip(half[0] * rng.uniform(0.17, 0.24), 0.6, 1.7))
            x, y = line + way * half[0] * rng.uniform(-0.42, 0.42)
            if np.hypot(*(decks - (x, y)).T).min() > 12.0:
                found[n].append((float(x), float(y), size, float(np.interp(at, run, r["z"]))))
            at += rng.uniform(25.0, 45.0)
    return found


def load():
    """설계를 계산한다. 약 1분 걸려서 결과를 임시 폴더에 두고, 코드와 그림이 그대로면 다시 쓴다"""
    sources = [open(f, "rb").read() for f in (__file__, L.__file__, MAP)]
    path = os.path.join(tempfile.gettempdir(), "island_02_%s.npy" % hashlib.sha1(b"".join(sources)).hexdigest()[:16])
    island = Island.__new__(Island)
    if os.path.exists(path):
        island.__dict__ = np.load(path, allow_pickle=True).item()
    else:
        assert Image, "먼저 python tools/map_layout.py를 실행한다"
        island.__init__()
        del island.masks
        np.save(path, island.__dict__, allow_pickle=True)
    return island


def check(island):
    """그림대로 됐는지: 화살표가 가리키는 쪽이 높고, 뛰어 넘는 턱의 높이가 맞고, 길과 강이 고르다"""
    bad = []
    for n, ring in [("해안선", island.coast)] + [(n, lake[:-1]) for n, lake in island.lakes.items()]:
        nxt = np.roll(ring, -1, 0)
        if crosses(ring[:, None], nxt[:, None], ring[None], nxt[None]).any():
            bad.append(n + "의 테두리가 스스로 겹침")
    for tail, head in ARROWS:
        a, b = np.array(tail, float), np.array(head, float)
        za, zb = island.height([a, b])
        if zb < za + 2.0:
            bad.append("화살표 %s → %s: %.1f → %.1f" % (tail, head, za, zb))
    for energy, low, high in GATES:
        a, b = island.height([low, high])
        if abs(b - a - L.rise(energy)) > 0.35:
            bad.append("턱 %s: %.1fm (필요 %.1f)" % (low, b - a, L.rise(energy)))
    for at, size, _ in HILLS:
        if island.wall_dist(np.array([at], float))[0] < min(size, 24.9) - 4 or np.min([np.hypot(*(w - at).T).min() for w in island.walls.values()]) < size - 6:
            bad.append("언덕 %s이 절벽에 닿음 %.0f" % (at, np.min([np.hypot(*(w - at).T).min() for w in island.walls.values()])))
    for n, p in island.paths.items():
        steep = np.abs(np.diff(p[:, 2]) / np.maximum(np.hypot(*np.diff(p[:, :2], axis=0).T), 0.1)).max()
        if steep > 0.36:
            bad.append("길 %s 기울기 %.2f" % (n, steep))
    for n, r in island.rivers.items():
        line, z = r["line"][:-1], r["z"][:-1]
        if n != "Main":  ## 호수에서 들어오는 입구까지
            line, z = np.vstack([lake_side(line), line]), np.append(np.full(8, z[0]), z)
        shallow = island.height(line) > z - 0.6
        if shallow.any():
            bad.append("강 %s이 얕음 %s" % (n, line[shallow][:4].round().tolist()))
        if n == "Main" and (island.wall_dist(r["line"][8:-8]) < r["half"][8:-8] + 1.5).any():
            k = island.wall_dist(r["line"][8:-8]).argmin() + 8
            bad.append("강이 절벽에 닿음 %s %.1f" % (r["line"][k].round(), island.wall_dist(r["line"][k:k + 1])[0]))
    return bad


ARROWS = [  ## 마젠타 화살표 (꼬리, 머리). 머리 쪽이 높다
    ((-267, 434), (-260, 474)), ((-166, 472), (-206, 469)), ((-146, 380), (-177, 355)), ((161, 520), (154, 493)), ((40, 272), (44, 230)), ((91, 315), (126, 322)),
    ((278, 71), (243, 66)), ((325, 37), (285, 46)), ((334, -11), (331, 30)), ((174, -22), (185, 7)), ((205, -60), (202, -29)), ((462, -2), (418, -2)),
    ((-442, -45), (-426, -25)), ((-305, -31), (-334, -47)), ((-259, -43), (-238, -68)), ((-177, -56), (-154, -34)), ((-454, -98), (-448, -135)), ((-270, -104), (-311, -111)),
    ((-178, -140), (-144, -142)), ((94, -144), (86, -118)), ((128, -168), (162, -164)), ((-50, -233), (-42, -210)), ((455, -100), (442, -139)), ((320, -246), (342, -222)),
    ((366, -208), (396, -226)), ((-394, -254), (-425, -254)), ((285, -295), (316, -310)), ((-279, -414), (-261, -385)), ((133, -377), (136, -416)), ((65, -482), (65, -454)),
]


if __name__ == "__main__":
    made = load()
    print("\n".join(check(made)) or "문제 없음")
