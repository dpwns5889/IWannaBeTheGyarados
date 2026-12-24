"""별의 조각 모델 생성 (기획서 섬 구성 > 수집요소). 실행하면 assets/models/star_piece.blend를 새로 만든다.
    blender --background --factory-startup --python-exit-code 1 --python tools/build_items.py
"""
import math
import os

import bpy

for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for item in list(coll):
        coll.remove(item)
## 다섯 갈래 별: 앞뒤로 볼록한 보석 모양
ring = [((0.5 if k % 2 == 0 else 0.22) * math.sin(math.pi * k / 5), 0.0, (0.5 if k % 2 == 0 else 0.22) * math.cos(math.pi * k / 5)) for k in range(10)]
verts = ring + [(0, -0.17, 0), (0, 0.17, 0)]
faces = [(k, (k + 1) % 10, 10) for k in range(10)] + [((k + 1) % 10, k, 11) for k in range(10)]
mesh = bpy.data.meshes.new("Star")
mesh.from_pydata(verts, [], faces)
mat = bpy.data.materials.new("star")
mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
for key, value in {"Base Color": (1.0, 0.62, 0.12, 1), "Roughness": 0.25, "Emission Color": (1.0, 0.45, 0.05, 1), "Emission Strength": 0.5}.items():
    bsdf.inputs[key].default_value = value
mesh.materials.append(mat)
bpy.context.scene.collection.objects.link(bpy.data.objects.new("Star", mesh))
mesh.validate()
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models", "star_piece.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
print("저장:", path)
