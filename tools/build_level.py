"""레벨 씬의 물체 배치와 지도 텍스처를 island_layout.py에서 다시 만든다 (기획서 섬 구성 > 배치).
    python tools/build_level.py        (numpy, pillow 필요)
level_01.tscn에서 Waters 노드부터 Story 노드까지와 발판 연결을 새로 쓰고, 그 앞(환경·경계 벽)과 나머지 시그널 연결은 그대로 둔다.
점검이 쓰는 자리(tests/island_points.json)도 함께 만든다.
"""
import json
import math
import os

import numpy as np
from PIL import Image

import island_layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVEL = os.path.join(ROOT, "assets", "scenes", "levels", "level_01.tscn")
SIZE = 1280  ## 지도 한 변의 픽셀 (1픽셀 1m)


def save_map(name, *channels):
    data = np.stack([np.clip(c, 0, 1).reshape(SIZE, SIZE) for c in channels], 2)
    Image.fromarray((data * 255 + 0.5).astype(np.uint8)).save(os.path.join(ROOT, "assets", "textures", name))


def build_maps(island):
    axis = (np.arange(SIZE) + 0.5) * 2 * L.MAP_HALF / SIZE - L.MAP_HALF
    x, y = np.meshgrid(axis, -axis)
    pts = np.stack([x.ravel(), y.ravel()], 1)

    ## 길 지도: 메인 길·샛길까지의 거리 / 16m
    near = [np.full(len(pts), 16.0) for _ in range(3)]
    for main, line in island.trails:
        at = np.flatnonzero(((pts > line.min(0) - 16) & (pts < line.max(0) + 16)).all(1))
        k = 0 if main else 1
        near[k][at] = np.minimum(near[k][at], L.line_dist(pts[at], line)[0])
    save_map("trail_map.png", *(d / 16.0 for d in near))

    ## 물 지도: R = √((물가까지 거리 + 4) / 64) — 물가 근처일수록 촘촘하게, G·B = 흐르는 방향 (Godot x, z)
    half = (np.arange(SIZE // 2) + 0.5) * 4 * L.MAP_HALF / SIZE - L.MAP_HALF
    cx, cy = np.meshgrid(half, -half)
    coarse = np.stack([cx.ravel(), cy.ravel()], 1)
    sea = np.where(L.inside(coarse, island.plain[0]), -1.0, 1.0) * L.edge_dist(coarse, island.plain[0])
    sea = np.asarray(Image.fromarray(sea.reshape(SIZE // 2, SIZE // 2).astype(np.float32)).resize((SIZE, SIZE), Image.BILINEAR)).ravel()
    ## 물가는 바닥이 수면과 만나는 곳. 바다는 섬을 돌면서 물가로 조금씩 밀려온다
    shore = np.where(sea < 0.0, -4.0, sea - 20.0 * L.SEA_LEVEL / L.SEA_FLOOR)
    center = pts / np.maximum(np.hypot(pts[:, 0], pts[:, 1]), 1.0)[:, None]
    flow = np.stack([-center[:, 1], center[:, 0]], 1) * 0.5 - center * 0.25

    def pour(at, dist, direction):
        on = (dist > shore[at]) & (dist > -4.0)
        shore[at[on]] = dist[on]
        flow[at[on]] = direction[on]

    t = np.linspace(0, 1, 400)
    for n, x, y, rad, _ in island.pools:
        at = np.flatnonzero(np.hypot(pts[:, 0] - x, pts[:, 1] - y) < rad * 1.12 + 5.0)
        away = pts[at] - np.array((x, y), float)
        away /= np.maximum(np.hypot(away[:, 0], away[:, 1]), 1.0)[:, None]
        pour(at, island.basin(pts[at], x, y, rad) - 2.0 * t[np.argmax(L.POOL_DEPTH * L.smooth(t) >= -L.POOL_WATER)], np.stack([-away[:, 1], away[:, 0]], 1) * 0.3)
    for lake in island.lakes:
        spine = np.array(lake[3], float)
        at = np.flatnonzero(((pts > (spine[:, :2] - spine[:, 2:]).min(0) - 7) & (pts < (spine[:, :2] + spine[:, 2:]).max(0) + 7)).all(1))
        depth, slope = L.lake_bowl(lake)
        dist = L.lake_basin(pts[at], lake) - slope * t[np.argmax(depth * L.smooth(t) >= -L.LAKE_WATER)]
        away = pts[at] - spine[:, :2].mean(0)
        away /= np.maximum(np.hypot(away[:, 0], away[:, 1]), 1.0)[:, None]
        pour(at, dist, np.stack([-away[:, 1], away[:, 0]], 1) * 0.3)
    for zone, river in island.rivers.items():  ## 강은 폭포와 폭포 사이의 자기 칸만 쓴다. 넓은 호수에서는 천천히 흐른다
        line = river["line"]
        top, low = island.fall_y.get(zone + 1, 1e9), island.fall_y.get(zone, -1e9)
        at = np.flatnonzero(((pts > line.min(0) - 26) & (pts < line.max(0) + 26)).all(1) & (pts[:, 1] < top) & (pts[:, 1] > low))
        edge, where = island.river_edge(pts[at], zone, True)  ## 동굴 쪽 끝까지 재면 폭포 앞을 가로지르는 거품 줄이 생긴다
        k = np.arange(len(line))
        wide = np.interp(where, k, (river["left"] + river["right"]) / 2)
        way = np.stack([np.interp(where, k, river["way"][:, c]) for c in (0, 1)], 1)
        pour(at, edge, way * np.clip(1.25 - wide / 24.0, 0.35, 1.0)[:, None])
    save_map("shore_map.png", np.sqrt(np.clip((shore + 4.0) / 64.0, 0, 1)), flow[:, 0] * 0.5 + 0.5, -flow[:, 1] * 0.5 + 0.5)


def num(v):
    return ("%.4f" % v).rstrip("0").rstrip(".") if abs(v) > 1e-6 else "0"


def place(x, y, z, turn=0.0):
    """설계 좌표 (x, y, 높이) → Godot transform. turn은 Y축 회전"""
    c, s = math.cos(turn), math.sin(turn)
    return "transform = Transform3D(%s)" % ", ".join(map(num, (c, 0, s, 0, 1, 0, -s, 0, c, x, z, -y)))


def vec(*v):
    return "Vector%d(%s)" % (len(v), ", ".join(map(num, v)))


def build_level(island):
    height = island.levels
    out = []

    def node(name, parent, res=None, *props, paths=""):
        kind = ' instance=ExtResource("%s")' % res if res else ""
        out.append('\n[node name="%s"%s parent="%s"%s%s]\n%s' % (
            name, "" if res else ' type="Node3D"', parent, " node_paths=PackedStringArray(%s)" % paths if paths else "", kind, "".join(p + "\n" for p in props)))

    node("Waters", ".")
    depth, size = L.SEA_LEVEL - L.SEA_FLOOR, 2 * L.MAP_HALF
    node("Sea", "Waters", "2", place(0, 0, L.SEA_FLOOR + depth / 2), "size = " + vec(size, depth, size), "on_map = true", "waves = true")
    for lake in island.lakes:  ## 원점은 가장 넓은 곳
        n, (x, y, _) = lake[0], max(lake[3], key=lambda s: s[2])
        flat = ", ".join("%s, %s" % (num(round(px - x, 2)), num(round(y - py, 2))) for px, py in L.lake_ring(lake, -L.WATER_MARGIN))
        node(n, "Waters", "2", place(x, y, height[n] + L.LAKE_WATER - 1.5), "size = " + vec(1, 3, 1), "outline = PackedVector2Array(%s)" % flat, "on_map = true")
    for n, x, y, r, _ in island.pools:
        node(n, "Waters", "2", place(x, y, height[n] + L.POOL_WATER - 0.3), "size = " + vec(r * 2.24, 0.6, r * 2.24), "is_round = true", "on_map = true")
    for n, group in island.solids.items():  ## 기둥 위의 얕은 물
        for k, (x, y, r, z, wet) in enumerate(group):
            if wet and not n.startswith("Lift"):
                node("Top%s%d" % (n, k + 1), "Waters", "2", place(x, y, z + 0.3), "size = " + vec(r * 1.7, 0.6, r * 1.7), "is_round = true")
    def fall(zone):
        """이 고원의 벽을 떨어지는 폭포: 가운데 자리와 높이"""
        low, top = L.FOOT[zone - 1] - L.WATER_DROP, L.RIM[zone] - L.WATER_DROP
        return L.FALLS[zone], island.fall_y[zone] - 0.3, (low + top) / 2, top - low

    for zone, river in island.rivers.items():
        ends = []
        for key, k in (("fall_in", zone + 1), ("fall_out", zone)):
            if k in L.FALLS:
                x, y, _, tall = fall(k)
                ends.append("%s = %s" % (key, vec(x, tall / 2, -y)))
        pick = np.unique(np.append(np.arange(0, len(river["s"]), 2), len(river["s"]) - 1))
        floats = lambda key: "PackedFloat32Array(%s)" % ", ".join(num(round(float(v), 2)) for v in river[key][pick])
        line = ", ".join("%s, %s, %s" % (num(round(x, 2)), num(round(z, 3)), num(round(-y, 2))) for (x, y), z in zip(river["line"][pick], river["z"][pick]))
        node("River" + L.NAMES[zone], "Waters", "2", 'script = ExtResource("17")', "path = PackedVector3Array(%s)" % line, "left = " + floats("left"), "right = " + floats("right"),
             "depth = " + floats("deep"), "map_z = " + vec(-island.fall_y.get(zone + 1, 1000) + 0.5, -island.fall_y.get(zone, -1000) - 0.5), "on_map = true", *ends)
    node("Waterfalls", ".")
    for zone in L.FALLS:
        x, y, z, tall = fall(zone)
        splash, ring = ((1.5, 4), (2.5, 6), (4, 8))[L.ZONE[zone] - 1]
        node("Fall" + L.NAMES[zone], "Waterfalls", "12", place(x, y, z), "size = " + vec(2 * L.RIVER_HALF, tall),
             "splash_height = " + num(splash), "ring_size = " + num(ring))
    node("Caves", ".")
    for n, _, _, (dx, dy) in L._CAVES:
        x, y, *_ = island.spots[n]
        node(n, "Caves", "11", place(x, y, height[n], math.atan2(dx, -dy)), 'exit = NodePath("../%s")' % (n[:-1] + ("B" if n[-1] == "A" else "A")), paths='"exit"')
    node("Plates", ".")
    for n, _, _, energy, open_time, _ in L.PLATES:
        x, y, *_ = island.spots[n]
        node(n, "Plates", "6", place(x, y, height[n] - 0.1), "required = %d" % energy, *(["open_time = %.1f" % open_time] if open_time else []))
    node("Movers", ".")
    for hut, _, _, _, door in L.HUTS:
        x, y, *_ = island.spots[hut]
        ## 문이 닫힐 때 집 안과 문간에 있으면 기다린다
        node(door, "Movers", "7", place(x, y + 2.25, height[hut] + 1.1), "offset = " + vec(0, -2.3, 0), "size = " + vec(2, 2.2, 0.5), "guard = AABB(-2.5, -1.1, -1, 5, 3.5, 6)")
    for n, _, _, _, _, up, _ in L.LIFTS:
        x, y, *_ = island.spots[n]
        node(n, "Movers", "7", place(x - 3.5, y, height[n] + 0.25), "offset = " + vec(0, up, 0), "size = " + vec(4, 0.5, 4))
        node("Water", "Movers/" + n, "2", place(0, 0, 0.55), "size = " + vec(4, 0.6, 4))
    for n, *_, period in L.SHUTTLES:
        (x, y), d, z = island.shuttles[n]
        node(n, "Movers", "7", 'script = ExtResource("18")', place(x, y, z - 0.25), "offset = " + vec(d[0] * L.SHUTTLE_SPAN, 0, -d[1] * L.SHUTTLE_SPAN),
             "duration = " + num(period), "size = " + vec(L.SHUTTLE_SIZE, 0.5, L.SHUTTLE_SIZE))
    for parent, kind, res in (("Candies", "Candy", "5"), ("Pearls", "Pearl", "15"), ("Stars", "Star", "16")):
        node(parent, ".")
        for n in sorted(island.items):
            if n.startswith(kind):
                node(n, parent, res, place(*island.items[n]))
    start, researcher = L.start_point(island), island.spots["Researcher"]
    node("Player", ".", "1", place(start[0], start[1], start[2] + 0.05))
    node("HUD", ".", "3")
    node("Researcher", ".", "10", place(*researcher[:2], height["Researcher"]))
    node("Story", ".", "9", place(*start), 'player = NodePath("../Player")', 'researcher = NodePath("../Researcher")', paths='"player", "researcher"')

    text = open(LEVEL, encoding="utf-8").read()
    head, tail = text[:text.index('\n[node name="Waters"')], text[text.index("\n[connection"):]
    links = [line for line in tail.strip().split("\n") if 'from="Plates/' not in line]
    for n, _, _, _, open_time, target in L.PLATES:
        links.append('[connection signal="activated" from="Plates/%s" to="Movers/%s" method="activate"]' % (n, target))
        if open_time:
            links.append('[connection signal="released" from="Plates/%s" to="Movers/%s" method="release"]' % (n, target))
    tail = "\n" + "\n".join(links) + "\n"
    with open(LEVEL, "w", encoding="utf-8", newline="\n") as f:
        f.write(head.rstrip("\n") + "\n" + "".join(out) + tail)


def save_points(island):
    """점검이 쓰는 자리 (Godot x, y, z): 단마다 메인 길, 점프 지형의 단, 턱 앞, 다리"""
    spot = lambda x, y, z=0.0: [round(float(x), 2), round(float(z), 2), round(float(-y), 2)]
    trails = []
    for k, (main, line) in enumerate(island.trails):
        zone = np.max([np.where(L.inside(line, island.plain[i]), i, 0) for i in range(L.TIERS)], axis=0)
        for run in np.split(np.arange(len(line)), np.flatnonzero(np.diff(zone)) + 1):
            run = run[np.min([L.edge_dist(line[run], island.plain[i]) for i in range(1, L.TIERS)], axis=0) > 4.0]
            if main and len(run) > 5:
                trails.append({"name": "길 %d %s" % (k, L.NAMES[zone[run[0]]]), "points": [spot(*p) for p in line[run][::3]]})
    jumps = []
    for n, zone, _, kind, costs, water, *_ in L.STRUCTURES:
        steps = island.solids[n]
        for k, (x, y, r, z, _) in enumerate(steps):
            if kind in L.CHAIN_RADIUS:
                toward = np.array(steps[1][:2]) - steps[0][:2] if len(steps) > 1 else np.array((1.0, 0.0))
                start = np.array((x, y)) - toward / np.hypot(*toward) * (r + 1.2) if k == 0 else np.array(steps[k - 1][:2])
            else:  ## 층진 바위는 웅덩이 반대쪽에서 오른다
                pool = next((p for p in island.pools if p[0] == "Pool" + n), (0, x + 1, y))
                away = np.array((x - pool[1], y - pool[2]))
                start = np.array((x, y)) + away / np.hypot(*away) * (r + 1.2)
            base = steps[k - 1][3] if k else (L.SEA_LEVEL - L.FLOAT_DEPTH if kind == "stones" else island.levels[n])
            jumps.append({"name": "%s %d단" % (n, k + 1), "from": spot(*start, base), "to": spot(x, y, z), "energy": costs[k]})
    gates = []
    for i in range(1, L.TIERS):
        ring = island.plain[i]
        for k in range(0, len(ring), len(ring) // 16):
            u = ring[(k + 1) % len(ring)] - ring[k]
            d = np.array((-u[1], u[0])) / np.hypot(*u)
            p = (ring[k] + ring[(k + 1) % len(ring)]) / 2 - d * 1.0
            if island.river_edge([p], i - 1)[0][0] < -4 and island.river_edge([p + d * 3], i)[0][0] < -4:
                gates.append({"energy": L.GATE[i], "from": spot(*p, L.FOOT[i - 1]), "dir": spot(*d), "top": L.RIM[i]})
    bridges = [{"zone": L.NAMES[z], "from": spot(*deck[0]), "middle": spot(*deck[8]), "to": spot(*deck[-1])} for z, _, deck, _ in island.bridges]
    data = {"start": spot(*L.start_point(island)), "trails": trails, "jumps": jumps, "gates": gates, "bridges": bridges, "needs": island.needs()}
    with open(os.path.join(ROOT, "tests", "island_points.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False)


if __name__ == "__main__":
    made = L.Island()
    build_maps(made)
    build_level(made)
    save_points(made)
    print("저장:", LEVEL)
