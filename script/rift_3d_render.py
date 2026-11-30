"""Render a rigged rift glb: RGBA picture + 16-bit depth, camera framed from the model's own bounding box.
blender -b -P rift_3d_render.py -- <glb> <out dir> <prefix> <action|REST> <frame> <width> <height>"""
import bpy, math, os, sys
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]                                          # all from the caller
glb, out, prefix, action, frame, W, H = args[:7]
yaw, pitch, roll = (float(v) for v in args[7:10]) if len(args) >= 10 else (0.0, 0.0, 0.0)   # head angles, degrees
body_yaw = float(args[10]) if len(args) >= 11 else 0.0                               # whole body turn, degrees (owner 11-28: 45-degree body)
bpy.ops.wm.read_factory_settings(use_empty=True)                                     # empty scene
bpy.ops.import_scene.gltf(filepath=glb)                                              # body + mask + armature
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
if action in ("REST", "STRAIGHT"):                                                   # A-pose the mask was fitted to
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
if action == "STRAIGHT":                                                              # owner 11-28: the rig's rest pose leans; level it from its own joints
    from mathutils import Matrix as _M
    def _level(bone, a_, b_, want):                                                   # turn `bone` so the a_->b_ joint line points along `want`
        bpy.context.view_layer.update()
        P = arm.pose.bones
        v = P[b_].head - P[a_].head if b_ != "mixamorig:HeadTop_End" else P[b_].head - P[a_].head
        q = v.normalized().rotation_difference(want)
        h = P[bone].head
        P[bone].matrix = _M.Translation(h) @ q.to_matrix().to_4x4() @ _M.Translation(-h) @ P[bone].matrix
    _level("mixamorig:Hips", "mixamorig:RightUpLeg", "mixamorig:LeftUpLeg", Vector((1, 0, 0)))   # hips level, square to the camera
    _level("mixamorig:Spine", "mixamorig:RightArm", "mixamorig:LeftArm", Vector((1, 0, 0)))      # shoulders level, square
    _level("mixamorig:Neck", "mixamorig:Neck", "mixamorig:HeadTop_End", Vector((0, 0, 1)))       # head straight above the neck
if action not in ("REST", "STRAIGHT"):
    arm.animation_data.action = bpy.data.actions[action]                             # e.g. Walking_Armature
    if frame in ("STRIDE", "KNEE", "CLOSE"):                                         # owner 11-29: no hand-picked frames; find them in the action
        f0, f1 = (int(v) for v in arm.animation_data.action.frame_range)
        P = arm.pose.bones
        def _score(f):
            bpy.context.scene.frame_set(f); bpy.context.view_layer.update()
            w = lambda n: arm.matrix_world @ P[n].head
            if frame == "STRIDE":                                                     # feet furthest apart
                return (w("mixamorig:LeftFoot") - w("mixamorig:RightFoot")).length
            if frame == "CLOSE":                                                      # feet closest together: standing, arms down
                return -(w("mixamorig:LeftFoot") - w("mixamorig:RightFoot")).length
            return max(w("mixamorig:LeftLeg").z, w("mixamorig:RightLeg").z) - w("mixamorig:Hips").z   # a knee highest
        frame = max(range(f0, f1 + 1), key=_score)
        print(f"[render] {action} picked frame {frame}", flush=True)
    bpy.context.scene.frame_set(int(frame))
arm.rotation_mode = 'XYZ'; arm.rotation_euler.z += math.radians(body_yaw)              # turn the whole character
hb = arm.pose.bones["mixamorig:Head"]                                                # turn the head; the mask follows
hb.rotation_mode = 'XYZ'
hb.rotation_euler = (math.radians(pitch), math.radians(yaw), math.radians(roll))     # Mixamo head: X pitch, Y yaw, Z roll
bpy.context.view_layer.update()

sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'                                # the card gpu_mgmt gave us
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'; prefs.get_devices()
for d in prefs.devices:
    d.use = True
sc.render.resolution_x, sc.render.resolution_y = int(W), int(H)                      # same size as the rift pictures
sc.render.film_transparent = True                                                    # transparent background
sc.view_layers[0].use_pass_z = True                                                  # depth pass on

dg = bpy.context.evaluated_depsgraph_get(); pts = []                                 # posed vertices of every mesh
for o in bpy.data.objects:
    if o.type == 'MESH':
        e = o.evaluated_get(dg); me = e.to_mesh()
        pts += [o.matrix_world @ v.co for v in me.vertices]; e.to_mesh_clear()
lo = Vector([min(p[i] for p in pts) for i in range(3)])                              # bounding box of the model
hi = Vector([max(p[i] for p in pts) for i in range(3)])
c = (lo + hi) / 2

cam_data = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_data)
sc.collection.objects.link(cam); sc.camera = cam
cam_data.sensor_fit = 'VERTICAL'                                                     # fit the height exactly
half_v = cam_data.angle_y / 2                                                        # vertical half field of view
half_h = math.atan(math.tan(half_v) * int(W) / int(H))                               # horizontal half field of view
dist = max((hi.z - lo.z) / 2 / math.tan(half_v), (hi.x - lo.x) / 2 / math.tan(half_h))   # whole model fits
cam.location = Vector((c.x, lo.y - dist, c.z))                                       # in front (-Y), centred
cam.rotation_euler = (math.pi / 2, 0, 0)                                             # look along +Y

key = bpy.data.objects.new("key", bpy.data.lights.new("key", 'SUN'))                 # one sun from the camera side
sc.collection.objects.link(key); key.rotation_euler = cam.rotation_euler

near = min((p - cam.location).dot(Vector((0, 1, 0))) for p in pts)                   # depth range = the model itself
far = max((p - cam.location).dot(Vector((0, 1, 0))) for p in pts)
sc.use_nodes = True; t = sc.node_tree; t.nodes.clear()
rl = t.nodes.new('CompositorNodeRLayers'); comp = t.nodes.new('CompositorNodeComposite')
t.links.new(rl.outputs['Image'], comp.inputs['Image'])
mr = t.nodes.new('CompositorNodeMapRange')                                           # near = white, far = black
mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = near, far
mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
mr.use_clamp = True
fo = t.nodes.new('CompositorNodeOutputFile'); fo.base_path = out
fo.file_slots[0].path = f"{prefix}_depth_"; fo.format.file_format = 'PNG'
fo.format.color_mode = 'BW'; fo.format.color_depth = '16'
t.links.new(rl.outputs['Depth'], mr.inputs['Value']); t.links.new(mr.outputs['Value'], fo.inputs[0])

sc.render.filepath = os.path.join(out, f"{prefix}_rgba.png")
bpy.ops.render.render(write_still=True)                                              # picture + depth file

# --- (A) mask-only depth: hide the body, depth range = the mask itself ---
dg = bpy.context.evaluated_depsgraph_get()
mask_objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent_type == 'BONE']   # the mask hangs on the head bone
mask_pts = []
for o in mask_objs:
    e = o.evaluated_get(dg); me = e.to_mesh(); mask_pts += [o.matrix_world @ v.co for v in me.vertices]; e.to_mesh_clear()
for o in bpy.data.objects:
    if o.type == 'MESH' and o not in mask_objs:
        o.hide_render = True                                                         # body out of this pass
if mask_pts:                                                                         # bare bodies have no mask: no mask-only pass
    fwd = Vector((0, 1, 0))                                                              # the camera looks along +Y
    mr.inputs['From Min'].default_value = min((p - cam.location).dot(fwd) for p in mask_pts)
    mr.inputs['From Max'].default_value = max((p - cam.location).dot(fwd) for p in mask_pts)
    fo.file_slots[0].path = f"{prefix}_maskdepth_"
    sc.render.filepath = os.path.join(out, f"{prefix}_maskonly.png")
    bpy.ops.render.render(write_still=True)
else:
    print("[render] no mask on this rig: mask-only depth skipped", flush=True)

# --- (C) OpenPose keypoints from the armature, projected with the same camera (drawn later, outside Blender) ---
import json
from bpy_extras.object_utils import world_to_camera_view
J = {0: ("headfront", "tail"), 1: ("mixamorig:Neck", "head"),                        # OpenPose COCO-18 index -> (bone, end)
     2: ("mixamorig:RightArm", "head"), 3: ("mixamorig:RightForeArm", "head"), 4: ("mixamorig:RightHand", "head"),
     5: ("mixamorig:LeftArm", "head"), 6: ("mixamorig:LeftForeArm", "head"), 7: ("mixamorig:LeftHand", "head"),
     8: ("mixamorig:RightUpLeg", "head"), 9: ("mixamorig:RightLeg", "head"), 10: ("mixamorig:RightFoot", "head"),
     11: ("mixamorig:LeftUpLeg", "head"), 12: ("mixamorig:LeftLeg", "head"), 13: ("mixamorig:LeftFoot", "head")}
kp = {}
for k, (bn, end) in J.items():
    pb = arm.pose.bones[bn]
    c2 = world_to_camera_view(sc, cam, arm.matrix_world @ (pb.tail if end == "tail" else pb.head))
    kp[k] = [c2.x * int(W), (1 - c2.y) * int(H)]                                     # pixels, top-left origin
json.dump({"width": int(W), "height": int(H), "points": kp}, open(os.path.join(out, f"{prefix}_openpose.json"), "w"))
