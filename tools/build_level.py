"""레벨 씬의 물체 배치와 지도 텍스처를 island_layout.py에서 다시 만든다 (기획서 섬 구성 > 배치).
    python tools/build_level.py        (numpy, pillow 필요)
level_01.tscn에서 Waters 노드부터 Story 노드까지를 새로 쓰고, 그 앞(환경·경계 벽)과 뒤(시그널 연결)는 그대로 둔다.
"""
import json
import math
import os
import re

import numpy as np
from PIL import Image

import island_layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVEL = os.path.join(ROOT, "assets", "scenes", "levels", "level_01.tscn")
STREAM_LAKES = {L.SMALL_FALL: "LakeStream", L.BIG_FALL: "LakeCliff"}  ## 폭포로 흘러가는 위쪽 호수
SIZE = 1024  ## 지도 한 변의 픽셀 (1픽셀 1m)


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
    for n, x, y, rad, _ in L.POOLS:
        at = np.flatnonzero(np.hypot(pts[:, 0] - x, pts[:, 1] - y) < rad * 1.12 + 5.0)
        away = pts[at] - np.array((x, y), float)
        away /= np.maximum(np.hypot(away[:, 0], away[:, 1]), 1.0)[:, None]
        pour(at, island.basin(pts[at], x, y, rad, True) - 2.0 * t[np.argmax(L.POOL_DEPTH * L.smooth(t) >= -L.POOL_WATER)], np.stack([-away[:, 1], away[:, 0]], 1) * 0.3)
    for lake in L.LAKES:
        n, spine = lake[0], np.array(lake[2], float)
        at = np.flatnonzero(((pts > (spine[:, :2] - spine[:, 2:]).min(0) - 7) & (pts < (spine[:, :2] + spine[:, 2:]).max(0) + 7)).all(1))
        if n in L.FALL_LAKES:  ## 절벽 위쪽 칸은 물길이 쓴다
            at = at[pts[at, 1] < L.FALL_LAKES[n][1]]
        depth, slope = L.lake_bowl(lake)
        dist = L.lake_basin(pts[at], lake) - slope * t[np.argmax(depth * L.smooth(t) >= -L.LAKE_WATER)]
        ## 폭포 아래 호수는 떨어진 곳에서 퍼져 나가고, 나머지는 천천히 돈다
        away = pts[at] - np.array(L.FALL_LAKES.get(n, spine[:, :2].mean(0)), float)
        away /= np.maximum(np.hypot(away[:, 0], away[:, 1]), 1.0)[:, None]
        pour(at, dist, away * 0.8 if n in L.FALL_LAKES else np.stack([-away[:, 1], away[:, 0]], 1) * 0.3)
    for _, a, b, width in L.CHANNELS:
        a, b = np.array(a, float), np.array(b, float)
        u = (b - a) / np.hypot(*(b - a))
        along, side = (pts - a) @ u, np.abs((pts - a) @ np.array([-u[1], u[0]]))
        at = np.flatnonzero((along > 0.0) & (along < np.hypot(*(b - a))) & (side < width + 5.0))
        pour(at, width + 0.4 - side[at], -u * np.ones((len(at), 1)))
    save_map("shore_map.png", np.sqrt(np.clip((shore + 4.0) / 64.0, 0, 1)), flow[:, 0] * 0.5 + 0.5, -flow[:, 1] * 0.5 + 0.5)


def num(v):
    return ("%.4f" % v).rstrip("0").rstrip(".") if abs(v) > 1e-6 else "0"


def place(x, y, z, turn=0.0):
    """설계 좌표 (x, y, 높이) → Godot transform. turn은 Y축 회전"""
    c, s = math.cos(turn), math.sin(turn)
    return "transform = Transform3D(%s)" % ", ".join(map(num, (c, 0, s, 0, 1, 0, -s, 0, c, x, z, -y)))


def vec(*v):
    return "Vector%d(%s)" % (len(v), ", ".join(map(num, v)))


def with_stream(ring, lip, w):
    """호수 물가 ring의 남쪽에 절벽 끝 lip까지 가는 폭 2w의 물길을 이은 수면 모양"""
    x, y = lip
    cut = (np.abs(ring[:, 0] - x) < w) & (ring[:, 1] < ring[:, 1].mean())
    start = next(k for k in range(len(ring)) if cut[k] and not cut[k - 1])
    ring, cut = np.roll(ring, -start, axis=0), np.roll(cut, -start)
    rest = ring[~cut]
    assert cut[:cut.sum()].all(), "물길이 호수와 두 군데에서 만남"
    return np.vstack([[(x - w, rest[-1, 1]), (x - w, y), (x + w, y), (x + w, rest[0, 1])], rest])


def build_level(island):
    height = island.levels
    out = []

    def node(name, parent, res=None, *props, paths=""):
        kind = ' instance=ExtResource("%s")' % res if res else ""
        out.append('\n[node name="%s"%s parent="%s"%s%s]\n%s' % (
            name, "" if res else ' type="Node3D"', parent, " node_paths=PackedStringArray(%s)" % paths if paths else "", kind, "".join(p + "\n" for p in props)))

    node("Waters", ".")
    depth, size = L.SEA_LEVEL - L.SEA_FLOOR, 2 * L.MAP_HALF
    node("Sea", "Waters", "2", place(0, 0, L.SEA_FLOOR + depth / 2), "size = " + vec(size, depth, size), "on_map = true")
    rings = {}
    for lake in L.LAKES:  ## 원점은 가장 넓은 곳
        n, (x, y, _) = lake[0], max(lake[2], key=lambda s: s[2])
        rings[n] = L.lake_ring(lake, -L.LAKE_MARGIN)
        flat = lambda ring: "PackedVector2Array(%s)" % ", ".join("%s, %s" % (num(round(px - x, 2)), num(round(y - py, 2))) for px, py in ring)
        stream = ["surface = " + flat(with_stream(rings[n], a, half + L.CHANNEL_BANK)) for _, a, b, half in L.CHANNELS if n == STREAM_LAKES[a]]
        side = ["map_z = " + vec(-1000, -a[1] - 0.5) for a, name in STREAM_LAKES.items() if n == name]
        side += ["map_z = " + vec(-a[1] + 0.5, 1000) for name, a in L.FALL_LAKES.items() if n == name]
        node(n, "Waters", "2", place(x, y, height[n] + L.LAKE_WATER - 1.5), "size = " + vec(1, 3, 1), "outline = " + flat(rings[n]), *stream, *side, "on_map = true")
    for n, x, y, r, _ in L.POOLS:
        node(n, "Waters", "2", place(x, y, height[n] + L.POOL_WATER - 0.3), "size = " + vec(r * 2.24, 0.6, r * 2.24), "is_round = true", "on_map = true")
    for k, (g, a, b, half) in enumerate(L.CHANNELS):  ## 벽 끝에서 호수 물 안까지. 물길은 남북으로만 둔다. 수면은 호수가 함께 그리므로 숨긴다
        ring = rings[STREAM_LAKES[a]]
        length = 0.0
        for side in (-half - 0.5, half + 0.5):  ## 물길 양옆이 모두 호수 물에 닿는 곳까지
            line = np.array([(a[0] + side, y) for y in np.arange(a[1], b[1], 0.1)])
            length = max(length, 0.1 * float(np.argmax(L.inside(line, ring))))
        if length > 0:
            node("Stream%d" % (k + 1), "Waters", "2", place(a[0], a[1] + length / 2, L.BASE[g] + L.LAKE_WATER - 0.4), "size = " + vec(2 * half + 1, 0.8, length), "visible = false")
    node("Waterfalls", ".")
    for n, lake, (g, (x, y), _, half), splash, ring in (("SmallFall", "LakeSmallFall", L.CHANNELS[0], 1.5, 4), ("BigFall", "LakeFall", L.CHANNELS[1], 2.5, 6)):
        low, top = height[lake] + L.LAKE_WATER, L.BASE[g] + L.LAKE_WATER
        width = 2 * (half + L.CHANNEL_BANK * (1 + L.LAKE_WATER / L.CHANNEL_DEPTH))  ## 절벽 끝에서 물길 수면의 폭
        node(n, "Waterfalls", "12", place(x, y - 0.3, (low + top) / 2), "size = " + vec(width, top - low), "splash_height = " + num(splash), "ring_size = " + num(ring))
    node("Caves", ".")
    for n, x, y, _, (dx, dy) in L.CAVES:
        node(n, "Caves", "11", place(x, y, height[n], math.atan2(dx, -dy)), 'exit = NodePath("../%s")' % (n[:-1] + ("B" if n[-1] == "A" else "A")), paths='"exit"')
    node("Plates", ".")
    for n, x, y, _, energy in L.PLATES:
        node(n, "Plates", "6", place(x, y, height[n] - 0.1), "required = %d" % energy)
    node("Movers", ".")
    for (hut, x, y, _), n in zip(L.HUTS, ("DoorBeach", "DoorCliff")):
        node(n, "Movers", "7", place(x, y + 2.25, height[hut] + 1.1), "offset = " + vec(0, -2.3, 0), "size = " + vec(2, 2.2, 0.5))
    pillars = {p[0]: p for p in L.PILLARS}
    for n, candy, up in (("LiftForest", "Candy07", 3.7), ("LiftSummit", "Candy15", 7)):
        _, x, y, *_ = pillars[candy]
        node(n, "Movers", "7", place(x - 3.5, y, height[candy] + 0.25), "offset = " + vec(0, up, 0), "size = " + vec(4, 0.5, 4))
        node("Water", "Movers/" + n, "2", place(0, 0, 0.55), "size = " + vec(4, 0.6, 4))
    for gate, (name, p, d, t, level) in zip(L.GATES, island.pads):
        q = p + t * gate[5] + d * 0.5
        node("DoorShortcut" + name, "Movers", "7", place(*q, level + 1.4, math.atan2(-d[0], d[1])), "offset = " + vec(0, -3.7, 0), "size = " + vec(6, 3.6, 0.6))
    node("Candies", ".")
    candies = {n: (x, y, height[n] + h + 0.8) for n, x, y, _, h, _ in L.PILLARS}
    on = {"Candy01": "Candy01", "Candy02": "LakeSmallFall", "Candy04": "HutBeach", "Candy11": "HutCliff"}
    candies.update({n: (x, y, height[on[n]] + 0.8) for n, (x, y, _) in L.GROUND_CANDIES.items()})
    for n, at in sorted(candies.items()):
        node(n, "Candies", "5", place(*at))
    node("Player", ".", "1", place(*L.START, height["Start"] + 0.05))
    node("HUD", ".", "3")
    node("Researcher", ".", "10", place(*L.RESEARCHER, height["Researcher"]))
    node("Story", ".", "9", place(*L.START, height["Start"]), 'player = NodePath("../Player")', 'researcher = NodePath("../Researcher")', paths='"player", "researcher"')

    text = open(LEVEL, encoding="utf-8").read()
    head, tail = text[:text.index('\n[node name="Waters"')], text[text.index("\n[connection"):]
    ## 경계 벽은 가장 높은 받침에서 뛰어도 넘지 못하는 높이로
    head = re.sub(r"size = Vector3\(1, \d+, (\d+)\)", r"size = Vector3(1, 400, \1)", head)
    head = re.sub(r"size = Vector3\((\d+), \d+, 1\)", r"size = Vector3(\1, 400, 1)", head)
    head = re.sub(r"(-?512\.5|0), 140, (-?512\.5|0)\)", r"\1, 180, \2)", head)
    with open(LEVEL, "w", encoding="utf-8", newline="\n") as f:
        f.write(head.rstrip("\n") + "\n" + "".join(out) + tail)


def save_legs(island):
    """tests/trail_flow.gd가 따라 달리는 메인 길: 구간 이름, 도착 높이, 점(Godot x, z)"""
    ramps = {r[0]: r[3] for r in island.ramps}
    legs = []
    for name, parts in (("해변", (0, "Beach")), ("숲 골짜기", (1, "Ravine", 3, "ForestTop")), ("숲 호수", (2, "Lake", 4)),
                        ("절벽", (5, "ZigSouth", 7, "ZigNorth")), ("정상", (8, "Spiral"))):
        lines = [ramps[p][:, :2] if isinstance(p, str) else island.trails[p][1] for p in parts]
        last = parts[-1]
        goal = ramps[last][-1, 2] if isinstance(last, str) else L.BASE[L.FOREST_TOP]
        ## 길 3은 갈라지는 곳에서 시작해 ForestTop까지 간다. 6m마다 한 점
        legs.append({"name": name, "goal": round(float(goal), 1), "points": [[round(float(x), 1), round(float(-y), 1)] for line in lines for x, y in line[::3]]})
    with open(os.path.join(ROOT, "tests", "trail_points.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(legs, f, ensure_ascii=False)


if __name__ == "__main__":
    made = L.Island()
    build_maps(made)
    build_level(made)
    save_legs(made)
    print("저장:", LEVEL)
