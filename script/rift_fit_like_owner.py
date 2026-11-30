"""Fit one mask to the size/place the owner gave the other levels (owner 11-29: "get l5 mask done"; he scaled lv1-4 by hand).
Targets are the mean of the owner's masks at rest pose: width, left-right centre, chin height, back (face-side) depth.
blender -b -P rift_fit_like_owner.py -- <glb to fit> <out glb> <owner glb> [<owner glb> ...]"""
import sys
import bpy
from mathutils import Matrix, Vector

src, out, *refs = sys.argv[sys.argv.index("--") + 1:]


def load(path):
    """Import a rigged glb at rest pose; return (armature, mask object)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    arm.data.pose_position = 'REST'                                                   # the A-pose the owner fitted on
    bpy.context.view_layer.update()
    return arm, next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent_type == 'BONE')


def box(o):
    """World box of the mask: (width, centre x, chin z, back y)."""
    ps = [o.matrix_world @ v.co for v in o.data.vertices]
    xs, ys, zs = [p.x for p in ps], [p.y for p in ps], [p.z for p in ps]
    return max(xs) - min(xs), (max(xs) + min(xs)) / 2, min(zs), max(ys)             # camera is at -Y, so the face side is max y


got = []
for r in refs:
    _, m = load(r)
    got.append(box(m)); print(f"[fit] owner {r.split('/')[-1]}: w {got[-1][0]:.3f} cx {got[-1][1]:.3f} chin {got[-1][2]:.3f} back {got[-1][3]:.3f}", flush=True)
tw, tx, tz, ty = (sum(g[i] for g in got) / len(got) for i in range(4))             # the owner's mean
arm, m = load(src)
w, cx, cz, cy = box(m)
k = tw / w                                                                            # same width as his masks
M = Matrix.Translation(Vector((tx, ty, tz))) @ Matrix.Scale(k, 4) @ Matrix.Translation(-Vector((cx, cy, cz)))
m.matrix_world = M @ m.matrix_world                                                   # still parented to mixamorig:Head
arm.data.pose_position = 'POSE'
bpy.context.view_layer.update()
print(f"[fit] scale x{k:.4f}; target w {tw:.3f} cx {tx:.3f} chin {tz:.3f} back {ty:.3f}", flush=True)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=False, export_skins=True, export_animations=True)
print(f"[fit] exported {out}", flush=True)
