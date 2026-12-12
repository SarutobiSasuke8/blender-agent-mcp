"""Inject unintended edits immediately before Blender saves a disposable copy."""
import json
from pathlib import Path
import runpy
import shutil
import sys
import bpy
from bpy.app.handlers import persistent

root = Path(__file__).resolve().parents[1]
spec = dict(part="PROP_Flask_A_Vessel", finish="jade", flare_pct=0)
sys.argv = ["blender", "--", json.dumps(spec)]
shutil.copyfile(root / "fixtures/flask.blend", "source.blend")

@persistent
def change_stopper(*_):
    material = bpy.data.objects["PROP_Flask_A_Stopper"].active_material
    inputs = material.node_tree.nodes["Principled BSDF"].inputs
    inputs[field].default_value = replacement
    injected.append(field)

bpy.app.handlers.save_pre.append(change_stopper)
try:
    for field, replacement in [
        ("Roughness", 0.9),
        ("Metallic", 0.8),
        ("Emission Strength", 0.71),
        ("Base Color", (0.014, 0.365, 0.255, 1.0)),
    ]:
        injected = []
        try:
            runpy.run_path(str(root / "blender/revise.py"))
        except RuntimeError as err:
            if "Change outside approved part" not in str(err):
                raise
            assert injected == [field], injected
            assert not Path("model.glb").exists()
            print("PASS rejected protected change before export:", field)
        else:
            raise AssertionError("Undetected material change: " + field)
finally:
    bpy.app.handlers.save_pre.remove(change_stopper)
