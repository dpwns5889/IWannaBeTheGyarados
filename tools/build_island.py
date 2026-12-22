"""섬 지형 생성 (기획서 섬 구성 > 배치). Blender에서 실행하면 지금 씬을 비우고 섬을 만든 뒤
assets/models/island.blend로 저장한다. 높이는 기획서 표 그대로이고, 손으로 고치지 말고 이 파일을 고친다.

좌표: Blender (x 동쪽, y 북쪽, z 위) = 기획서 평면 좌표. Godot에서는 (x, z, -y)가 된다.
이름 끝 "-col"은 Godot 임포트 때 trimesh 충돌(StaticBody3D, 레이어 1 world)이 붙는다.
"""
import math
import os

## 구역 바닥 높이 (기획서 섬 구성: 턱 = 에너지 N × 1.5 − 0.3)
BEACH = 0.0
FOREST = 4.2
CLIFF = 12.9
SUMMIT = 27.6
SEA_FLOOR = -3.0

## 사탕 받침: 이름, x, y, 구역 바닥, 받침 높이, 모양("rock" | "stump"). 사탕은 윗면 + 0.8
PILLARS = [
    ("Candy02", -35, -38, BEACH, 1.2, "rock"),
    ("Candy03", -5, -30, BEACH, 2.7, "rock"),
    ("Candy05", -35, 5, FOREST, 4.2, "stump"),
    ("Candy06", -45, 20, FOREST, 5.7, "stump"),
    ("Candy07", -40, 45, FOREST, 12.9, "stump"),
    ("Candy08", -10, 15, FOREST, 7.2, "stump"),
    ("Candy09", 25, 10, CLIFF, 7.2, "rock"),
    ("Candy10", 50, 15, CLIFF, 8.7, "rock"),
    ("Candy12", 15, 55, CLIFF, 10.2, "rock"),
    ("Candy13", 32, 32, SUMMIT, 11.7, "rock"),
    ("Candy14", 32, 47, SUMMIT, 13.2, "rock"),
    ("Candy15", 53, 48, SUMMIT, 23.7, "rock"),
]
PILLAR_HALF = 1.5

## 돌집 (문은 Godot의 mover): 이름, x, y, 바닥. 문은 북쪽
HUTS = [("HutBeach", -50, -50, BEACH), ("HutCliff", 48, -3, CLIFF)]
HUT_HALF = 2.5
HUT_HEIGHT = 3.5
HUT_WALL = 0.5
DOOR_HALF_WIDTH = 1.0
DOOR_HEIGHT = 2.2

## 숲 장식 나무 (줄기만 충돌). 줄기 꼭대기는 잎 안 7m: 사탕 받침·절벽 턱에서 10m 넘게 떨어뜨린다
TREES = [(-55, 0), (-50, 35), (-20, 25), (-25, 55), (-5, 50), (-55, 55), (-15, 0), (-50, -5)]
TRUNK_HEIGHT = 7.0


def candy_positions():
    """Godot 좌표의 사탕 위치 (레벨 씬 배치용). 받침 없는 사탕은 땅 + 0.8."""
    out = {name: (x, ground + h + 0.8, -y) for name, x, y, ground, h, _ in PILLARS}
    out["Candy01"] = (-15, BEACH + 0.8, 40)
    out["Candy04"] = (HUTS[0][1], HUTS[0][3] + 0.8, -HUTS[0][2])
    out["Candy11"] = (HUTS[1][1], HUTS[1][3] + 0.8, -HUTS[1][2])
    return out


def build():
    import bmesh
    import bpy

    ## 파일을 새로 열지 않고 비운다 (열린 Blender의 MCP 연결이 끊기지 않게)
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(coll):
            coll.remove(item)
    mats = {}

    def mat(name, rgb):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
        mats[name] = m

    mat("sand", (0.85, 0.76, 0.52))
    mat("grass", (0.32, 0.55, 0.25))
    mat("rock", (0.45, 0.43, 0.40))
    mat("cliff_top", (0.55, 0.52, 0.45))
    mat("summit_top", (0.85, 0.87, 0.9))
    mat("wood", (0.42, 0.28, 0.16))
    mat("leaves", (0.18, 0.42, 0.2))
    mat("hut", (0.6, 0.58, 0.55))

    def add(name, bm, top=None, side="rock", col=True):
        """윗면(법선이 위)은 top 재질, 나머지는 side 재질"""
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        names = [side] if top is None else [side, top]
        for n in names:
            me.materials.append(mats[n])
        if top is not None:
            for f in me.polygons:
                f.material_index = 1 if f.normal.z > 0.9 else 0
        ob = bpy.data.objects.new(name + ("-col" if col else ""), me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def box_bm(x0, x1, y0, y1, z0, z1, bm=None):
        bm = bm or bmesh.new()
        v = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        for i in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            bm.faces.new([v[j] for j in i])
        return bm

    def box(name, x0, x1, y0, y1, z0, z1, top=None, side="rock", col=True):
        return add(name, box_bm(x0, x1, y0, y1, z0, z1), top, side, col)

    def cylinder_bm(x, y, r, z0, z1, segs=12, r_top=None):
        bm = bmesh.new()
        r_top = r if r_top is None else r_top
        bot = [bm.verts.new((x + r * math.cos(a), y + r * math.sin(a), z0))
               for a in (2 * math.pi * i / segs for i in range(segs))]
        top = [bm.verts.new((x + r_top * math.cos(a), y + r_top * math.sin(a), z1))
               for a in (2 * math.pi * i / segs for i in range(segs))]
        bm.faces.new(list(reversed(bot)))
        if r_top > 0:
            bm.faces.new(top)
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        return bm

    ## 바다 바닥과 구역 (기획서 섬 구성 > 배치)
    box("SeaFloor", -80, 80, -80, 80, SEA_FLOOR - 1, SEA_FLOOR, top="sand", side="sand")
    ## 해변: 바다 쪽 사방이 비탈(12m에 3m). 북쪽·동쪽 비탈 일부는 숲·절벽 상자 안에 묻힌다
    bm = bmesh.new()
    s = 12.0
    v = [bm.verts.new(p) for p in (
        (-60 - s, -60 - s, SEA_FLOOR), (10 + s, -60 - s, SEA_FLOOR), (10 + s, -10 + s, SEA_FLOOR), (-60 - s, -10 + s, SEA_FLOOR),
        (-60, -60, BEACH), (10, -60, BEACH), (10, -10, BEACH), (-60, -10, BEACH))]
    for i in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([v[j] for j in i])
    add("Beach", bm, top="sand", side="sand")
    box("Forest", -60, 10, -10, 60, SEA_FLOOR, FOREST, top="grass")
    box("Cliff", 10, 60, -10, 60, SEA_FLOOR, CLIFF, top="cliff_top")
    box("Summit", 25, 55, 25, 55, CLIFF, SUMMIT, top="summit_top")

    for name, x, y, ground, h, shape in PILLARS:
        if shape == "stump":
            add("Stump" + name[5:], cylinder_bm(x, y, PILLAR_HALF, ground, ground + h, 16), top="wood", side="wood")
        else:
            box("Rock" + name[5:], x - PILLAR_HALF, x + PILLAR_HALF, y - PILLAR_HALF, y + PILLAR_HALF, ground, ground + h,
                top="cliff_top")

    for name, x, y, g in HUTS:
        a, w, d = HUT_HALF, HUT_WALL, DOOR_HALF_WIDTH
        bm = box_bm(x - a, x + a, y - a, y - a + w, g, g + HUT_HEIGHT)  ## 남
        box_bm(x - a, x - a + w, y - a, y + a, g, g + HUT_HEIGHT, bm)  ## 서
        box_bm(x + a - w, x + a, y - a, y + a, g, g + HUT_HEIGHT, bm)  ## 동
        box_bm(x - a, x - d, y + a - w, y + a, g, g + HUT_HEIGHT, bm)  ## 북 왼쪽
        box_bm(x + d, x + a, y + a - w, y + a, g, g + HUT_HEIGHT, bm)  ## 북 오른쪽
        box_bm(x - d, x + d, y + a - w, y + a, g + DOOR_HEIGHT, g + HUT_HEIGHT, bm)  ## 문 위
        box_bm(x - a, x + a, y - a, y + a, g + HUT_HEIGHT, g + HUT_HEIGHT + 0.4, bm)  ## 지붕
        add(name, bm, side="hut")

    for i, (x, y) in enumerate(TREES):
        add("Trunk%02d" % (i + 1), cylinder_bm(x, y, 0.4, FOREST, FOREST + TRUNK_HEIGHT, 8), side="wood")
        add("Leaves%02d" % (i + 1), cylinder_bm(x, y, 3.0, FOREST + 2.5, FOREST + TRUNK_HEIGHT + 1.5, 10, 0.0),
            side="leaves", col=False)

    path = os.path.join(PROJECT_DIR, "assets", "models", "island.blend")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("저장:", path, "/ 오브젝트", len(bpy.data.objects))


## MCP 등으로 exec할 때는 PROJECT_DIR을 먼저 정의해 둔다
if __name__ == "__main__" or "PROJECT_DIR" in globals():
    PROJECT_DIR = globals().get("PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    build()
