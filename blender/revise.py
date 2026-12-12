"""Run in isolated Blender on one of the packaged static fixtures."""
import bpy, json, hashlib, sys, math, bmesh
from pathlib import Path
out=Path.cwd()
spec=json.loads(sys.argv[-1])
def reopen(file):
    bpy.ops.wm.open_mainfile(filepath=str(out/file),load_ui=False,use_scripts=False)
def objects():
    return [o for o in bpy.context.scene.objects if o.type=='MESH']
def rgb(mat):
    return mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color']
def rounded(row):return [round(float(x),6) for x in row]
def material_state(mat):
    # The pinned fixtures use direct Principled values, without texture graphs.
    inputs = mat.node_tree.nodes['Principled BSDF'].inputs
    state = {'name': mat.name}
    for key in ('Base Color', 'Metallic', 'Roughness', 'Emission Color',
                'Emission Strength', 'Alpha', 'IOR', 'Coat Weight', 'Transmission Weight'):
        socket = inputs[key]
        if socket.is_linked:
            raise RuntimeError('Linked shader input outside fixture contract')
        value = socket.default_value
        state[key] = round(value, 6) if isinstance(value, float) else rounded(value)
    return state

def snapshot():
    data={}
    for o in bpy.context.scene.objects:
        if o.type not in ('MESH','EMPTY'):continue
        info={'matrix':[rounded(row) for row in o.matrix_world],'mark':o.get('artist_mark')}
        if o.type=='MESH':
            d=o.data
            info.update(vertices=[rounded(v.co) for v in d.vertices],
                faces=[(tuple(f.vertices),f.material_index) for f in d.polygons],
                uv=[[rounded(v.uv) for v in uv.data] for uv in d.uv_layers],
                palette=[material_state(m) for m in d.materials])
        data[o.name]=hashlib.sha256(json.dumps(info,sort_keys=True).encode()).hexdigest()
    return data
reopen('source.blend')
before=snapshot()
target=spec['part']
obj=bpy.data.objects[target]
slot=next(i for i,m in enumerate(obj.data.materials) if m.name.endswith('_Enamel'))
original=obj.data.materials[slot]
shared=[o.name for o in objects() if original in list(o.data.materials)]
if spec['finish']!='original':
    colors={'jade':(.014,.365,.255),'crimson':(.46,.036,.018),'indigo':(.095,.059,.37)}
    private=original.copy()
    private.name=original.name+'_'+spec['finish']
    private.diffuse_color=(*colors[spec['finish']],1)
    rgb(private).default_value=private.diffuse_color
    obj.data.materials[slot]=private
if spec['flare_pct']:
    # Deform only the profile band, leaving both connection rings fixed.
    low,peak,high=spec['band']
    for v in obj.data.vertices:
        x,y,z=v.co
        w=max(0,min((z-low)/(peak-low),(high-z)/(high-peak)))
        f=1+spec['flare_pct']*.01*w
        v.co=(x*f,y*f,z)
    obj.data.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'model.blend'),copy=True)
reopen('model.blend')
after=snapshot()
changed=sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))
expected=[target] if spec['finish']!='original' or spec['flare_pct'] else []
if changed!=expected:raise RuntimeError('Change outside approved part or ineffective revision')
report={'changed':changed,'shared_before':shared,'before':before,'after':after,'parts':{},'blender':bpy.app.version_string}
bpy.ops.object.select_all(action='DESELECT')
copies=[]
for o in objects():
    bm=bmesh.new();bm.from_mesh(o.data)
    o.data.calc_loop_triangles()
    report['parts'][o.name]={'triangles':len(o.data.loop_triangles),'open_edges':sum(not e.is_manifold for e in bm.edges),'uv':bool(o.data.uv_layers),'degenerate':sum(f.calc_area()<1e-10 for f in bm.faces)}
    bm.free()
    cp=o.copy();cp.data=o.data.copy();bpy.context.scene.collection.objects.link(cp)
    cp.select_set(True);copies.append(cp)
for o in bpy.context.scene.objects:
    if o.type=='EMPTY':o.select_set(True)
bpy.context.view_layer.objects.active=copies[0]
bpy.ops.object.join()
merged=bpy.context.object
bpy.ops.export_scene.gltf(filepath=str(out/'model.glb'),export_format='GLB',use_selection=True,export_yup=True,export_texcoords=True,export_cameras=False,export_lights=False)
bpy.data.objects.remove(merged,do_unlink=True)
report['triangles']=sum(x['triangles'] for x in report['parts'].values())
(out/'mesh.json').write_text(json.dumps(report,indent=2))
sc=bpy.context.scene
sc.render.filepath=str(out/'studio.png')
bpy.ops.render.render(write_still=True)
