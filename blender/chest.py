"""Original 70-part barrel lid chest."""
import math
import bpy
import bmesh


def voyager(add, parts, materials, profiles):
    def arch(name, mat, left, right, radius, bottom, top, start=0, end=12, inner=0):
        # Evenly spaced curved slats or a solid half-barrel along X.
        # Leave narrow reveals between neighbouring staves instead of coplanar faces.
        angles = [j*math.pi/12 for j in range(start,end+1)]
        if end-start==1:
            angles[0]+=.009
            angles[-1]-=.009
        line = [(radius*math.cos(a),bottom+top*math.sin(a)) for a in angles]
        if inner:
            line.extend(((radius-inner)*math.cos(a),bottom+(top-inner)*math.sin(a)) for a in reversed(angles))
        n=len(line)
        points = [(x,y,z) for x in (left,right) for y,z in line]
        faces = [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
        faces.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
        data=bpy.data.meshes.new(name)
        data.from_pydata(points,[],faces)
        bm=bmesh.new()
        bm.from_mesh(data)
        profiles['finish'](bm,{'shape':'arch'})
        bm.to_mesh(data)
        bm.free()
        data.materials.append(materials[mat])
        obj=bpy.data.objects.new(name,data)
        bpy.context.scene.collection.objects.link(obj)
        parts.append(obj)

    add('Inset case','Iron',(0,0,.313),(1.345,.752,.501),bevel=.018)
    for j in range(3):
        add('Chest board','Boards',(0,0,.19+j*.135),(1.365,.786,.132),bevel=.009)
    add('Plinth','Iron',(0,0,.091),(1.445,.865,.106),bevel=.022)
    add('Plinth inlay','Gilt',(0,0,.14),(1.421,.856,.024),bevel=.007)
    for sx in (-1,1):
        for sy in (-1,1):
            add('Brass foot','Gilt',(sx*.602,sy*.323,.047),(.18,.169,.094),bevel=.021)
            add('Corner binding','Iron',(sx*.638,sy*.345,.329),(.126,.139,.41),bevel=.012)
    add('Lower lip','Iron',(0,0,.539),(1.444,.85,.063),bevel=.012)
    add('Gold piping','Gilt',(0,0,.566),(1.451,.855,.017))
    add('Upper lip','Iron',(0,0,.597),(1.447,.849,.049),bevel=.01)
    arch('Lid core','Iron',-.697,.697,.396,.601,.282)
    for j in range(12):
        arch('Lid stave','Boards',-.687,.687,.405,.603,.296,j,j+1,.023)
    for side in (-1,1):
        x=.498*side
        add('Body strap','Gilt',(x,0,.331),(.087,.846,.444),bevel=.009)
        arch('Lid strap','Gilt',x-.049,x+.049,.43,.591,.329,inner=.047)
        arch('End cap','Gilt',.658*side-.022,.658*side+.022,.411,.602,.303,inner=.029)
        for sy in (-1,1):
            for z in (.202,.456,.609):
                add('Rivet','Iron',(x,.427*sy,z),(.039,.023,.039),'disc')
        add('Handle plate','Iron',(.697*side,0,.331),(.063,.295,.178),bevel=.018)
        for y in (-.11,.11):
            add('Handle mount','Gilt',(.749*side,y,.349),(.107,.057,.073),bevel=.01)
        add('Carry bar','Gilt',(.792*side,0,.349),(.061,.275,.058),bevel=.011)
        add('Hinge','Gilt',(.299*side,.426,.56),(.102,.058,.176),bevel=.014)
    add('Lock backing','Iron',(0,-.441,.507),(.286,.123,.305),bevel=.032)
    add('Lock frame','Gilt',(0,-.502,.512),(.23,.038,.251),bevel=.014)
    add('Lock enamel','Enamel',(0,-.528,.516),(.192,.027,.207),bevel=.01)
    add('Compass rim','Gilt',(0,-.547,.533),(.178,.019,.178),'diamond')
    add('Faceted jewel','Jewel',(0,-.561,.533),(.117,.052,.122),'diamond',bevel=.008)
    add('Clasp','Gilt',(0,-.492,.347),(.073,.071,.112),bevel=.013)
    for side in (-1,1):
        add('Inlaid star','Gilt',(.299*side,-.404,.314),(.125,.038,.155),'star')
        for z in (.19,.446):
            add('Brass pin','Gilt',(.637*side,-.413,z),(.039,.019,.039),'disc')
