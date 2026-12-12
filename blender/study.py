"""Bounded revisions for a trusted single-mesh prop. No caller-supplied code or paths."""
import hashlib
import json
import math
import runpy
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

audit = runpy.run_path(str(Path(__file__).with_name('contact.py')))['audit']
profiles = runpy.run_path(str(Path(__file__).with_name('profiles.py')))
OUT = Path.cwd()
REQUEST = json.loads((OUT / 'request.json').read_text(encoding='utf-8'))
TARGET = REQUEST['object']
EDITS = {x['material']: x for x in REQUEST['finishes']}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def open_copy(file):
    bpy.ops.wm.open_mainfile(filepath=str(OUT / file), load_ui=False, use_scripts=False)
    return bpy.context.scene.objects[TARGET]


def rounded(values):
    return [round(x, 6) for x in values]


def inputs(mat):
    nodes = mat.node_tree.nodes
    require(len(nodes) == 2, 'direct shader required')
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    require(not any(p.is_linked for p in shader.inputs), 'linked shader')
    require(any(link.to_node.type == 'OUTPUT_MATERIAL' for link in shader.outputs[0].links), 'output required')
    return shader.inputs


def state(mat):
    values = {}
    for socket in inputs(mat):
        if not hasattr(socket, 'default_value'):
            continue
        v = socket.default_value
        values[socket.identifier] = v if isinstance(v, (int, str, bool)) else (
            round(v, 6) if isinstance(v, float) else rounded(v))
    return values


def appearance(mat):
    p = inputs(mat)
    return dict(name=mat.name,
                emission=rounded(x*p['Emission Strength'].default_value for x in p['Emission Color'].default_value[:3]),
                rgb=rounded(p['Base Color'].default_value[:3]),
                metallic=p['Metallic'].default_value, roughness=p['Roughness'].default_value)


def regions(obj):
    """Report disconnected islands so a caller can locate repeated parts in a joined mesh."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rows, seen = [], set()
    for v in bm.verts:
        if v in seen:
            continue
        pending, points, names = [v], [], set()
        while pending:
            vertex = pending.pop()
            if vertex in seen:
                continue
            seen.add(vertex)
            points.append(vertex.co)
            names.update(obj.data.materials[f.material_index].name for f in vertex.link_faces)
            pending.extend(e.other_vert(vertex) for e in vertex.link_edges)
        box = [rounded(fn(p[i] for p in points) for i in range(3)) for fn in (min, max)]
        rows.append(dict(materials=sorted(names), bounds=box, vertices=len(points)))
    bm.free()
    rows.sort(key=lambda row: -row['vertices'])
    return dict(count=len(rows), largest=rows[:64])


def fingerprint(o):
    d = o.data
    payload = [list(map(rounded, o.matrix_world)), [rounded(v.co) for v in d.vertices],
               [(list(p.vertices), p.material_index, p.use_smooth) for p in d.polygons],
               [[rounded(v.uv) for v in layer.data] for layer in d.uv_layers],
               [rounded(n.vector) for n in d.corner_normals], [m.name for m in d.materials]]
    return hashlib.sha256(json.dumps(payload, separators=(',', ':')).encode()).hexdigest()


def bounds(o):
    vertices = [o.matrix_world @ Vector(v) for v in o.bound_box]
    return [Vector([f(v[i] for v in vertices) for i in range(3)]) for f in (min, max)]


def linear(hex_value):
    def channel(byte):
        x = int(byte, 16) / 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    return tuple(channel(hex_value[i:i+2]) for i in (1, 3, 5))


def make_detail(index, detail, materials):
    # Build closed front-facing profiles or vertical cylinders with a UV layer.
    shape = detail['shape']
    if shape in profiles['PROFILES']:
        verts, faces = profiles['sweep'](detail)
    else:
        x, y, z = [v / 2 for v in detail['size']]
        vertical = shape in ('band', 'pin')
        n = {'box': 4, 'diamond': 4, 'star': 8}.get(shape, detail.get('segments', 16))
        outline = []
        for i in range(n):
            angle = math.tau * i / n
            r = .34 if shape == 'star' and i % 2 else 1
            outline.append((r * math.cos(angle), r * math.sin(angle)))
        if shape == 'box':
            outline = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        hollow = shape == 'ring'
        levels = [(1, -1), (1, 1), (.78, 1), (.78, -1)] if hollow else [(1, -1), (1, 1)]
        verts, faces = [], []
        for radius, plane in levels:
            for a, b in outline:
                verts.append((x*a*radius, y*b*radius, z*plane) if vertical else (x*a*radius, y*plane, z*b*radius))
        for j in range(len(levels) if hollow else 1):
            for i in range(n):
                k = (i+1) % n
                l = (j+1) % len(levels)
                faces.append((j*n+i, j*n+k, l*n+k, l*n+i))
        if not hollow:
            faces.extend([tuple(reversed(range(n))), tuple(range(n, 2*n))])
    label = f'Detail_{index:02d}_{shape}'
    data = bpy.data.meshes.new(label)
    data.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    profiles['finish'](bm, detail)
    bm.to_mesh(data)
    bm.free()
    data.materials.append(materials[detail['material']])
    o = bpy.data.objects.new(label, data)
    bpy.context.scene.collection.objects.link(o)
    o.location = detail['center']
    o.rotation_euler.y = math.radians(detail['turn'])
    return o


def frame(scene, center, span):
    # Remove lighting dependencies from the preview without saving the rig to the model.
    world = bpy.data.worlds.new('Studio')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.045, .078, .125, 1)
    scene.world = world
    scene.use_nodes = False
    scene.render.use_sequencer = False
    scene.render.use_border = False
    scene.render.use_compositing = False
    scene.render.film_transparent = False
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    def aim(o, offset):
        o.location = center + Vector(offset)*span
        o.rotation_euler = (center-o.location).to_track_quat('-Z', 'Y').to_euler()
    for pos, energy, col in [((-1,-1.3,1.4),70,(1,.84,.72)),((1,-.8,.4),28,(.64,.8,1)),((-.6,.8,1.1),92,(.84,.93,1))]:
        bpy.ops.object.light_add(type='AREA')
        light = bpy.context.object
        light.data.energy = energy*span**2
        light.data.size = span
        light.data.color = col
        aim(light, pos)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = span
    cam.data.clip_end = max(100, 8*span)
    aim(cam, (.78, -3, .50))
    scene.render.filepath = str(OUT / 'studio.png')
    bpy.ops.render.render(write_still=True)


design = None
if REQUEST.get('generator'):
    design = runpy.run_path(str(Path(__file__).with_name('design.py')))['build'](REQUEST,make_detail,linear,profiles)
obj = open_copy('source.blend')
require(len(bpy.context.scene.objects) == 1 and obj.type == 'MESH', 'one static mesh required')
require(not bpy.data.libraries and not obj.modifiers and not obj.parent and not obj.animation_data
        and not obj.data.shape_keys and not obj.constraints and not obj.hide_render, 'unsupported dependencies')
require(obj.data.uv_layers and len(obj.data.vertices) <= 50000, 'mesh bound or UV')
require(all(abs(obj.matrix_world[i][j] - float(i == j)) < 1e-6 for i in range(4) for j in range(4)), 'apply transforms')
materials = {m.name:m for m in obj.data.materials}
require(len(materials) == len(obj.data.materials) <= 16 and set(REQUEST['slots']) <= set(materials), 'slot contract')
require('Accent' not in bpy.data.materials, 'reserved accent name')
before = fingerprint(obj)
states = {name:state(m) for name,m in materials.items()}
low, high = bounds(obj)
size = max(high-low)
require(.01 < size <= 30, 'unexpected scale')
original = {'bounds':[rounded(low),rounded(high)], 'materials':[appearance(m) for m in materials.values()],
            'triangles':len(obj.data.loop_triangles), 'islands':regions(obj)}
for name, edit in EDITS.items():
    require(name in REQUEST['slots'], 'material outside contract')
    p = inputs(materials[name])
    p['Base Color'].default_value = (*linear(edit['color']), p['Base Color'].default_value[3])
    materials[name].diffuse_color = p['Base Color'].default_value
    if 'glow' in edit:
        p['Emission Color'].default_value = (*linear(edit['glow']['color']), 1)
        p['Emission Strength'].default_value = edit['glow']['strength']
    for key in ('metallic','roughness'):
        if key in edit:
            p[key.title()].default_value = edit[key]
for name in EDITS:
    states[name] = state(materials[name])

if any(d['material'] == 'Accent' for d in REQUEST['details']):
    accent = bpy.data.materials.new('Accent')
    accent.use_nodes = True
    p = inputs(accent)
    p['Base Color'].default_value = (*linear('#F0AB45'), 1)
    p['Metallic'].default_value = .58
    p['Roughness'].default_value = .32
    materials['Accent'] = accent
    states['Accent'] = state(accent)
bpy.ops.object.select_all(action='DESELECT')
extras = [make_detail(i,d,materials) for i,d in enumerate(REQUEST['details'])]
detail_names = [o.name for o in extras]
if extras:
    for o in extras:
        o.select_set(True)
    bpy.context.view_layer.objects.active = extras[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.005)
    bpy.ops.object.mode_set(mode='OBJECT')
weighted = []
for i, (part, detail_spec) in enumerate(zip(extras, REQUEST['details'])):
    if detail_spec.get('bevel'):
        profiles['weight_chamfer'](part.data)
        weighted.append(i)
bpy.context.view_layer.update()
for o in extras:
    a,b = bounds(o)
    require(all(a[i]>=low[i]-.10*size and b[i]<=high[i]+.10*size for i in range(3)), 'detail out of bounds')
bpy.ops.object.select_all(action='DESELECT')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'model.blend'), copy=True)
obj = open_copy('model.blend')
require(fingerprint(obj)==before,'protected geometry changed')
for name, expected in states.items():
    require(state(bpy.data.materials[name]) == expected, 'shader changed on reopen')
scene = bpy.context.scene
objects = list(scene.objects)
require(len(objects)==1+len(REQUEST['details']), 'lost details')
# Preserve spec indices even if Blender reorders objects or renames a generated part.
details = [scene.objects[name] for name in detail_names]
require(all(details[i].data.has_custom_normals for i in weighted), 'lost bevel normals')
contact = audit(obj, details, 128 if design else 64)
report = dict(design=design, weighted_details=weighted, contact=contact, original=original, protected_geometry=before, protected_slots=sorted(set(states)-set(EDITS)-{'Accent'}),
              blender=bpy.app.version_string, open_edges=0, degenerate=0)
def export_and_render():
    if contact['detached_details'] or (REQUEST.get('require_connected') and contact['after'] != 1):
        (OUT/'mesh.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        return
    bpy.ops.object.select_all(action='DESELECT')
    copies=[]
    for o in objects:
        bm=bmesh.new()
        bm.from_mesh(o.data)
        report['open_edges'] += sum(not e.is_manifold for e in bm.edges)
        report['degenerate'] += sum(f.calc_area()<1e-10 for f in bm.faces)
        bm.free()
        require(o.data.uv_layers, 'missing UV layer')
        cp=o.copy()
        cp.data=o.data.copy()
        scene.collection.objects.link(cp)
        cp.select_set(True)
        copies.append(cp)
        if o == obj:
            primary = cp
    bpy.context.view_layer.objects.active=primary
    if len(copies)>1:
        bpy.ops.object.join()
    merged=bpy.context.object
    bpy.context.view_layer.update()
    a,b=bounds(merged)
    report['bounds_mm']=[round(v*1000) for v in (a.x,a.z,-b.y,b.x,b.z,-a.y)]
    report['triangles']=len(merged.data.loop_triangles)
    report['materials']=[appearance(m) for m in merged.data.materials]
    looks = {name:e['texture'] for name,e in EDITS.items() if e.get('texture')}
    if looks:
        for original_obj in objects:
            bpy.data.objects.remove(original_obj, do_unlink=True)
        painter = runpy.run_path(str(Path(__file__).with_name('surface.py')))
        report['bake'] = painter['paint'](merged, looks, REQUEST.get('resolution',512), REQUEST.get('wear',0))
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'textured.blend'), copy=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/'model.glb'),export_format='GLB',use_selection=True,
                              export_yup=True,export_texcoords=True,export_cameras=False,export_lights=False)
    if not looks:
        bpy.data.objects.remove(merged,do_unlink=True)
    center=(low+high)*.5
    span=size*1.35
    report['camera']={'center':[center.x,center.z,-center.y],'span':span}
    (OUT/'mesh.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    frame(scene,center,span)


export_and_render()
