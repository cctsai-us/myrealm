"""Mixamo animation (FBX, any Mixamo rig) -> our base body (models3d.json glb, 24 mixamorig bones), owner 11-29 "Fist Fight A".
Per frame, per bone shared by both rigs (parents first): r1 = the same world turn away from rest as the source bone
(keeps the twist), then a swing so the bone points exactly like the source bone (head -> tail): swing-twist retarget. Hips keep their own
place (in place). The result is baked as a new action named <name> and exported as a glb (body + every action).
blender -b -P body3d_retarget.py -- <base glb> <mixamo fbx> <action name> <out glb>"""
import sys
import bpy

base, fbx, name, out = sys.argv[sys.argv.index("--") + 1:][:4]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=base)                             # our body + its armature
tgt = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=fbx, automatic_bone_orientation=False)   # the Mixamo animation
src = next(o for o in bpy.data.objects if o not in before and o.type == 'ARMATURE')
sact = src.animation_data.action
f0, f1 = (int(v) for v in sact.frame_range)
shared = [b.name for b in tgt.data.bones if b.name in src.data.bones]   # bones both rigs have (names match)
order = [b.name for b in tgt.data.bones if b.name in shared]         # parents come before children in Blender's list
print(f"[retarget] {len(shared)} shared bones, frames {f0}-{f1}", flush=True)

tgt.animation_data_create()
act = bpy.data.actions.new(name); tgt.animation_data.action = act    # the new action on our body
sc = bpy.context.scene
from mathutils import Matrix, Vector                                 # world-space turns
W = lambda o, v: o.matrix_world @ v                                  # armature space -> world
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    for n in order:
        sb, tb = src.pose.bones[n], tgt.pose.bones[n]
        s_rest = (src.matrix_world @ src.data.bones[n].matrix_local).to_quaternion()   # source rest, world
        s_now = (src.matrix_world @ sb.matrix).to_quaternion()       # source this frame, world
        t_rest = (tgt.matrix_world @ tgt.data.bones[n].matrix_local).to_quaternion()   # target rest, world
        r1 = (s_now @ s_rest.inverted()) @ t_rest                    # same turn from rest: keeps the twist
        want = (W(src, sb.tail) - W(src, sb.head)).normalized()      # source bone direction, world
        swing = (r1 @ Vector((0, 1, 0))).rotation_difference(want)   # extra swing so the direction matches exactly
        r = swing @ r1                                               # direction from the swing, twist from r1
        bpy.context.view_layer.update()                              # target parents already placed
        head = W(tgt, tb.head)                                       # the joint stays where the parent put it
        tb.matrix = tgt.matrix_world.inverted() @ (Matrix.Translation(head) @ r.to_matrix().to_4x4())   # world -> armature space
        bpy.context.view_layer.update()                              # children see the new parent
        tb.keyframe_insert("rotation_quaternion", frame=f)
print(f"[retarget] baked {name}", flush=True)

for o in list(bpy.data.objects):                                     # drop the source rig
    if o not in before and o != tgt:
        bpy.data.objects.remove(o, do_unlink=True)
bpy.data.actions.remove(sact)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_animations=True, export_skins=True, export_apply=False)
print(f"[retarget] exported {out}", flush=True)
