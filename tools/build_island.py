"""섬 모델 생성 (기획서 섬 구성 > 배치). 실행하면 assets/models/island.blend를 새로 만든다.
    blender --background --factory-startup --python-exit-code 1 --python tools/build_island.py
자리와 높이는 tools/island_layout.py에서 정한다. 만든 뒤 tools/build_level.py로 레벨 씬도 다시 만든다.

이름 끝 "-col"은 Godot 임포트 때 trimesh 충돌(StaticBody3D, 레이어 1 world)이 붙는다. 충돌은 앞면에서만 걸린다.
벽 면의 UV: x = 벽 전체 높이, y = 앞의 땅에서 잰 높이 (둘 다 1.5m 단위). 벽의 가로 선(assets/shaders/terrain.gdshader)이 쓴다.
"""
import math
import os
import random
import sys

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_DIR, "tools"))
import bpy
import numpy as np
from mathutils import Vector, geometry

import island_layout as L

STEP = 1.5
TRUNK_HEIGHT = 7.0


def build():
    island = L.Island()
    levels = island.levels
    problems = island.check()
    assert not problems, "배치가 겹침:\n" + "\n".join(problems)
    rng = random.Random(7)

    ## ---- Blender 쪽 도우미. 파일을 새로 열지 않고 비운다
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(coll):
            coll.remove(item)
    mats = {}
    for name, rgb in {
        "sand": (0.85, 0.76, 0.52), "seabed": (0.55, 0.52, 0.42), "grass": (0.32, 0.55, 0.25), "grass_dark": (0.24, 0.46, 0.2),
        "rock": (0.45, 0.43, 0.40), "cliff_top": (0.55, 0.52, 0.45), "summit_top": (0.85, 0.87, 0.9), "wood": (0.42, 0.28, 0.16),
        "leaves": (0.18, 0.42, 0.2), "hut": (0.6, 0.58, 0.55), "dark": (0.01, 0.01, 0.015),
        "trail": (0.50, 0.28, 0.14), "trail_side": (0.68, 0.47, 0.26),  ## terrain.gdshader의 흙길 색과 같게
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
            self.verts, self.faces, self.mats, self.uvs = [], [], [], []

        def add(self, verts, faces, mat, uvs=None):
            """mat: 재질 이름 하나 또는 면마다 이름. uvs: 면마다 모서리의 (벽 높이, 땅에서 높이) 미터"""
            n = len(self.verts)
            self.verts += [tuple(map(float, v)) for v in verts]
            self.faces += [tuple(int(i) + n for i in f) for f in faces]
            self.mats += [mat] * len(faces) if isinstance(mat, str) else list(mat)
            self.uvs += uvs or [((0.0, 0.0),) * len(f) for f in faces]

        def wall(self, a, b, base_a, base_b, mat="rock", bottom=1.0):
            """a, b(윗모서리 x, y, z) 아래의 벽. 앞면은 a → b로 갈 때 오른쪽. base는 벽 앞 땅 높이"""
            if abs(base_a - base_b) > 0.8:  ## 공터 끝처럼 땅이 끊기는 곳은 선이 기울지 않게 한 높이로 본다
                base_a = base_b = max(base_a, base_b)
            low_a, low_b = min(base_a - bottom, a[2] - 0.01), min(base_b - bottom, b[2] - 0.01)
            verts = [(a[0], a[1], low_a), (b[0], b[1], low_b), (b[0], b[1], b[2]), (a[0], a[1], a[2])]
            ta, tb = max(a[2] - base_a, 0.0), max(b[2] - base_b, 0.0)
            self.add(verts, [(0, 1, 2, 3)], mat, [((ta, low_a - base_a), (tb, low_b - base_b), (tb, tb), (ta, ta))])

        def prism(self, ring, z, base, side="rock", top=None, bottom=1.0, r_top=None):
            """반시계 바닥 ring(x, y)을 z까지 세운 기둥. base: 앞 땅 높이 하나 또는 점마다"""
            n = len(ring)
            base = [base] * n if np.isscalar(base) else list(base)
            upper = ring if r_top is None else r_top
            for i in range(n):
                j = (i + 1) % n
                lo_i, lo_j = base[i] - bottom, base[j] - bottom
                self.add([(*ring[i], lo_i), (*ring[j], lo_j), (*upper[j], z), (*upper[i], z)], [(0, 1, 2, 3)], side,
                         [((z - base[i], -bottom), (z - base[j], -bottom), (z - base[j], z - base[j]), (z - base[i], z - base[i]))])
            self.add([(*p, z) for p in upper], [tuple(range(n))], top or side)

        def box(self, bx0, bx1, by0, by1, bz0, bz1, side="rock", top=None, ground=None):
            """축에 나란한 상자. ground를 주면 옆면에 선을 긋는다"""
            v = [(x, y, z) for z in (bz0, bz1) for y in (by0, by1) for x in (bx0, bx1)]
            faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
            uvs = None
            if ground is not None:
                uvs = [((0.0, 0.0),) * 4] * 2 + [tuple((bz1 - ground, v[k][2] - ground) for k in f) for f in faces[2:]]
            self.add(v, faces, [side, top or side, side, side, side, side], uvs)

        def build(self, name, col=True, smooth_faces=False):
            me = bpy.data.meshes.new(name)
            me.from_pydata(self.verts, [], self.faces)
            used = sorted(set(self.mats))
            for n in used:
                me.materials.append(mats[n])
            me.polygons.foreach_set("material_index", [used.index(n) for n in self.mats])
            me.polygons.foreach_set("use_smooth", [smooth_faces] * len(self.faces) if isinstance(smooth_faces, bool) else smooth_faces)
            ## 내보낼 때 v가 뒤집힌다(1 - v)
            layer = me.uv_layers.new(name="wall")
            layer.data.foreach_set("uv", [c for f in self.uvs for top, k in f for c in (top / STEP, 1.0 - k / STEP)])
            me.update()
            ob = bpy.data.objects.new(name + ("-col" if col else ""), me)
            bpy.context.scene.collection.objects.link(ob)

    def circle(x, y, r, n, jitter=0.0):
        return [(x + r * rng.uniform(1 - jitter, 1 + jitter) * math.cos(2 * math.pi * k / n), y + r * rng.uniform(1 - jitter, 1 + jitter) * math.sin(2 * math.pi * k / n))
                for k in range(n)]

    ## ---- 고원 윗면: 격자 + 물가 고리 점을 윤곽 안에서 삼각형으로 나누고, 둘레에 벽을 세운다
    def surface(i):
        outline = island.outline[i]
        if i == L.BEACH:
            h = L.MAP_HALF
            outline = L.resample([(-h, -h), (h, -h), (h, h), (-h, h)], 16.0, True)
        lo, hi = outline.min(0), outline.max(0)
        grid = np.array([(x + rng.uniform(-0.8, 0.8), y + rng.uniform(-0.8, 0.8)) for x in np.arange(lo[0], hi[0], 4.5) for y in np.arange(lo[1], hi[1], 4.5)])
        if i == L.BEACH:  ## 먼 바다 바닥은 성기게
            far = ~L.inside(grid, island.plain[0])
            far[far] = L.edge_dist(grid[far], island.plain[0]) > 28.0
            coarse = np.array([(x, y) for x in np.arange(lo[0] + 12, hi[0], 24.0) for y in np.arange(lo[1] + 12, hi[1], 24.0)])
            off = ~L.inside(coarse, island.plain[0])
            off[off] = L.edge_dist(coarse[off], island.plain[0]) > 28.0
            grid = np.vstack([grid[~far], coarse[off]])
        if i < L.PEAK:  ## 위 고원 속에 깊이 묻힐 점은 뺀다
            grid = grid[~L.inside(grid, island.outline[i + 1]) | (L.edge_dist(grid, island.outline[i + 1]) < 10.0)]
        ## 길과 비탈은 촘촘하게. 길 가장자리는 점을 줄지어 놓아 또렷하게 꺾는다
        edges = []
        for _, main, width, line, _, _, low in island.ramps:
            if low == i:
                way = np.gradient(line[:, :2], axis=0)
                left = np.stack([-way[:, 1], way[:, 0]], 1) / np.hypot(*way.T)[:, None] * width / 2
                edges += [L.resample(line[:, :2] + left, 1.5), L.resample(line[:, :2] - left, 1.5)]
                for end, step in ((line[0], -1), (line[-1], 1)):
                    edges.append(np.linspace(end[:2] - left[0 if step < 0 else -1], end[:2] + left[0 if step < 0 else -1], 6))
        for g, (_, p, d, t, _) in zip(L.GATES, island.pads):
            if g[1] - 1 == i:
                edges.append(L.resample([p + d - t * L.GATE_HALF, p - d * L.GATE_DEPTH - t * L.GATE_HALF, p - d * L.GATE_DEPTH + t * L.GATE_HALF, p + d + t * L.GATE_HALF], 2.0))
        edges += [np.array(circle(x, y, r, int(r * 3))) for _, x, y, r, g, _, _ in L.KNOLLS if g == i]
        if edges:
            fine = np.stack(np.meshgrid(np.arange(lo[0], hi[0], 2.25), np.arange(lo[1], hi[1], 2.25)), 2).reshape(-1, 2)
            heap = lambda p: island.bank(p, i)[0] > L.BASE[i] + island._natural(p, i)[0] - 3.0
            fine, grid = fine[heap(fine)], grid[~heap(grid)]
            grid = np.vstack([grid, fine])
            if i < L.PEAK:
                grid = grid[~L.inside(grid, island.outline[i + 1]) | (L.edge_dist(grid, island.outline[i + 1]) < 10.0)]
            edges = np.vstack(edges)
            grid = grid[np.concatenate([np.hypot(*(q[:, None] - edges[None]).transpose(2, 0, 1)).min(1) > 1.25 for q in np.array_split(grid, len(grid) // 2000 + 1)])]
        extra = list(edges)
        keep = np.ones(len(grid), bool)
        for _, x, y, rad, g in L.POOLS:
            if g != i:
                continue
            keep &= island.basin(grid, x, y, rad, True) < -3.0
            for inset in (-2.0, 0, 0.7, 1.4, 2.1, 5):
                for th in np.linspace(0, 2 * math.pi, max(10, int(2 * math.pi * (rad - max(inset, 0)) / 2.0)), endpoint=False):
                    rr = island.lake_radius(x, y, rad, th) - inset
                    if rr > 0.6:
                        extra.append((x + rr * math.cos(th), y + rr * math.sin(th)))
            extra.append((x, y))
        for lake in L.LAKES:  ## 물가는 등고선을 따라, 안쪽은 촘촘한 격자로
            if lake[1] == i:
                keep &= L.lake_basin(grid, lake) < -3.2
                rim = np.vstack([L.lake_ring(lake, inset) for inset in (-2.4, -0.8, 0.5)])
                for half, across, on in island._channel(rim, i):  ## 물길 가장자리에 톱니가 생기지 않게
                    rim = rim[~(on & (across < half + 1.8) & (L.lake_basin(rim, lake) < 0))]
                extra += list(rim)
                spine = np.array(lake[2], float)
                low, high = (spine[:, :2] - spine[:, 2:]).min(0) - 4, (spine[:, :2] + spine[:, 2:]).max(0) + 4
                inner = np.stack(np.meshgrid(np.arange(low[0], high[0], 1.8), np.arange(low[1], high[1], 1.8)), 2).reshape(-1, 2)
                extra += list(inner[L.lake_basin(inner, lake) > 1.6])
        for half, across, on in island._channel(grid, i):
            keep &= ~(on & (across < half + 2.5))
        for g, a, b, half in L.CHANNELS:
            if g == i:
                a, b = np.array(a, float), np.array(b, float)
                u = (b - a) / np.hypot(*(b - a))
                v = np.array([-u[1], u[0]])
                for s in np.arange(1.0, np.hypot(*(b - a)), 2.0):
                    extra += [a + u * s + v * t for t in (-half - L.CHANNEL_BANK, -half, 0, half, half + L.CHANNEL_BANK)]
        pts = np.concatenate([grid[keep]] + ([np.array(extra)] if extra else []))
        if i > L.BEACH:
            pts = pts[L.inside(pts, outline)]
            pts = pts[L.edge_dist(pts, outline) > 0.8]
        ring = list(range(len(outline)))
        area = np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1])
        assert area > 0, "윤곽은 반시계여야 함: %s" % L.NAMES[i]
        verts, _, faces = geometry.delaunay_2d_cdt([Vector(p) for p in np.concatenate([outline, pts])], [], [ring], 1, 0.001, False)[:3]
        flat, tri = np.array([tuple(v) for v in verts]), np.array(faces)
        z = island.height(flat, i)
        a, b, d = flat[tri[:, 0]], flat[tri[:, 1]], flat[tri[:, 2]]
        flip = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) < 0
        tri[flip] = tri[flip][:, ::-1]
        center = (a + b + d) / 3.0
        if i < L.PEAK:
            deep = L.inside(center, island.outline[i + 1]) & (L.edge_dist(center, island.outline[i + 1]) > 5.0)
            tri, center = tri[~deep], center[~deep]
        names = ["sand", "grass", "grass", "cliff_top", "cliff_top", "summit_top", "summit_top"]
        dark = {L.FOREST: "grass_dark", L.FOREST_TOP: "grass_dark"}.get(i, names[i])
        mat = np.where(L.noise(center[:, 0] / 17, center[:, 1] / 17, 3) > 0.25, dark, names[i]).astype(object)
        for lake in L.LAKES:
            if lake[1] == i:
                ## 모두 물에 잠긴 면만. 모서리가 물 밖으로 나오면 물가에 조각처럼 보인다
                mat[(L.lake_basin(center, lake) > 0) & (z[tri].max(1) < levels[lake[0]] + L.LAKE_WATER)] = "seabed"
        for half, across, on in island._channel(center, i):  ## 물길 바닥. 굴 지붕 윗면과 같은 색
            mat[on & (across < half)] = "seabed"
        road = island.bank(center, i)[1]
        mat[road == 1], mat[road == 2] = "trail", "trail_side"
        on_bank = island.bank(flat, i)[0] > L.BASE[i] + island._natural(flat, i)[0] - 1.0
        rough = (road > 0) | on_bank[tri].any(1)
        corner = flat[tri]
        side_a, side_b = np.column_stack([corner[:, 1] - corner[:, 0], z[tri[:, 1]] - z[tri[:, 0]]]), np.column_stack([corner[:, 2] - corner[:, 0], z[tri[:, 2]] - z[tri[:, 0]]])
        up = np.cross(side_a, side_b)
        slope = np.degrees(np.arccos(np.clip(up[:, 2] / np.maximum(np.linalg.norm(up, axis=1), 1e-9), -1, 1)))
        steep = (slope > 45) & ~rough & (np.abs(up[:, 2]) > 0.2)
        if i < L.PEAK:  ## 위 고원 아래(숏컷 바닥 밑)는 보이지 않는다
            steep &= ~L.inside(center, island.plain[i + 1])
        if steep.any():
            too_steep.append("%s: 비탈이 아닌데 45도를 넘는 땅 %d곳 %s" % (L.NAMES[i], steep.sum(), center[steep][:6].round().tolist()))
        me = Mesh()
        me.add(np.column_stack([flat, z]), tri, list(mat))
        me.build(L.NAMES[i], smooth_faces=[bool(v) for v in road == 0])  ## 길만 각지게 두어 가장자리가 또렷하다
        if i == L.BEACH:
            return
        top = island.height(outline, i)
        out = np.roll(outline, -1, axis=0) - outline
        out = np.stack([out[:, 1], -out[:, 0]], 1) / np.hypot(out[:, 0], out[:, 1])[:, None]
        nxt = np.roll(outline, -1, axis=0)

        def before(p):  ## 벽 바로 앞(바깥 0.4m)에서 발을 딛는 높이
            q = p + out * 0.4
            return np.maximum(island.height(q, i - 1), shortcut_floor(q))
        front_a, front_b = before(outline + (nxt - outline) * 0.02), before(outline + (nxt - outline) * 0.98)
        wall = Mesh()
        for k in range(len(outline)):
            n = (k + 1) % len(outline)
            wall.wall((*outline[k], top[k]), (*outline[n], top[n]), front_a[k], front_b[k], bottom=3.0)
        wall.build(L.NAMES[i] + "Wall")

    def shortcut_floor(pts):
        z = np.full(len(pts), -99.0)
        for g, (_, p, d, t, level) in zip(L.GATES, island.pads):
            rel = pts - p
            a, b = rel @ d, rel @ t - g[5]
            on = (np.abs(b) < L.SHORTCUT_HALF) & (a > 0) & (a < g[6])
            z[on] = level + (L.BASE[g[1]] - level) * a[on] / g[6]
        return z

    too_steep = []
    for i in range(7):
        surface(i)
    assert not too_steep, "\n".join(too_steep)

    ## ---- 메인 경사로의 낭떠러지 쪽 가장자리에 낮은 돌
    edge_stones = Mesh()
    for name, main, width, line, _, _, low in island.ramps:
        way = np.gradient(line[:, :2], axis=0)
        left = np.stack([-way[:, 1], way[:, 0]], 1) / np.hypot(*way.T)[:, None]
        for s in (1, -1):
            drop = line[:, 2] - island.ground(line[:, :2] + s * left * (width / 2 + 2.0))
            for k in range(4, len(line) - 4, 5):
                if main and drop[k] > 2.0 and rng.random() < 0.7:
                    r = rng.uniform(0.3, 0.5)
                    q = line[k, :2] + s * left[k] * (width / 2 - 0.7)
                    edge_stones.prism(circle(*q, r, 6, 0.15), line[k, 2] + r * 0.9, line[k, 2], "rock", bottom=0.4, r_top=circle(*q, r * 0.6, 6, 0.1))
    edge_stones.uvs = [((0.0, 0.0),) * len(f) for f in edge_stones.faces]
    edge_stones.build("EdgeStones", col=False)

    ## ---- 숏컷
    for g, (name, p, d, t, level) in zip(L.GATES, island.pads):
        at = lambda a, b, z: (*(p + d * a + t * (g[5] + b)), z)
        s, top = L.SHORTCUT_HALF, L.BASE[g[1]]
        me = Mesh()
        floor = [at(0, -s, level), at(0, s, level), at(g[6], s, top), at(g[6], -s, top)]
        me.add(floor, [(0, 1, 2, 3) if t[0] * d[1] - t[1] * d[0] > 0 else (3, 2, 1, 0)], "trail_side")
        lintel = [at(0, -s, 0)[:2], at(0, s, 0)[:2], at(1.0, s, 0)[:2], at(1.0, -s, 0)[:2]]
        me.prism(lintel if t[0] * d[1] - t[1] * d[0] > 0 else lintel[::-1], top, level + L.SHORTCUT_DOOR, "hut", bottom=0.0)
        me.add([(*q, level + L.SHORTCUT_DOOR) for q in lintel], [(3, 2, 1, 0) if t[0] * d[1] - t[1] * d[0] > 0 else (0, 1, 2, 3)], "hut")
        me.uvs = [((0.0, 0.0),) * len(f) for f in me.faces]
        me.build("Shortcut" + name)

    ## ---- 물체
    for name, x, y, _, h, shape in L.PILLARS:
        me, ground, r = Mesh(), levels[name], L.PILLAR_HALF
        if shape == "stump":
            me.prism(circle(x, y, r, 16), ground + h, ground, "wood", bottom=0.5)
            me.build("Stump" + name[5:])
        else:
            me.box(x - r, x + r, y - r, y + r, ground - 0.5, ground + h, "rock", "cliff_top", ground)
            me.build("Rock" + name[5:])

    HALF, HEIGHT, WALL, DOOR, DOOR_HEIGHT = 2.5, 3.5, 0.5, 1.0, 2.2
    for name, x, y, _ in L.HUTS:
        g = levels[name]
        me = Mesh()
        for x0, x1, y0, y1, z0, z1 in ((-HALF, HALF, -HALF, -HALF + WALL, 0, HEIGHT), (-HALF, -HALF + WALL, -HALF, HALF, 0, HEIGHT), (HALF - WALL, HALF, -HALF, HALF, 0, HEIGHT),
                                       (-HALF, -DOOR, HALF - WALL, HALF, 0, HEIGHT), (DOOR, HALF, HALF - WALL, HALF, 0, HEIGHT),
                                       (-DOOR, DOOR, HALF - WALL, HALF, DOOR_HEIGHT, HEIGHT), (-HALF, HALF, -HALF, HALF, HEIGHT, HEIGHT + 0.4)):
            me.box(x + x0, x + x1, y + y0, y + y1, g + z0, g + z1, "hut")
        for f in range(len(me.faces)):  ## 문은 북쪽. 선은 지붕 꼭대기까지의 높이로 센다
            if len({me.verts[k][2] for k in me.faces[f]}) > 1:
                me.uvs[f] = tuple((HEIGHT + 0.4, me.verts[k][2] - g) for k in me.faces[f])
        me.build(name)

    ## 작은 폭포 뒤 굴의 지붕 (물길 바닥이기도 하다)
    me = Mesh()
    fx, fy = L.SMALL_FALL
    me.box(fx - L.ALCOVE_HALF, fx + L.ALCOVE_HALF, fy, fy + L.ALCOVE_DEPTH, levels["LakeSmallFall"] + L.ALCOVE_CEILING, L.BASE[L.FOREST] - L.CHANNEL_DEPTH, "rock", "seabed")
    me.build("AlcoveRoof")

    ## 동굴 바위: 앞이 뚫리고 속이 검은 둥근 바위
    for name, x, y, _, (dx, dy) in L.CAVES:
        me, g = Mesh(), levels[name]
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

    ## 못 오르는 봉우리: 위로 갈수록 좁아지는 바위. 옆면은 걸을 수 없게 가파르다
    me = Mesh()
    for x, y, r, h in L.SPIRES:
        n = 11
        rings, mids = [], [(0.0, 1.0), (0.35, 0.86), (0.72, 0.7), (1.0, 0.42)]
        base = island.ground(np.array(circle(x, y, r, n)))
        lean = (rng.uniform(-0.12, 0.12) * r, rng.uniform(-0.12, 0.12) * r)
        for part_h, k in mids:
            rings.append([(px, py) for px, py in circle(x + lean[0] * part_h, y + lean[1] * part_h, r * k, n, 0.07)])
        tops = [[base[i] + (base.mean() + h - base[i]) * m[0] for i in range(n)] for m in mids]
        tops[0] = [b - 1.5 for b in base]
        for a in range(3):
            for i in range(n):
                j = (i + 1) % n
                hi, hj = base.mean() + h - base[i], base.mean() + h - base[j]
                me.add([(*rings[a][i], tops[a][i]), (*rings[a][j], tops[a][j]), (*rings[a + 1][j], tops[a + 1][j]), (*rings[a + 1][i], tops[a + 1][i])], [(0, 1, 2, 3)], "rock",
                       [((hi, tops[a][i] - base[i]), (hj, tops[a][j] - base[j]), (hj, tops[a + 1][j] - base[j]), (hi, tops[a + 1][i] - base[i]))])
        me.add([(*q, z) for q, z in zip(rings[3], tops[3])], [tuple(range(n))], "rock")
    me.build("Spires")

    ## ---- 장식: 벽·길·물체에서 떨어진 곳에만 둔다 (지름길이 되지 않게)
    trails = [(p, L.MAIN_HALF if main else L.SIDE_HALF) for main, p in island.trails] + [(r[3][:, :2], r[2] / 2) for r in island.ramps]

    def scatter(i, count, gap):
        p = np.array([(rng.uniform(-460, 460), rng.uniform(-460, 460)) for _ in range(count * 40)])
        p = p[L.inside(p, island.plain[i]) & ~L.inside(p, island.plain[i + 1])]
        p = p[(L.edge_dist(p, island.plain[i]) >= 6.0) & (L.edge_dist(p, island.plain[i + 1]) >= 12.0)]
        for line, half in trails:
            p = p[L.line_dist(p, line)[0] >= half + 4.0]
        p = p[island.bank(p, i)[0] < L.BASE[i] - 1.0]
        for _, q, d, t, _ in island.pads:
            p = p[np.hypot(*(p - q).T) >= 30.0]
        for x, y, r, _ in L.SPIRES:
            p = p[np.hypot(p[:, 0] - x, p[:, 1] - y) >= r + 5.0]
        for _, x, y, g, rad in island.flats:
            if g == i:
                p = p[np.hypot(p[:, 0] - x, p[:, 1] - y) >= rad + 4.0]
        out = []
        for q in p:
            if len(out) < count and all(math.hypot(q[0] - o[0], q[1] - o[1]) >= gap for o in out):
                out.append(q)
        return np.column_stack([out, island.height(np.array(out), i)])

    trunks, leaves, stones = Mesh(), Mesh(), Mesh()
    for i, count in ((L.FOREST, L.TREE_COUNT * 3 // 4), (L.FOREST_TOP, L.TREE_COUNT // 4)):
        for x, y, z in scatter(i, count, 7.0):
            s = rng.uniform(0.85, 1.25)
            trunks.prism(circle(x, y, 0.4 * s, 8), z + TRUNK_HEIGHT * s, z, "wood", bottom=0.5)
            leaves.prism(circle(x, y, 3.0 * s, 10), z + (TRUNK_HEIGHT + 1.5) * s, z + 2.5 * s, "leaves", bottom=0.0, r_top=circle(x, y, 0.05, 10))
            leaves.add([(*q, z + 2.5 * s) for q in circle(x, y, 3.0 * s, 10)], [tuple(range(10))[::-1]], "leaves")
    for i, count in ((L.BEACH, L.BOULDER_COUNT // 2), (L.CLIFF, L.BOULDER_COUNT // 4), (L.CLIFF_TOP, L.BOULDER_COUNT // 4)):
        for x, y, z in scatter(i, count, 9.0):
            s = rng.uniform(0.7, 1.4)
            stones.prism(circle(x, y, s, 7, 0.1), z + 0.55 * s, z, "rock", r_top=circle(x, y, s * 0.6, 7, 0.1))
    for me, name, col in ((trunks, "Trunks", True), (leaves, "Leaves", False), (stones, "Stones", True)):
        me.uvs = [((0.0, 0.0),) * len(f) for f in me.faces]
        me.build(name, col)

    path = os.path.join(PROJECT_DIR, "assets", "models", "island.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("저장:", path, "/ 오브젝트", len(bpy.data.objects), "/ 면", sum(len(m.polygons) for m in bpy.data.meshes))


build()
