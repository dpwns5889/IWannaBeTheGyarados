"""섬 모델 생성 (기획서 섬 구성 > 배치). 실행하면 assets/models/island.blend를 새로 만든다.
    blender --background --factory-startup --python-exit-code 1 --python tools/build_island.py
자리와 높이는 tools/island_layout.py에서 정한다. 만든 뒤 tools/build_level.py로 레벨 씬도 다시 만든다.

이름 끝 "-col"은 Godot 임포트 때 trimesh 충돌(StaticBody3D, 레이어 1 world)이 붙는다. 충돌은 앞면에서만 걸린다.
벽 면의 UV: x = 벽 전체 높이, y = 앞의 땅에서 잰 높이 (둘 다 3m 단위). 벽의 가로 선(assets/shaders/terrain.gdshader)이 쓴다.
"""
import math
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_DIR, "tools"))
import bpy
import numpy as np
from mathutils import Vector, geometry

import island_layout as L
import island_parts as parts


def build():
    island = L.Island()
    levels = island.levels
    problems = island.check()
    assert not problems, "배치가 겹침:\n" + "\n".join(problems)

    Mesh = parts.Mesh
    parts.make_materials()
    circle, cone, plant, boulder = parts.circle, parts.cone, parts.plant, parts.boulder
    rng = parts.rng
    trunks, leaves, stones = parts.trunks, parts.leaves, parts.stones  ## 밑동(충돌), 잎, 돌(충돌)

    def rock_of(x, y, zone):
        """그 자리의 바위 색. 정상은 한 가지 모습이다"""
        return "rock" if L.ZONE[zone] == 3 else "rock_%d" % L.theme([(x, y)])[0]

    def ground_of(x, y, zone):
        return "summit_top" if L.ZONE[zone] == 3 else "%s_%d" % (("sand", "grass", "stone")[L.ZONE[zone]], L.theme([(x, y)])[0])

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

    for i, count in enumerate(L.TREE_COUNT):
        for x, y, z, look in scatter(i, count, 7.0) if count else ():
            plant(x, y, z, look)
    for i, count in enumerate(L.BOULDER_COUNT):
        for x, y, z, look in scatter(i, count, 7.0) if count else ():
            boulder(x, y, z, rock_of(x, y, i), look == L.NORTH and L.ZONE[i] in (1, 2))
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
