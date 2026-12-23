"""섬 지형 생성 (기획서 섬 구성 > 배치). 실행하면 assets/models/island.blend를 새로 만든다.
    blender --background --factory-startup --python tools/build_island.py
높이는 기획서 표 그대로이고, 손으로 고치지 말고 이 파일을 고친다.

좌표: Blender (x 동쪽, y 북쪽, z 위) = 기획서 평면 좌표. Godot에서는 (x, z, -y)가 된다.
이름 끝 "-col"은 Godot 임포트 때 trimesh 충돌(StaticBody3D, 레이어 1 world)이 붙는다.
"""
import math
import os
import random

## 구역 바닥 높이 (기획서 섬 구성: 턱 = 에너지 N × 1.5 − 0.3)
BEACH = 0.0
FOREST = 4.2
CLIFF = 12.9
SUMMIT = 27.6
SEA_FLOOR = -5.0
SEA_LEVEL = -0.5
MAP_HALF = 256.0
LAND_HALF = 205.0
## 구역은 바깥에서 안으로 해변 → 숲 → 절벽 → 정상. 경계는 둥근 고리이고, 곧은 면이 필요한 쪽만 잘라 낸다
FOREST_R, FOREST_Y = 165.0, -157.0
CLIFF_R, CLIFF_Y, CLIFF_X = 95.0, -88.0, -88.0
SUMMIT_R, SUMMIT_Y = 52.0, -48.0

START = (-5, -182)
RESEARCHER = (8, -145)

## 사탕 받침: 이름, x, y, 구역 바닥, 받침 높이, 모양("rock" | "stump"). 사탕은 윗면 + 0.8
PILLARS = [
    ("Candy03", -110, -180, BEACH, 2.7, "rock"),
    ("Candy05", -85, -115, FOREST, 4.2, "stump"),
    ("Candy06", -130, 80, FOREST, 5.7, "stump"),
    ("Candy07", -60, 130, FOREST, 12.9, "stump"),
    ("Candy08", 125, 40, FOREST, 7.2, "stump"),
    ("Candy09", -50, -68, CLIFF, 7.2, "rock"),
    ("Candy10", 78, 20, CLIFF, 8.7, "rock"),
    ("Candy12", -60, 62, CLIFF, 10.2, "rock"),
    ("Candy13", -34, -8, SUMMIT, 11.7, "rock"),
    ("Candy14", -22, 30, SUMMIT, 13.2, "rock"),
    ("Candy15", 28, 30, SUMMIT, 23.7, "rock"),
]
PILLAR_HALF = 1.5

## 돌집 (문은 Godot의 mover): 이름, x, y, 바닥. 문은 북쪽
HUTS = [("HutBeach", 0, 184, BEACH), ("HutCliff", 45, 76, CLIFF)]
HUT_HALF = 2.5
HUT_HEIGHT = 3.5
HUT_WALL = 0.5
DOOR_HALF_WIDTH = 1.0
DOOR_HEIGHT = 2.2

## 받침 없는 사탕: 이름 → x, y, 바닥
GROUND_CANDIES = {
    "Candy01": (18, -176, BEACH), "Candy02": (-45, -154, BEACH),
    "Candy04": HUTS[0][1:], "Candy11": HUTS[1][1:],
}

## 호수: 이름, x, y, 반지름, 바닥
LAKES = [
    ("LakeSmallFall", -45, -169, 12, BEACH), ("LakeBeach", 150, -160, 17, BEACH),
    ("LakeBig", -117, 10, 31, FOREST), ("LakeNorth", 30, 125, 18, FOREST),
    ("LakeStream", -45, -142, 7.5, FOREST), ("LakeEast", 130, -20, 13, FOREST),
    ("LakeCliff", -70, 10, 9, CLIFF), ("LakeCliffEast", 72, -25, 8, CLIFF),
    ("LakeSummit", 30, -22, 8, SUMMIT),
]
LAKE_WATER = -0.3  ## 바닥에서 잰 수면. 해변 호수는 바다 수면을 그대로 쓴다
## 얕은 웅덩이: 이름, x, y, 반지름, 바닥
POOLS = [
    ("PoolStart", START[0], START[1], 5, BEACH), ("PoolCandy03", -100, -186, 3.5, BEACH),
    ("PoolPlateBeach", 36, 184, 3.5, BEACH), ("PoolForestGate", 8, -165, 3.5, BEACH),
    ("PoolShortcut1", 70, -132, 3.5, FOREST), ("PoolCandy05", -75, -122, 3.5, FOREST),
    ("PoolCandy06", -120, 72, 3.5, FOREST), ("PoolPlateForest", -30, 138, 3.5, FOREST),
    ("PoolCandy08", 115, 32, 3.5, FOREST), ("PoolCliffGate", -10, -96, 3.5, FOREST),
    ("PoolShortcut2", 48, -66, 3.5, CLIFF), ("PoolCandy09", -40, -74, 3.5, CLIFF),
    ("PoolCandy10", 70, 10, 3.5, CLIFF), ("PoolPlateCliff", 10, 76, 3.5, CLIFF),
    ("PoolCandy12", -50, 70, 3.5, CLIFF), ("PoolShortcut3", 8, -32, 3.5, SUMMIT),
    ("PoolCandy13", -34, -20, 3.5, SUMMIT), ("PoolCandy14", -12, 22, 3.5, SUMMIT),
    ("PoolPlateSummit", 18, 2, 3.5, SUMMIT),
]
POOL_DEPTH = 0.45  ## 해변 웅덩이 바닥이 바다 수면(-0.5)보다 위에 있어야 물이 겹쳐 보이지 않는다
POOL_WATER = -0.1

## 폭포로 이어지는 물길: 구역 바닥, 절벽 끝 점, 호수 점, 반폭. 절벽 끝이 CHANNEL_DEPTH만큼 낮아진다
CHANNELS = [
    (FOREST, (-45, FOREST_Y), (-45, -142), 2.5),
    (CLIFF, (CLIFF_X, 10), (-70, 10), 6.0),
]
CHANNEL_DEPTH = 0.5
## 작은 폭포 뒤 굴 (숲 경계를 파낸 자리)
ALCOVE_DEPTH = 6.0
ALCOVE_CEILING = 2.6

## 숏컷 비탈길: 이름, x, 아래쪽 끝 y, 길이, 아래 바닥, 위 바닥. 북쪽으로 올라간다
SHORTCUTS = [
    ("1", 45, FOREST_Y, 16, BEACH, FOREST),
    ("2", 20, CLIFF_Y, 28, FOREST, CLIFF),
    ("3", -14, SUMMIT_Y, 32, CLIFF, SUMMIT),
]
SHORTCUT_HALF = 3.0
SHORTCUT_DOOR = 3.2  ## 문 위 상인방까지의 높이

## 발판: 이름, x, y, 바닥, 필요 에너지
PLATES = [
    ("PlateBeach", 25, 184, BEACH, 3), ("PlateForest", -38, 130, FOREST, 4),
    ("PlateCliff", 20, 74, CLIFF, 6), ("PlateSummit", 8, 6, SUMMIT, 10),
    ("PlateShortcut1", 60, -132, FOREST, 3), ("PlateShortcut2", 38, -68, CLIFF, 6),
    ("PlateShortcut3", 0, -26, SUMMIT, 10),
]

## 동굴: 이름, x, y, 바닥, 입구가 향하는 쪽 (dx, dy). A와 B가 서로 이어진다
CAVES = [
    ("BeachA", 110, -184, BEACH, (-1, 0)), ("BeachB", -60, 186, BEACH, (1, 0)),
    ("ForestA", 100, -120, FOREST, (-1, 0)), ("ForestB", -125, 118, FOREST, (1, 0)),
    ("CliffA", -80, -30, CLIFF, (0, -1)), ("CliffB", 80, 50, CLIFF, (0, -1)),
]

TREE_COUNT = 90
BOULDER_COUNT = 45
TRUNK_HEIGHT = 7.0
HILL = {BEACH: 2.5, FOREST: 4.0, CLIFF: 2.0, SUMMIT: 0.0}


def candy_positions():
    """Godot 좌표의 사탕 위치 (레벨 씬 배치용)"""
    out = {name: (x, ground + h + 0.8, -y) for name, x, y, ground, h, _ in PILLARS}
    out.update({name: (x, ground + 0.8, -y) for name, (x, y, ground) in GROUND_CANDIES.items()})
    return out


def build():
    import bpy
    import numpy as np
    from mathutils import Vector, geometry, noise

    rng = random.Random(7)

    def smooth(t):
        t = np.clip(t, 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    def edge_dist(pts, poly):
        """점마다 다각형 테두리까지의 거리"""
        a, b = poly, np.roll(poly, -1, axis=0)
        ab = b - a
        out = np.full(len(pts), 1e9)
        for i in range(len(a)):
            t = np.clip(((pts - a[i]) @ ab[i]) / max(ab[i] @ ab[i], 1e-9), 0, 1)
            out = np.minimum(out, np.hypot(*(pts - a[i] - t[:, None] * ab[i]).T))
        return out

    def inside(pts, poly):
        x, y = pts.T
        res = np.zeros(len(pts), bool)
        for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, axis=0)):
            if y0 != y1:
                res ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
        return res

    ## ---- 구역 경계: 곧은 뼈대를 잘게 나눈 뒤 물결치게 민다. straight 근처는 그대로 둔다
    def resample(poly, step=4.0):
        out = []
        for a, b in zip(poly, np.roll(poly, -1, axis=0)):
            n = max(1, int(np.hypot(*(b - a)) / step))
            out += [a + (b - a) * i / n for i in range(n)]
        return np.array(out)

    def wavy(poly, straight, amp=6.0):
        poly = resample(poly)
        tangent = np.roll(poly, -1, axis=0) - np.roll(poly, 1, axis=0)
        normal = np.stack([tangent[:, 1], -tangent[:, 0]], 1) / np.hypot(*tangent.T)[:, None]
        wave = np.sin(poly[:, 0] / 17.0 + poly[:, 1] / 23.0) * 0.6 + np.sin(poly[:, 0] / 41.0 - poly[:, 1] / 29.0) * 0.4
        for p in straight:
            wave = wave * smooth((np.hypot(*(poly - np.array(p)).T) - 13.0) / 15.0)
        return poly + normal * (wave * amp)[:, None]

    def notch(poly, x, y, half, depth):
        """y에 놓인 곧은 남쪽 면에서 x±half를 북쪽으로 depth만큼 파낸다"""
        on_face = [i for i in range(len(poly)) if abs(poly[i][1] - y) < 0.05 and abs(poly[i][0] - x) < half + 0.5]
        first, last = on_face[0], on_face[-1]
        assert last - first == len(on_face) - 1 and len(on_face) >= 1, "파낼 면이 곧지 않음"
        sx = 1 if poly[(last + 1) % len(poly)][0] > poly[first - 1][0] else -1
        path = [(x - sx * half, y), (x - sx * half, y + depth), (x + sx * half, y + depth), (x + sx * half, y)]
        return np.array(list(poly[:first]) + path + list(poly[last + 1:]))

    def ring(radius, power):
        angles = np.linspace(0, 2 * math.pi, 400, endpoint=False)
        r = radius / (np.abs(np.cos(angles)) ** power + np.abs(np.sin(angles)) ** power) ** (1.0 / power)
        return np.stack([np.cos(angles) * r, np.sin(angles) * r], 1)

    def clip(poly, axis, limit):
        """poly에서 좌표[axis] > limit인 쪽만 남긴다"""
        out = []
        for a, b in zip(poly, np.roll(poly, -1, axis=0)):
            if a[axis] > limit:
                out.append(a)
            if (a[axis] > limit) != (b[axis] > limit):
                out.append(a + (b - a) * (limit - a[axis]) / (b[axis] - a[axis]))
        return np.array(out)

    fall_x = CHANNELS[0][1][0]
    coast = wavy(ring(LAND_HALF, 4), [])
    forest = wavy(clip(ring(FOREST_R, 3), 1, FOREST_Y), [(fall_x, FOREST_Y), (45, FOREST_Y), (8, FOREST_Y)])
    cliff = wavy(clip(clip(ring(CLIFF_R, 3), 1, CLIFF_Y), 0, CLIFF_X), [CHANNELS[1][1], (20, CLIFF_Y), (-10, CLIFF_Y)], 5.0)
    summit = wavy(clip(ring(SUMMIT_R, 3), 1, SUMMIT_Y), [(-14, SUMMIT_Y)], 3.0)
    forest = notch(forest, fall_x, FOREST_Y, CHANNELS[0][3], ALCOVE_DEPTH)
    outlines = {FOREST: forest, CLIFF: cliff, SUMMIT: summit}
    for _, x, y, length, _, top in SHORTCUTS:
        outlines[top] = notch(outlines[top], x, y, SHORTCUT_HALF, length)
    above = {BEACH: outlines[FOREST], FOREST: outlines[CLIFF], CLIFF: outlines[SUMMIT]}

    ## ---- 높이: 구역 바닥 + 언덕 − 호수·웅덩이·물길. 턱·받침·물체 근처는 평평하게 둔다
    flats = [(x, y, g, 22.0) for _, x, y, g, _, _ in PILLARS]
    flats += [(x, y, g, 12.0) for _, x, y, g in HUTS] + [(x, y, g, 10.0) for _, x, y, g, _ in CAVES]
    flats += [(x, y, g, 8.0) for _, x, y, g, _ in PLATES] + [(*RESEARCHER, FOREST, 8.0), (*START, BEACH, 25.0)]
    flats += [(x, y, g, rad * 1.2 + 3.0) for _, x, y, rad, g in LAKES + POOLS]

    def lake_radius(cx, cy, rad, theta):
        return rad * (1.0 + 0.07 * np.sin(3 * theta + cx) + 0.04 * np.sin(5 * theta + cy))

    def basin(pts, cx, cy, rad, wobble):
        d = pts - np.array((cx, cy))
        edge = lake_radius(cx, cy, rad, np.arctan2(d[:, 1], d[:, 0])) if wobble else rad
        return edge - np.hypot(*d.T)

    def height(pts, base):
        z = np.array([max(0.0, noise.noise(Vector((x / 45.0, y / 45.0, base))) * 1.7) for x, y in pts]) * HILL[base]
        if base in above:
            z *= smooth((edge_dist(pts, above[base]) - 30.0) / 20.0)
        z *= smooth((edge_dist(pts, coast if base == BEACH else outlines[base]) - 4.0) / 16.0)
        for x, y, g, rad in flats:
            if g == base:
                z *= smooth((np.hypot(pts[:, 0] - x, pts[:, 1] - y) - rad) / 15.0)
        for _, x, y, rad, g in LAKES:
            if g == base:
                z -= min(3.5, rad * 0.35) * smooth(basin(pts, x, y, rad, True) / 8.0)
        for _, x, y, rad, g in POOLS:
            if g == base:
                z -= POOL_DEPTH * smooth(basin(pts, x, y, rad, False) / 1.5)
        for g, a, b, half in CHANNELS:
            if g == base:
                a, b = np.array(a, float), np.array(b, float)
                along = (pts - a) @ (b - a) / np.hypot(*(b - a))
                across = np.abs((pts - a) @ np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a)))
                on = (along > -0.01) & (along < np.hypot(*(b - a)))
                z = np.where(on, np.minimum(z, -CHANNEL_DEPTH * smooth((half + 0.8 - across) / 0.8)), z)
        if base == BEACH:
            out = np.where(inside(pts, coast), 0.0, edge_dist(pts, coast))
            z += SEA_FLOOR * np.clip(out / 20.0, 0, 1)
        return base + z

    ## ---- Blender 쪽 도우미. 파일을 새로 열지 않고 비운다
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(coll):
            coll.remove(item)
    mats = {}
    for name, rgb in {
        "sand": (0.85, 0.76, 0.52), "seabed": (0.55, 0.52, 0.42), "grass": (0.32, 0.55, 0.25), "grass_dark": (0.24, 0.46, 0.2),
        "rock": (0.45, 0.43, 0.40), "cliff_top": (0.55, 0.52, 0.45), "summit_top": (0.85, 0.87, 0.9), "wood": (0.42, 0.28, 0.16),
        "leaves": (0.18, 0.42, 0.2), "hut": (0.6, 0.58, 0.55), "dark": (0.01, 0.01, 0.015),
    }.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
        mats[name] = m

    class Mesh:
        """면을 모아 오브젝트 하나로 만든다"""

        def __init__(self):
            self.verts, self.faces, self.face_mats = [], [], []

        def add(self, verts, faces, mat):
            """mat: 재질 이름 하나 또는 면마다 이름"""
            n = len(self.verts)
            self.verts += [tuple(map(float, v)) for v in verts]
            self.faces += [tuple(int(i) + n for i in f) for f in faces]
            self.face_mats += [mat] * len(faces) if isinstance(mat, str) else list(mat)

        def box(self, bx0, bx1, by0, by1, bz0, bz1, side="rock", top=None):
            v = [(x, y, z) for z in (bz0, bz1) for y in (by0, by1) for x in (bx0, bx1)]
            faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
            self.add(v, faces, [side, top or side, side, side, side, side])

        def cylinder(self, x, y, rad, z0, z1, segs, side, top=None, r_top=None):
            r_top = rad if r_top is None else r_top
            ring = [(math.cos(2 * math.pi * i / segs), math.sin(2 * math.pi * i / segs)) for i in range(segs)]
            v = [(x + rad * cx, y + rad * cy, z0) for cx, cy in ring] + [(x + r_top * cx, y + r_top * cy, z1) for cx, cy in ring]
            faces = [tuple(reversed(range(segs))), tuple(range(segs, 2 * segs))]
            faces += [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
            self.add(v, faces, [side, top or side] + [side] * segs)

        def build(self, name, col=True, smooth_faces=False):
            me = bpy.data.meshes.new(name)
            me.from_pydata(self.verts, [], self.faces)
            used = sorted(set(self.face_mats))
            for n in used:
                me.materials.append(mats[n])
            me.polygons.foreach_set("material_index", [used.index(n) for n in self.face_mats])
            me.polygons.foreach_set("use_smooth", [smooth_faces] * len(self.faces))
            me.update()
            ob = bpy.data.objects.new(name + ("-col" if col else ""), me)
            bpy.context.scene.collection.objects.link(ob)

    ## ---- 구역 윗면: 격자 + 물가 고리 점을 경계 안에서 삼각형으로 나눈다
    def surface(name, outline, base, mat_of, skirt_to=None):
        lo, hi = outline.min(0), outline.max(0)
        grid = np.array([(x + rng.uniform(-1, 1), y + rng.uniform(-1, 1))
                         for x in np.arange(lo[0], hi[0], 5.0) for y in np.arange(lo[1], hi[1], 5.0)])
        extra = []
        keep = np.ones(len(grid), bool)
        for i, (_, x, y, rad, g) in enumerate(LAKES + POOLS):
            if g != base:
                continue
            is_lake = i < len(LAKES)
            keep &= basin(grid, x, y, rad, is_lake) < -1.5 if rad < 16 else np.abs(basin(grid, x, y, rad, True) - 4.0) > 5.5
            for inset in ([0, 1.5, 3, 5, 8] if is_lake else [0, 0.7, 1.5]):
                n = max(8, int(2 * math.pi * rad / 2.0))
                for th in np.linspace(0, 2 * math.pi, n, endpoint=False):
                    rr = (lake_radius(x, y, rad, th) if is_lake else rad) - inset
                    if rr > 0.6:
                        extra.append((x + rr * math.cos(th), y + rr * math.sin(th)))
            if rad < 16:
                extra.append((x, y))
        for g, a, b, half in CHANNELS:
            if g == base:
                a, b = np.array(a, float), np.array(b, float)
                u = (b - a) / np.hypot(*(b - a))
                v = np.array([-u[1], u[0]])
                for s in np.arange(1.0, np.hypot(*(b - a)), 2.0):
                    extra += [a + u * s + v * t for t in (-half - 0.8, -half, 0, half, half + 0.8)]
        pts = np.concatenate([grid[keep]] + ([np.array(extra)] if extra else []))
        pts = pts[inside(pts, outline) & (edge_dist(pts, outline) > 0.6)]
        coords = [Vector(p) for p in np.concatenate([outline, pts])]
        ring = list(range(len(outline)))
        area = np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1])
        verts, _, faces = geometry.delaunay_2d_cdt(coords, [], [ring if area > 0 else ring[::-1]], 1, 0.001, False)[:3]
        flat = np.array([tuple(v) for v in verts])
        z = height(flat, base)
        tri = np.array(faces)
        a, b, d = flat[tri[:, 0]], flat[tri[:, 1]], flat[tri[:, 2]]
        flip = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) < 0
        tri[flip] = tri[flip][:, ::-1]
        center = (a + b + d) / 3.0
        if base in above:  ## 위 구역에 깊이 묻히는 면은 뺀다
            tri = tri[~(inside(center, above[base]) & (edge_dist(center, above[base]) > 8.0))]
        center = flat[tri].mean(1)
        zc = z[tri].mean(1)
        me = Mesh()
        me.add(np.column_stack([flat, z]), tri, [mat_of(p, h) for p, h in zip(center, zc)])
        me.build(name, smooth_faces=True)
        if skirt_to is not None:
            top_z = height(outline, base)
            n = len(outline)
            v = [(*p, h) for p, h in zip(outline, top_z)] + [(*p, skirt_to) for p in outline]
            f = [(i, n + i, n + (i + 1) % n, (i + 1) % n) if area > 0 else (i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
            wall = Mesh()
            wall.add(v, f, "rock")
            wall.build(name + "Wall")

    def patch(p):
        return noise.noise(Vector((p[0] / 14.0, p[1] / 14.0, 5.0))) > 0.12

    h = MAP_HALF
    square = resample(np.array([(-h, -h), (h, -h), (h, h), (-h, h)]), 8.0)
    surface("Ground", square, BEACH, lambda p, z: "sand" if z > -1.2 else "seabed")
    surface("Forest", outlines[FOREST], FOREST, lambda p, z: "seabed" if z < FOREST - 0.4 else "grass_dark" if patch(p) else "grass", SEA_FLOOR - 1)
    surface("Cliff", outlines[CLIFF], CLIFF, lambda p, z: "seabed" if z < CLIFF - 0.4 else "rock" if patch(p) else "cliff_top", SEA_FLOOR - 1)
    surface("Summit", outlines[SUMMIT], SUMMIT, lambda p, z: "seabed" if z < SUMMIT - 0.4 else "summit_top", CLIFF - 5)

    ## 턱 높이 확인: 경계 바깥 2m의 아래 땅이 바닥보다 높지 않고, 위 가장자리는 물길 말고는 바닥 높이 그대로여야 한다
    for low, top in ((BEACH, FOREST), (FOREST, CLIFF), (CLIFF, SUMMIT)):
        o = outlines[top]
        assert height(o, low).max() < low + 0.01, "턱 아래 땅이 높음"
        assert top - CHANNEL_DEPTH - 0.01 < height(o, top).min() and height(o, top).max() < top + 0.01, "턱 위 높이가 다름"

    ## ---- 물체
    for name, x, y, ground, ph, shape in PILLARS:
        me = Mesh()
        if shape == "stump":
            me.cylinder(x, y, PILLAR_HALF, ground - 0.5, ground + ph, 16, "wood")
            me.build("Stump" + name[5:])
        else:
            me.box(x - PILLAR_HALF, x + PILLAR_HALF, y - PILLAR_HALF, y + PILLAR_HALF, ground - 0.5, ground + ph, "rock", "cliff_top")
            me.build("Rock" + name[5:])

    for name, x, y, g in HUTS:
        a, w, d = HUT_HALF, HUT_WALL, DOOR_HALF_WIDTH
        me = Mesh()
        me.box(x - a, x + a, y - a, y - a + w, g, g + HUT_HEIGHT, "hut")  ## 남
        me.box(x - a, x - a + w, y - a, y + a, g, g + HUT_HEIGHT, "hut")  ## 서
        me.box(x + a - w, x + a, y - a, y + a, g, g + HUT_HEIGHT, "hut")  ## 동
        me.box(x - a, x - d, y + a - w, y + a, g, g + HUT_HEIGHT, "hut")  ## 북 왼쪽
        me.box(x + d, x + a, y + a - w, y + a, g, g + HUT_HEIGHT, "hut")  ## 북 오른쪽
        me.box(x - d, x + d, y + a - w, y + a, g + DOOR_HEIGHT, g + HUT_HEIGHT, "hut")  ## 문 위
        me.box(x - a, x + a, y - a, y + a, g + HUT_HEIGHT, g + HUT_HEIGHT + 0.4, "hut")  ## 지붕
        me.build(name)

    ## 작은 폭포 뒤 굴의 지붕 (물길 바닥이기도 하다)
    me = Mesh()
    half = CHANNELS[0][3]
    me.box(fall_x - half, fall_x + half, FOREST_Y, FOREST_Y + ALCOVE_DEPTH, ALCOVE_CEILING, FOREST - CHANNEL_DEPTH, "rock", "seabed")
    me.build("AlcoveRoof")

    ## 숏컷: 비탈과 문 위 상인방
    for name, x, y, length, low, top in SHORTCUTS:
        s = SHORTCUT_HALF
        me = Mesh()
        me.add([(x - s, y, low), (x + s, y, low), (x + s, y + length, top), (x - s, y + length, top)], [(0, 1, 2, 3)], "sand")
        me.box(x - s, x + s, y, y + 1.0, low + SHORTCUT_DOOR, top, "hut", "hut")
        me.build("Shortcut" + name)

    ## 동굴 바위: 앞이 뚫리고 속이 검은 둥근 바위
    for name, x, y, g, (dx, dy) in CAVES:
        me = Mesh()
        n = 12
        def at(side, up, back):
            return (x - dy * side - dx * back, y + dx * side - dy * back, g + up)
        arc = [math.pi * i / n for i in range(n + 1)]
        jit = [[rng.uniform(0.92, 1.1) for _ in arc] for _ in range(3)]
        rings = [[at(2.2 * math.cos(t), 3.2 * math.sin(t), 0.0) for t in arc]]
        rings.append([at(2.2 * math.cos(t), 3.2 * math.sin(t), 5.0) for t in arc])
        for k, (w, hh, back) in enumerate(((4.4, 5.2, 0.0), (5.0, 5.6, 4.0), (3.6, 4.0, 8.0))):
            rings.append([at(w * math.cos(t) * jit[k][i], (hh * math.sin(t) - 0.3) * jit[k][i], back) for i, t in enumerate(arc)])
        v = [p for ring in rings for p in ring]
        m = n + 1
        faces, fm = [], []
        for i in range(n):
            ## 충돌은 앞면에서만 걸린다: 겉은 바깥, 굴 안은 안쪽을 보게 감는다
            faces += [(a + i + 1, b + i + 1, b + i, a + i) for a, b in ((0, m), (2 * m, 0), (3 * m, 2 * m), (4 * m, 3 * m))]
            fm += ["dark", "rock", "rock", "rock"]
        faces += [tuple(range(m, 2 * m)), tuple(range(4 * m, 5 * m))[::-1]]
        fm += ["dark", "rock"]
        me.add(v, faces, fm)
        me.build("Cave" + name)

    ## ---- 장식: 턱·받침·물에서 떨어진 곳에만 둔다 (지름길이 되지 않게)
    def scatter(base, outline, count, gap):
        out = []
        for _ in range(count * 200):
            if len(out) == count:
                break
            p = np.array([[rng.uniform(-200, 200), rng.uniform(-200, 200)]])
            if not inside(p, outline)[0] or edge_dist(p, outline)[0] < 8:
                continue
            if base in above and (inside(p, above[base])[0] or edge_dist(p, above[base])[0] < 22):
                continue
            if any(g == base and math.hypot(p[0][0] - x, p[0][1] - y) < rad + 3 for x, y, g, rad in flats):
                continue
            if any(math.hypot(p[0][0] - q[0], p[0][1] - q[1]) < gap for q in out):
                continue
            out.append((*p[0], height(p, base)[0]))
        return out

    trunks, leaves = Mesh(), Mesh()
    for x, y, z in scatter(FOREST, outlines[FOREST], TREE_COUNT, 7.0):
        s = rng.uniform(0.85, 1.15)
        trunks.cylinder(x, y, 0.4 * s, z - 0.5, z + TRUNK_HEIGHT * s, 8, "wood")
        leaves.cylinder(x, y, 3.0 * s, z + 2.5 * s, z + (TRUNK_HEIGHT + 1.5) * s, 10, "leaves", r_top=0.05)
    trunks.build("Trunks")
    leaves.build("Leaves", col=False)
    stones = Mesh()
    for base, outline, count in ((BEACH, coast, BOULDER_COUNT * 2 // 3), (CLIFF, outlines[CLIFF], BOULDER_COUNT // 3)):
        for x, y, z in scatter(base, outline, count, 10.0):
            if base == BEACH and inside(np.array([[x, y]]), outlines[FOREST])[0]:
                continue
            s = rng.uniform(0.7, 1.4)
            stones.cylinder(x, y, s, z - 0.4, z + 0.55 * s, 7, "rock", r_top=s * 0.6)
    stones.build("Stones")

    path = os.path.join(PROJECT_DIR, "assets", "models", "island.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("저장:", path, "/ 오브젝트", len(bpy.data.objects), "/ 면", sum(len(m.polygons) for m in bpy.data.meshes))


## MCP 등으로 exec할 때는 PROJECT_DIR을 먼저 정의해 둔다
if __name__ == "__main__" or "PROJECT_DIR" in globals():
    PROJECT_DIR = globals().get("PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    build()
