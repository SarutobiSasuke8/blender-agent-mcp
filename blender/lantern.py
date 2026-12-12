"""Original Lantern Gate prop. All dimensions in metres."""
import bpy, bmesh, json, math, sys
from pathlib import Path
from math import sin, cos, pi
from mathutils import Vector

args=json.loads(sys.argv[sys.argv.index('--')+1])
detail=args['stage']=='refined'
r=args['width_mm']/2000
height=args['panel_mm']/1000
eave=args['eave_pct']/100
out=Path.cwd()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.render.engine='CYCLES'
sc.cycles.samples=6
sc.cycles.use_denoising=True
sc.render.resolution_x=sc.render.resolution_y=640
sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.render.image_settings.file_format='PNG'
sc.render.film_transparent=False
world=bpy.data.worlds.new('Studio')
sc.world=world
if not world.use_nodes:world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.065,.095,.15,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.65

def mat(name,c,m=0,rough=.4,emit=None):
    a=bpy.data.materials.new('M_Lantern_'+name)
    if not a.use_nodes:a.use_nodes=True
    p=a.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Metallic'].default_value=m
    p.inputs['Roughness'].default_value=rough
    if emit:
        p.inputs['Emission Color'].default_value=(*emit,1)
        p.inputs['Emission Strength'].default_value=1
    a.diffuse_color=(*c,1)
    return a
jade=args['finish']=='jade'
dark=mat('Iron',(.017,.029,.035),.52,.36)
coat=mat('Enamel',(.026,.174,.159) if jade else (.39,.035,.017),.28,.39)
gold=mat('Brass',(.71,.34,.077),.73,.36)
wine=mat('Wrap',(.38,.035,.012) if jade else (.023,.112,.094),.05,.48)
glass=mat('Amber',(.75,.29,.068),0,.56,(.91,.222,.035))
parts={}
def mesh(part,v,f,ma,smooth=False):
    data=bpy.data.meshes.new(part)
    data.from_pydata(v,[],f)
    data.materials.append(ma)
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:p.use_smooth=smooth
    o=bpy.data.objects.new(part,data)
    sc.collection.objects.link(o)
    parts.setdefault(part,[]).append(o)
    return o
def span(part,rows,ma,smooth=False,closed=False):
    n=len(rows[0])
    f=[]
    for j in range(len(rows) if closed else len(rows)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;k=((j+1)%len(rows))*n
            f.append([a,b,k+(i+1)%n,k+i])
    if not closed:f.extend([list(reversed(range(n))),list(range((len(rows)-1)*n,len(rows)*n))])
    return mesh(part,[p for row in rows for p in row],f,ma,smooth)
N=6
def xy(a,d,z):return Vector((sin(a)*d,-cos(a)*d,z))
def lathe(part,profile,ma,n=N):
    span(part,[[xy(2*pi*(i-.5)/n,d,z) for i in range(n)] for z,d in profile],ma)
def tube(part,points,rad,ma,n=8,closed=False):
    pts=list(map(Vector,points))
    rows=[]
    for j,p in enumerate(pts):
        d=(pts[(j+1)%len(pts) if closed else min(len(pts)-1,j+1)]-pts[j-1 if closed else max(j-1,0)]).normalized()
        u=d.cross(Vector((0,1,0)) if abs(d.y)<.96 else Vector((1,0,0))).normalized()
        w=d.cross(u)
        rows.append([p+rad*(u*cos(2*pi*i/n)+w*sin(2*pi*i/n)) for i in range(n)])
    span(part,rows,ma,True,closed)
lo=.062
hi=lo+height
base='Foot'
top='Crown'
mid='Panels'
trim='Filigree'
grip='Bail'
if not detail:
    lathe(base,[(0,r*1.03),(lo,r*1.03)],dark)
    lathe(mid,[(lo,r*.92),(hi,r*.92)],glass)
    lathe(top,[(hi,r*1.10),(hi+.083,.032)],coat)
else:
    lathe(base,[(0,r*.85),(.006,r*.90),(.013,r*.90),(.02,r*.97),(.03,r*1.09),(.042,r*1.09),(.053,r),(.063,r)],dark)
    lathe(base,[(.008,r*.906),(.013,r*.906)],gold)
    lathe(base,[(.026,r*1.067),(.030,r*1.105),(.041,r*1.105),(.045,r*1.067)],coat)
    lathe(base,[(.04,r*1.11),(.044,r*1.11)],gold)
    lathe(base,[(.053,r*1.02),(.059,r*1.02)],gold)
    lathe(mid,[(lo,.949*r),(hi,.949*r)],glass)
    for i in range(N):
        a=i*2*pi/N
        norm=xy(a,1,0)
        tan=xy(a+pi/2,1,0)
        def panel(pt,depth):
            return norm*(.949*r*cos(pi/N)+depth)+tan*(pt[0]*r)+Vector((0,0,lo+pt[1]*height))
        def relief(p,ma,depth=.001):
            span(trim,[[panel(q,d) for q in p] for d in [depth,depth+.0015]],ma)
        for ridge,ma,depth in [
            ([(-.47,.15),(-.27,.295),(-.12,.19),(.17,.375),(.47,.13)],coat,.0006),
            ([(-.47,.12),(-.23,.215),(-.02,.105),(.08,.14),(.24,.23),(.47,.145)],dark,.0023)]:
            relief([(-.47,0)]+ridge+[(.47,0)],ma,depth)
        def star(x,z,w,h):
            relief([(x+w*cos(j*pi/4)*(1 if j%2==0 else .30),z+h*sin(j*pi/4)*(1 if j%2==0 else .30)) for j in range(8)],dark,.0014)
        star(0,.64,.162,.148)
        star(-.243,.47,.045,.047)
        star(.251,.75,.039,.037)
        for sign in [-1,1]:
            relief([(sign*.48,1),(sign*.18,1),(sign*.48,.823)],dark,.002)
            relief([(sign*.444,.997),(sign*.36,.997),(sign*.444,.941)],gold,.0036)
        for z in [.048,.958]:
            relief([(-.48,z-.008),(.48,z-.008),(.48,z+.008),(-.48,z+.008)],gold,.004)
        edge=a-pi/N
        for z,w in [(lo,.012),(hi-.036,.012)]:
            tube(mid,[xy(edge,r*.963,z),xy(edge,r*.963,z+.036)],w,gold)
        tube(mid,[xy(edge,r*.959,lo+.004),xy(edge,r*.959,hi-.004)],.009,dark)
        tube(mid,[xy(edge,r*1.018,lo+.037),xy(edge,r*1.018,hi-.037)],.0024,gold,6)
    lathe(top,[(hi-.005,r*1.015),(hi+.009,r*1.015),(hi+.015,r*1.09)],dark)
    lathe(top,[(hi+.002,r*1.03),(hi+.007,r*1.03)],gold)
    # Curved eaves and six raised ridges, built on the same roof profile.
    def roof(z,scale,lift):
        verts=[]
        for i in range(N):
            p=xy((i*2-1)*pi/N,r*scale,hi+z)
            q=xy((i*2+1)*pi/N,r*scale,hi+z)
            for k in range(6):
                t=k/6
                verts.append(p.lerp(q,t)+Vector((0,0,lift*(2*t-1)**2)))
        return verts
    rows=[roof(*p) for p in [(.014,eave,.019),(.021,eave,.019),(.026,eave*.83,.011),(.044,eave*.57,.004),(.078,.39,0),(.088,.29,0)]]
    span(top,[roof(.013,eave*.72,0)]+rows,coat)
    span(top,[roof(.012,eave-.024,.019),roof(.012,eave+.008,.019),roof(.018,eave+.008,.019),roof(.018,eave-.024,.019)],gold,closed=True)
    for i in range(N):
        tube(top,[row[i*6] for row in rows[1:]],.0026,gold,6)
    lathe(top,[(hi+.079,.046),(hi+.086,.05),(hi+.094,.05),(hi+.1,.036),(hi+.113,.029)],dark,12)
    lathe(top,[(hi+.087,.051),(hi+.092,.051)],gold,12)
    lathe(top,[(hi+.11,.032),(hi+.118,.032),(hi+.124,.024)],gold,12)
zc=hi+.166
def arc(a,b,n,rad=.059):
    return [(rad*cos(a+(b-a)*i/n),0,zc+rad*sin(a+(b-a)*i/n)) for i in range(n+1)]
tube(grip,arc(0,2*pi,32)[:-1],.008,gold if detail else dark,10,True)
if detail:
    tube(grip,arc(.23*pi,.77*pi,18),.011,wine,10)
    for i in range(7):
        a=pi*(.23+.09*i)
        tube(grip,arc(a-.018,a+.018,2),.0116,gold if i in (0,6) else dark,10)
else:
    lathe(top,[(hi+.081,.03),(hi+.118,.03)],dark)
bpy.ops.object.select_all(action='DESELECT')
objects=[]
for part,group in parts.items():
    for o in group:o.select_set(True)
    bpy.context.view_layer.objects.active=group[0]
    if len(group)>1:bpy.ops.object.join()
    obj=group[0];obj.name='PROP_Lantern_A_'+part
    objects.append(obj)
    bpy.ops.object.select_all(action='DESELECT')
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(56),island_margin=.003,scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
for name,z in [('Socket_Hang',zc+.059),('Socket_Light',(lo+hi)/2)]:
    o=bpy.data.objects.new(name,None);sc.collection.objects.link(o)
    o.location.z=z;o.empty_display_size=.016;o.select_set(True)
# Join disposable copies for one runtime mesh, keep the source parts editable.
for o in objects:o.select_set(False)
exportparts=[]
for o in objects:
    cp=o.copy();cp.data=o.data.copy();sc.collection.objects.link(cp);exportparts.append(cp);cp.select_set(True)
bpy.context.view_layer.objects.active=exportparts[0]
bpy.ops.object.join()
merged=bpy.context.object
merged.name='PROP_Lantern_A'
bpy.ops.export_scene.gltf(filepath=str(out/'lantern.glb'),export_format='GLB',use_selection=True,export_yup=True,export_texcoords=True,export_cameras=False,export_lights=False)
bpy.data.objects.remove(merged,do_unlink=True)
report={'parts':{},'blender':bpy.app.version_string,'settings':args}
for o in objects:
    bm=bmesh.new();bm.from_mesh(o.data)
    o.data.calc_loop_triangles()
    report['parts'][o.name]={'triangles':len(o.data.loop_triangles),'open_edges':sum(not e.is_manifold for e in bm.edges),'uv':bool(o.data.uv_layers),'degenerate':sum(f.calc_area()<1e-10 for f in bm.faces)}
    bm.free()
report['triangles']=sum(x['triangles'] for x in report['parts'].values())
(out/'mesh.json').write_text(json.dumps(report,indent=2))
bpy.ops.object.select_all(action='DESELECT')
def aim(obj,p):
    obj.rotation_euler=(Vector(p)-obj.location).to_track_quat('-Z','Y').to_euler()
for point,power,col,size in [((-.6,-.65,1.05),22,(1,.82,.62),.65),((.6,-.3,.54),10,(.52,.75,1),.57),((-.35,.45,.83),32,(.72,.87,1),.42)]:
    bpy.ops.object.light_add(type='AREA',location=point)
    light=bpy.context.object;light.data.energy=power;light.data.color=col;light.data.shape='DISK';light.data.size=size
    aim(light,(0,0,.24))
bpy.ops.object.camera_add()
cam=bpy.context.object;sc.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.71
def frame(a,elev):
    cam.location=(sin(a)*1.5,-cos(a)*1.5,.268+elev)
    aim(cam,(0,0,.268))
frame(.365,.36)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'lantern.blend'),copy=True)
for name,az,el in [('studio',.365,.36),('front',0,0),('back',3.72,.68)]:
    frame(az,el)
    sc.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
