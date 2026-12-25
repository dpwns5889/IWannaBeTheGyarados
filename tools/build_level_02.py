"""두 번째 섬의 레벨 씬과 지도 텍스처 생성 (기획서 섬 구성 > 그린 지도 섬). 손으로 고치지 않는다.
    python tools/build_level_02.py        (numpy, pillow 필요)
level_02.tscn을 통째로 새로 쓰고, 점검이 쓰는 자리(tests/map_points.json)도 함께 만든다.
"""
import json
import math
import os

import numpy as np

import build_level as B
import island_layout as L
import map_layout as M

ROOT = B.ROOT
TEST_CANDIES = 15  ## 사탕을 놓기 전이라 다 먹은 상태로 시작한다 (에너지 16)

HEAD = '''[gd_scene format=3]

[ext_resource type="PackedScene" path="res://assets/objects/player.tscn" id="1"]
[ext_resource type="PackedScene" path="res://assets/objects/water.tscn" id="2"]
[ext_resource type="PackedScene" path="res://assets/scenes/hud.tscn" id="3"]
[ext_resource type="Script" path="res://assets/scripts/level.gd" id="4"]
[ext_resource type="PackedScene" path="res://assets/models/island_02.blend" id="5"]
[ext_resource type="PackedScene" path="res://assets/objects/waterfall.tscn" id="6"]
[ext_resource type="Script" path="res://assets/scripts/island.gd" id="7"]
[ext_resource type="Material" path="res://assets/materials/terrain_02.tres" id="8"]
[ext_resource type="Material" path="res://assets/materials/water_02.tres" id="9"]
[ext_resource type="Script" path="res://assets/scripts/river.gd" id="10"]
[ext_resource type="Material" path="res://assets/materials/river.tres" id="11"]

[sub_resource type="ProceduralSkyMaterial" id="sky_mat"]
ground_bottom_color = Color(0.06, 0.24, 0.5, 1)
ground_horizon_color = Color(0.06, 0.24, 0.5, 1)
ground_curve = 0.005

[sub_resource type="Sky" id="sky"]
sky_material = SubResource("sky_mat")

[sub_resource type="Environment" id="env"]
background_mode = 2
sky = SubResource("sky")
ambient_light_source = 3

[sub_resource type="BoxShape3D" id="wall_x"]
size = Vector3(1, 600, 1282)

[sub_resource type="BoxShape3D" id="wall_z"]
size = Vector3(1282, 600, 1)

[node name="Level02" type="Node3D" node_paths=PackedStringArray("player")]
script = ExtResource("4")
player = NodePath("Player")
test_candies = %d

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("env")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.866, -0.354, 0.354, 0, 0.707, 0.707, -0.5, -0.612, 0.612, 0, 40, 0)
shadow_enabled = true
directional_shadow_max_distance = 150.0

[node name="Island" parent="." instance=ExtResource("5")]
script = ExtResource("7")
terrain = ExtResource("8")
environment = SubResource("env")
fog_density = 0.0

[node name="Bounds" type="StaticBody3D" parent="."]
''' % TEST_CANDIES


def build_maps(island):
    axis = (np.arange(B.SIZE) + 0.5) * 2 * M.HALF / B.SIZE - M.HALF
    x, y = np.meshgrid(axis, -axis)
    pts = np.stack([x.ravel(), y.ravel()], 1)
    road = np.min([M.near_dist(pts, p[:, :2], 16.0)[0] for p in island.paths.values()], axis=0)
    B.save_map("trail_map_02.png", np.minimum(road, 16.0) / 16.0, np.ones(len(pts)), np.ones(len(pts)))

    ## 물 지도 (build_level.py와 같은 형식)
    shore = np.where(L.inside(pts, island.coast), -4.0, np.minimum(M.near_dist(pts, np.vstack([island.coast, island.coast[:1]]), 62.0)[0], 60.0))
    center = pts / np.maximum(np.hypot(pts[:, 0], pts[:, 1]), 1.0)[:, None]
    flow = np.stack([-center[:, 1], center[:, 0]], 1) * 0.5 - center * 0.25
    for n, lake in island.lakes.items():
        d = np.where(island.in_lake(n, pts), 1.0, -1.0) * M.near_dist(pts, lake, 70.0)[0]
        if n == "Lake":  ## 넘치는 쪽은 물가가 아니다
            edge = lake[len(island.walls["GiantFall"]) - 1:]
            d = np.where(d > 0, M.near_dist(pts, edge, 70.0)[0], d)
        on = np.flatnonzero(d > -4.0)
        shore[on] = np.minimum(d[on], 60.0) - 0.4
        away = pts[on] - lake[:-1].mean(0)
        flow[on] = (np.array((-0.45, 0.0)) if n == "Lake" else np.stack([-away[:, 1], away[:, 0]], 1) / np.maximum(np.hypot(*away.T), 1.0)[:, None] * 0.3)
    for n, r in island.rivers.items():
        d, k = M.near_dist(pts, r["line"], 14.0)
        edge = np.interp(k, np.arange(len(r["half"])), r["half"]) - d - 0.4
        on = np.flatnonzero((edge > -4.0) & (edge > shore))
        way = np.gradient(r["line"], axis=0)
        way /= np.hypot(*way.T)[:, None]
        shore[on] = edge[on]
        flow[on] = np.stack([np.interp(k[on], np.arange(len(way)), way[:, c]) for c in (0, 1)], 1)
    B.save_map("shore_map_02.png", np.sqrt(np.clip((shore + 4.0) / 64.0, 0, 1)), flow[:, 0] * 0.5 + 0.5, -flow[:, 1] * 0.5 + 0.5)


def crossing(line, wall):
    """선의 끝을 늘였을 때 절벽과 만나는 곳과, 그 절벽이 바라보는 쪽"""
    way = line[-1] - line[-4]
    way /= np.hypot(*way)
    a, b = line[-1] - way * 6, line[-1] + way * 25
    hit = np.flatnonzero(M.crosses(a, b, wall[:-1], wall[1:]))
    k = int(hit[0])
    u, v = wall[k + 1] - wall[k], b - a
    t = ((wall[k] - a)[0] * u[1] - (wall[k] - a)[1] * u[0]) / (v[0] * u[1] - v[1] * u[0])
    out = np.array((u[1], -u[0])) / np.hypot(*u)
    return a + v * t, out if out @ way > 0 else -out


def build_level(island):
    out = [HEAD]

    def node(name, parent, res=None, *props):
        out.append('\n[node name="%s"%s parent="%s"%s]\n%s' % (name, "" if res else ' type="Node3D"', parent, ' instance=ExtResource("%s")' % res if res else "", "".join(p + "\n" for p in props)))

    e = M.HALF + 0.5
    for name, x, y, shape in (("East", e, 0, "x"), ("West", -e, 0, "x"), ("North", 0, e, "z"), ("South", 0, -e, "z")):
        out.append('\n[node name="%s" type="CollisionShape3D" parent="Bounds"]\n%s\nshape = SubResource("wall_%s")\n' % (name, B.place(x, y, 280), shape))
    skin = 'surface_material = ExtResource("9")'
    node("Waters", ".")
    depth = L.SEA_LEVEL - L.SEA_FLOOR
    node("Sea", "Waters", "2", B.place(0, 0, L.SEA_FLOOR + depth / 2), "size = " + B.vec(2 * M.HALF, depth, 2 * M.HALF), "on_map = true", "waves = true", skin)
    for n, z in (("Lake", M.LAKE_Z), ("Crater", M.CRATER_Z)):
        lake = island.lakes[n][:-1]
        way = M.normals(island.lakes[n], True)[:-1]
        way = -way if L.inside([lake[0] + way[0]], lake)[0] else way
        reach = np.full(len(lake), L.WATER_MARGIN)
        if n == "Lake":  ## 넘치는 쪽은 절벽 끝까지만, 정상 절벽 쪽은 벽 속으로 조금만
            reach[M.near_dist(lake, island.walls["GiantFall"], 20.0)[0] < 1.0] = M.WALL
        ring, (x, y) = lake + way * reach[:, None], lake.mean(0)
        flat = ", ".join("%s, %s" % (B.num(round(px - x, 2)), B.num(round(y - py, 2))) for px, py in ring)
        node(n, "Waters", "2", B.place(x, y, z - 1.75), "size = " + B.vec(1, 3.5, 1), "outline = PackedVector2Array(%s)" % flat, "on_map = true", skin)
    falls, rocks = [], M.river_rocks(island)
    for n, r in island.rivers.items():
        wall = island.walls[{"Outlet": "PlateauSouth", "Main": "CoastEast", "Creek": "CoastNorth"}[n]]
        edge, face = crossing(r["line"], wall)
        line, z, half = np.vstack([r["line"], edge + face * M.WALL]), np.append(r["z"], r["z"][-1]), np.append(r["half"], r["half"][-1])
        if n == "Main":  ## 폭포 밑에서 시작
            line, z, half = np.vstack([falls[0][1] + falls[0][2] * M.WALL, line]), np.append(z[0], z), np.append(half[0], half)
        else:  ## 호수 안에서 시작해 서서히 강물로 바뀐다
            mouth = M.lake_side(r["line"], 6.0)[::2]
            line, z, half = np.vstack([mouth, line]), np.append(np.full(len(mouth), z[0]), z), np.append(np.full(len(mouth), half[0]), half)
        falls.append((n, edge, face, z[-1], M.SPRING_Z if n == "Outlet" else L.SEA_LEVEL, 2 * half[-1]))
        wide = "PackedFloat32Array(%s)" % ", ".join(B.num(round(float(v), 2)) for v in half)
        deep = "PackedFloat32Array(%s)" % ", ".join(["1.8"] * len(line))
        path = ", ".join("%s, %s, %s" % (B.num(round(x, 2)), B.num(round(h, 3)), B.num(round(-y, 2))) for (x, y), h in zip(line, z))
        node("River" + n, "Waters", "2", 'script = ExtResource("10")', "path = PackedVector3Array(%s)" % path, "left = " + wide, "right = " + wide, "depth = " + deep, "on_map = true", "soft_start = " + B.num(0 if n == "Main" else 6),
             "rocks = PackedVector3Array(%s)" % ", ".join(B.vec(round(x, 2), round(size, 2), round(-y, 2))[8:-1] for x, y, size, _ in (rocks if n == "Main" else [])), 'surface_material = ExtResource("11")')
    node("Waterfalls", ".")

    def fall(name, at, face, top, low, width, splash, ring):
        x, y = at + face * (M.WALL + 0.35)
        node(name, "Waterfalls", "6", B.place(x, y, (top + low) / 2, math.atan2(face[0], -face[1])), "size = " + B.vec(width, top - low), "splash_height = " + B.num(splash), "ring_size = " + B.num(ring))

    for n, at, face, top, low, width in falls:
        fall("Fall" + n, at, face, top, low, width, 3.0 if n == "Outlet" else 2.0, 7 if n == "Outlet" else 5)
    ## 초대형 폭포: 휜 절벽을 따라 여러 폭으로 나눠 세운다
    wall = L.resample(island.walls["GiantFall"], 3.0)
    ends = np.linspace(0, len(wall) - 1, 13).round().astype(int)
    for k, (i, j) in enumerate(zip(ends, ends[1:])):
        a, b = wall[i], wall[j]
        face = np.array((b[1] - a[1], a[0] - b[0])) / np.hypot(*(b - a))
        if L.inside([(a + b) / 2 + face * 6], island.coast)[0]:
            face = -face
        bulge = max(float(((wall[i:j + 1] - a) @ face).max()), 0.0)  ## 휜 절벽이 폭포 앞으로 튀어나오지 않게
        fall("Giant%02d" % (k + 1), (a + b) / 2 + face * bulge, face, M.LAKE_Z, L.SEA_LEVEL, np.hypot(*(b - a)) + 0.5, 9.0, 14)
    x, y, z = island.start()
    node("Player", ".", "1", B.place(x, y, z + 0.05), "has_run_skill = true")
    node("HUD", ".", "3")
    out.append('\n[connection signal="stats_changed" from="Player" to="HUD" method="show_stats"]\n')
    with open(os.path.join(ROOT, "assets", "scenes", "levels", "level_02.tscn"), "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(out))


def save_points(island):
    spot = lambda x, y, z=0.0: [round(float(x), 2), round(float(z), 2), round(float(-y), 2)]
    trails = [{"name": "길 " + n, "points": [spot(*p) for p in path[2:-2:3]]} for n, path in island.paths.items()]
    deck = island.bridges[-1][0]
    trails.append({"name": "긴 다리", "points": [spot(*p) for p in deck[::6]]})
    gates = []
    for energy, low, high in M.GATES:
        z = float(island.height([low])[0])
        gates.append({"energy": energy, "from": spot(*low, z), "dir": spot(*((np.array(high) - low) / 8.0))})
    with open(os.path.join(ROOT, "tests", "map_points.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"start": spot(*island.start()), "trails": trails, "gates": gates}, f, ensure_ascii=False)


if __name__ == "__main__":
    made = M.load()
    problems = M.check(made)
    assert not problems, "그림과 다름:\n" + "\n".join(problems)
    build_maps(made)
    build_level(made)
    save_points(made)
    print("저장: level_02.tscn")
