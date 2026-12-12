"""In-memory checks for the same world-space surface test used by study.py."""
from pathlib import Path
import runpy

import bpy

audit = runpy.run_path(str(Path(__file__).resolve().parents[1]/'blender/contact.py'))['audit']


def cube(x, size=1, z=0):
    bpy.ops.mesh.primitive_cube_add(size=size, location=(x, 0, z))
    return bpy.context.object


def joined(count):
    objects = [cube(i * 2) for i in range(count)]
    for obj in objects:
        obj.select_set(True)
    bpy.ops.object.join()
    return bpy.context.object


base = cube(0)
# The outer piece intersects only the inner piece, which bridges it to the base.
inner, outer = cube(.57, .15), cube(.695, .15, .02)
bpy.context.view_layer.update()
for chain in [[inner, outer], [outer, inner]]:
    report = audit(base, chain)
    assert report['before'] == report['after'] == 1
    assert report['detached_details'] == []
for x in [.5785, .5751]:
    inner.location.x = x
    bpy.context.view_layer.update()
    report = audit(base, [inner, outer])
    assert report['detached_details'] == [0, 1]
    assert report['after'] == 2

# Bounding boxes overlap here, while the actual corner of the rotated square misses.
corner = cube(.58, .2, .58)
corner.rotation_euler.y = .785398
bpy.context.view_layer.update()
assert audit(base, [corner])['detached_details'] == [0]
source = joined(2)
bridge = cube(1, 1.05)
bpy.context.view_layer.update()
report = audit(source, [bridge])
assert (report['before'], report['after']) == (2, 1)
assert report['components'] == [dict(islands=[0, 1], details=[0])]
many = joined(65)
report = audit(many, [bridge])
assert report['source_grouped'] and report['after'] is None
assert report['detached_details'] == []
print('PASS contact chains, gaps, corner clearance, joined islands and analysis limit')
