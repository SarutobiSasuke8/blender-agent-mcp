import fs from 'node:fs';
import os from 'node:os';
import {execFileSync} from 'node:child_process';
import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport,getDefaultEnvironment} from '@modelcontextprotocol/client/stdio';
import path from 'node:path';
import assert from 'node:assert/strict';
const BLENDER_OUTPUT=fs.mkdtempSync(path.join(os.tmpdir(),'blender-fixtures-'));
const base={asset:'flask',finish:'original',flare_pct:0};
for(const enabled of [false,true]){
    const client=new Client({name:'art-test',version:'0.1.0'});
    const {GODOT_EXE,BLENDER_EXE,CAPTURE='0'}=process.env;
    const t=new StdioClientTransport({command:process.execPath,args:[path.join(import.meta.dirname,'..','src','stdio.mjs')],
        env:{...getDefaultEnvironment(),GODOT_EXE,BLENDER_EXE,CAPTURE,ALLOW_WRITES:enabled?'1':'0',BLENDER_OUTPUT}});
    await client.connect(t);
    const call=(name,args={})=>client.callTool({name,arguments:args},{timeout:210000});
    try{
        const tools=(await client.listTools()).tools;
        assert.equal(tools.length,enabled?(CAPTURE==='1'?8:6):2);
        assert.equal((await call('blender_brief')).structuredContent.enabled,enabled);
        assert.ok((await call('blender_view',{revision:'pass-Abc123',view:'studio'})).isError);
        if(!enabled){await assert.rejects(call('blender_design',{}),/not found/);await assert.rejects(call('blender_revise',base),/not found/);continue;}
        assert.equal((await call('blender_design',{style:'unknown'})).isError,true);
        assert.equal((await call('blender_design',{scale:99})).isError,true);
        assert.equal((await call('blender_design',{reference:'unknown'})).isError,true);
        if(CAPTURE==='1')assert.ok((await call('blender_lineup',{revisions:['pass-000000','pass-111111']})).isError);
        for(const args of [{family:'unknown'},{resolution:2048},{wear:1.5},{side_reference:'side'},{wear:.5,bake:false}])
            assert.ok((await call('blender_design',args)).isError);
        for(const invalid of [{flare_pct:11},{filename:'out.blend'},{finish:'other'}])
            assert.ok((await call('blender_revise',{...base,...invalid})).isError);
        for(const options of (process.argv.length>2?process.argv.slice(2).map(s=>JSON.parse(s)):[{},{finish:'jade'},{finish:'crimson',flare_pct:8},{asset:'lantern',finish:'indigo',flare_pct:6}])){
            const result=await call('blender_revise',{...base,...options});
            if(result.isError)console.log(result.content[0].text);
            assert.ok(!result.isError);
            assert.equal(result.content[1].type,'image');
            const target=options.asset==='lantern'?'PROP_Lantern_A_Crown':'PROP_Flask_A_Vessel';
            const changed=(options.finish&&options.finish!=='original')||options.flare_pct;
            assert.deepEqual(result.structuredContent.changed,changed?[target]:[]);
            assert.ok(result.structuredContent.sharedBefore.length>1);
            assert.equal(result.structuredContent.protectedCount,changed?6:7);
            const {revision,views}=result.structuredContent;
            for(const view of views){
                const image=(await call('blender_view',{revision,view})).content[1];
                assert.equal(image.type,'image');
                assert.equal(Buffer.from(image.data,'base64').toString('hex',0,8),'89504e470d0a1a0a');
            }
            const prior=(await call('blender_brief',{})).structuredContent.remaining;
            const report=await call('blender_review',{revisions:[revision],max_triangles:1,view:'studio',require_editor:true});
            assert.equal(report.structuredContent.within_budget,false);
            assert.equal(report.structuredContent.rows[0].issues[0].over,result.structuredContent.engine.triangles-1);
            assert.equal(report.content[1].data,result.content[1].data);
            assert.ok((await call('blender_review',{revisions:[revision,revision]})).isError);
            assert.ok((await call('blender_review',{revisions:[revision],view:'../studio'})).isError);
            assert.equal((await call('blender_brief',{})).structuredContent.remaining,prior);
            console.log('Verified review and all views',revision);
        }
    }finally{await client.close()}
}
for(const script of ['contact.py','profiles.py','match.py'])execFileSync(process.env.BLENDER_EXE,['--background','--factory-startup','--disable-autoexec',
    '--python-exit-code','1','--python',path.join(import.meta.dirname,script)],
    {windowsHide:true,timeout:90000,stdio:'inherit'});

// Keep fault injection in a separate Blender process, outside the server API.
const cwd=fs.mkdtempSync(path.join(os.tmpdir(),'blender-material-test-'));
try {
    execFileSync(process.env.BLENDER_EXE,['--background','--factory-startup','--disable-autoexec',
        '--python-exit-code','1','--python',path.join(import.meta.dirname,'protected_material.py')],
        {cwd,windowsHide:true,timeout:90000,stdio:'inherit',
         env:{...getDefaultEnvironment(),USERPROFILE:cwd,HOME:cwd,APPDATA:cwd,LOCALAPPDATA:cwd}});
} finally {
    for(const name of ['model.blend','source.blend']){
        const file=path.join(cwd,name);
        if(fs.existsSync(file))fs.unlinkSync(file);
    }
}
