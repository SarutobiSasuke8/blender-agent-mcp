import fs from 'node:fs';
import path from 'node:path';

function picture(dir,view){
    const file=path.join(dir,view+'.png');
    const st=fs.lstatSync(file);
    if(!st.isFile()||st.nlink!==1||st.size>8*1024*1024||fs.realpathSync.native(file)!==file)
        throw new Error('invalid_capture');
    const bytes=fs.readFileSync(file);
    if(bytes.toString('hex',0,8)!=='89504e470d0a1a0a')throw new Error('invalid_png');
    return 'data:image/png;base64,'+bytes.toString('base64');
}

// Reports are from this server's in-memory session. Never accept caller paths.
export function gallery(output,report,runs){
    const file=f=>path.join(output,report.revision,f);
    const images=r=>Object.fromEntries(r.views.map(v=>[v,picture(path.join(output,r.revision),v)]));
    const collection={name:'Collection',pics:images(report),triangles:report.triangles,
        surfaces:report.entries.reduce((n,r)=>n+r.surfaces,0)};
    const cards=report.entries.map(entry=>{
        const {revision,asset,triangles,surfaces,bounds_mm:b}=entry;
        const name=asset[0].toUpperCase()+asset.slice(1).replaceAll('_',' ');
        const size=[0,2,1].map(i=>((b[i+3]-b[i])/1000).toFixed(2)).join(' × ')+' m (W × D × H)';
        return {revision,name,triangles,surfaces,size,pics:images(runs.get(revision))};
    });
    const data=JSON.stringify([collection,...cards]).replaceAll('<','\\u003c');
    const template=fs.readFileSync(path.join(import.meta.dirname,'gallery.html'),'utf8');
    fs.writeFileSync(file('collection.html'),template.replace('/*BUNDLE*/',()=>data),{flag:'wx'});
}
