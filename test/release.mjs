import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport,getDefaultEnvironment} from '@modelcontextprotocol/client/stdio';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const client=new Client({name:'operator-test',version:'1.0.0'});
let options={...getDefaultEnvironment(),ALLOW_WRITES:'1'};
for(let k of ['GODOT_EXE','BLENDER_EXE','BLENDER_LIBRARY','BLENDER_OUTPUT','BLENDER_REFERENCES','BLENDER_STYLES','BLENDER_RECIPES','CAPTURE'])if(process.env[k])options[k]=process.env[k]
await client.connect(new StdioClientTransport({command:process.execPath,args:[process.argv[2]??path.resolve(import.meta.dirname,'../src/stdio.mjs')],env:options}));
try{
 const call=(name,args)=>client.callTool({name,arguments:args},{timeout:420000})
 console.log((await client.listTools()).tools.map(t=>t.name))
 let brief=(await call('blender_brief',{})).structuredContent;
 console.log(brief.references,brief.recipes,brief.styles.map(p=>p.id));
 let previous;
 const built=[];
 for(let entry of (process.argv[3]?JSON.parse(fs.readFileSync(process.argv[3])):[{args:{style:'tide'}}])){
 if(entry.tool==='blender_refine')entry.args.revision=previous;
 if(entry.tool==='blender_lineup'){
   const revisions=entry.order.map(i=>built[i]);
   const first=revisions[0];
   assert.ok((await call('blender_lineup',{revisions:[first,first]})).isError);
   const res=await call('blender_lineup',{revisions});
   assert.ok(!res.isError,res.content[0].text);
   const {revision,entries,views}=res.structuredContent;
   assert.ok(fs.statSync(path.join(options.BLENDER_OUTPUT,revision,'collection.html')).size>50000);
   console.log('lineup',revision,entries);
   assert.deepEqual(entries.map(row=>row.revision),revisions);
   assert.deepEqual(views,['lineup','dusk']);
   for (const [i,view] of views.entries()){
     const bytes=Buffer.from(res.content[i+1].data,'base64');
     const image=(await call('blender_view',{revision,view})).content[1];
     assert.deepEqual(bytes,Buffer.from(image.data,'base64'));
     assert.deepEqual(bytes,fs.readFileSync(path.join(options.BLENDER_OUTPUT,revision,view+'.png')));
   }
   continue;
 }
 const res=await call(entry.tool||'blender_design',entry.args);
 let r=res.structuredContent;
 if(!r){console.log(res.content[0].text.slice(0,200));process.exitCode=1;continue}
 if(entry.tool==='blender_refine'){
   console.log(r); assert.ok(r.passed&&r.history.length>1);assert.equal(r.chosen,r.history.reduce((a,b)=>a.error<=b.error?a:b).revision);
   assert.deepEqual(Buffer.from(res.content[1].data,'base64'),fs.readFileSync(path.join(options.BLENDER_OUTPUT,r.chosen,'godot.png')));continue;
 }
 previous=r.revision;
 built.push(previous);
 console.log(r.visual,r.revision,r.problems,r.contact?.after,r.engine?.triangles,r.design?{...r.design,candidates:r.design.candidates?.[0]}:null,r.bake)
 if(res.isError){process.exitCode=1;continue}
 assert.ok(r.passed);
 assert.equal(r.views.length,options.CAPTURE==='1'?11:1);
 assert.equal(r.imported.triangles,r.engine.triangles);
 assert.equal(r.imported.surfaces,r.engine.surfaces);
 if(entry.tool==='blender_recipe'&&options.CAPTURE==='1'){
   assert.equal(r.design,null);
   assert.ok((await call('blender_refine',{revision:r.revision})).isError);
   const item=brief.library.find(a=>a.id===r.spec.asset);
   assert.ok(r.engine.triangles<=item.triangles&&r.engine.surfaces<=item.surfaces);
 }
 if(r.design){
   assert.ok(r.engine.triangles<=brief.families[r.design.family].triangles&&r.engine.surfaces===5&&r.contact.after===1);
   if(r.spec.reference){
     const baseline=r.design.candidates[0];
     assert.ok(r.design.best_iou>=baseline.silhouette_iou);
     if(r.spec.side_reference)assert.ok(r.design.best_side_iou>=baseline.side_iou);
   }
   if(r.spec.bake)assert.equal(r.bake.size,r.spec.resolution);
   assert.ok(fs.statSync(path.join(options.BLENDER_OUTPUT,r.revision,'parts.blend')).size>0);
 }
 for(const view of r.views){
 let im=(await call('blender_view',{revision:r.revision,view})).content[1]
 assert.deepEqual(Buffer.from(im.data,'base64'),fs.readFileSync(path.join(options.BLENDER_OUTPUT,r.revision,view+'.png')))
 }
 console.log('verified',r.views.length)
 }
}finally{await client.close()}
