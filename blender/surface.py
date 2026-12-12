"""UV and texture baking for opaque meshes in a throwaway Blender export scene."""
import math
from pathlib import Path
import struct
import zlib

import bpy
import bmesh
import numpy as np


def unwrap(obj, angle=65):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    while obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    obj.data.uv_layers.new(name='Atlas')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=.004, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.array([p.uv[:] for p in obj.data.uv_layers[0].data])
    if not np.isfinite(uv).all() or uv.min() < -.001 or uv.max() > 1.001:
        raise ValueError('atlas bounds')
    tri = uv[np.array([t.loops[:] for t in obj.data.loop_triangles])]
    a, b = tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]
    areas = np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])*.5
    if np.min(areas) < 1e-12:
        if angle>25:
            return unwrap(obj,angle-20)
        raise ValueError('collapsed UV triangle')
    return round(float(areas.sum()), 5)


def ao_pass(obj, size):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 8
    scene.cycles.device = 'CPU'
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.target = 'IMAGE_TEXTURES'
    target = bpy.data.images.new('Occlusion', width=size, height=size, float_buffer=True)
    target.colorspace_settings.name = 'Non-Color'
    for m in obj.data.materials:
        tree = m.node_tree
        tmp = tree.nodes.new('ShaderNodeTexImage')
        tmp.image = target
        tree.nodes.active = tmp
    result = bpy.ops.object.bake(type='AO', margin=3, use_clear=True)
    if 'FINISHED' not in result:
        raise ValueError('bake failed')
    buf = np.empty(size*size*4, dtype='f')
    target.pixels.foreach_get(buf)
    for m in obj.data.materials:
        m.node_tree.nodes.remove(m.node_tree.nodes.active)
    bpy.data.images.remove(target)
    return np.clip(buf.reshape(size,size,4)[:,:,0],0,1)


def png(name, data, data_map=False):
    # Store channel bytes directly so the colour map gets exactly one sRGB transform.
    def chunk(tag, b):
        return struct.pack('>I',len(b))+tag+b+struct.pack('>I', zlib.crc32(tag+b))
    size = data.shape[0]
    buf = np.rint(np.clip(data,0,1)*255).astype('uint8')
    path = Path.cwd()/name
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(b''.join(b'\0'+r.tobytes() for r in buf[::-1])))
                     +chunk(b'IEND',b''))
    im = bpy.data.images.load(str(path),check_existing=False)
    if data_map:
        im.colorspace_settings.name = 'Non-Color'
    im.pack()
    im.filepath = '//'+name
    return im


def ridges(mesh):
    """Only real convex edges can lose their finish. Ignore UV seams and diagonals."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    result = {tuple(sorted(v.index for v in edge.verts)) for edge in bm.edges
              if edge.is_manifold and edge.is_convex and edge.calc_face_angle() > .47}
    bm.free()
    return result


def field(obj, size, wear):
    # Interpolate model coordinates per occupied texel. Patterns continue across UV seams.
    mesh = obj.data
    xyz = np.asarray([v.co[:] for v in mesh.vertices])
    uv = np.asarray([p.uv[:] for p in mesh.uv_layers[0].data])*size-.5
    points = np.zeros((size,size,3), dtype='f')
    slots = np.full((size,size), -1, dtype='int16')
    light = np.zeros((size,size), dtype='f')
    edge_mask = np.zeros_like(light)
    edges = ridges(mesh) if wear else set()
    for t in mesh.loop_triangles:
        tri = uv[list(t.loops)]
        p = xyz[list(t.vertices)]
        x0,y0 = np.maximum(0,np.ceil(tri.min(0)).astype(int))
        x1,y1 = np.minimum(size-1,np.floor(tri.max(0)).astype(int))
        if x1<x0 or y1<y0:
            continue
        yy,xx = np.mgrid[y0:y1+1,x0:x1+1]
        a,b,c = tri
        ab,ac = b-a,c-a
        dx,dy = xx-a[0],yy-a[1]
        den = ab[0]*ac[1]-ac[0]*ab[1]
        u,v = (dx*ac[1]-dy*ac[0])/den,(dy*ab[0]-dx*ab[1])/den
        inside = (u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)
        i,j = yy[inside],xx[inside]
        points[i,j] = p[0]+u[inside,None]*(p[1]-p[0])+v[inside,None]*(p[2]-p[0])
        slots[i,j] = t.material_index
        light[i,j] = max(t.normal.z,0)*.09+(1-max(abs(n) for n in t.normal))*.24
        if edges:
            # Convert barycentric distance into metres relative to each physical edge.
            vertices = list(t.vertices)
            twice_area = np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))
            for k, weight in enumerate((1-u-v,u,v)):
                if tuple(sorted((vertices[k-2],vertices[k-1]))) not in edges:
                    continue
                altitude = twice_area/max(1e-8,np.linalg.norm(p[k-2]-p[k-1]))
                strength = np.maximum(0,1-weight[inside]*altitude/.016)
                edge_mask[i,j] = np.maximum(edge_mask[i,j],strength)
    return points,slots,light,edge_mask


def paint(obj, looks, size=512, wear=0):
    fill = unwrap(obj)
    ao = ao_pass(obj,size)
    points,slots,light,edge_mask = field(obj,size,wear)
    valid = slots>=0
    if not valid.any() or not np.isfinite(ao).all() or ao[valid].mean()<.05:
        raise ValueError('invalid AO bake')
    base = np.zeros_like(points)
    orm = np.zeros_like(points)
    textured = []
    rng = np.random.default_rng(42)
    for i,mat in enumerate(obj.data.materials):
        shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs
        portion = slots==i
        if not portion.any():
            raise ValueError('empty material in atlas')
        x,y,z = points[portion].T
        dust = rng.normal(0,1,len(x))
        wave = np.sin(28*x+np.sin(16*y)+11*z)*np.cos(21*z-17*y)
        fine = np.sin(250*z+9*np.sin(7*x+5*y)+np.sin(49*x))*np.sin(17*x+12*y)
        style = looks.get(mat.name)
        if style=='timber':
            bend = z+.018*np.sin(9*x+3*y)+.01*np.cos(17*y)+.003*np.sin(42*x+11*y)
            grain = np.sin(320*bend+1.5*np.sin(68*bend))
            value = .93+.12*np.sin(89*bend)+.12*grain-.15*(grain>.87)+.04*dust+.075*wave
        elif style=='stone':
            value = .93+.13*wave+.08*dust+.025*fine-.22*(dust>1.8)
        elif style=='brass':
            value = 1+.08*wave+.05*dust+.08*fine-.24*(wave<-.74)
        elif style=='lacquer':
            value = .95+.065*wave+.04*fine+.015*dust
        elif style=='cloth':
            value = .94+.055*np.sin(x*460)+.045*np.sin(z*493)+.025*dust
        else:
            value = np.ones_like(x)
        colour = np.array(shader['Base Color'].default_value[:3])
        factor = (value+light[portion])*(.55+.45*ao[portion])
        linear = np.clip(colour[None,:]*factor[:,None],0,1)
        base[portion] = np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)
        rough = shader['Roughness'].default_value
        metal = shader['Metallic'].default_value
        finish = rough+.12*(1-value)+.02*dust
        if wear and style and mat.name!='Jewel':
            # Broken highlights at outer edges, grime low on the piece and in recesses.
            chips = np.clip(.68+.5*wave+.25*fine+.23*dust,0,1)
            polish = edge_mask[portion]*chips*wear
            grit = wear*np.exp(-np.maximum(z,0)/.32)*(1-ao[portion])*(1+.35*wave)
            substrate = (.88,.65,.36) if style in ('timber','brass') else (.68,.65,.58)
            bias = (.42 if style=='timber' else .17)*polish[:,None]
            base[portion] = (base[portion]*(1-bias)+np.array(substrate)*bias)*(1-.18*grit[:,None])
            finish += .14*grit-.1*polish
        orm[portion] = np.stack((ao[portion],np.clip(finish,.06,.98),np.full_like(x,metal)),axis=1)
        if style:
            textured.append(mat.name)
    # Pad the atlas by a few pixels for bilinear sampling.
    filled = valid.copy()
    for _ in range(5):
        old = filled.copy()
        for dy,dx in ((1,0),(0,1),(-1,0),(0,-1)):
            dst = np.roll(old,(dy,dx),(0,1)) & ~filled
            if dy: dst[0 if dy>0 else -1,:]=False
            if dx: dst[:,0 if dx>0 else -1]=False
            i,j = np.where(dst)
            base[i,j],orm[i,j] = base[i-dy,j-dx],orm[i-dy,j-dx]
            filled[dst] = True
    albedo = png('albedo.png',base)
    packed = png('orm.png',orm,True)
    for mat in obj.data.materials:
        if mat.name not in textured:
            continue
        tree = mat.node_tree
        inputs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED').inputs
        def image_node(im, y):
            node = tree.nodes.new('ShaderNodeTexImage')
            node.image = im
            node.location=(-850,y)
            return node.outputs[0]
        tree.links.new(image_node(albedo,350),inputs['Base Color'])
        split = tree.nodes.new('ShaderNodeSeparateColor')
        split.location=(-490,0)
        tree.links.new(image_node(packed,0),split.inputs[0])
        tree.links.new(split.outputs[1],inputs['Roughness'])
        tree.links.new(split.outputs[2],inputs['Metallic'])
    return dict(size=size, wear=wear, edge_pixels=int((edge_mask>0).sum()), materials=textured, uv_area=fill, covered_pixels=int(valid.sum()),
                ao_mean=round(float(ao[valid].mean()),4), ao_std=round(float(ao[valid].std()),4))
