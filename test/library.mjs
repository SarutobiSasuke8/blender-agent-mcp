import path from 'node:path';
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport,getDefaultEnvironment} from '@modelcontextprotocol/client/stdio';

const {GODOT_EXE,BLENDER_EXE,BLENDER_LIBRARY,BLENDER_OUTPUT,CAPTURE='1'}=process.env;
const client=new Client({name:'asset-study',version:'0.4.0'});
const requests=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
assert.ok(Array.isArray(requests)&&requests.length>0&&requests.length<=8);
assert.ok(BLENDER_LIBRARY&&BLENDER_OUTPUT);
await client.connect(new StdioClientTransport({
    command:process.execPath,args:[path.resolve(import.meta.dirname,'../src/stdio.mjs')],
    env:{...getDefaultEnvironment(),GODOT_EXE,BLENDER_EXE,BLENDER_LIBRARY,BLENDER_OUTPUT,CAPTURE,ALLOW_WRITES:'1'}
}));
const call=(name,args={})=>client.callTool({name,arguments:args},{timeout:390000});
try {
    const brief=(await call('blender_brief')).structuredContent;
    assert.ok(brief.library.length);
    assert.ok((await client.listTools()).tools.some(t=>t.name==='blender_study'));
    const id=brief.library[0].id;
    const finish={material:brief.library[0].slots[0],color:'#FFFFFF'};
    for(const bad of [{file:'alternate.blend'},{asset:'../invalid'},{finishes:[finish,finish]},
                       {finishes:[{...finish,material:'Accent'}]},{details:[{shape:'script'}]}]){
        assert.ok((await call('blender_study',{asset:id,...bad})).isError);
    }
    assert.equal((await call('blender_brief')).structuredContent.remaining,brief.remaining);
    for(const request of requests){
        const result=await call('blender_study',request);
        assert.ok(!result.isError,result.content[0].text);
        const report=result.structuredContent;
        const {revision,engine,original,views,totalMs}=report;
        assert.ok(report.passed&&report.imported.triangles===engine.triangles&&original.islands.count&&report.protectedGeometry);
        assert.deepEqual(report.contact.detached_details,[]);
        if(request.require_connected)assert.equal(report.contact.after,1);
        assert.deepEqual(views,brief.studyViews);
        assert.equal(views.length,CAPTURE==='1'?11:1);
        for(const view of views){
            const response=await call('blender_view',{revision,view});
            const data=Buffer.from(response.content[1].data,'base64');
            assert.equal(data.toString('hex',0,8),'89504e470d0a1a0a');
            assert.deepEqual(data,fs.readFileSync(path.join(BLENDER_OUTPUT,revision,view+'.png')));
        }
        console.log(request.asset,revision,engine.triangles,engine.surfaces,totalMs,'ms');
    }
} finally { await client.close(); }
