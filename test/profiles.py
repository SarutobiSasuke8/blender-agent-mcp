"""Mesh checks for profile orientation, taper, curved joins, normals and triangle cost."""
from pathlib import Path
import runpy
import bmesh
import bpy

profiles = runpy.run_path(str(Path(__file__).resolve().parents[1]/'blender/profiles.py'))
for kind, section in profiles['PROFILES'].items():
    n = len(section)
    for count in (8, 12, 16):
        for rise in (-.16, 0, .22):
            d = dict(shape=kind, size=[2, .8, .2], segments=count, rise=rise, taper=.75)
            if kind=='roof':
                d['ridge'] = .45
            vertices, faces = profiles['sweep'](d)
            assert len(vertices) == (count+1)*n
            for i, t in [(0, .75), (count//2, 1), (count, .75)]:
                ring = vertices[i*n:(i+1)*n]
                for (_, y, z), (sy, sz) in zip(ring, section):
                    if kind=='roof' and sz==1:
                        assert abs(abs(y)-.45*.4*t)<1e-6
                    else:
                        assert abs(y-sy*.4*t)<1e-6
                    assert abs(z-sz*.1*t-(0 if i==count//2 else rise))<1e-6
            mesh = bpy.data.meshes.new('Profile')
            mesh.from_pydata(vertices, [], faces)
            bm = bmesh.new()
            bm.from_mesh(mesh)
            profiles['finish'](bm, d)
            assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
            assert sum(e.smooth for e in bm.edges) == (count-1)*n
            assert bm.calc_volume(signed=True)>0
            bm.to_mesh(mesh)
            bm.free()
            assert len(mesh.loop_triangles) == 2*(count+1)*n-4
            bpy.data.meshes.remove(mesh)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1)
profiles['finish'](bm, {'shape':'box', 'bevel':.1})
assert len(bm.faces)==26 and all(e.is_manifold for e in bm.edges)
assert 0 < bm.calc_volume(signed=True) < 1
box = bpy.data.meshes.new('Chamfer')
bm.to_mesh(box)
bm.free()
profiles['weight_chamfer'](box)
assert box.has_custom_normals and all(p.use_smooth for p in box.polygons)
assert all(abs(n.vector.length-1)<1e-4 for n in box.corner_normals)
assert all(n.vector.dot(box.vertices[loop.vertex_index].co)>0
           for n,loop in zip(box.corner_normals,box.loops))
print('PASS 27 sweep cases and chamfered box')
