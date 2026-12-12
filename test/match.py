"""Regression tests for orthographic matching. Run under Blender --factory-startup."""
import runpy
from pathlib import Path
import bpy
import numpy as np

matcher = runpy.run_path(str(Path(__file__).parents[1]/'blender'/'match.py'))
fit = matcher['fit']
cube = bpy.data.objects['Cube']
before = [v.co[:] for v in cube.data.vertices]
front = np.ones((120,100),bool)
side = np.ones((120,80),bool)
for rounds in (0,1,2):
    r = fit([cube], front, side, rounds)
    assert r['chosen_height_multiplier']==(1 if rounds==0 else 1.2), r
    assert r['chosen_depth_multiplier']==(1 if rounds==0 else .8)
    if rounds:
        assert r['best_iou']==r['best_side_iou']==1
    assert len(r['candidates'])<=30
assert before==[v.co[:] for v in cube.data.vertices]
assert fit([cube],front,None,2)['chosen_depth_multiplier']==1
for shape in ((30,140),(140,30),(64,64)):
    r = fit([cube], np.ones(shape,bool), side, 2)
    assert r['best_side_iou']>=r['candidates'][0]['side_iou']
    assert r['best_iou']>=r['candidates'][0]['silhouette_iou']
    for candidate in r['candidates']:
        assert all(.72<=candidate[key]<=1.36 for key in ('height_multiplier','depth_multiplier'))
print('PASS orthographic front, right side, bounds, no regression and zero-round baseline')
