"""섬 모델 생성 (기획서 섬 구성 > 배치). 실행하면 assets/models/island.blend를 새로 만든다.
    blender --background --factory-startup --python-exit-code 1 --python tools/build_island.py
자리와 높이는 tools/island_layout.py에서 정한다. 만든 뒤 tools/build_level.py로 레벨 씬도 다시 만든다.

이름 끝 "-col"은 Godot 임포트 때 trimesh 충돌(StaticBody3D, 레이어 1 world)이 붙는다. 충돌은 앞면에서만 걸린다.
벽 면의 UV: x = 벽 전체 높이, y = 앞의 땅에서 잰 높이 (둘 다 3m 단위). 벽의 가로 선(assets/shaders/terrain.gdshader)이 쓴다.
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

STEP = L.STEP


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
    colors = {
        "seabed": (0.55, 0.52, 0.42), "cliff_top": (0.55, 0.52, 0.45), "summit_top": (0.85, 0.87, 0.9), "wood": (0.42, 0.28, 0.16),
        "leaves": (0.18, 0.42, 0.2), "hut": (0.6, 0.58, 0.55), "dark": (0.01, 0.01, 0.015), "plank": (0.55, 0.36, 0.2),
        "round_leaves": (0.30, 0.58, 0.20), "cactus": (0.22, 0.46, 0.24), "dry": (0.62, 0.46, 0.22), "cap_red": (0.70, 0.20, 0.22), "cap_purple": (0.45, 0.28, 0.55), "stem": (0.80, 0.76, 0.64),
        "petal_a": (0.95, 0.80, 0.25), "petal_b": (0.92, 0.45, 0.60),
    }
    ## 땅과 벽의 색: 방향(동, 북, 서, 남)마다 다르다 (기획서 섬 구성 > 네 방향)
    for kind, tones in {
        "sand": ((0.80, 0.52, 0.34), (0.66, 0.70, 0.74), (0.50, 0.47, 0.34), (0.85, 0.76, 0.52)),
        "grass": ((0.70, 0.42, 0.25), (0.50, 0.63, 0.58), (0.28, 0.42, 0.24), (0.36, 0.60, 0.24)),
        "grass_dark": ((0.62, 0.35, 0.21), (0.78, 0.84, 0.88), (0.22, 0.35, 0.25), (0.28, 0.51, 0.20)),
        "stone": ((0.74, 0.38, 0.24), (0.64, 0.72, 0.80), (0.38, 0.44, 0.33), (0.60, 0.58, 0.44)),
        "stone_dark": ((0.66, 0.31, 0.19), (0.80, 0.86, 0.92), (0.30, 0.38, 0.29), (0.42, 0.54, 0.30)),
        "rock": ((0.58, 0.27, 0.17), (0.44, 0.51, 0.60), (0.31, 0.32, 0.27), (0.45, 0.43, 0.40)),
        "band": ((0.76, 0.48, 0.30), (0.55, 0.63, 0.72), (0.27, 0.36, 0.25), (0.50, 0.47, 0.42)),
    }.items():
        colors.update({"%s_%d" % (kind, k): rgb for k, rgb in enumerate(tones)})
    colors["rock"] = colors["rock_3"]
    for name, rgb in colors.items():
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
            low_a, low_b = min(base_a - bottom, a[2] - 0.01), min(base_b - bottom, b[2] - 0.01)
            verts = [(a[0], a[1], low_a), (b[0], b[1], low_b), (b[0], b[1], b[2]), (a[0], a[1], a[2])]
            ta, tb = max(a[2] - base_a, 0.0), max(b[2] - base_b, 0.0)
            self.add(verts, [(0, 1, 2, 3)], mat, [((ta, low_a - base_a), (tb, low_b - base_b), (tb, tb), (ta, ta))])

        def prism(self, ring, z, base, side="rock", top=None, bottom=1.0, r_top=None):
            """반시계 바닥 ring(x, y)을 z까지 세운 기둥. base: 앞 땅 높이 하나 또는 점마다"""
            n = len(ring)
            base = [base] * n if np.isscalar(base) else [min(b, z - 0.01) for b in base]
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

    def rock_of(x, y, zone):
        """그 자리의 바위 색. 정상은 한 가지 모습이다"""
        return "rock" if L.ZONE[zone] == 3 else "rock_%d" % L.theme([(x, y)])[0]

    def ground_of(x, y, zone):
        return "summit_top" if L.ZONE[zone] == 3 else "%s_%d" % (("sand", "grass", "stone")[L.ZONE[zone]], L.theme([(x, y)])[0])

    def circle(x, y, r, n, jitter=0.0):
        return [(x + r * rng.uniform(1 - jitter, 1 + jitter) * math.cos(2 * math.pi * k / n), y + r * rng.uniform(1 - jitter, 1 + jitter) * math.sin(2 * math.pi * k / n))
                for k in range(n)]

    ## ---- 고원 윗면: 격자 + 물가를 따라가는 점을 윤곽 안에서 삼각형으로 나누고, 둘레에 벽을 세운다
    def surface(i):
        outline = island.outline[i]
        if i == L.BEACH:
            h = L.MAP_HALF
            outline = L.resample([(-h, -h), (h, -h), (h, h), (-h, h)], 16.0, True)
        lo, hi = outline.min(0), outline.max(0)
        axes = [np.arange(lo[c], hi[c], 5.0) for c in (0, 1)]
        grid = np.stack(np.meshgrid(*axes), 2).reshape(-1, 2)
        grid = grid + np.array([(rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)) for _ in range(len(grid))])
        if i == L.BEACH:  ## 먼 바다 바닥은 성기게
            near = lambda p: L.inside(p, island.plain[0]) | (L.edge_dist(p, island.plain[0]) < 28.0)
            coarse = np.stack(np.meshgrid(np.arange(lo[0] + 12, hi[0], 24.0), np.arange(lo[1] + 12, hi[1], 24.0)), 2).reshape(-1, 2)
            grid = np.vstack([grid[near(grid)], coarse[~near(coarse)]])
        if i < L.PEAK:  ## 위 단 속에 깊이 묻힐 점은 뺀다
            grid = grid[~L.inside(grid, island.outline[i + 1]) | (L.edge_dist(grid, island.outline[i + 1]) < 10.0)]
        else:
            grid = grid[L.inside(grid, outline)]
        extra = []
        keep = np.ones(len(grid), bool)
        for _, x, y, rad, g in island.pools:
            if g != i:
                continue
            keep &= island.basin(grid, x, y, rad) < -3.0
            for inset in (-2.0, 0, 0.7, 1.4, 2.1, 5):
                for th in np.linspace(0, 2 * math.pi, max(10, int(2 * math.pi * (rad - max(inset, 0)) / 2.0)), endpoint=False):
                    d = np.array((math.cos(th), math.sin(th)))
                    rr = float(island.basin(np.array([(x, y)]) + d * 1e-6, x, y, rad)[0]) - inset
                    if rr > 0.6:
                        extra.append((x + rr * d[0], y + rr * d[1]))
            extra.append((x, y))
        for lake in island.lakes:  ## 물가는 등고선을 따라, 안쪽은 촘촘한 격자로
            if lake[1] == i:
                keep &= L.lake_basin(grid, lake) < -3.2
                extra += [p for inset in (-2.4, -0.8, 0.5) for p in L.lake_ring(lake, inset)]
                spine = np.array(lake[3], float)
                low, high = (spine[:, :2] - spine[:, 2:]).min(0) - 4, (spine[:, :2] + spine[:, 2:]).max(0) + 4
                inner = np.stack(np.meshgrid(np.arange(low[0], high[0], 1.8), np.arange(low[1], high[1], 1.8)), 2).reshape(-1, 2)
                extra += list(inner[L.lake_basin(inner, lake) > 1.6])
        ## 강: 물가와 나란한 줄로 점을 놓는다
        river = island.rivers[i]
        edge = island.river_edge(grid, i)[0]
        keep &= (edge < -5.8) | (edge > 1.0 + 3.4 * river["deep"].max())
        rows = []
        for half, sign in (("left", 1), ("right", -1)):
            for inset in (-4.6, -2.5, -1.2, 0.0, 0.6, 1.2, 2.2, 3.4, 4.8, 6.0, 8.0):
                offset = river[half] - inset
                on = offset > (0.5 if inset < 6 else 1.5)
                row, out = (river["line"] + river["side"] * (offset * sign)[:, None])[on], river["side"][on] * sign
                for _ in range(6):  ## 폭이 변하는 곳에서도 물가와 나란하게 옮긴다
                    row = row + out * np.clip(island.river_edge(row, i)[0] - inset, -1, 1)[:, None] * 0.8
                rows.append(row)
        rows = np.vstack(rows)
        inset = island.river_edge(rows, i)[0]
        extra += list(rows[inset > -4.8])
        pts = np.concatenate([grid[keep], np.array(extra)])
        if i > L.BEACH:
            pts = pts[L.inside(pts, outline)]
            pts = pts[L.edge_dist(pts, outline) > 0.6]
        pts = pts[np.unique(np.round(pts / 0.45).astype(int), axis=0, return_index=True)[1]]  ## 굽이 안쪽에서 몰리는 점은 하나만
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
        zone = L.ZONE[i]
        if zone == 3:
            mat = np.full(len(center), "summit_top", object)
        else:
            patch = L.noise(center[:, 0] / 17, center[:, 1] / 17, 3) > 0.25
            kind = np.where(patch, ("sand", "grass_dark", "stone_dark")[zone], ("sand", "grass", "stone")[zone])
            mat = np.array(["%s_%d" % (a, b) for a, b in zip(kind, L.theme(center))], object)
        for lake in island.lakes:
            if lake[1] == i:
                ## 모두 물에 잠긴 면만. 모서리가 물 밖으로 나오면 물가에 조각처럼 보인다
                mat[(L.lake_basin(center, lake) > 0) & (z[tri].max(1) < levels[lake[0]] + L.LAKE_WATER)] = "seabed"
        edge, where = island.river_edge(center, i)
        mat[(edge > 0) & (z[tri].max(1) < np.interp(where, np.arange(len(river["z"])), river["z"]))] = "seabed"
        corner = np.dstack([flat[tri], z[tri]])
        up = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        slope = np.degrees(np.arccos(np.clip(up[:, 2] / np.maximum(np.linalg.norm(up, axis=1), 1e-9), -1, 1)))
        steep = (slope > 45) & (np.abs(up[:, 2]) > 0.2)
        if i < L.PEAK:
            steep &= ~L.inside(center, island.plain[i + 1])
        if steep.any():
            too_steep.append("%s: 45도를 넘는 땅 %d곳 %s" % (L.NAMES[i], steep.sum(), center[steep][:6].round().tolist()))
        me = Mesh()
        me.add(np.column_stack([flat, z]), tri, list(mat))
        me.build(L.NAMES[i], smooth_faces=True)
        if i == L.BEACH:
            return
        top = island.height(outline, i)
        nxt = np.roll(outline, -1, axis=0)
        out = nxt - outline
        out = np.stack([out[:, 1], -out[:, 0]], 1) / np.hypot(out[:, 0], out[:, 1])[:, None]
        ## 벽 바로 앞(바깥 0.4m)에서 발을 딛는 높이
        front_a, front_b = (island.height(outline + (nxt - outline) * t + out * 0.4, i - 1) for t in (0.02, 0.98))
        wall = Mesh()
        for k in range(len(outline)):
            n = (k + 1) % len(outline)
            wall.wall((*outline[k], top[k]), (*outline[n], top[n]), front_a[k], front_b[k], rock_of(*(outline[k] + outline[n]) / 2, i), bottom=3.0)
        wall.build(L.NAMES[i] + "Wall")

    too_steep = []
    for i in range(L.TIERS):
        surface(i)
    assert not too_steep, "\n".join(too_steep)

    ## ---- 폭포 뒤 동굴의 지붕 (강바닥이기도 하다)
    me = Mesh()
    for i, x in L.FALLS.items():
        if i not in L.GATES:
            continue
        y = island.fall_y[i]
        me.box(x - L.CAVE_HALF, x + L.CAVE_HALF, y, y + L.CAVE_DEPTH, L.FOOT[i - 1] + L.CAVE_HEIGHT[i], L.RIM[i] - L.WATER_DROP - L.LIP_DEPTH, "rock", "seabed")
        me.mats[-6] = "dark"  ## 천장
    me.build("CaveRoofs")

    ## ---- 비탈의 평평한 단과 구역 턱 앞의 바위. 바위를 밟고 올라도 드는 에너지의 합은 같다
    me = Mesh()
    for zone, ring, top in island.terraces:
        me.prism(ring, top, island.height(ring, zone), rock_of(*ring[0], zone), ground_of(*ring[0], zone))
    me.build("Terraces")

    ## ---- 언덕: 비탈로 걸어 오르고, 반대쪽 벽은 뛰어 오른다
    me = Mesh()
    U, V = np.linspace(0, 1, 13), np.linspace(-1, 1, 7)
    for hill in island.hills:
        zone, x, y, *_ = hill
        u, v = np.meshgrid(U, V, indexing="ij")
        p = island.hill_point(hill, u.ravel(), v.ravel())
        at = lambda a, b: a * len(V) + b
        faces = [(at(a, b), at(a + 1, b), at(a + 1, b + 1), at(a, b + 1)) for a in range(len(U) - 1) for b in range(len(V) - 1)]
        me.add(p[:, :3], [t for f in faces for t in ((f[0], f[1], f[2]), (f[0], f[2], f[3]))], ground_of(x, y, zone))
        side = [at(a, 0) for a in range(len(U))] + [at(len(U) - 1, b) for b in range(1, len(V))] + [at(a, len(V) - 1) for a in range(len(U) - 2, -1, -1)]
        for a, b in zip(side, side[1:]):
            me.wall(p[a, :3], p[b, :3], p[a, 3], p[b, 3], rock_of(x, y, zone))
    me.build("Hills")
    me = Mesh()
    for i, count in enumerate(L.SHELF_COUNT):
        done = []
        for _ in range(count * 6):
            k = rng.randrange(len(island.plain[i]))
            p, q = island.plain[i][k - 1], island.plain[i][k]
            out = np.array((q[1] - p[1], p[0] - q[0])) / math.hypot(*(q - p))
            along = (q - p) / math.hypot(*(q - p))
            if len(done) >= count or any(math.hypot(*(q - o)) < 14 for o in done):
                continue
            high = rng.randint(1, L.GATE[i] - 1)
            rocks = [(q + out * 1.5, rng.uniform(2.6, 4.6), high)]
            if high > 1:
                rocks.append((q + out * 4.5 + along * rng.choice((-2.0, 2.0)), rng.uniform(2.0, 3.0), rng.randint(1, high - 1)))
            if island.blocked([r[0] for r in rocks], i - 1, 5.0).any() or island.blocked([q - out * 3], i, 3.0).any():
                continue
            done.append(q)
            for at, r, energy in rocks:
                ring = L.blob(*at, r, k, 9, 0.18)
                base = float(island.height([at + out * r * 0.6], i - 1)[0])
                me.prism(ring, base + L.rise(energy), base, rock_of(*at, i - 1), ground_of(*at, i - 1), bottom=3.0)
    me.build("Shelves")

    ## ---- 점프 지형
    for name, zone, _, kind, costs, water, _, _ in L.STRUCTURES:
        me = Mesh()
        ground = levels.get(name, L.SEA_LEVEL - L.FLOAT_DEPTH)
        base = L.SEA_LEVEL - L.FLOAT_DEPTH if kind == "stones" else ground
        below = base
        look = int(L.theme([island.spots[name][:2]])[0])
        rock, cover = rock_of(*island.spots[name][:2], zone), ground_of(*island.spots[name][:2], zone)
        for k, (x, y, r, top, _) in enumerate(island.solids[name]):
            side = "wood" if kind == "stump" else rock
            if kind == "floating":
                ring = L.blob(x, y, r, k, 10)
                me.prism(ring, top, top - 1.2, side, "summit_top", bottom=0.0)
                tip = [(*p, top - 1.2) for p in ring] + [(x, y, top - 1.2 - r * 1.1)]
                me.add(tip, [((j + 1) % 10, j, 10) for j in range(10)], side)
            elif kind in ("moss", "tower"):
                me.prism(L.blob(x, y, r, k, 18, 0.07), top, below, "band_0" if look == L.EAST and k % 2 else side, cover, bottom=0.6)
                below = top
            else:
                me.prism(circle(x, y, r, 16) if kind == "stump" else L.blob(x, y, r, k, 12, 0.08), top, base, side, "wood" if kind == "stump" else cover, bottom=4.6 if kind == "stones" else 0.6)
        me.build(name)

    ## ---- 퍼즐 기둥과 돌집
    h = L.PILLAR_HALF
    for name, zone, _, _, energy, _, shape in L.LIFTS:
        x, y, *_ = island.spots[name]
        me, ground = Mesh(), levels[name]
        rock, cover = rock_of(x, y, zone), ground_of(x, y, zone)
        if shape == "stump":
            me.prism(circle(x, y, h, 16), ground + L.rise(energy), ground, "wood", bottom=0.5)
        else:
            me.box(x - h, x + h, y - h, y + h, ground - 0.5, ground + L.rise(energy), rock, cover, ground)
        me.build(name + "Pillar")
    for name, zone, *_ in L.SHUTTLES:
        me, ground = Mesh(), levels[name]
        (rx, ry, rr, rz, _), _, (px, py, pr, pz, _) = island.solids[name]
        rock, cover = rock_of(rx, ry, zone), ground_of(rx, ry, zone)
        me.prism(L.blob(rx, ry, rr, 3, 12, 0.05), rz, ground, rock, cover, bottom=0.6)
        if L.ZONE[zone] == 1:  ## 서쪽 습지: 굵은 버섯. 갓이 튀어나오면 옆에서 뛰어오를 때 머리가 걸리므로 폭을 같게 한다
            me.prism(circle(px, py, pr, 16), pz - 1.0, ground, "stem", bottom=0.6)
            me.prism(circle(px, py, pr, 16), pz, pz - 1.0, "cap_red", bottom=0.0)
        else:
            me.prism(circle(px, py, pr, 16), pz, ground, rock, cover, bottom=0.6)
        me.build(name + "Pillars")

    HALF, HEIGHT, WALL, DOOR, DOOR_HEIGHT = 2.5, L.HUT_HEIGHT - 0.4, 0.5, 1.0, 2.2
    for name, *_ in L.HUTS:
        x, y, *_ = island.spots[name]
        g = levels[name]
        me = Mesh()
        for x0, x1, y0, y1, z0, z1 in ((-HALF, HALF, -HALF, -HALF + WALL, 0, HEIGHT), (-HALF, -HALF + WALL, -HALF, HALF, 0, HEIGHT), (HALF - WALL, HALF, -HALF, HALF, 0, HEIGHT),
                                       (-HALF, -DOOR, HALF - WALL, HALF, 0, HEIGHT), (DOOR, HALF, HALF - WALL, HALF, 0, HEIGHT),
                                       (-DOOR, DOOR, HALF - WALL, HALF, DOOR_HEIGHT, HEIGHT), (-HALF, HALF, -HALF, HALF, HEIGHT, HEIGHT + 0.4)):
            me.box(x + x0, x + x1, y + y0, y + y1, g + z0, g + z1, "hut")
        for f in range(len(me.faces)):  ## 선은 지붕 꼭대기까지의 높이로 센다
            if len({me.verts[k][2] for k in me.faces[f]}) > 1:
                me.uvs[f] = tuple((HEIGHT + 0.4, me.verts[k][2] - g) for k in me.faces[f])
        me.build(name)

    ## ---- 나무 다리: 살짝 솟은 널판. 밑으로 헤엄쳐 지나간다
    me, posts = Mesh(), Mesh()
    for _, _, deck, half in island.bridges:
        u = deck[-1, :2] - deck[0, :2]
        side = np.array((-u[1], u[0])) / math.hypot(*u) * half
        for k in range(len(deck) - 1):
            (ax, ay, az), (bx, by, bz) = deck[k], deck[k + 1]
            v = [(ax + s * side[0], ay + s * side[1], az - t) for t in (0, 0.25) for s in (-1, 1)] + [(bx + s * side[0], by + s * side[1], bz - t) for t in (0, 0.25) for s in (-1, 1)]
            me.add(v, [(0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3), (0, 1, 3, 2), (4, 6, 7, 5)], "plank" if k % 2 else "wood")
        for k in range(0, len(deck), 4):  ## 양옆 말뚝
            for s in (-1, 1):
                x, y = deck[k, :2] + side * s * 0.95
                posts.prism(circle(x, y, 0.16, 6), deck[k, 2] + 0.9, deck[k, 2], "wood", bottom=1.0)
    for m, name, col in ((me, "Bridges", True), (posts, "BridgePosts", False)):  ## 말뚝에는 걸리지 않게 충돌을 두지 않는다
        m.uvs = [((0.0, 0.0),) * len(f) for f in m.faces]
        m.build(name, col)

    ## 동굴 바위: 앞이 뚫리고 속이 검은 둥근 바위
    for name, zone, _, (dx, dy) in L._CAVES:
        x, y, *_ = island.spots[name]
        rock = rock_of(x, y, zone)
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
            fm += ["dark", rock, rock, rock]
        faces += [tuple(range(m, 2 * m)), tuple(range(4 * m, 5 * m))[::-1]]
        fm += ["dark", rock]
        me.add(v, faces, fm)
        me.build("Cave" + name)

    ## 못 오르는 봉우리: 위로 갈수록 좁아지는 바위. 옆면은 걸을 수 없게 가파르다
    me = Mesh()
    for x, y, zone, r, h in island.spires:
        n, rock = 11, rock_of(x, y, zone)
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
                me.add([(*rings[a][i], tops[a][i]), (*rings[a][j], tops[a][j]), (*rings[a + 1][j], tops[a + 1][j]), (*rings[a + 1][i], tops[a + 1][i])], [(0, 1, 2, 3)], "band_%s" % rock[-1] if a == 1 and rock[-1] in "012" else rock,
                       [((hi, tops[a][i] - base[i]), (hj, tops[a][j] - base[j]), (hj, tops[a + 1][j] - base[j]), (hi, tops[a + 1][i] - base[i]))])
        me.add([(*q, z) for q, z in zip(rings[3], tops[3])], [tuple(range(n))], "summit_top" if rock == "rock_1" else rock)
    me.build("Spires")

    ## ---- 바위 아치: 동쪽 메인 길 위. 두 기둥 사이로 길이 지난다
    me = Mesh()
    for tier, angle in L.ARCHES:
        goal = island.at(tier, (angle, 0.5))
        line = min((t for main, t in island.trails if main), key=lambda t: np.hypot(*(t - goal).T).min())
        k = int(np.hypot(*(line - goal).T).argmin())
        way = (line[k + 2] - line[k - 2]) / np.hypot(*(line[k + 2] - line[k - 2]))
        side, base = np.array((-way[1], way[0])), float(island.height([line[k]], tier)[0])
        n, half, thick = 10, 9.0, 2.2
        rows = []
        for t in np.linspace(0, math.pi, n + 1):
            for reach in (half, half + thick * (1.5 - 0.5 * math.sin(t))):
                for depth in (-1.8, 1.8):
                    q = line[k] + side * reach * math.cos(t) + way * depth
                    rows.append((*q, base - 2.5 + (reach + 2.0) * math.sin(t)))
        for a in range(n):  ## 단면의 모서리: 안앞, 안뒤, 밖앞, 밖뒤
            o, e = a * 4, a * 4 + 4
            me.add([rows[c] for c in (o, o + 1, o + 2, o + 3, e, e + 1, e + 2, e + 3)],
                   [(0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], "rock_0" if a % 2 else "band_0")
    me.uvs = [((0.3, 0.0),) * len(f) for f in me.faces]  ## 길 위라서 길 색이 칠해지지 않게 표시한다
    me.build("Arches")

    ## ---- 장식: 길·물·물체에서 떨어진 곳에만 둔다. 방향마다 식물이 다르다 (기획서 섬 구성 > 네 방향)
    def scatter(i, count, gap):
        reach = np.abs(island.plain[i]).max()
        p = np.array([(rng.uniform(-reach, reach), rng.uniform(-reach, reach)) for _ in range(count * 25)])
        p = p[L.inside(p, island.plain[i]) & ~L.inside(p, island.plain[i + 1])]
        p = p[(L.edge_dist(p, island.plain[i]) >= 6.0) & (L.edge_dist(p, island.plain[i + 1]) >= 9.0)]
        p = p[~island.blocked(p, i, 4.0)]
        for zone, ring, _ in island.terraces:
            if zone == i:
                p = p[~L.inside(p, ring) & (L.edge_dist(p, ring) > 2.0)]
        out = []
        for q in p:
            if len(out) < count and all(math.hypot(q[0] - o[0], q[1] - o[1]) >= gap for o in out):
                out.append(q)
        out = np.array(out)
        return zip(*out.T, island.height(out, i), L.theme(out))

    trunks, leaves, stones = Mesh(), Mesh(), Mesh()  ## 밑동(충돌), 잎, 돌(충돌)

    def cone(me, x, y, r, low, high, mat, n=10, top=0.05):
        me.prism(circle(x, y, r, n), high, low, mat, bottom=0.0, r_top=circle(x, y, top, n))
        me.add([(*q, low) for q in circle(x, y, r, n)], [tuple(range(n))[::-1]], mat)

    def ball(me, x, y, r, z, mat, n=9):
        rings = [[(*q, z + r * 0.85 * math.sin(a)) for q in circle(x, y, r * math.cos(a), n)] for a in (-1.2, -0.5, 0.15, 0.75, 1.25)]
        for low, high in zip(rings, rings[1:]):
            me.add(low + high, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], mat)
        me.add(rings[0], [tuple(range(n))[::-1]], mat)
        me.add(rings[-1], [tuple(range(n))], mat)

    def limb(me, a, b, ra, rb, mat, n=6):
        """a에서 b로 뻗은 굵은 가지·뿌리"""
        a, b = Vector(a), Vector(b)
        u = (b - a).normalized()
        v = u.cross(Vector((0.3, 0.2, 1.0))).normalized()
        w = u.cross(v)
        ring = lambda c, r: [tuple(c + (v * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r) for k in range(n)]
        me.add(ring(a, ra) + ring(b, rb), [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], mat)

    def plant(x, y, z, look):
        s = rng.uniform(0.85, 1.25)
        if look == L.SOUTH:  ## 둥근 나무
            trunks.prism(circle(x, y, 0.4 * s, 8), z + 5.0 * s, z, "wood", bottom=0.5)
            ball(leaves, x, y, 3.0 * s, z + 6.4 * s, "round_leaves")
        elif look == L.EAST and rng.random() < 0.55:  ## 선인장
            trunks.prism(circle(x, y, 0.6 * s, 8), z + 5.5 * s, z, "cactus", bottom=0.5)
            turn = rng.uniform(0, math.pi)
            for sign, low in ((1, 2.2), (-1, 3.0)):
                dx, dy = math.cos(turn) * sign * 1.7 * s, math.sin(turn) * sign * 1.7 * s
                limb(leaves, (x, y, z + low * s), (x + dx, y + dy, z + (low + 0.3) * s), 0.38 * s, 0.38 * s, "cactus")
                limb(leaves, (x + dx, y + dy, z + low * s), (x + dx, y + dy, z + (low + 2.0) * s), 0.42 * s, 0.34 * s, "cactus")
        elif look == L.EAST:  ## 마른 덤불
            for k in range(7):
                a = 2 * math.pi * k / 7 + rng.uniform(-0.3, 0.3)
                limb(leaves, (x, y, z - 0.1), (x + 1.3 * s * math.cos(a), y + 1.3 * s * math.sin(a), z + rng.uniform(0.7, 1.5) * s), 0.12, 0.04, "dry", 4)
        elif look == L.NORTH:  ## 눈 덮인 침엽수: 초록 원뿔 위에 흰 원뿔
            trunks.prism(circle(x, y, 0.4 * s, 8), z + 4.0 * s, z, "wood", bottom=0.5)
            for r, low, high in ((3.0, 2.2, 6.4), (2.3, 4.6, 8.4), (1.6, 6.8, 10.4)):
                cone(leaves, x, y, r * s, z + low * s, z + high * s, "leaves")
                part = 0.5
                cone(leaves, x, y, r * s * part * 1.12, z + (low + (high - low) * (1 - part)) * s, z + (high + 0.15) * s, "summit_top")
        elif rng.random() < 0.7:  ## 큰 버섯
            tall = rng.uniform(3.0, 6.5) * s
            trunks.prism(circle(x, y, 0.55 * s, 8), z + tall, z, "stem", bottom=0.5)
            cone(leaves, x, y, 2.6 * s, z + tall - 0.3, z + tall + 1.5 * s, rng.choice(("cap_red", "cap_purple")), 12, 0.7 * s)
        else:  ## 땅 위로 휘어 나온 굵은 뿌리
            a = rng.uniform(0, 2 * math.pi)
            at = [(x + math.cos(a) * d * s, y + math.sin(a) * d * s, z + up * s) for d, up in ((-3, -0.8), (-1.6, 1.2), (0.4, 1.7), (2.2, 0.8), (3.2, -0.9))]
            for k in range(4):
                limb(trunks, at[k], at[k + 1], (0.65 - 0.08 * k) * s, (0.57 - 0.08 * k) * s, "wood")

    for i, count in enumerate(L.TREE_COUNT):
        for x, y, z, look in scatter(i, count, 7.0) if count else ():
            plant(x, y, z, look)
    for i, count in enumerate(L.BOULDER_COUNT):
        for x, y, z, look in scatter(i, count, 7.0) if count else ():
            s, rock = rng.uniform(0.7, 1.4), rock_of(x, y, i)
            if look == L.NORTH and L.ZONE[i] in (1, 2):  ## 얼어붙은 듯한 뾰족한 바위
                cone(stones, x, y, 1.3 * s, z - 0.4, z + 4.2 * s, "band_1", 6, 0.12)
            else:
                stones.prism(circle(x, y, s, 7, 0.1), z + 0.55 * s, z, rock, r_top=circle(x, y, s * 0.6, 7, 0.1))
    for i in range(L.FOREST, L.SUMMIT):  ## 남쪽의 꽃: 낮은 꽃송이 묶음
        for x, y, z, look in scatter(i, 90, 5.0):
            if look == L.SOUTH:
                for _ in range(5):
                    q = np.array([(x + rng.uniform(-1.6, 1.6), y + rng.uniform(-1.6, 1.6))])
                    g = float(island.height(q, i)[0])
                    leaves.prism(circle(*q[0], 0.05, 4), g + 0.4, g, "leaves", bottom=0.1)
                    cone(leaves, *q[0], 0.28, g + 0.36, g + 0.5, rng.choice(("petal_a", "petal_b")), 6, 0.12)
    for me, name, col in ((trunks, "Trunks", True), (leaves, "Leaves", False), (stones, "Stones", True)):
        me.uvs = [((0.0, 0.0),) * len(f) for f in me.faces]
        me.build(name, col)

    path = os.path.join(PROJECT_DIR, "assets", "models", "island.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("저장:", path, "/ 오브젝트", len(bpy.data.objects), "/ 면", sum(len(m.polygons) for m in bpy.data.meshes))


build()
