import fs from 'node:fs';
import path from 'node:path';
import {randomInt} from 'node:crypto';
import {z} from 'zod';

const sample=z.strictObject({revision:z.string().regex(/^pass-[a-zA-Z0-9]{6}$/),label:z.string().min(1).max(64)});
const format=z.array(z.strictObject({title:z.string().min(1).max(64),brief:z.string().min(1).max(240),
    options:z.array(sample).min(2).max(3)})).min(1).max(8);
const [manifest,destination]=process.argv.slice(2);
const groups=format.parse(JSON.parse(fs.readFileSync(manifest,'utf8')));
const base=fs.realpathSync(process.env.BLENDER_OUTPUT);
const basics=['distance','godot','studio'];
const angles=['front','front_right','right','back_right','back','back_left','left','front_left'];
for(const group of groups){
    let identity;
    let orbit;
    const seen=new Set();
    for(const entry of group.options){
        const {revision}=entry;
        const dir=path.join(base,revision);
        const read=name=>{
            const file=path.join(dir,name);
            if(fs.realpathSync.native(file)!==file)throw Error('Expected local pass files');
            return fs.readFileSync(file);
        };
        const report=JSON.parse(read('review.json'));
        const mesh=JSON.parse(read('mesh.json'));
        if(!report.passed||!report.source||report.revision!==revision||!mesh.camera||
            !report.protectedGeometry||seen.has(revision))throw Error('Expected distinct successful studies');
        const complete=angles.every(v=>report.views.includes(v));
        if(orbit!==undefined&&orbit!==complete)throw Error('Use matching camera sets');
        orbit=complete;
        const views=orbit?[...basics,...angles]:basics;
        const detail=orbit&&report.views.includes('detail');
        if(detail)views.push('detail');
        const key=JSON.stringify([detail,report.source,report.protectedGeometry,report.engine.engine,report.blender,mesh.camera]);
        if(identity&&key!==identity)throw Error('Source, geometry, camera or engine mismatch');
        identity=key;
        seen.add(revision);
        entry.triangles=report.engine.triangles;
        entry.surfaces=report.engine.surfaces;
        entry.pictures=views.map(view=>{
            const bytes=read(view+'.png');
            const side=view==='distance'?160:view==='detail'?1024:detail&&view==='studio'?960:640;
            if(bytes.toString('hex',0,8)!=='89504e470d0a1a0a'||bytes.readUInt32BE(16)!==side||
               bytes.readUInt32BE(20)!==side)throw Error('Unexpected image');
            return 'data:image/png;base64,'+bytes.toString('base64');
        });
    }
    for(let i=group.options.length-1;i>0;i--){
        const j=randomInt(i+1);
        [group.options[i],group.options[j]]=[group.options[j],group.options[i]];
    }
}
const template=fs.readFileSync(path.join(import.meta.dirname,'review.html'),'utf8');
const data=JSON.stringify(groups).replaceAll('<','\\u003c');
fs.writeFileSync(destination,template.replace('/*ROWS*/',()=>data),{flag:'wx'});
