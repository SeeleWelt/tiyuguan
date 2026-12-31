"""Blender pass for the stadium patrol. Run from the stadium directory."""

import json
import sys
from math import acos, atan2, cos, exp, pi, sin, sqrt
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector

out = Path("build/go2").resolve()
out.mkdir(parents=True, exist_ok=True)
args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
test = "--test" in args
bridges = "--bridges" in args
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(
    filepath=str(Path("assets/robots/unitree-go2.glb").resolve())
)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
if sys.platform == "darwin":
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    if any(d.use for d in prefs.devices):
        scene.cycles.device = "GPU"
scene.cycles.samples = 4
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.cycles.diffuse_bounces = 1
scene.cycles.glossy_bounces = 2
scene.cycles.sample_clamp_indirect = 3
scene.render.use_persistent_data = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 50 if test else 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.compression = 12
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world = bpy.data.worlds.new("Day")
scene.world.use_nodes = True
nt = scene.world.node_tree
env = nt.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(
    str(
        Path(bpy.utils.system_resource("DATAFILES"))
        / "studiolights/world/courtyard.exr"
    )
)
nt.links.new(env.outputs[0], nt.nodes["Background"].inputs[0])
nt.nodes["Background"].inputs[1].default_value = 0.70


def mat(name, color, rough=0.5, metal=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


def block(name, location, size, m, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(m)
    if bevel:
        mod = obj.modifiers.new("Edge", "BEVEL")
        mod.width = bevel
        mod.segments = 4
    return obj


# Rubber surface and lane markings on the east straight.
rubber = mat("Track", (0.32, 0.049, 0.033), 0.78)
nt = rubber.node_tree
coord = nt.nodes.new("ShaderNodeTexCoord")


def noise(scale):
    node = nt.nodes.new("ShaderNodeTexNoise")
    node.inputs["Scale"].default_value = scale
    nt.links.new(coord.outputs["Object"], node.inputs[0])
    return node.outputs[0]


fine = noise(335)
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.21
ramp.color_ramp.elements[0].color = (0.115, 0.013, 0.009, 1)
ramp.color_ramp.elements[1].position = 0.76
ramp.color_ramp.elements[1].color = (0.53, 0.086, 0.056, 1)
nt.links.new(fine, ramp.inputs[0])
nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.55
bump.inputs["Distance"].default_value = 0.0017
nt.links.new(fine, bump.inputs["Height"])
nt.links.new(bump.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])
white = mat("Paint", (0.72, 0.74, 0.72), 0.64)
block("Track", (0, 0, -0.036), (28, 10, 0.07), rubber)
for lane in range(-4, 5):
    block("Line", (0, lane * 1.22 + 0.49, -0.001), (28, 0.042, 0.002), white)
for lane in range(-4, 4):
    block(
        "Mark",
        (2.35 + lane * 0.74, lane * 1.22 + 0.34, -0.001),
        (0.046, 0.23, 0.002),
        white,
    )
night = mat("Rubber", (0.025, 0.027, 0.031), 0.62)
orange = mat("Orange", (0.95, 0.098, 0.008), 0.36)
# A single physical obstacle with a 30 cm square base.
block("Cone base", (0, 0, 0.018), (0.30, 0.30, 0.036), night, 0.01)
for a, b, m in [(0, 0.45, orange), (0.45, 0.68, white), (0.68, 1, orange)]:
    bpy.ops.mesh.primitive_cone_add(
        vertices=72,
        radius1=0.122 - 0.099 * a,
        radius2=0.122 - 0.099 * b,
        depth=0.38 * (b - a),
        location=(0, 0, 0.035 + 0.19 * (a + b)),
    )
    bpy.context.object.data.materials.append(m)
bpy.ops.mesh.primitive_cylinder_add(
    vertices=48, radius=0.016, depth=0.002, location=(0, 0, 0.415)
)
bpy.context.object.data.materials.append(night)
# Key, fill and rim highlights for the metal housing.
for typ, pos, energy, size in [
    ("SUN", (3, -2, 5), 2.6, 0.16),
    ("AREA", (-2, 2, 3), 140, 3),
    ("AREA", (3, -2, 2), 80, 2.5),
]:
    bpy.ops.object.light_add(type=typ, location=pos)
    lamp = bpy.context.object
    lamp.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    lamp.data.energy = energy
    if typ == "SUN":
        lamp.data.angle = size
    else:
        lamp.data.size = size
for i, color, rough, metal in [
    (0, (0.012, 0.016, 0.021), 0.32, 0.18),
    (1, (0.75, 0.81, 0.87), 0.32, 0.35),
    (2, (0.48, 0.55, 0.62), 0.29, 0.48),
    (3, (0.06, 0.077, 0.09), 0.39, 0.55),
]:
    shader = bpy.data.materials[f"Material_{i}"].node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
bpy.ops.object.camera_add()
cam = bpy.context.object
scene.camera = cam
cam.data.clip_start = 0.01
root = bpy.data.objects["base"].parent
rest = Quaternion((0, 0, 1), pi / 2) @ root.rotation_quaternion.copy()
legs = ["FL", "FR", "RL", "RR"]


def ease(a, b, t):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def route(t):
    x = 0.76 * (t - 3.58)
    y = -0.68 * exp(-((x / 1.06) ** 2))
    return x, y, atan2(-2 * x * y, 1.06**2)


def stripe(points, radius, m):
    data = bpy.data.curves.new("Path", "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 2
    line = data.splines.new("POLY")
    line.points.add(len(points) - 1)
    for p, xyz in zip(line.points, points):
        p.co = (*xyz, 1)
    obj = bpy.data.objects.new("Path", data)
    scene.collection.objects.link(obj)
    data.materials.append(m)
    return obj


signal = mat("Guidance", (0.015, 0.6, 0.95))
bs = signal.node_tree.nodes["Principled BSDF"]
bs.inputs["Emission Color"].default_value = (0.01, 0.62, 1, 1)
bs.inputs["Emission Strength"].default_value = 2.2
for j in range(-18, 50):
    a = j * 0.24
    stripe([(*route(a + 0.144 * i / 8)[:2], 0.002) for i in range(9)], 0.009, signal)
contact = [
    stripe(
        [
            (0.052 * cos(i * pi / 32), 0.052 * sin(i * pi / 32), 0.002)
            for i in range(65)
        ],
        0.0045,
        signal,
    )
    for leg in legs
]


def target(t, i):
    x, y, a = route(t)
    dx = 0.1934 if i < 2 else -0.1934
    dy = 0.142 if i % 2 == 0 else -0.142
    return Vector((x + dx * cos(a) - dy * sin(a), y + dx * sin(a) + dy * cos(a), 0.021))


def pose(t):
    x, y, angle = route(t)
    period = 0.48
    duty = 0.55
    root.location = (x, y, 0.33 + 0.007 * cos(4 * pi * (t / period - 0.26)))
    root.rotation_quaternion = Quaternion((0, 0, 1), angle) @ rest
    feet = []
    for i, name in enumerate(legs):
        p = (t / period + (0.5 if i in (1, 2) else 0)) % 1
        mid = t + (duty * 0.5 - p) * period
        f = target(mid, i)
        q = ease(duty, 1, p)
        f = f.lerp(target(mid + period, i), q)
        if p > duty:
            f.z += 0.073 * sin(pi * (p - duty) / (1 - duty)) ** 2
        # Solve abduction, hip pitch and knee for a world-locked stance foot.
        v = Quaternion((0, 0, 1), -angle) @ (f - root.location)
        sign = 1 if i % 2 == 0 else -1
        dx = v.x - (0.1934 if i < 2 else -0.1934)
        dy = v.y - sign * 0.0465
        side = 0.0955 * sign
        down = sqrt(dy * dy + v.z * v.z - side * side)
        abduction = atan2(dy, -v.z) - atan2(side, down)
        knee = -2 * acos(sqrt(dx * dx + down * down) / 0.426)
        thigh = atan2(-dx, down) - 0.5 * knee
        for part, axis, rot in [
            ("hip", (1, 0, 0), abduction),
            ("thigh", (0, 0, 1), thigh),
            ("calf", (0, 0, 1), knee),
        ]:
            obj = bpy.data.objects[name + "_" + part]
            obj.rotation_mode = "QUATERNION"
            obj.rotation_quaternion = Quaternion(axis, rot)
        feet.append((f, p <= duty))
        contact[i].location = (f.x, f.y, 0)
        contact[i].hide_render = p > duty
    # Track from a high rear quarter through a profile to a low front quarter.
    u = ease(0, 7.8, t)
    az = -2.42 + 1.93 * u
    el = 0.142 + 0.87 * (1 - ease(1.5, 4.77, t)) + 0.46 * ease(6.6, 7.8, t)
    dist = 1.90 + 1.47 * (1 - ease(1.34, 4.2, t)) + 0.82 * ease(6.6, 7.8, t)
    if t < 0:
        # Continue the follow shot backwards, easing to the same velocity at frame 0.
        v = -t / 2
        dist *= exp(1.94 * (1.6 * v * v - 0.6 * v**3))
        el += 0.15 * ease(0, 1, v)
        az += 0.095 * ease(0, 1, v)
    elif t >= 7.8:
        v = (t - 7.8) / 2.3
        dist *= exp(2.58 * (1.55 * v * v - 0.55 * v**3))
        el += 0.72 * ease(0, 1, v)
        az -= 0.85 * v * v
    look = Vector((x + 0.22 - 0.21 * u, y + 0.09 - 0.11 * u, 0.208))
    cam.location = look + dist * Vector((cos(el) * cos(az), cos(el) * sin(az), sin(el)))
    cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 42
    cam.data.sensor_width = 36
    bpy.context.view_layer.update()

    def project(pt):
        uv = world_to_camera_view(scene, cam, Vector(pt))
        return [uv.x * 1920, (1 - uv.y) * 1080, uv.z]

    for i, name in enumerate(legs):
        calf = bpy.data.objects[name + "_calf"]
        err = (calf.matrix_world @ Vector((0, 0.213, 0)) - feet[i][0]).length
        assert err < 0.0001, (i, err)
    return {
        "camera": list(cam.location),
        "look": list(look),
        "body": project(root.location),
        "cone": project((0, 0, 0.365)),
        "feet": [(project(f), c, list(f)) for f, c in feet],
        "ground": project((x + 0.35, y - 0.45, 0)),
        "x": x,
        "y": y,
    }


indices = [0, 70, 108, 146, 195, 227] if test else range(234)
if bridges:
    indices = list(range(-60, 0)) + list(range(234, 304))
    if test:
        indices = [-60, -47, -33, -1, 234, 261, 281, 303]
for i in indices:
    info = pose(i / 30)
    stem = out / (("preview" if test else "shot") + f"{i:03d}")
    stem.with_suffix(".json").write_text(json.dumps(info))
    scene.render.filepath = str(stem.with_suffix(".png"))
    bpy.ops.render.render(write_still=True)
    print("FRAME", i, flush=True)
