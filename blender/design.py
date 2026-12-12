"""Material and geometry construction shared by the four original designs."""
import math
import runpy
from pathlib import Path
import bpy
import bmesh

OUT = Path.cwd()


def module(file):
    return runpy.run_path(str(Path(__file__).with_name(file)))


def build(spec, make, linear, profiles):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ref, side, reference_luma = None, None, None
    palette = []
    if spec.get('reference'):
        matcher = module('match.py')
        ref, palette, reference_luma = matcher['reference'](OUT/'reference.png')
        if spec.get('side_reference'):
            side = matcher['reference'](OUT/'side.png')[0]
    materials = {}
    for entry in spec['finishes']:
        if entry['material']=='Boards' and spec.get('sample_colour') and palette:
            entry['color'] = palette[0]
        m = bpy.data.materials.new(entry['material'])
        m.use_nodes = True
        p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs
        p['Base Color'].default_value = (*linear(entry['color']),1)
        p['Roughness'].default_value = entry['roughness']
        p['Metallic'].default_value = entry['metallic']
        m.diffuse_color = p['Base Color'].default_value
        materials[m.name] = m
    parts = []
    def add(name, mat, at, size, shape='box', bevel=0, turn=0, segments=8):
        if bevel > min(size)*.4:
            raise ValueError('bevel too large for '+name)
        d = dict(shape=shape,material=mat,center=at,size=size,bevel=bevel,turn=turn,segments=segments)
        o = make(len(parts),d,materials)
        o.name=name
        parts.append(o)
        return o

    def solid(name, material, points, count):
        # Join corresponding vertices on successive rings. Cap the two ends.
        faces = []
        for offset in range(0,len(points)-count,count):
            for i in range(count):
                a, b = offset+i, offset+(i+1)%count
                faces.append((a,b,b+count,a+count))
        faces += [tuple(reversed(range(count))),tuple(range(len(points)-count,len(points)))]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points,[],faces)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        profiles['finish'](bm, {'shape':'solid'})
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(materials[material])
        obj = bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        parts.append(obj)

    def lathe(name, mat, x, y, z, profile, n=8):
        ring = [(math.cos(j*math.tau/n),math.sin(j*math.tau/n)) for j in range(n)]
        solid(name,mat,[(x+r*dx,y+r*dy,z+h) for h,r in profile for dx,dy in ring],n)

    family = spec['generator']
    if family=='voyager':
        module('chest.py')['voyager'](add,parts,materials,profiles)
    else:
        market = module('market.py')
        maker = {'stall':'market_stall','cart':'handcart','beacon':'sun_lamp'}[family]
        market[maker](add,solid,lathe)

    bpy.context.view_layer.update()
    result = dict(family=family,palette=palette,parts=len(parts),reference_luma=reference_luma)
    if ref is not None:
        result.update(matcher['fit'](parts,ref,side,spec['rounds']))
    # Apply whole-model dimensions in world axes, including any angled components.
    depth = result.get('chosen_depth_multiplier',1.)
    height = result.get('chosen_height_multiplier',1.)
    for part in parts:
        rotation = part.rotation_euler.to_matrix()
        part.rotation_euler = (0,0,0)
        part.location.y *= depth
        part.location.z *= height
        part.location *= spec['scale']
        for v in part.data.vertices:
            p = rotation @ v.co
            p.y *= depth
            p.z *= height
            v.co = p * spec['scale']
        part.data.update()
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'parts.blend'),copy=True)
    bpy.ops.object.join()
    obj = bpy.context.object
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    obj.name=spec['object']
    runpy.run_path(str(Path(__file__).with_name('surface.py')))['unwrap'](obj)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'source.blend'),copy=True)
    return result
