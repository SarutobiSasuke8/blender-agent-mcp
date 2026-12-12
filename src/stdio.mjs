import {registerPreparation,lightViews,finishes} from './prepare.mjs';
import {reviewFields,review} from './review.mjs';
import {gallery} from './gallery.mjs';
import {readLibrary,readPinned,evaluate,validateSpec,studyFields,StudyError} from './study.mjs';
import {families,catalogues,designSpec,designFields,pinnedPng} from './design.mjs';
import fs from 'node:fs';
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {McpServer} from '@modelcontextprotocol/server';
import {StdioServerTransport} from '@modelcontextprotocol/server/stdio';
import {z} from 'zod';

const env=process.env, root=path.resolve(import.meta.dirname,'..');
const server=new McpServer({name:'blender-agent-mcp',version:'1.3.0'});
const enabled=env.ALLOW_WRITES==='1';
const capture=env.CAPTURE==='1';
const runs=new Map();
let busy=false,left=8;
const TOOL_CONTRACTS=new Map();
function register(name,description,fields,write,fn){
    TOOL_CONTRACTS.set(name,{description,writes:write});
    server.registerTool(name,{description,inputSchema:z.strictObject(fields),
        annotations:{readOnlyHint:!write,destructiveHint:false,idempotentHint:!write,openWorldHint:false}
    },async args=>{
        try{
            const [result,images=[]]=await fn(args);
            if(write)console.error(JSON.stringify({actor:'stdio',tool:name,outcome:result.passed?'succeeded':'failed'}));
            return {isError:result.passed===false,structuredContent:result,content:[
                {type:'text',text:JSON.stringify(result)},
                ...images.map(file=>({type:'image',mimeType:'image/png',data:fs.readFileSync(file).toString('base64')}))
            ]};
        }catch(e){
            if(write)console.error(JSON.stringify({actor:'stdio',tool:name,outcome:'failed'}));
            return {isError:true,content:[{type:'text',text:(e instanceof BuildError||e instanceof StudyError)?e.message:'asset_check_failed'}]};
        }
    });
}
class BuildError extends Error{}
const fixtures={
    flask:{source:'flask.blend',hash:'ed85b529d36d6a7d831781789801c3edb6031e6f35f3406f425e415aaa968f05',part:'PROP_Flask_A_Vessel',band:[.217,.3,.335],height:523,sockets:['Socket_Neck','Socket_Base']},
    lantern:{source:'lantern.blend',hash:'6be54cdc49492acdaba09a9f5391863decb7ad82d49b087e08f2c1514ed26dae',part:'PROP_Lantern_A_Crown',band:[.30,.314,.371],height:527,sockets:['Socket_Hang','Socket_Light']}
};
import {createHash} from 'node:crypto';
const digest=data=>createHash('sha256').update(data).digest('hex');
function prepareEngine(dir,width=640,height=640){
    const file=f=>path.join(dir,f);
    fs.writeFileSync(file('project.godot'),'config_version=5\n[display]\nwindow/size/viewport_width='+width+'\nwindow/size/viewport_height='+height+'\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n');
    fs.copyFileSync(path.join(root,'blender','inspect.gd'),file('engine.gd'));
}
async function checkEngine(dir){
    await run(env.GODOT_EXE,[...(capture?['--position','-2000,-2000','--audio-driver','Dummy']:['--headless']),
        '--path',dir,'--quit-after','120','--script','res://engine.gd'],dir,'godot');
}
// The editor sees only our GLB, script and blank project. Never import the adjacent .blend files.
async function checkImport(dir){
    const project=path.join(dir,'imported');
    fs.mkdirSync(project);
    prepareEngine(project);
    fs.copyFileSync(path.join(dir,'model.glb'),path.join(project,'model.glb'));
    const args=['--headless','--path',project];
    await run(env.GODOT_EXE,[...args,'--import'],project,'godot_import');
    await run(env.GODOT_EXE,[...args,'--script','res://engine.gd','--','--imported'],project,'godot_editor');
    return JSON.parse(fs.readFileSync(path.join(project,'engine.json'),'utf8'));
}
const settings={asset:z.enum(['flask','lantern']),finish:z.enum(['original','jade','crimson','indigo']),flare_pct:z.number().int().min(0).max(10)};
const views=['studio',...(capture?['godot','distance']:[])];
const angles=['front','front_right','right','back_right','back','back_left','left','front_left'];
const studyViews=capture?[...views,...angles]:views;
register('blender_brief','List approved model parts and limits.',{},false,()=>[{
    enabled,capture,views,studyViews,finishes,review:enabled,lineup:enabled&&capture,remaining:left,parts:Object.values(fixtures).map(f=>f.part),
    instructions:'Render original with flare_pct 0 for comparison. Change one finish or widen the shoulder or eaves by up to 10 percent. Inspect at gameplay distance.',
    library:[...library.values()].map(({id,slots,triangles,surfaces})=>({id,slots,triangles,surfaces})),
    study:enabled&&library.size?'Call blender_study with asset alone first. Inspect original.islands and compare each revision using blender_view.':undefined,
    families,styles:[...styles.values()],references:[...refs.keys()],
    recipes:[...recipes.values()].map(({id,spec})=>({id,asset:spec.asset})),
    previous:[...runs.keys()]
}]);
register('blender_view','Retrieve one image of a successful revision in this session.',{
    revision:z.string().regex(/^pass-[a-zA-Z0-9]{6}$/),view:z.enum([...studyViews,...lightViews,'detail','profile','portrait','lineup','dusk'])
},false,({revision,view})=>{
    if(!runs.has(revision)||!runs.get(revision).views.includes(view))throw new BuildError('unknown_revision');
    return [runs.get(revision),[path.join(output,revision,view+'.png')]];
});
async function run(exe,args,cwd,stage){
    if(!exe||!path.isAbsolute(exe))throw new BuildError('missing_'+stage);
    const childEnv={PATH:env.PATH,SystemRoot:env.SystemRoot,APPDATA:cwd,LOCALAPPDATA:cwd,
        USERPROFILE:cwd,TEMP:cwd,TMP:cwd,HOME:cwd};
    try {
        const {stdout,stderr}=await promisify(execFile)(fs.realpathSync.native(exe),args,
            {cwd,env:childEnv,timeout:['fit_display','prepare'].includes(stage)?240000:90000,maxBuffer:512000,windowsHide:true});
        if(/SCRIPT ERROR:|^ERROR:|Traceback \(most recent call last\)/m.test(stdout+stderr)){
            throw new Error('diagnostics');
        }
    }catch(e){

        throw new BuildError(stage+'_failed');
    }
}
async function build(spec){
    if(busy||left===0)throw new BuildError('busy_or_session_limit');
    busy=true;left--;
    try{
        const fixture=fixtures[spec.asset];
        const source=fs.readFileSync(path.join(root,'fixtures',fixture.source));
        if(createHash('sha256').update(source).digest('hex')!==fixture.hash)throw new BuildError('source_changed');
        const dir=fs.mkdtempSync(path.join(output,'pass-'));
        const revision=path.basename(dir);
        const file=f=>path.join(dir,f);
        const get=f=>JSON.parse(fs.readFileSync(file(f),'utf8'));
        prepareEngine(dir);
        fs.writeFileSync(file('source.blend'),source,{flag:'wx'});
        await run(env.BLENDER_EXE,['--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
            '--python',path.join(root,'blender','revise.py'),'--',JSON.stringify({...spec,part:fixture.part,band:fixture.band})],dir,'blender');
        await checkEngine(dir);
        const mesh=get('mesh.json'), engine=get('engine.json');
        const problems=[];
        if(engine.triangles!==mesh.triangles||!mesh.triangles)problems.push('triangle_mismatch');
        if(engine.triangles>5500)problems.push('triangle_budget');
        if(engine.meshes!==1||engine.surfaces>6)problems.push('surface_budget');
        if(!engine.uv)problems.push('missing_uv');
        if(engine.base_mm!==0||Math.abs(engine.height_mm-fixture.height)>5)problems.push('scale_or_pivot');
        for(const socket of fixture.sockets)if(!engine.sockets.includes(socket))problems.push('missing_'+socket);
        for(const [name,p] of Object.entries(mesh.parts))if(p.open_edges||p.degenerate||!p.uv)problems.push('check_'+name);
        for(const view of views)if(!fs.existsSync(file(view+'.png')))problems.push('missing_'+view);
        const report={revision,spec,sharedBefore:mesh.shared_before,changed:mesh.changed,protectedCount:Object.keys(mesh.after).length-mesh.changed.length,blender:mesh.blender,engine,problems,passed:!problems.length,views,glbHash:digest(fs.readFileSync(file('model.glb'))),
            note:'Technical checks only. Inspect the returned studio image and compare with the game view before choosing.'};
        if(!problems.length)runs.set(revision,report);
        fs.writeFileSync(file('review.json'),JSON.stringify(report,null,2));
        return [report,problems.length?[]:[file('studio.png')]];
    }finally{busy=false}
}
if(enabled)register('blender_revise','Revise one approved part in a fresh copy. Reopen, verify unchanged parts, export and test in Godot.',
    settings,true,build);

// The operator chooses trusted local files. MCP callers only see aliases and approved slots.
const library=readLibrary(env.BLENDER_LIBRARY);
const {styles,recipes,refs}=catalogues(env,library);
if(enabled&&!env.BLENDER_OUTPUT)throw new Error('private_output_required');
if(env.BLENDER_OUTPUT&&!path.isAbsolute(env.BLENDER_OUTPUT))throw new Error('absolute_output_required');
const output=enabled?fs.realpathSync.native(env.BLENDER_OUTPUT):null;
if(enabled&&(!fs.statSync(output).isDirectory()||output===path.parse(output).root))throw new Error('private_directory_required');
async function study(spec){
    if(busy||left===0)throw new BuildError('busy_or_session_limit');
    const generated=Object.hasOwn(families,spec.generator);
    const item=generated?{...families[spec.generator],slots:spec.finishes.map(f=>f.material),
        sha256:['design.py',spec.generator==='voyager'?'chest.py':'market.py','match.py','profiles.py']
            .reduce((digest,name)=>digest.update(fs.readFileSync(path.join(root,'blender',name))),
                createHash('sha256').update(spec.generator)).digest('hex')}:library.get(spec.asset);
    validateSpec(item,spec);
    const source=generated?null:readPinned(item);
    const reference=generated&&spec.reference?pinnedPng(env.BLENDER_REFERENCES,refs,spec.reference):null;
    const side=generated&&spec.side_reference?pinnedPng(env.BLENDER_REFERENCES,refs,spec.side_reference):null;
    const dir=fs.mkdtempSync(path.join(output,'pass-'));
    const revision=path.basename(dir);
    const file=f=>path.join(dir,f);
    const start=Date.now();
    busy=true;left--;
    try{
        if(source)fs.writeFileSync(file('source.blend'),source,{flag:'wx'});
        if(side)fs.writeFileSync(file('side.png'),side,{flag:'wx'});
        if(reference)fs.writeFileSync(file('reference.png'),reference,{flag:'wx'});
        fs.writeFileSync(file('request.json'),JSON.stringify({...spec,object:item.object,slots:item.slots}));
        prepareEngine(dir);
        await run(env.BLENDER_EXE,['--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
            '--python',path.join(root,'blender','study.py')],dir,'blender');
        const mesh=JSON.parse(fs.readFileSync(file('mesh.json'),'utf8'));
        const blenderMs=Date.now()-start;
        const contact=mesh.contact;
        const detached=contact.detached_details;
        if(detached.length || (spec.require_connected && contact.after!==1)){
            const problems=detached.length?detached.map(index=>'detached_detail:'+index):
                [contact.source_grouped?'too_many_islands':'separate_groups'];
            const report={revision,spec,source:item.sha256,passed:false,problems,contact,
                original:mesh.original,views:[],blenderMs,totalMs:Date.now()-start,
                note:'Export skipped. Indices start at zero. Check the listed parts for surface contact.'};
            fs.writeFileSync(file('review.json'),JSON.stringify(report,null,2));
            return [report];
        }
        await checkEngine(dir);
        const engine=JSON.parse(fs.readFileSync(file('engine.json'),'utf8'));
        const imported=await checkImport(dir);
        const visual=capture?JSON.parse(fs.readFileSync(file('visual.json'),'utf8')):null;
        const views=studyViews;
        const problems=[...evaluate(item,mesh,engine),
            ...evaluate(item,mesh,imported).map(problem=>'editor_'+problem)];
        for(const view of views)if(!fs.existsSync(file(view+'.png')))problems.push('missing_'+view);
        if(visual?.border_pixels)problems.push('distance_clipped');
        if(mesh.design && spec.sample_colour)spec.finishes[0].color=mesh.design.palette[0]??spec.finishes[0].color;
        const report={revision,spec,source:item.sha256,visual,passed:!problems.length,problems,
            frame:mesh.camera,blender:mesh.blender,original:mesh.original,protectedGeometry:mesh.protected_geometry,protectedSlots:mesh.protected_slots,
            engine,imported,contact,glbHash:digest(fs.readFileSync(file('model.glb'))),bake:mesh.bake,design:mesh.design,views,blenderMs,totalMs:Date.now()-start};
        fs.writeFileSync(file('review.json'),JSON.stringify(report,null,2));
        if(report.passed)runs.set(revision,report);
        return [report,problems.length?[]:[file('studio.png')]];
    }finally{busy=false}
}
if(enabled && library.size)register('blender_study',
    'Copy an approved static prop. Omit edits for a baseline including bounds of up to 64 disconnected islands. Colours are sRGB hex. Optional glow sets emission colour and strength. Detail centers and full sizes are XYZ metres, Z up, front -Y, turn in degrees about Y. Accent is brass. Ring and disc face front, band and pin are vertical. Round shapes and X-axis sweeps (roof, beam, cord) accept 8, 12 or 16 segments. Sweeps use rise in metres at both ends, taper as end size multiplier. Roof ridge is the flat top fraction of depth. Bevel on boxes is in metres. Added parts must intersect the source directly or via other additions. Set require_connected for one surface group across the entire prop.',
    studyFields,true,study);

if(enabled)register('blender_design',
    'Create an editable static prop. See blender_brief for family, style, triangle budgets and pinned PNG IDs. Pass reference for the front and optionally side_reference for the right side. Fits height and depth from silhouettes. Optionally sample board colour. Bake UV textures by default.',
    designFields,true,options=>study(designSpec(options,styles)));
if(enabled&&recipes.size)register('blender_recipe','Build an operator-approved prop design. Use blender_brief for IDs.',
    {id:z.string().min(1).max(40)},true,({id})=>{
        if(!recipes.has(id))throw new StudyError('unknown_recipe');
        return study(recipes.get(id).spec);
    });
if(enabled&&capture)register('blender_refine',
    'Re-render a successful generated design up to twice to approach target gameplay luma (0.2 to 0.75). Uses reference mean when available. Keeps every revision, recommends the smallest measured error and returns its game view.',
    {revision:z.string().regex(/^pass-[a-zA-Z0-9]{6}$/), target_luma:z.number().min(.2).max(.75).optional(),
        attempts:z.number().int().min(1).max(2).default(1)},true,async ({revision,target_luma,attempts})=>{
        const original=runs.get(revision);
        if(!Object.hasOwn(families,original?.spec?.generator)||!original.design||!original.visual)throw new BuildError('design_required');
        if(busy||left<attempts)throw new BuildError('busy_or_session_limit');
        const target=target_luma??Math.min(.75,Math.max(.2,original.design.reference_luma??.43));
        const score=r=>Math.abs(r.visual.luma-target)+r.visual.white_fraction;
        const history=[];
        const log=r=>history.push({revision:r.revision,visual:r.visual,error:score(r)});
        let best=original;
        log(original);
        for(let i=0;i<attempts && score(best)>.008;i++){
            const updated=structuredClone(best.spec);
            updated.sample_colour=false;
            const gain=Math.max(.68,Math.min(1.44,1+(target-best.visual.luma)*2.4/(i+1)));
            for(const finish of updated.finishes){
                if(finish.glow)continue;
                finish.color='#'+finish.color.slice(1).match(/../g).map(s=>
                    Math.min(255,Math.round(parseInt(s,16)*gain)).toString(16).padStart(2,'0')).join('');
            }
            const [trial]=await study(updated);
            if(!trial.passed){history.push({revision:trial.revision,problems:trial.problems});break}
            log(trial);
            if(score(trial)<score(best))best=trial;
        }
        const report={passed:true,target,history,chosen:best.revision,improved:best!==original,
            note:'Luma and clipping only. Review colour, form and style before accepting.'};
        if(history.length>1)fs.writeFileSync(path.join(output,history.at(-1).revision,'refinement.json'),JSON.stringify(report,null,2),{flag:'wx'});
        return [report,[path.join(output,best.revision,'godot.png')]];
    });
if(enabled)register('blender_review',
    'Check 1 to 4 successful session models against triangle, surface and size limits. Returns signed changes from the first revision, editor coverage and optionally the same view for each model. No build cost.',
    reviewFields,false,spec=>{
        if(new Set(spec.revisions).size!==spec.revisions.length)throw new BuildError('duplicate_revision');
        const models=spec.revisions.map(id=>{
            const model=runs.get(id);
            if(!model?.glbHash || !model.engine?.bounds_mm)throw new BuildError('model_required');
            const file=path.join(output,id,'model.glb');
            const stat=fs.lstatSync(file);
            if(!stat.isFile()||stat.nlink!==1||stat.size>32*1024*1024||fs.realpathSync.native(file)!==file||
                digest(fs.readFileSync(file))!==model.glbHash)throw new BuildError('export_changed');
            return model;
        });
        const report=review(spec,models);
        if(spec.view&&!report.common_views.includes(spec.view))throw new BuildError('view_unavailable');
        return [report,spec.view?models.map(m=>path.join(output,m.revision,spec.view+'.png')):[]];
    });

if(enabled)registerPreparation({register,runs,root,output,env,refs,capture,studyViews,prepareEngine,checkEngine,
    checkImport,run,digest,BuildError,begin(){
        if(busy||!left)throw new BuildError('busy_or_session_limit');
        busy=true;left--;
    },end(){busy=false}});

if(enabled&&capture)register('blender_lineup',
    'Render 2 to 4 distinct successful model revisions from this session side by side in Godot in daylight and at dusk. The floor grid is one metre. Preserves relative size. Costs one build.',
    {revisions:z.array(z.string().regex(/^pass-[a-zA-Z0-9]{6}$/)).min(2).max(4)},true,async ({revisions})=>{
        if(busy||!left)throw new BuildError('busy_or_session_limit');
        if(new Set(revisions).size!==revisions.length)throw new BuildError('duplicate_revision');
        const models=revisions.map(revision=>{
            const run=runs.get(revision);
            if(!run?.glbHash||!run.engine?.bounds_mm)throw new BuildError('model_required');
            const file=path.join(output,revision,'model.glb');
            const st=fs.lstatSync(file);
            if(!st.isFile()||st.nlink!==1||st.size>32*1024*1024||fs.realpathSync.native(file)!==file)
                throw new BuildError('invalid_export');
            const bytes=fs.readFileSync(file);
            if(digest(bytes)!==run.glbHash)throw new BuildError('export_changed');
            return {bytes,info:{revision,asset:run.spec.asset,style:run.spec.style,
                triangles:run.engine.triangles,surfaces:run.engine.surfaces,bounds_mm:run.engine.bounds_mm}};
        });
        const dir=fs.mkdtempSync(path.join(output,'pass-'));
        const revision=path.basename(dir);
        const file=f=>path.join(dir,f);
        busy=true;left--;
        try{
            const entries=models.map(m=>m.info);
            models.forEach(({bytes},i)=>fs.writeFileSync(file('piece'+i+'.glb'),bytes,{flag:'wx'}));
            fs.writeFileSync(file('lineup.json'),JSON.stringify(entries));
            prepareEngine(dir,1600,900);
            fs.copyFileSync(path.join(root,'blender','lineup.gd'),file('engine.gd'));
            await checkEngine(dir);
            const views=['lineup','dusk'];
            for(const view of views){
                const pic=fs.readFileSync(file(view+'.png'));
                if(pic.readUInt32BE(16)!==1600||pic.readUInt32BE(20)!==900)throw new BuildError('bad_lineup');
            }
            const result={revision,passed:true,views,entries,review:'collection.html',triangles:entries.reduce((n,r)=>n+r.triangles,0),
                note:'Real scale. One metre grid. Lighting changes only. Check silhouettes and materials at dusk.'};
            gallery(output,result,runs);
            fs.writeFileSync(file('review.json'),JSON.stringify(result,null,2));
            runs.set(revision,result);
            return [result,views.map(v=>file(v+'.png'))];
        }finally{busy=false}
    });
await server.connect(new StdioServerTransport(process.stdin,process.stdout));
