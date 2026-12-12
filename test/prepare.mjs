import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport,getDefaultEnvironment} from '@modelcontextprotocol/client/stdio';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';

const client=new Client({name:'prepare-check',version:'1.3.0'});
const {GODOT_EXE,BLENDER_EXE,BLENDER_OUTPUT,CAPTURE='0'}=process.env;
const transport=new StdioClientTransport({command:process.execPath,args:[path.resolve(import.meta.dirname,'../src/stdio.mjs')],
    env:{...getDefaultEnvironment(),GODOT_EXE,BLENDER_EXE,BLENDER_OUTPUT,CAPTURE,ALLOW_WRITES:'1'}});
const call=(name,args)=>client.callTool({name,arguments:args},{timeout:420000});
const glb=id=>path.join(BLENDER_OUTPUT,id,'model.glb');
const hash=id=>createHash('sha256').update(fs.readFileSync(glb(id))).digest('hex');
try{
    await client.connect(transport);
    const src=await call('blender_revise',{asset:'flask',finish:'crimson',flare_pct:5});
    assert.ok(!src.isError,src.content[0].text);
    const source=src.structuredContent;
    const revision=source.revision;
    const spec={revision,layers:[{material:'M_Flask_Gold',finish:'antique_brass'}]};
    assert.ok((await call('blender_prepare',{...spec,path:'.'})).isError);
    const made=await call('blender_prepare',spec);
    assert.ok(!made.isError,made.content[0].text);
    const r=made.structuredContent;
    assert.equal(hash(revision),source.glbHash);
    assert.notEqual(hash(r.revision),source.glbHash);
    assert.deepEqual(r.packed.sockets.sort(),source.engine.sockets.sort());
    assert.equal(r.views.length,CAPTURE==='1'?16:2);
    assert.ok(r.packed.ray_hit);
    assert.equal(r.engine.triangles,r.packed.triangles);
    assert.ok(r.packed.lowest_triangles<=r.packed.triangles);
    assert.equal(fs.existsSync(path.join(BLENDER_OUTPUT,r.revision,'standalone','model.glb')),false);
    assert.ok((await call('blender_prepare',{revision:r.revision})).isError);
    if(CAPTURE==='1'){
        const html=fs.readFileSync(path.join(BLENDER_OUTPUT,r.revision,r.review),'utf8');
        assert.equal(r.review,'scene.html');
        assert.ok(!html.includes('DATA_HERE')&&html.includes('data:image/png;base64,'));
        for(const view of ['candle','lowest','moonlight','daylight']){
            const shown=await call('blender_view',{revision:r.revision,view});
            assert.equal(shown.content[1].type,'image');
        }
    }
    const report=await call('blender_review',{revisions:[revision,r.revision]});
    assert.equal(report.structuredContent.rows[1].lowest_triangles,r.packed.lowest_triangles);
    console.log('Verified',revision,r.revision,r.views.length,'views',r.packed);
}finally{await client.close()}
