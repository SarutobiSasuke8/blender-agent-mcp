"""Closed cross-sections swept along local X. Each station has the same vertex order."""
import math
import bmesh

PROFILES = {
    # YZ pairs. The roof has a ridge, pitched faces, a folded lip and a level underside.
    'roof': [(-.93, -1), (.93, -1), (1, -.76), (1, -.40),
             (.09, 1), (-.09, 1), (-1, -.40), (-1, -.76)],
    'beam': [(-1, -1), (1, -1), (1, 1), (-1, 1)],
    'cord': [(math.cos(i*math.tau/6), math.sin(i*math.tau/6)) for i in range(6)]
}


def sweep(detail):
    width, depth, height = detail['size']
    section = PROFILES[detail['shape']]
    if detail['shape']=='roof':
        ridge = detail.get('ridge', .09)
        section = [(math.copysign(ridge, y) if z==1 else y, z) for y,z in section]
    steps = detail.get('segments', 12)
    rise = detail.get('rise', 0)
    taper = detail.get('taper', 1)
    n = len(section)
    points, faces = [], []
    for i in range(steps+1):
        u = 2*i/steps-1
        # A shallower middle and steeper ends suit architectural eaves.
        offset = rise*u*u if detail['shape']=='cord' else rise*(.4*u*u+.6*u**4)
        scale = 1 + (taper-1)*u*u
        for y, z in section:
            points.append((u*width/2, y*depth*scale/2, z*height*scale/2 + offset))
        if i:
            a = (i-1)*n
            for j in range(n):
                b = a+(j+1)%n
                faces.append((a+j, b, b+n, a+j+n))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(steps*n, (steps+1)*n)))
    return points, faces


def finish(bm, detail):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bevel = detail.get('bevel', 0)
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1,
                        affect='EDGES', clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if detail['shape'] in PROFILES:
        # Smooth between stations, keep profile corners and end caps crisp.
        half = detail['size'][0]/2
        for face in bm.faces:
            face.smooth = True
        for edge in bm.edges:
            x, other = (v.co.x for v in edge.verts)
            edge.smooth = abs(x-other)<1e-7 and abs(x)<half-1e-7
    if not all(e.is_manifold for e in bm.edges) or any(f.calc_area()<1e-10 for f in bm.faces):
        raise ValueError('invalid detail geometry')


def weight_chamfer(mesh):
    """Bias chamfer shading towards the larger adjacent faces without changing topology."""
    from mathutils import Vector
    mesh.update()
    weights = [Vector((0, 0, 0)) for _ in mesh.vertices]
    for poly in mesh.polygons:
        poly.use_smooth = True
        for index in poly.vertices:
            weights[index] += poly.normal * poly.area
    for edge in mesh.edges:
        edge.use_edge_sharp = False
    if any(v.length == 0 for v in weights):
        raise ValueError('missing bevel normal')
    mesh.normals_split_custom_set_from_vertices([v.normalized() for v in weights])
    mesh.update()
