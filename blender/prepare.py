"""Material variants on a verified GLB. Keep every original vertex buffer intact."""

import copy
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct
import bpy
import numpy as np
from mathutils import Vector

root = Path.cwd()
request = json.loads((root / "request.json").read_text())
size = request["resolution"]
png = runpy.run_path(str(Path(__file__).with_name("surface.py")))["png"]
match = runpy.run_path(str(Path(__file__).with_name("match.py")))
# Linear-light palettes. The maps repeat at the boundaries of UV tiles.
finishes = {
    "burnished_steel": ((0.245, 0.284, 0.329), (0.045, 0.054, 0.072), 0.85, 0.32),
    "blued_steel": ((0.078, 0.117, 0.157), (0.018, 0.021, 0.036), 0.79, 0.325),
    "antique_brass": ((0.64, 0.335, 0.090), (0.047, 0.088, 0.068), 0.82, 0.31),
    "walnut": ((0.218, 0.066, 0.021), (0.038, 0.011, 0.006), 0.04, 0.47),
    "oxblood_leather": ((0.179, 0.031, 0.018), (0.049, 0.007, 0.005), 0.025, 0.56),
}


def noise(rng, freq):
    # Periodic interpolated noise. Independent fields for grain, tarnish and pits.
    lattice = rng.standard_normal((freq, freq)).astype("f")
    u = np.arange(size, dtype="f") * (freq / size)
    k = u.astype(int)
    s = u - k
    s = (s * s * (3 - 2 * s)).astype("f")
    a = lattice[:, k] * (1 - s) + lattice[:, (k + 1) % freq] * s
    return a[k, :] * (1 - s[:, None]) + a[(k + 1) % freq, :] * s[:, None]


def texture(profile, wear, seed):
    rng = np.random.default_rng(seed)
    y, x = (np.arange(size, dtype="f") * math.tau / size)[None, :], None
    x = y.T
    macro = noise(rng, 5) * 0.51 + noise(rng, 13) * 0.29 + noise(rng, 37) * 0.2
    grain = noise(rng, 111) * 0.56 + noise(rng, 208) * 0.34 + noise(rng, size) * 0.1
    high = np.clip((macro + 0.45 * grain - 0.42) * 1.8, 0, 1)
    pits = np.clip((grain - 1.08) * 1.6, 0, 1)
    lines = np.zeros((size, size), dtype="f")
    for a, b in [(11, 54), (1, 82), (43, -8)]:
        streak = np.clip((np.cos(a * x + b * y + 0.4 * macro) - 0.969) * 32, 0, 1)
        lines += streak * np.clip(noise(rng, 9) - 0.65, 0, 1) ** 2
    base, dark, metal, rough = finishes[profile]
    if profile == "walnut":
        wave = y + macro * 0.09 + 0.06 * np.sin(3 * x + 2 * y) + 0.011 * grain
        ring = (np.sin(16 * wave) + 0.38 * np.sin(47 * wave)) * 0.5
        fiber = (np.sin(wave * 182) + np.sin(wave * 133)) * 0.5
        value = 0.52 + 0.19 * macro + 0.39 * ring + 0.15 * fiber + 0.055 * grain
        relief = 0.16 * ring + 0.035 * fiber + 0.019 * grain
        rough_map = rough + 0.11 * ring + 0.04 * grain
    elif profile == "oxblood_leather":
        pebble = np.tanh(1.7 * grain)
        value = 0.67 + 0.19 * macro + 0.14 * pebble
        relief = 0.12 * pebble + 0.03 * grain
        rough_map = rough - 0.105 * pebble + 0.04 * macro
    else:
        brush = (np.sin(x * 163 + np.sin(4 * y)) + 0.45 * np.cos(201 * x - 3 * y)) * 0.65
        value = 0.88 + 0.021 * brush + 0.069 * macro + 0.013 * grain
        relief = 0.009 * brush + 0.014 * grain
        rough_map = rough + 0.026 * brush + 0.046 * macro + 0.016 * grain
    patina = wear * (0.55 * high + 0.32 * pits)
    value = np.clip(value - patina + 0.29 * wear * lines, 0.03, 1.4)
    color = np.array(dark, dtype="f") + value[:, :, None] * (np.array(base, dtype="f") - np.array(dark, dtype="f"))
    rough_map = np.clip(rough_map + 0.32 * patina - 0.14 * wear * lines, 0.16, 0.91)
    relief -= wear * (0.083 * lines + 0.07 * pits)
    du = (np.roll(relief, 1, 1) - np.roll(relief, -1, 1)) * 0.5
    dv = (np.roll(relief, 1, 0) - np.roll(relief, -1, 0)) * 0.5
    orm = np.stack([np.ones_like(rough_map), rough_map, metal * (1 - 0.64 * patina)], 2)
    return color, orm, np.stack([du, dv, np.ones_like(du)], 2)


def old_map(slot, live, doc, bin_data, default):
    if slot is None:
        return np.array(default, dtype="f")
    if slot.get("texCoord", 0) != 0 or "extensions" in slot:
        raise ValueError("unsupported UV transform")
    image = doc["images"][doc["textures"][slot["index"]]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    offset = view.get("byteOffset", 0)
    live.write_bytes(bin_data[offset : offset + view["byteLength"]])
    im = bpy.data.images.load(str(live), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    pixels = np.empty(w * h * 4, dtype="f")
    im.pixels.foreach_get(pixels)
    bpy.data.images.remove(im)

    def idx(n):
        return ((np.arange(size) + 0.5) * n / size).astype(int)

    return pixels.reshape(h, w, 4)[idx(h)[:, None], idx(w), :3]


def pad(data, value):
    return data + value * ((-len(data)) % 4)


def apply_materials(raw):
    magic, version, length, count, kind = struct.unpack_from("<4sIIII", raw)
    assert magic == b"glTF" and version == 2 and length == len(raw) and kind == 0x4E4F534A
    doc = json.loads(raw[20 : 20 + count])
    assert len(doc["buffers"]) == 1 and not any("uri" in r for r in doc["buffers"] + doc.get("images", []))
    data = bytearray(raw[28 + count :])
    assert len(data) - doc["buffers"][0]["byteLength"] in range(4)
    original = copy.deepcopy(doc)
    names = [m["name"] for m in doc["materials"]]
    assert len(names) == len(set(names))

    def add(name, pixels):
        im = png(name + ".png", pixels, True)
        bpy.data.images.remove(im)
        blob = (root / (name + ".png")).read_bytes()
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(blob)))
        data.extend(pad(blob, b"\0"))
        doc.setdefault("images", []).append(
            dict(bufferView=len(doc["bufferViews"]) - 1, name=name, mimeType="image/png")
        )
        doc.setdefault("textures", []).append(dict(source=len(doc["images"]) - 1))
        return dict(index=len(doc["textures"]) - 1)

    for k, item in enumerate(request["layers"]):
        m = doc["materials"][names.index(item["material"])]
        p = m.setdefault("pbrMetallicRoughness", {})
        alpha = item["strength"]
        color, orm, normal = texture(item["finish"], item["wear"], 271 + k)
        temp = root / "prior.png"
        c = old_map(p.get("baseColorTexture"), temp, original, data, [1] * 3)
        c = np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        c = c * np.array(p.get("baseColorFactor", [1] * 4)[:3])
        o = old_map(p.get("metallicRoughnessTexture"), temp, original, data, [1] * 3)
        o = o * np.array([1, p.get("roughnessFactor", 1), p.get("metallicFactor", 1)])
        n = old_map(m.get("normalTexture"), temp, original, data, [0.5, 0.5, 1]) * 2 - 1
        color = np.clip(c * (1 - alpha) + color * alpha, 0, 1)
        color = np.where(color < 0.0031308, 12.92 * color, 1.055 * color ** (1 / 2.4) - 0.055)
        normal = n * (1 - alpha) + normal * alpha
        normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 0.0001)
        name = "finish_" + str(k)
        p["baseColorTexture"] = add(name + "_color", color)
        p["baseColorFactor"] = [1, 1, 1, p.get("baseColorFactor", [1] * 4)[3]]
        p["metallicRoughnessTexture"] = add(name + "_orm", o * (1 - alpha) + orm * alpha)
        p["metallicFactor"] = p["roughnessFactor"] = 1
        m["normalTexture"] = add(name + "_normal", normal * 0.5 + 0.5)
    doc["buffers"][0]["byteLength"] = len(data)
    meta = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    result = (
        struct.pack("<4sIIII", b"glTF", 2, 28 + len(meta) + len(data), len(meta), kind)
        + meta
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    assert result[28 + len(meta) : 28 + len(meta) + len(raw) - 28 - count] == raw[28 + count :]
    return result if request["layers"] else raw


raw = (root / "input.glb").read_bytes()
assert hashlib.sha256(raw).hexdigest() == request["source"]
result = apply_materials(raw)
if len(result) > 32 * 1024 * 1024:
    raise ValueError("export too large")
(root / "model.glb").write_bytes(result)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root / "model.glb"), merge_vertices=False)
scene = bpy.context.scene
objects = [o for o in scene.objects if o.type == "MESH"]
assert len(objects) == 1
obj = objects[0]
triangles = len(obj.data.loop_triangles)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root / "model.blend"), copy=True)
pts = np.array([(obj.matrix_world @ v.co)[:] for v in obj.data.vertices])
low = pts.min(axis=0)
high = pts.max(axis=0)
center = (low + high) * 0.5
extent = high - low
width, depth, height = extent
span = max(width + 0.36 * depth, height + 0.22 * depth, depth) * 1.16
report = dict(
    triangles=triangles,
    blender=bpy.app.version_string,
    objects=1,
    camera=dict(center=[center[0], center[2], -center[1]], span=span),
    references={},
)
if "camera" in request:
    report["camera"] = request["camera"]
if request.get("reference"):
    faces = np.array([t.vertices[:] for t in obj.data.loop_triangles])
    for axis, view in enumerate(("reference", "side_reference")):
        if not request.get(view):
            continue
        target = match["reference"](str(root / (view + ".png")))[0]
        mask, aspect = match["projection"](pts, faces, axis)
        score = match["measure"](mask, aspect, target)[0](1.0)

        def bands(a, ratio):
            return [
                round(float(section.sum(1).mean() / a.shape[1] / ratio), 4)
                for section in np.array_split(a, 8, axis=0)
            ]

        actual = bands(mask, aspect)
        expected = bands(target, target.shape[0] / target.shape[1])
        diff = [round((a - b) * 100, 2) for a, b in zip(actual, expected)]
        report["references"][view] = dict(
            id=request[view],
            iou=score,
            width_delta_pct_height=diff,
            worst_band_from_base=int(np.argmax(np.abs(diff))) + 1,
        )
(root / "mesh.json").write_text(json.dumps(report, indent=2))

scale = span / 2.14
# Museum softboxes. The saved model contains no lights or backdrop.
world = bpy.data.worlds.new("Gallery")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.105, 0.132, 0.168, 1)
scene.world = world
scene.render.engine = "CYCLES"
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.render.use_sequencer = False
scene.render.use_compositing = False
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.49
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"


def aim(o, point):
    o.rotation_euler = (Vector(point) - o.location).to_track_quat("-Z", "Y").to_euler()


for at, w, h, power, col in [
    ((-1.7, -1.7, 2.77), 1.25, 2.75, 220, (1, 0.82, 0.62)),
    ((1.62, -0.82, 1.9), 0.61, 2.7, 154, (0.65, 0.81, 1)),
    ((-0.67, 0.88, 2.2), 0.34, 2.05, 265, (0.65, 0.82, 1)),
    ((1.34, 0.9, 2.94), 1.0, 1.8, 245, (1, 0.69, 0.38)),
    ((0.08, -2.5, 1.36), 1.45, 0.24, 69, (1, 0.97, 0.9)),
]:
    bpy.ops.object.light_add(type="AREA", location=Vector(center) + Vector((at[0], at[1], at[2] - 0.92)) * scale)
    o = bpy.context.object
    o.data.energy = power * scale**2
    o.data.shape = "RECTANGLE"
    o.data.size = w * scale
    o.data.size_y = h * scale
    o.data.color = col
    aim(o, center)
bpy.ops.mesh.primitive_plane_add(size=200 * scale, location=(0, 0, low[2] - 0.002 * scale))
floor = bpy.data.materials.new("Slate")
floor.use_nodes = True
surface = next(n for n in floor.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
surface["Base Color"].default_value = (0.011, 0.020, 0.034, 1)
surface["Roughness"].default_value = 0.84
surface["Specular IOR Level"].default_value = 0.11
bpy.context.object.data.materials.append(floor)
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.type = "ORTHO"
scene.camera = cam

for name, a, z, zoom in [("studio", 15, 0, 1), ("detail", 14, 0.22, 0.50)]:
    cam.data.ortho_scale = span * zoom
    target = Vector(center) + Vector((0, 0, z * height))
    cam.location = (
        target + Vector((math.sin(math.radians(a)) * 5.16, -math.cos(math.radians(a)) * 5.16, 0.75)) * scale
    )
    aim(cam, target)
    scene.render.resolution_x = scene.render.resolution_y = 920
    scene.render.filepath = str(root / (name + ".png"))
    bpy.ops.render.render(write_still=True)
