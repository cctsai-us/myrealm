"""Rigged body + mask glb (owner 11-28): take the mask placed by the owner in a merged glb (mym8_output/body_<sex>_mask_lvN.glb,
node Mesh_0 next to the un-rigged body), move it into the rigged body's space with the transform that maps the merged body onto
the rigged body (scale from heights, offset from the boxes: all measured, nothing typed in), parent it to mixamorig:Head at rest
pose, export a rigged glb with the original actions.
blender -b -P rift_rig_masks.py -- <rigged body glb> <merged glb> <out glb>"""
import sys
import bpy
from mathutils import Matrix, Vector

rig_glb, merged_glb, out = sys.argv[sys.argv.index("--") + 1:][:3]


def world_box(objs):
    """World bounding box of the evaluated meshes."""
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); pts += [o.matrix_world @ v.co for v in me.vertices]; e.to_mesh_clear()
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=rig_glb)                                           # armature + rigged body
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
body = [o for o in bpy.data.objects if o.type == 'MESH']
act = arm.animation_data.action if arm.animation_data else None
if arm.animation_data:
    arm.animation_data.action = None                                                  # rest pose: the pose the owner fitted on
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
rlo, rhi = world_box(body)

before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=merged_glb)                                        # un-rigged body + placed mask
new = [o for o in bpy.data.objects if o not in before]
mask = next(o for o in new if o.type == 'MESH' and o.name.startswith("Mesh_0"))
mbody = [o for o in new if o.type == 'MESH' and o is not mask]
bpy.context.view_layer.update()
klo, khi = world_box([mask])
fit = [o for o in mbody if (lambda lo, hi: all(lo[i] <= klo[i] and khi[i] <= hi[i] for i in (0, 2)))(*world_box([o]))]   # the body the mask was fitted on (its box holds the mask)
print(f"[rig] fitted body: {[o.name for o in fit]} of {[o.name for o in mbody]}", flush=True)
fit = [min(fit, key=lambda o: (lambda lo, hi: hi.z - lo.z)(*world_box([o])))]       # the tightest one (the others are larger copies)
print(f"[rig] using body: {fit[0].name}", flush=True)
mlo, mhi = world_box(fit)

s = (rhi.z - rlo.z) / (mhi.z - mlo.z)                                                 # height ratio
sx = (rhi.x - rlo.x) / (mhi.x - mlo.x); sy = (rhi.y - rlo.y) / (mhi.y - mlo.y)       # must agree with s (same body shape)
mc = Vector(((mlo.x + mhi.x) / 2, (mlo.y + mhi.y) / 2, mlo.z)); rc = Vector(((rlo.x + rhi.x) / 2, (rlo.y + rhi.y) / 2, rlo.z))
T = Matrix.Translation(rc) @ Matrix.Scale(s, 4) @ Matrix.Translation(-mc)             # merged body -> rigged body
print(f"[rig] scale z {s:.5f} x {sx:.5f} y {sy:.5f}", flush=True)
target = T @ mask.matrix_world                                                        # the owner's mask place, in rig space

# mask size and distance: kept exactly as the owner placed them (owner 11-28: he adjusts them himself)
empties = [o for o in new if o.type == 'EMPTY']                                    # glTF root nodes of the merged file
mask.parent = None                                                                    # detach before anything is removed
for o in mbody + empties:
    bpy.data.objects.remove(o, do_unlink=True)                                        # the un-rigged body is not needed
mask.parent = arm; mask.parent_type = 'BONE'; mask.parent_bone = "mixamorig:Head"     # follow the head
bpy.context.view_layer.update()
mask.matrix_world = target                                                            # Blender solves the local transform
bpy.context.view_layer.update()
if act:
    arm.animation_data.action = act                                                   # keep the actions
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=False, export_skins=True, export_animations=True)
print(f"[rig] exported {out}", flush=True)
