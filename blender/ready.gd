extends SceneTree
# Bake native mesh LODs in an isolated project. Validate the single-file scene in a fresh process.
var options: Dictionary
var chosen: MeshInstance3D
var count := 0
var sockets: Array[Node3D]=[]

func _initialize():
    call_deferred("run")

func find_mesh(node: Node):
    if node is Node3D and node.name.begins_with("Socket_"):
        sockets.append(node)
    if node is MeshInstance3D:
        chosen=node
        count+=1
    for c in node.get_children():
        find_mesh(c)

func stop(reason: String):
    printerr(reason)
    quit(1)

func run():
    options=JSON.parse_string(FileAccess.get_file_as_string("res://options.json"))
    if "--verify" in OS.get_cmdline_user_args():
        await verify()
        return
    var doc=GLTFDocument.new()
    var state=GLTFState.new()
    if doc.append_from_file("res://model.glb",state)!=OK:
        stop("bad source")
        return
    var source=doc.generate_scene(state)
    root.add_child(source)
    find_mesh(source)
    if count!=1:
        stop("one mesh required")
        return
    var mesh=chosen.mesh
    var im=ImporterMesh.new()
    for i in mesh.get_surface_count():
        var mat=mesh.surface_get_material(i)
        var arrays=mesh.surface_get_arrays(i)
        if mesh.surface_get_primitive_type(i)!=Mesh.PRIMITIVE_TRIANGLES or not mat:
            stop("unsupported surface")
            return
        im.add_surface(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},mat,mat.resource_name)
    im.generate_lods(60.0,25.0,[])
    var prop=StaticBody3D.new()
    prop.name="Prop"
    root.add_child(prop)
    var visual=MeshInstance3D.new()
    visual.name="Visual"
    prop.add_child(visual)
    visual.owner=prop
    visual.mesh=budget_mesh(im)
    visual.transform=chosen.global_transform
    for socket in sockets:
        var marker=Marker3D.new()
        marker.name=socket.name
        prop.add_child(marker)
        marker.owner=prop
        marker.transform=socket.global_transform
    var shape=CollisionShape3D.new()
    shape.name="Collision"
    prop.add_child(shape)
    shape.owner=prop
    shape.transform=visual.transform
    if options.collision=="convex":
        shape.shape=visual.mesh.create_convex_shape(true,false)
    else:
        var box=BoxShape3D.new()
        box.size=visual.mesh.get_aabb().size
        shape.shape=box
        shape.position+=visual.transform.basis * visual.mesh.get_aabb().get_center()
    var saved=PackedScene.new()
    if not shape.shape or saved.pack(prop)!=OK or ResourceSaver.save(saved,"res://prop.scn",ResourceSaver.FLAG_COMPRESS|ResourceSaver.FLAG_BUNDLE_RESOURCES)!=OK:
        stop("save failed")
        return
    quit()

func verify():
    var scene=load("res://prop.scn")
    if not scene:
        stop("missing scene")
        return
    var prop=scene.instantiate()
    root.add_child(prop)
    var collision=prop.get_node("Collision")
    var visual=prop.get_node("Visual")
    var mesh=visual.mesh
    var bounds=visual.transform*mesh.get_aabb()
    var surfaces=[]
    var base=0
    var lowest=0
    for i in mesh.get_surface_count():
        var arrays=mesh.surface_get_arrays(i)
        var indices=arrays[Mesh.ARRAY_INDEX]
        var total=int((indices.size() if indices!=null else arrays[Mesh.ARRAY_VERTEX].size())/3.0)
        var mat=mesh.surface_get_material(i)
        var tex=[]
        for t in [mat.albedo_texture,mat.normal_texture,mat.roughness_texture,mat.metallic_texture]:
            tex.append([t.get_width(),t.get_height()] if t else [])
        var info=RenderingServer.mesh_get_surface(mesh.get_rid(),i)
        var steps=[]
        for step in info.get("lods",[]):
            var stride=2 if info.vertex_count<=65536 else 4
            steps.append(int(step.index_data.size()/(3.0*stride)))
        base+=total
        lowest+=total if steps.is_empty() else steps.min()
        surfaces.append({"material":mat.resource_name,"triangles":total,"lod_triangles":steps,"maps":tex})
    var points=0
    if collision.shape is ConvexPolygonShape3D:
        points=collision.shape.points.size()
    var markers=[]
    for node in prop.get_children():
        if node is Marker3D: markers.append(str(node.name))
    # Cross the interior of the stored collider in an otherwise empty physics world.
    var inside=Vector3.ZERO
    if points:
        for p in collision.shape.points: inside+=p
        inside/=float(points)
    inside=collision.global_transform*inside
    await physics_frame
    await physics_frame
    var delta=Vector3.UP*(bounds.size.length()+1)
    var query=PhysicsRayQueryParameters3D.create(inside+delta,inside-delta)
    var hit=prop.get_world_3d().direct_space_state.intersect_ray(query)
    var report={"ray_hit":hit.get("collider")==prop,"sockets":markers,"surface_lods":surfaces,"triangles":base,"lowest_triangles":lowest,"shape":collision.shape.get_class(),"hull_points":points,
        "bounds_mm":[roundi(bounds.position.x*1000),roundi(bounds.position.y*1000),roundi(bounds.position.z*1000),roundi(bounds.end.x*1000),roundi(bounds.end.y*1000),roundi(bounds.end.z*1000)]}
    var file=FileAccess.open("res://packed.json",FileAccess.WRITE)
    file.store_string(JSON.stringify(report,"  "))
    file.close()
    if DisplayServer.get_name()=="headless":
        quit()
        return
    await light_study(visual,bounds)
    quit()

func light_study(visual: MeshInstance3D, bounds: AABB):
    root.msaa_3d=Viewport.MSAA_4X
    var env=Environment.new()
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    root.world_3d.environment=env
    var camera=Camera3D.new()
    root.add_child(camera)
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    var center=bounds.get_center()
    var extent=bounds.size.length()
    camera.position=center+Vector3(.34,.21,1)*extent*3
    camera.look_at(center)
    camera.size=maxf(bounds.size.y+.22*bounds.size.z,bounds.size.x+.34*bounds.size.z)*1.14
    camera.make_current()
    visual.lod_bias=1000.0
    var lights=[]
    for dir in [Vector3(-1,1.45,1.3),Vector3(1,.6,.35),Vector3(.4,.6,-1)]:
        var light=DirectionalLight3D.new()
        root.add_child(light)
        light.position=dir
        light.look_at(Vector3.ZERO)
        lights.append(light)
    gallery_reflections(env)
    var palettes=[
        ["daylight","e5edfc",.68,"fff1d7",1.56,"b9d8ff",.7,"ffefcd",1.65,"263443"],
        ["candle","f3b88a",.29,"ffbb72",1.45,"ff9e59",.26,"91c0ff",.92,"231815"],
        ["moonlight","94b4fc",.26,"abcfff",.8,"799cec",.35,"90c5ff",1.95,"101829"],
        ["lowest","e5edfc",.68,"fff1d7",1.56,"b9d8ff",.7,"ffefcd",1.65,"263443"]
    ]
    for row in palettes:
        if row[0]=="lowest":
            visual.mesh=coarsest(visual.mesh)
        env.ambient_light_color=Color(row[1])
        env.ambient_light_energy=row[2]
        env.sky.sky_material.set_shader_parameter("backdrop",Color(row[9]))
        env.sky.sky_material.set_shader_parameter("tint_light",Color(row[1])*float(row[2])*1.5)
        for k in 3:
            lights[k].light_color=Color(row[3+k*2])
            lights[k].light_energy=row[4+k*2]
        for frame in 3:
            await process_frame
            await RenderingServer.frame_post_draw
        var image=root.get_texture().get_image()
        if image.save_png("res://"+row[0]+".png")!=OK:
            stop("preview failed")
            return

# Force the smallest stored index buffer for visual inspection, independent of screen size.
func coarsest(mesh: ArrayMesh) -> ArrayMesh:
    var far=ArrayMesh.new()
    for i in mesh.get_surface_count():
        var info=RenderingServer.mesh_get_surface(mesh.get_rid(),i)
        var arrays=mesh.surface_get_arrays(i)
        var best=PackedByteArray()
        for step in info.get("lods",[]):
            if best.is_empty() or step.index_data.size()<best.size():
                best=step.index_data
        if not best.is_empty():
            var indices=PackedInt32Array()
            if info.vertex_count<=65536:
                for k in range(0,best.size(),2):
                    indices.append(best.decode_u16(k))
            else:
                indices=best.to_int32_array()
            arrays[Mesh.ARRAY_INDEX]=indices
        far.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
        far.surface_set_material(i,mesh.surface_get_material(i))
    return far

func gallery_reflections(env: Environment) -> void:
    # Metals need reflected illumination. Keep the same solid review background.
    var sky := Sky.new()
    var mat := ShaderMaterial.new()
    var shader := Shader.new()
    shader.code="""shader_type sky;
    uniform vec4 backdrop : source_color;
    uniform vec4 tint_light : source_color;
    void sky(){
        vec3 n=EYEDIR;
        float belt=smoothstep(-.65,.85,n.y);
        vec3 tint=mix(vec3(.22,.195,.162),vec3(.64,.75,.86),belt);
        float warm=pow(max(0.,dot(n,normalize(vec3(-1.,.65,.48)))),18.);
        float cool=pow(max(0.,dot(n,normalize(vec3(.8,.41,.35)))),26.);
        COLOR=AT_CUBEMAP_PASS ? (tint+vec3(2.4,1.9,1.3)*warm+vec3(1.,1.5,2.4)*cool)*tint_light.rgb : backdrop.rgb;
    }"""
    mat.shader=shader
    sky.sky_material=mat
    env.background_mode=Environment.BG_SKY
    sky.process_mode=Sky.PROCESS_MODE_QUALITY
    env.sky=sky
    env.reflected_light_source=Environment.REFLECTION_SOURCE_SKY

# Reject reduction of individual disconnected pieces if area or shape changes too far.
# Coincident vertices belong to the same part across UV seams.
func root_of(ids: PackedInt32Array, i: int) -> int:
    while ids[i]!=i:
        i=ids[i]
    return i

func groups(vertices: PackedVector3Array, indices: PackedInt32Array, ids: PackedInt32Array) -> Dictionary:
    var parts={}
    for i in range(0,indices.size(),3):
        var a=indices[i]
        var b=indices[i+1]
        var c=indices[i+2]
        var id=ids[a]
        if ids[b]!=id or ids[c]!=id:
            return {}
        if not parts.has(id):
            parts[id]={"indices":[],"area":0.0,"box":AABB(vertices[a],Vector3.ZERO)}
        var p=parts[id]
        p.indices.append(a)
        p.indices.append(b)
        p.indices.append(c)
        p.area+=(vertices[b]-vertices[a]).cross(vertices[c]-vertices[a]).length()
        p.box=p.box.expand(vertices[a]).expand(vertices[b]).expand(vertices[c])
    return parts

func budget_mesh(im: ImporterMesh) -> ArrayMesh:
    var result=ArrayMesh.new()
    for i in im.get_surface_count():
        var arrays=im.get_surface_arrays(i)
        var v=arrays[Mesh.ARRAY_VERTEX]
        var idx=arrays[Mesh.ARRAY_INDEX]
        if idx==null:
            idx=PackedInt32Array(range(v.size()))
            arrays[Mesh.ARRAY_INDEX]=idx
        var ids=PackedInt32Array(range(v.size()))
        var welded={}
        for k in ids.size():
            if welded.has(v[k]): ids[k]=welded[v[k]]
            else: welded[v[k]]=k
        for k in range(0,idx.size(),3):
            var a=root_of(ids,idx[k])
            ids[root_of(ids,idx[k+1])]=a
            ids[root_of(ids,idx[k+2])]=a
        for k in ids.size():
            ids[k]=root_of(ids,k)
        var baseline=groups(v,idx,ids)
        var lods={}
        var previous=idx.size()
        var last_size=0.0
        for level in im.get_surface_lod_count(i):
            var small=im.get_surface_lod_indices(i,level)
            var pieces=groups(v,small,ids)
            if pieces.is_empty(): continue
            var safe=PackedInt32Array()
            for id in baseline:
                var original=baseline[id]
                var choice=original
                if pieces.has(id):
                    var reduced=pieces[id]
                    var tolerance=maxf(0.0005,original.box.size.length()*.035)
                    if (reduced.indices.size()>=original.indices.size()*.29
                        and absf(reduced.area-original.area)<=.055*original.area
                        and reduced.box.position.distance_to(original.box.position)<=tolerance
                        and reduced.box.end.distance_to(original.box.end)<=tolerance
                        and retains_curve(v,original,reduced)):
                        choice=reduced
                safe.append_array(PackedInt32Array(choice.indices))
            var distance=im.get_surface_lod_size(i,level)
            if safe.size()<previous*.94 and distance>last_size:
                lods[distance]=safe
                previous=safe.size()
                last_size=distance
        result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],lods)
        result.surface_set_material(i,im.get_surface_material(i))
    return result

# A curved strap can keep its area and bounds yet sink below a neighbouring panel.
# Every discarded vertex must stay close to a triangle of its own reduced part.
func retains_curve(v: PackedVector3Array, original: Dictionary, reduced: Dictionary) -> bool:
    var removed={}
    for index in original.indices: removed[index]=true
    for index in reduced.indices: removed.erase(index)
    if removed.size()*reduced.indices.size()>1800000: return false
    var limit=clampf(original.box.size.length()*.025,0.0016,0.0040)
    var limit_sq=limit*limit
    for index in removed:
        var p=v[index]
        var near=false
        for k in range(0,reduced.indices.size(),3):
            var a=v[reduced.indices[k]]
            var b=v[reduced.indices[k+1]]
            var c=v[reduced.indices[k+2]]
            var normal=(b-a).cross(c-a).normalized()
            var d=normal.dot(p-a)
            if absf(d)>limit: continue
            if (normal.length_squared()>.5
                and normal.dot((b-a).cross(p-a))>=0
                and normal.dot((c-b).cross(p-b))>=0
                and normal.dot((a-c).cross(p-c))>=0):
                near=true
                break
            if (p.distance_squared_to(Geometry3D.get_closest_point_to_segment(p,a,b))<=limit_sq
                or p.distance_squared_to(Geometry3D.get_closest_point_to_segment(p,b,c))<=limit_sq
                or p.distance_squared_to(Geometry3D.get_closest_point_to_segment(p,c,a))<=limit_sq):
                near=true
                break
        if not near:return false
    return true
