"""섬 모델을 만드는 공통 도우미: 재질, 면 모으기, 나무·바위. build_island.py와 build_island_02.py가 Blender 안에서 함께 쓴다."""
import math
import random

import bpy
import numpy as np
from mathutils import Vector

import island_layout as L

STEP = L.STEP
rng = random.Random(7)
mats = {}


def make_materials():
    """파일을 비우고 재질을 만든다"""
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(coll):
            coll.remove(item)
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


def circle(x, y, r, n, jitter=0.0):
    return [(x + r * rng.uniform(1 - jitter, 1 + jitter) * math.cos(2 * math.pi * k / n), y + r * rng.uniform(1 - jitter, 1 + jitter) * math.sin(2 * math.pi * k / n))
            for k in range(n)]


trunks, leaves, stones = Mesh(), Mesh(), Mesh()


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


def boulder(x, y, z, rock, sharp):
    s = rng.uniform(0.7, 1.4)
    if sharp:  ## 얼어붙은 듯한 뾰족한 바위
        cone(stones, x, y, 1.3 * s, z - 0.4, z + 4.2 * s, "band_1", 6, 0.12)
    else:
        stones.prism(circle(x, y, s, 7, 0.1), z + 0.55 * s, z, rock, r_top=circle(x, y, s * 0.6, 7, 0.1))
