extends SceneTree
# Load only GLBs copied by the server into this revision. Preserve mesh transforms.
var stage := Node3D.new()
var source: Array
var extent := 0.0
var tallest := 0.0
var depth := 0.0

func _initialize() -> void:
    run.call_deferred()

func light(pos: Vector3, tint: String, energy: float, shadow: bool) -> DirectionalLight3D:
    var key := DirectionalLight3D.new()
    root.add_child(key)
    key.position=pos
    key.light_color=Color(tint)
    key.light_energy=energy
    key.look_at(Vector3.ZERO)
    key.shadow_enabled=shadow
    key.directional_shadow_max_distance=60
    key.shadow_bias=.045
    return key

func load_prop(i: int) -> bool:
    var doc := GLTFDocument.new()
    var state := GLTFState.new()
    if doc.append_from_file("res://piece%d.glb"%i,state)!=OK: return false
    var piece := doc.generate_scene(state) as Node3D
    if not piece: return false
    stage.add_child(piece)
    var b=source[i].bounds_mm
    var width: float=(b[3]-b[0])*.001
    var height: float=(b[4]-b[1])*.001
    var length_z: float=(b[5]-b[2])*.001
    tallest=maxf(tallest,height)
    depth=maxf(depth,length_z)
    piece.position+=Vector3(extent-b[0]*.001,-b[1]*.001,-(b[5]+b[2])*.0005)
    extent+=width
    if i+1<source.size(): extent+=.34
    return true

func run() -> void:
    source=JSON.parse_string(FileAccess.get_file_as_string("res://lineup.json"))
    root.add_child(stage)
    for i in source.size():
        if not load_prop(i):
            quit(2)
            return
    stage.position.x=-extent/2
    root.msaa_3d=Viewport.MSAA_4X
    var env := Environment.new()
    env.background_mode=Environment.BG_COLOR
    env.background_color=Color("213445")
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("d4e4ff")
    env.ambient_light_energy=.52
    root.world_3d.environment=env
    var sun := light(Vector3(-2,3,2),"ffdbb0",1.14,true)
    var fill := light(Vector3(1,.7,.5),"8bc9ff",.7,false)
    var rim := light(Vector3(.5,1,-1),"fff4d8",0.78,false)
    # A quiet, graduated slate floor. Each square is one metre across.
    var ground := MeshInstance3D.new()
    var plane := PlaneMesh.new()
    plane.size=Vector2(250,250)
    ground.mesh=plane
    var mat := ShaderMaterial.new()
    var shader := Shader.new()
    shader.code="""shader_type spatial;
        varying vec3 world;
        void vertex(){world=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
        void fragment(){
            vec2 p=world.xz;
            vec2 dist=abs(fract(p-.5)-.5)/max(fwidth(p),vec2(.0001));
            float line=1.-min(1.,min(dist.x,dist.y));
            float shine=exp(-0.02*p.x*p.x-0.085*p.y*p.y);
            ALBEDO=mix(vec3(.018,.056,.092),vec3(.122,.218,.287),shine)+.025*line*shine;
            ROUGHNESS=1.;
            SPECULAR=0.;
        }"""
    mat.shader=shader
    ground.material_override=mat
    ground.position.y=-.003
    root.add_child(ground)
    var camera := Camera3D.new()
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    root.add_child(camera)
    camera.make_current()
    camera.far=300.0
    var focus := Vector3(0,tallest*.47,0)
    var span := maxf((extent+.21*depth)*.5625,tallest+.23*depth+.048*extent)*1.17
    camera.size=span
    camera.position=focus+Vector3(.208,.23,1)*maxf(10,extent*1.35)
    camera.look_at(focus)
    for shot in ["lineup","dusk"]:
        if shot=="dusk":
            env.ambient_light_color=Color("93a9ff")
            env.ambient_light_energy=.31
            sun.light_color=Color("b1caff")
            sun.light_energy=.34
            fill.light_energy=.23
            rim.light_color=Color("ff9460")
            rim.light_energy=1.21
        await process_frame
        await RenderingServer.frame_post_draw
        var image := root.get_texture().get_image()
        if image.save_png("res://"+shot+".png")!=OK:
            quit(3)
            return
    quit()
