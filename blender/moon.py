"""Original Lantern Gate prop. All dimensions in metres."""
import bpy, bmesh, json, math, sys
from pathlib import Path
from math import sin, cos, pi
from mathutils import Vector

args=json.loads(sys.argv[sys.argv.index('--')+1])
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
    a=bpy.data.materials.new('M_Flask_'+name)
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
dark=mat('Ink',(.009,.028,.064),.36,.32)
blue=mat('Enamel',(.018,.135,.29),.3,.24)
gold=mat('Gold',(.86,.43,.09),.74,.29)
wine=mat('Silk',(.60,.031,.022),.05,.46)
gem=mat('Moon',(.14,.81,.74),.24,.23,(.03,.22,.20))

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

# High-shouldered ceramic flask with separate stopper and carved moon badge.
body='Vessel'
trim='Foot'
collar='Collar'
seal='Seal'
lathe(body,[(.023,.081),(.047,.112),(.071,.132),(.11,.155),(.17,.17),(.217,.17),(.265,.152),(.3,.126),(.327,.089),(.342,.060),(.38,.057)],blue,32)
for p in parts[body]:
    for face in p.data.polygons:face.use_smooth=len(face.vertices)==4
lathe(trim,[(0,.092),(.006,.103),(.02,.105),(.026,.11),(.046,.119),(.056,.118)],dark,24)
lathe(trim,[(.008,.106),(.015,.106)],gold,24)
lathe(trim,[(.034,.116),(.052,.126),(.06,.126)],gold,24)
lathe(collar,[(.335,.079),(.345,.08),(.355,.068),(.399,.066),(.413,.087),(.426,.087),(.432,.065)],dark,24)
for z,r in [(.337,.081),(.407,.088),(.425,.089)]:
    lathe(collar,[(z,r),(z+.006,r)],gold,24)
for i in range(4):
    z=.353+i*.012
    lathe(collar,[(z,.067),(z+.004,.073),(z+.009,.073),(z+.012,.067)],wine,24)
lathe('Stopper',[(.43,.052),(.438,.053),(.46,.076),(.476,.073),(.501,.045),(.511,.018)],blue,10)
lathe('Stopper',[(.461,.077),(.469,.077)],gold,10)
lathe('Stopper',[(.506,.027),(.515,.023),(.523,.011)],gem,10)
def disc(radius,y,z,ma,n=32):
    span(seal,[[Vector((radius*cos(i*2*pi/n),d,z+radius*sin(i*2*pi/n))) for i in range(n)] for d in (y,y-.006)],ma)
disc(.078,-.162,.19,gold)
disc(.069,-.169,.19,dark)
def badge(points,y,ma):
    span(seal,[[Vector((x,d,z+.19)) for x,z in points] for d in (y,y-.003)],ma)
def polar(i):return (cos(i),sin(i))
angles=[.34*pi+1.32*pi*j/24 for j in range(25)]
crescent=[(.052*cos(t),.052*sin(t)) for t in angles]
crescent+=[(.025-.046*sin(pi*j/20),-.045*cos(pi*j/20)) for j in range(1,20)]
badge(crescent,-.176,gold)
def star(x,z,r,y,ma):
    badge([(x+cos(i*pi/4)*r*(.3 if i%2 else 1),z+sin(i*pi/4)*r*(.36 if i%2 else 1.24)) for i in range(8)],y,ma)
star(.023,.002,.023,-.177,gem)
for s in (-1,1):
    tube(collar,[(s*.028,-.067,.37),(s*.039,-.1,.323),(s*.024,-.14,.29),(s*.005,-.169,.266)],.004,gold)
    for j in range(3):
        a=s*(.83+j*.25)
        z=.18+.019*(j%2)
        size=.009 if j==1 else .005
        points=[(size*cos(k*pi/4)*(.33 if k%2 else 1),size*1.6*sin(k*pi/4)*(.33 if k%2 else 1)) for k in range(8)]
        span(trim,[[xy(a,d,z+y)+xy(a+pi/2,x,0) for x,y in points] for d in (.166,.172)],gold)
# A deliberate asymmetric addition on the protected badge.
star(-.007,.034,.005,-.181,wine)
bpy.ops.object.select_all(action='DESELECT')
objects=[]
for part,group in parts.items():
    for o in group:o.select_set(True)
    bpy.context.view_layer.objects.active=group[0]
    if len(group)>1:bpy.ops.object.join()
    obj=group[0];obj.name='PROP_Flask_A_'+part
    objects.append(obj)
    bpy.ops.object.select_all(action='DESELECT')
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(56),island_margin=.003,scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
for name,z in [('Socket_Neck',.372),('Socket_Base',0)]:
    o=bpy.data.objects.new(name,None);sc.collection.objects.link(o);o.location.z=z;o.empty_display_size=.012
parts['Seal'][0]['artist_mark']='off-centre red star'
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
bpy.ops.wm.save_as_mainfile(filepath=str(out/'moon.blend'),copy=True)
