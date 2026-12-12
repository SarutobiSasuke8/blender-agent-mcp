"""Make an independent awning blockout. Run with Blender in an empty scratch directory."""
import bpy
import math
from mathutils import Vector
from pathlib import Path
import hashlib
import json

root = Path.cwd()
bpy.ops.wm.read_factory_settings(use_empty=True)
def block(loc,size,angle=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    ob=bpy.context.object
    ob.scale=size
    ob.rotation_euler.x=angle

# Rough art-direction mockup, intentionally different construction and ratios.
block((0,0,.60),(2.18,.79,1.20))
block((0,0,1.19),(2.34,.88,.13))
for x in (-1.02,1.02):
    for y in (-.33,.33):
        block((x,y,1.515),(.15,.115,3.03))
block((0,0,3.32),(2.77,.165,.135))
for sign in (-1,1):
    block((0,.313*sign,2.989),(2.76,.963,.107),-sign*math.radians(49))
block((0,-.604,2.54),(2.75,.076,.287))
for x in (-1.01,1.01):
    block((x,0,3.35),(.126,.108,.44))
for x in (-.79,-.32,.19,.66):
    block((x,0,1.447),(.27,.29,.409))

scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=2
scene.render.resolution_x=scene.render.resolution_y=480
scene.render.resolution_percentage=100
scene.render.film_transparent=True
world=bpy.data.worlds.new('Sky')
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.46,.54,1)
scene.world=world
bpy.ops.object.camera_add()
cam=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=4.2
scene.camera=cam
refs=[]
for name,loc in [('awning-front',(0,-8,1.8)),('awning-side',(8,0,1.8))]:
    cam.location=loc
    cam.rotation_euler=(Vector((0,0,1.8))-cam.location).to_track_quat('-Z','Y').to_euler()
    target=root/(name+'.png')
    scene.render.filepath=str(target)
    bpy.ops.render.render(write_still=True)
    refs.append(dict(id=name,sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
(root/'awning.json').write_text(json.dumps(refs,indent=2))
