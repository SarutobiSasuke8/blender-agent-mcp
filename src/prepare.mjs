import fs from 'node:fs';
import path from 'node:path';
import {z} from 'zod';
import {pinnedPng} from './design.mjs';

export const finishes=['burnished_steel','blued_steel','antique_brass','walnut','oxblood_leather'];
export const lightViews=['daylight','candle','moonlight','lowest'];
const reference=z.string().regex(/^[a-z][a-z0-9_-]{0,47}$/);
export const prepareFields={
    revision:z.string().regex(/^pass-[a-zA-Z0-9]{6}$/),
    layers:z.array(z.strictObject({
        material:z.string().min(1).max(100),
        finish:z.enum(finishes),
        strength:z.number().min(.05).max(1).default(.8),
        wear:z.number().min(0).max(1).default(.35)
    })).max(4).default([]),
    reference:reference.optional(),side_reference:reference.optional(),
    resolution:z.union([z.literal(512),z.literal(1024)]).default(512),
    collision:z.enum(['box','convex']).default('box')
};
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export function preflight(source,spec){
    if(!source?.passed||!source.glbHash||!source.engine?.bounds_mm)return 'model_required';
    if(source.prepared)return 'use_original_revision';
    if(spec.side_reference&&!spec.reference)return 'front_reference_required';
    if(spec.side_reference&&spec.reference===spec.side_reference)return 'distinct_views_required';
    const names=spec.layers.map(l=>l.material);
    if(new Set(names).size!==names.length)return 'duplicate_material';
    if(names.some(k=>source.engine.materials.filter(m=>m.name===k).length!==1))return 'unknown_material';
}

export function inspect(source,spec,mesh,engine,imported,packed){
    const problems=[];
    const prior=source.engine;
    const selected=new Set(spec.layers.map(l=>l.material));
    const fits=b=>prior.bounds_mm.every((v,i)=>Math.abs(v-b[i])<=2);
    const same=(x,y)=>Math.abs(x-y)<.015;
    const vector=(a,b)=>a.length===b.length&&a.every((x,i)=>same(x,b[i]));
    const full=t=>equal(t,[spec.resolution,spec.resolution]);
    for(const [stage,g] of [['runtime',engine],['editor',imported]]){
        if(!g.uv||g.meshes!==1||g.triangles!==prior.triangles||mesh.triangles!==prior.triangles||
            g.surfaces!==prior.surfaces||!fits(g.bounds_mm)||!equal([...g.sockets].sort(),[...prior.sockets].sort()))
            problems.push(stage+'_geometry');
        for(const m of prior.materials){
            const after=g.materials.find(t=>t.name===m.name);
            if(!after||!vector(after.emission,m.emission))problems.push(stage+'_missing_or_emission:'+m.name);
            else if(selected.has(m.name)){
                if(!full(after.normal)||!after.textures.every(full))problems.push(stage+'_maps:'+m.name);
            }else if(!vector(after.rgb,m.rgb)||!same(after.roughness,m.roughness)||!same(after.metallic,m.metallic)||
                !equal(after.normal,m.normal)||!equal(after.textures,m.textures))problems.push(stage+'_protected:'+m.name);
        }
    }
    if(!fits(packed.bounds_mm)||packed.triangles!==prior.triangles||packed.surface_lods.length!==prior.surfaces)
        problems.push('packed_geometry');
    if(spec.collision==='convex'?(packed.shape!=='ConvexPolygonShape3D'||packed.hull_points<4):
        packed.shape!=='BoxShape3D')problems.push('collision');
    if(!packed.ray_hit)problems.push('collision_probe');
    if(!equal([...packed.sockets].sort(),[...prior.sockets].sort()))problems.push('packed_sockets');
    if(packed.lowest_triangles!==packed.surface_lods.reduce((sum,row)=>
        sum+Math.min(row.triangles,...row.lod_triangles),0))problems.push('lod_total');
    for(const row of packed.surface_lods){
        const m=engine.materials.find(t=>t.name===row.material);
        if(!m||!equal(row.maps,[m.textures[0],m.normal,m.textures[1],m.textures[2]]))problems.push('packed_maps:'+row.material);
        if(row.lod_triangles.some(n=>!Number.isInteger(n)||n<=0||n>=row.triangles))problems.push('lod:'+row.material);
    }
    return problems;
}

function viewer(file,report){
    const {spec,packed,engine,revision}=report;
    const b=packed.bounds_mm;
    const data={asset:spec.asset,revision,finishes:spec.layers,collision:spec.collision,
        size:[b[3]-b[0],b[4]-b[1],b[5]-b[2]].join(' × '),surfaces:engine.surfaces,
        low:packed.lowest_triangles,base:packed.triangles,images:{}};
    for(const key of [...lightViews,'studio','detail','front','right'])
        data.images[key]=fs.readFileSync(file(key+'.png')).toString('base64');
    const template=fs.readFileSync(new URL('./scene.html',import.meta.url),'utf8');
    const payload=JSON.stringify(data).replaceAll('<','\\u003c');
    fs.writeFileSync(file('scene.html'),template.replace('DATA_HERE',()=>payload),{flag:'wx'});
}

export function registerPreparation(ctx){
    const {register,runs,root,output,env,refs,capture,studyViews,prepareEngine,checkEngine,
        checkImport,run,digest,BuildError,begin,end}=ctx;
    register('blender_prepare',
        'Turn a successful session revision into a standalone Godot prop.scn with bounded mesh LODs, static collision and lighting previews. Optional PBR finishes target exact engine.materials names. Compare reference silhouettes using approved front and side PNG IDs. Keeps the base geometry. Costs one build.',
        prepareFields,true,async spec=>{
        const prior=runs.get(spec.revision);
        const reason=preflight(prior,spec);
        if(reason)throw new BuildError(reason);
        const inputs={};
        for(const key of ['reference','side_reference']){
            if(spec[key])inputs[key]=pinnedPng(env.BLENDER_REFERENCES,refs,spec[key]);
        }
        const original=path.join(output,spec.revision,'model.glb');
        const st=fs.lstatSync(original);
        if(!st.isFile()||st.nlink!==1||st.size>32*1024*1024||fs.realpathSync.native(original)!==original)
            throw new BuildError('invalid_export');
        const bytes=fs.readFileSync(original);
        if(digest(bytes)!==prior.glbHash)throw new BuildError('export_changed');
        begin();
        try{
            const dir=fs.mkdtempSync(path.join(output,'pass-'));
            const revision=path.basename(dir);
            const file=f=>path.join(dir,f);
            const json=f=>JSON.parse(fs.readFileSync(file(f),'utf8'));
            const start=Date.now();
            fs.writeFileSync(file('input.glb'),bytes,{flag:'wx'});
            for(const [key,data] of Object.entries(inputs))fs.writeFileSync(file(key+'.png'),data,{flag:'wx'});
            fs.writeFileSync(file('request.json'),JSON.stringify({...spec,source:prior.glbHash,camera:prior.frame}));
            prepareEngine(dir);
            await run(env.BLENDER_EXE,['--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
                '--python',path.join(root,'blender','prepare.py')],dir,'prepare');
            const mesh=json('mesh.json');
            if(fs.statSync(file('model.glb')).size>32*1024*1024)throw new BuildError('export_too_large');
            const glbHash=digest(fs.readFileSync(file('model.glb')));
            if(!spec.layers.length&&glbHash!==prior.glbHash)throw new BuildError('changed_source');
            await checkEngine(dir);
            const engine=json('engine.json');
            const imported=await checkImport(dir);
            const ready=file('ready.gd');
            fs.copyFileSync(path.join(root,'blender','ready.gd'),ready);
            fs.writeFileSync(file('options.json'),JSON.stringify({collision:spec.collision}));
            await run(env.GODOT_EXE,['--headless','--path',dir,'--quit-after','120','--script','res://ready.gd'],dir,'pack');
            const isolated=file('standalone');
            fs.mkdirSync(isolated);
            for(const name of ['project.godot','ready.gd','prop.scn','options.json'])
                fs.copyFileSync(file(name),path.join(isolated,name));
            await run(env.GODOT_EXE,[...(capture?['--position','-2000,-2000','--audio-driver','Dummy']:['--headless']),
                '--path',isolated,'--quit-after','120','--script','res://ready.gd','--','--verify'],isolated,'scene');
            const packed=json('standalone/packed.json');
            const problems=inspect(prior,spec,mesh,engine,imported,packed);
            const views=[...studyViews,'detail'];
            if(capture)for(const view of lightViews){
                views.push(view);
                fs.copyFileSync(file('standalone/'+view+'.png'),file(view+'.png'));
            }
            for(const view of views)if(!fs.existsSync(file(view+'.png')))problems.push('missing_'+view);
            const visual=capture?json('visual.json'):null;
            if(visual?.border_pixels)problems.push('distance_clipped');
            const report={revision,spec:{asset:prior.spec.asset,...spec},source:prior.glbHash,glbHash,
                prepared:true,passed:!problems.length,problems,views,visual,frame:mesh.camera,blender:mesh.blender,
                engine,imported,packed,references:mesh.references,scene:'prop.scn',
                sceneHash:digest(fs.readFileSync(file('prop.scn'))),totalMs:Date.now()-start,
                note:'Static mesh. Keep the parent Blender file for part edits. Lowest forces each surface to its smallest retained index buffer. Review collision and LOD changes in the game.'};
            if(report.passed&&capture){
                viewer(file,report);
                report.review='scene.html';
            }
            fs.writeFileSync(file('review.json'),JSON.stringify(report,null,2));
            if(report.passed)runs.set(revision,report);
            return [report,report.passed?[file('studio.png')]:[]];
        }finally{end()}
    });
}
