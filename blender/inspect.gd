extends SceneTree

var triangles := 0
var surfaces := 0
var meshes := 0
var materials := []
var sockets := []
var uvs := true
var bounds := AABB()

func scan(node: Node) -> void:
    if node.name.begins_with("Socket_"):
        sockets.append(str(node.name))
    if node is MeshInstance3D:
        meshes += 1
        bounds = node.global_transform * node.get_aabb()
        for i in node.mesh.get_surface_count():
            surfaces += 1
            var mat = node.mesh.surface_get_material(i)
            if mat is BaseMaterial3D:
                var color: Color = mat.albedo_color.srgb_to_linear()
                var light: Color = mat.emission.srgb_to_linear() * mat.emission_energy_multiplier if mat.emission_enabled else Color.BLACK
                var textures := []
                for tex in [mat.albedo_texture, mat.roughness_texture, mat.metallic_texture]:
                    textures.append([tex.get_width(),tex.get_height()] if tex != null else [])
                var normal := []
                if mat.normal_enabled and mat.normal_texture:
                    normal=[mat.normal_texture.get_width(),mat.normal_texture.get_height()]
                materials.append({"normal":normal,"textures":textures,"emission":[light.r,light.g,light.b],"name":mat.resource_name,"rgb":[color.r,color.g,color.b],"metallic":mat.metallic,"roughness":mat.roughness})
            var data: Array = node.mesh.surface_get_arrays(i)
            var indices = data[Mesh.ARRAY_INDEX]
            var count: int = data[Mesh.ARRAY_VERTEX].size() if indices == null else indices.size()
            triangles += int(count/3.0)
            if data[Mesh.ARRAY_TEX_UV] == null: uvs = false
    for child in node.get_children(): scan(child)

func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    var model: Node
    if "--imported" in OS.get_cmdline_user_args():
        var resource = load("res://model.glb")
        if resource is PackedScene:
            model = resource.instantiate()
    else:
        model = load_runtime()
    if model == null:
        quit(1)
        return
    root.add_child(model)
    scan(model)
    var report := {"engine":Engine.get_version_info().string,"meshes":meshes,"surfaces":surfaces,"triangles":triangles,"sockets":sockets,"uv":uvs,"height_mm":roundi(bounds.size.y*1000),"width_mm":roundi(bounds.size.x*1000),"base_mm":roundi(bounds.position.y*1000)}
    report["materials"]=materials
    var edges := []
    for corner in [bounds.position,bounds.end]:
        for n in [corner.x,corner.y,corner.z]:
            edges.append(roundi(n*1000))
    report["bounds_mm"]=edges
    var file := FileAccess.open("res://engine.json",FileAccess.WRITE)
    file.store_string(JSON.stringify(report,"  "))
    file.close()
    if DisplayServer.get_name()=="headless":
        quit()
        return
    root.msaa_3d=Viewport.MSAA_4X
    var env := Environment.new()
    env.background_mode=Environment.BG_COLOR
    env.background_color=Color("213445")
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("d4e4ff")
    env.ambient_light_energy=.62
    root.world_3d.environment=env
    for row in [[Vector3(-1,1.8,1.2),Color("ffdfa9"),1.65],[Vector3(1,.7,.5),Color("94cbff"),.95],[Vector3(.5,1,-1),Color("fff1d2"),1.65]]:
        var key := DirectionalLight3D.new()
        root.add_child(key)
        key.position=row[0]
        key.light_color=row[1]
        key.light_energy=row[2]
        key.look_at(Vector3.ZERO)
    var camera := Camera3D.new()
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    root.add_child(camera)
    camera.position=Vector3(.535,.628,1.402)
    camera.look_at(Vector3(0,.268,0))
    var span := .71
    var source = JSON.parse_string(FileAccess.get_file_as_string("res://mesh.json"))
    var center := Vector3.ZERO
    var angles := ["front","front_right","right","back_right","back","back_left","left","front_left"]
    var shots := [["godot",span],["distance",span*5]]
    if source.has("objects"):
        gallery_reflections(env)
    if source.has("camera"):
        var xyz = source.camera.center
        center = Vector3(xyz[0],xyz[1],xyz[2])
        span=source.camera.span
        camera.position=center+Vector3(.78,.5,3)*span
        camera.look_at(center)
        shots=[["godot",span],["distance",span*5]]
        for i in angles.size():
            shots.append([angles[i],span*1.10,i*TAU/angles.size()])
    camera.make_current()
    for shot in shots:
        if shot.size()==3:
            camera.position=center+Vector3(sin(shot[2]),.16,cos(shot[2]))*3*span
            camera.look_at(center)
        camera.size=shot[1]
        await process_frame
        await RenderingServer.frame_post_draw
        var image := root.get_texture().get_image()
        if shot[0]=="distance":
            image=image.get_region(Rect2i(240,240,160,160))
            if source.has("camera"):
                var stats := measure(image)
                if stats.pixels == 0:
                    quit(3)
                    return
                var metrics := FileAccess.open("res://visual.json",FileAccess.WRITE)
                metrics.store_string(JSON.stringify(stats))
                metrics.close()
        if image.save_png("res://"+shot[0]+".png") != OK:
            quit(2)
            return
    quit()

func load_runtime() -> Node:
    var doc := GLTFDocument.new()
    var state := GLTFState.new()
    if doc.append_from_file("res://model.glb",state) != OK:
        return null
    return doc.generate_scene(state)

# Display-referred luma of the isolated prop, measured on the actual distant render.
func measure(image: Image) -> Dictionary:
    var bg := image.get_pixel(0,0)
    var count := 0
    var clipped := 0
    var border := 0
    var total := 0.0
    var contrast := 0.0
    for y in image.get_height():
        for x in image.get_width():
            var c := image.get_pixel(x,y)
            if c==bg: continue
            count+=1
            if x==0 or x==image.get_width()-1 or y==0 or y==image.get_height()-1: border+=1
            var luma := c.get_luminance()
            total+=luma
            contrast+=absf(luma-bg.get_luminance())
            if luma>.97: clipped+=1
    var denom := float(maxi(1,count))
    return {"pixels":count,"luma":total/denom,"background_delta":contrast/denom,
            "white_fraction":clipped/denom,"border_pixels":border}

func gallery_reflections(env: Environment) -> void:
    # Metals need reflected illumination. Keep the same solid review background.
    var sky := Sky.new()
    var mat := ShaderMaterial.new()
    var shader := Shader.new()
    shader.code="""shader_type sky;
    void sky(){
        vec3 n=EYEDIR;
        float belt=smoothstep(-.65,.85,n.y);
        vec3 tint=mix(vec3(.22,.195,.162),vec3(.64,.75,.86),belt);
        float warm=pow(max(0.,dot(n,normalize(vec3(-1.,.65,.48)))),18.);
        float cool=pow(max(0.,dot(n,normalize(vec3(.8,.41,.35)))),26.);
        COLOR=AT_CUBEMAP_PASS ? tint+vec3(2.4,1.9,1.3)*warm+vec3(1.,1.5,2.4)*cool : vec3(.13,.20,.27);
    }"""
    mat.shader=shader
    sky.sky_material=mat
    env.background_mode=Environment.BG_SKY
    sky.process_mode=Sky.PROCESS_MODE_QUALITY
    env.sky=sky
    env.reflected_light_source=Environment.REFLECTION_SOURCE_SKY
