"""Swap the mask mesh inside a rigged body+mask glb (owner 11-29: Lv.5 = Meshy_AI_mask_lv5_hannya_oni_..._image-to-3d-texture).
The mask object (Mesh_0, parented to mixamorig:Head) keeps its place, size and parent; only its mesh + material change.
blender -b -P rift_swap_mask.py -- <rigged glb> <mask glb> <out glb>"""
import sys
import bpy

rig, mask_glb, out = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=rig)
old = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent_type == 'BONE')   # the mask on the head
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=mask_glb)
new = [o for o in bpy.data.objects if o not in before]
src = next(o for o in new if o.type == 'MESH')
me = src.data.copy(); me.transform(src.matrix_world)                                  # new mask in its own normalized frame, as Meshy made it
old_bb = [old.data.vertices[i].co for i in range(len(old.data.vertices))]
print(f"[swap] old mask verts {len(old.data.vertices)}, new {len(me.vertices)}", flush=True)
from mathutils import Matrix, Vector
def _box(vs):
    lo = Vector([min(v[i] for v in vs) for i in range(3)]); hi = Vector([max(v[i] for v in vs) for i in range(3)]); return lo, hi
olo, ohi = _box([v.co for v in old.data.vertices])                                    # old mask, in the mask object's own frame
nlo, nhi = _box([v.co for v in me.vertices])
k = (ohi.x - olo.x) / (nhi.x - nlo.x)                                                 # same width as the mask it replaces
me.transform(Matrix.Translation((olo + ohi) / 2) @ Matrix.Scale(k, 4) @ Matrix.Translation(-(nlo + nhi) / 2))   # same centre
print(f"[swap] fitted to the old mask box: width x{k:.5f}", flush=True)
old.data = me                                                                         # same object, same place on the head
for o in new:
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=False, export_skins=True, export_animations=True)
print(f"[swap] exported {out}", flush=True)
