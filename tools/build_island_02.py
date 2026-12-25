"""두 번째 섬 모델 생성 (기획서 섬 구성 > 그린 지도 섬). 실행하면 assets/models/island_02.blend를 새로 만든다.
    python tools/map_layout.py        (먼저 한 번: 설계를 계산하고 점검한다. 그림을 읽는 pillow가 Blender에는 없다)
    blender --background --factory-startup --python-exit-code 1 --python tools/build_island_02.py
자리와 높이는 tools/map_layout.py에서 정한다. 이름 끝 "-col"과 벽 UV의 뜻은 build_island.py와 같다.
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
import map_layout as M

GRID = 4.5  ## 땅을 나누는 간격
PINE_LINE = 85.0  ## 이 높이부터 고원: 풀밭 대신 돌밭
SNOW_LINE = 110.0
TREES, BOULDERS = 620, 170


def build():
    island = M.load()
    rng = np.random.default_rng(7)
    parts.make_materials()
    walls = list(island.walls.values())

    ## ---- 점: 땅은 촘촘하게, 먼 바다는 성기게. 절벽 양옆과 물가는 선을 따라 놓는다
    def grid(step, jitter):
        axis = np.arange(-M.HALF + step / 2, M.HALF, step)
        p = np.stack(np.meshgrid(axis, axis), 2).reshape(-1, 2)
        return p + rng.uniform(-jitter, jitter, p.shape)

    fine, coarse = grid(GRID, 0.7), grid(26.0, 0.0)
    near = lambda p: L.inside(p, island.coast) | (L.edge_dist(p, island.coast) < 28.0)
    pts = [fine[near(fine)]]
    for river in island.rivers.values():
        d = M.near_dist(pts[0], river["line"], 20.0)[0]
        pts[0] = pts[0][d > river["half"][0] + 5.5]
    for lake in island.lakes.values():
        d = M.near_dist(pts[0], lake, 10.0)[0]
        pts[0] = pts[0][d > 6.0]
        way = M.normals(lake, True)[:-1]
        if L.inside([lake[0] + way[0]], lake[:-1])[0]:
            way = -way
        pts += [lake[:-1] + way * out for out in (3.5, 1.2, 0.0, -1.2, -2.6, -4.5)]
    pts.append(coarse[~near(coarse)])
    for river in island.rivers.values():
        line, half = river["line"], river["half"][0]
        side = M.normals(line)
        for out in (-half + 0.6, -3.0, -1.6, -0.7, 0.0, 1.0, 2.6, 4.6):
            for sign in (-1, 1):
                row = line + side * sign * (half + out)
                pts.append(row[M.near_dist(row, line, 20.0)[0] > half + out - 0.4])  ## 굽이 안쪽에서 겹치는 점은 뺀다
    pts = np.vstack(pts)
    pts = pts[(np.abs(pts) < M.HALF - 1).all(1) & (island.wall_dist(pts) > 1.6)]
    pts = pts[np.unique(np.round(pts / 0.6).astype(int), axis=0, return_index=True)[1]]

    h = float(M.HALF)
    verts = [L.resample([(-h, -h), (h, -h), (h, h), (-h, h)], 26.0, True)]
    count, edges = len(verts[0]), []
    for wall in walls:  ## 절벽 선을 M.WALL만큼 양옆으로 벌린 고리
        closed = np.allclose(wall[0], wall[-1])
        side = M.normals(wall, closed) * M.WALL
        rings = [wall[:-1] + side[:-1], wall[:-1] - side[:-1]] if closed else [np.vstack([wall + side, (wall - side)[::-1]])]
        for ring in rings:
            edges += [(count + i, count + (i + 1) % len(ring)) for i in range(len(ring))]
            verts.append(ring)
            count += len(ring)
    verts.append(pts)
    flat, _, tri = geometry.delaunay_2d_cdt([Vector(p) for p in np.vstack(verts)], edges, [], 0, 0.001, False)[:3]
    flat, tri = np.array([tuple(v) for v in flat]), np.array(tri)
    a, b, c = flat[tri[:, 0]], flat[tri[:, 1]], flat[tri[:, 2]]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    tri[area < 0] = tri[area < 0][:, ::-1]
    tri = tri[np.abs(area) > 1e-7]
    z = island.height(flat)
    assert island.lost < 30, "어느 쪽 땅인지 모르는 점 %d개" % island.lost  ## 두 절벽이 맞닿는 틈의 몇 점은 가까운 칸의 높이를 쓴다
    center = flat[tri].mean(1)
    middle, top, low = center, z[tri].max(1), z[tri].min(1)

    ## ---- 벽: 절벽 선 위에 걸친 면. 나머지가 땅이다
    is_wall = island.wall_dist(middle) < M.WALL * 0.95
    look = L.theme(middle)
    rock = np.where(top > SNOW_LINE, "rock", np.char.add("rock_", look.astype(str)))
    me = parts.Mesh()
    w = tri[is_wall]
    tall = (top - low)[is_wall]
    uvs = [tuple((t, z[i] - lo) for i in f) for f, t, lo in zip(w, tall, low[is_wall])]
    me.add(np.column_stack([flat, z]), w, list(rock[is_wall]), uvs)
    me.build("Walls")

    ground = tri[~is_wall]
    middle, top, low, look = middle[~is_wall], top[~is_wall], low[~is_wall], look[~is_wall]
    patch = L.noise(middle[:, 0] / 17, middle[:, 1] / 17, 3) > 0.25
    kind = np.where(patch, "grass_dark_", "grass_")
    kind = np.where(top > PINE_LINE, np.where(patch, "stone_dark_", "stone_"), kind)
    beach = np.min([M.near_dist(middle, line, 90.0)[0] for line in island.beaches.values()], axis=0)
    kind = np.where((top < 5.5) & (beach < 90.0), "sand_", kind)
    mat = np.char.add(kind, look.astype(str)).astype(object)
    mat[top > SNOW_LINE] = "summit_top"
    mat[top < L.SEA_LEVEL] = "seabed"
    for river in island.rivers.values():
        d, k = M.near_dist(middle, river["line"], 12.0)
        mat[(d < river["half"][0]) & (top < np.interp(k, np.arange(len(river["z"])), river["z"]))] = "seabed"
    for n, level in (("Lake", M.LAKE_Z), ("Crater", M.CRATER_Z)):
        mat[island.in_lake(n, middle) & (top < level)] = "seabed"
    corner = np.dstack([flat[ground], z[ground]])
    up = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    slope = np.degrees(np.arccos(np.clip(up[:, 2] / np.maximum(np.linalg.norm(up, axis=1), 1e-9), -1, 1)))
    steep = np.flatnonzero((slope > 45) & (up[:, 2] > 1.0) & (mat != "seabed"))
    print("45도를 넘는 땅 %d곳" % len(steep), [tuple(p) for p in middle[steep][np.argsort(-up[steep, 2])][:24].round().astype(int).tolist()])
    me = parts.Mesh()
    me.add(np.column_stack([flat, z]), ground, list(mat))
    me.build("Ground", smooth_faces=True)

    ## ---- 다리
    deck_mesh, posts = parts.Mesh(), parts.Mesh()
    for deck, half in island.bridges:
        u = deck[-1, :2] - deck[0, :2]
        side = np.array((-u[1], u[0])) / math.hypot(*u) * half
        for k in range(len(deck) - 1):
            (ax, ay, az), (bx, by, bz) = deck[k], deck[k + 1]
            v = [(ax + s * side[0], ay + s * side[1], az - t) for t in (0, 0.25) for s in (-1, 1)] + [(bx + s * side[0], by + s * side[1], bz - t) for t in (0, 0.25) for s in (-1, 1)]
            deck_mesh.add(v, [(0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3), (0, 1, 3, 2), (4, 6, 7, 5)], "plank" if k % 2 else "wood")
        for k in range(0, len(deck), 4):
            for s in (-1, 1):
                x, y = deck[k, :2] + side * s * 0.95
                posts.prism(parts.circle(x, y, 0.16, 6), deck[k, 2] + 0.9, deck[k, 2], "wood", bottom=1.0)
    for m, name, col in ((deck_mesh, "Bridges", True), (posts, "BridgePosts", False)):
        m.uvs = [((0.3 if col else 0.0, 0.0),) * len(f) for f in m.faces]
        m.build(name, col)

    ## ---- 나무와 바위: 길·물·절벽에서 떨어진 완만한 땅에만
    p = rng.uniform(-M.HALF, M.HALF, (30000, 2))
    p = p[L.inside(p, island.coast)]
    p = p[island.wall_dist(p) > 5.0]
    for line, gap in [(r["line"], 11.0) for r in island.rivers.values()] + [(q[:, :2], 9.0) for q in island.paths.values()] + [(v, 5.0) for v in island.lakes.values()] + [(d[:, :2], 9.0) for d, _ in island.bridges]:
        p = p[M.near_dist(p, line, 15.0)[0] > gap]
    for lake in island.lakes.values():
        p = p[~L.inside(p, lake[:-1])]
    tall = island.height(p)
    rise = np.max([np.abs(island.height(p + d) - tall) for d in ((1.5, 0.0), (0.0, 1.5))], axis=0) / 1.5
    keep = (tall > 5.5) & (rise < 0.55)
    p, tall = p[keep], tall[keep]
    p, tall = p[:6000], tall[:6000]
    done = np.empty((0, 2))
    for q, zq in zip(p, tall):
        if len(done) >= TREES + BOULDERS:
            break
        if len(done) and np.hypot(*(done - q).T).min() < 8.0:
            continue
        x, y = map(float, q)
        view = int(L.theme([q])[0])
        if len(done) % 5 == 4:
            parts.boulder(x, y, float(zq), "rock" if zq > SNOW_LINE else "rock_%d" % view, view == L.NORTH)
        elif zq < SNOW_LINE:
            parts.plant(x, y, float(zq), view)
        done = np.vstack([done, q])
    for me, name, col in ((parts.trunks, "Trunks", True), (parts.leaves, "Leaves", False), (parts.stones, "Stones", True)):
        me.uvs = [((0.0, 0.0),) * len(f) for f in me.faces]
        me.build(name, col)

    path = os.path.join(PROJECT_DIR, "assets", "models", "island_02.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("저장:", path, "/ 심은 것", len(done), "/ 면", sum(len(m.polygons) for m in bpy.data.meshes))


build()
