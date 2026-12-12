import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';
import {z} from 'zod';
import {catalog,readPinned,readLibrary,evaluate,validateSpec,studyFields} from '../src/study.mjs';

const item={id:'gate',slots:['Roof'],file:'Gate.blend',object:'Gate',
    triangles:1200,surfaces:2,sha256:createHash('sha256').update('sample').digest('hex')};
const schema=z.strictObject(studyFields);
test('catalog rejects traversal, devices, duplicate aliases and reserved slot',()=>{
    for(const changes of [{file:'../Gate.blend'},{file:'CON.blend'},{id:'a/b'},{slots:['Accent']},
        {slots:['a','a']},{sha256:'bad'},{triangles:50001},{code:'unsafe'}]){
        assert.equal(catalog.safeParse([{...item,...changes}]).success,false);
    }
    assert.throws(()=>catalog.parse([item,item]));
    assert.throws(()=>readLibrary('relative.json'));
    assert.equal(readLibrary().size,0);
});
test('copy is pinned to the bytes even after catalog load',t=>{
    const temp=fs.mkdtempSync(path.join(os.tmpdir(),'asset-study-'));
    const manifest=path.join(temp,'catalog.json'),file=path.join(temp,item.file);
    t.after(()=>{fs.unlinkSync(file);fs.unlinkSync(manifest);fs.rmdirSync(temp)});
    fs.writeFileSync(manifest,JSON.stringify([item]));
    fs.writeFileSync(file,'sample');
    const entry=readLibrary(manifest).get('gate');
    assert.equal(readPinned(entry).toString(),'sample');
    fs.writeFileSync(file,'edited');
    assert.throws(()=>readPinned(entry),/source_changed/);
});
test('only authorised materials and bounded details',()=>{
    const detail={shape:'ring',center:[0,0,1],size:[1,.01,1],material:'Accent'};
    const finish={material:'Roof',color:'#bA1200',glow:{color:'#bb1122',strength:.5}};
    const parse=opts=>schema.parse({asset:'gate',...opts});
    const spec=parse({finishes:[finish],details:[detail]});
    validateSpec(item,spec);
    const check=changes=>validateSpec(item,parse({details:[{...detail,...changes}]}));
    for(const shape of ['beam','roof','cord'])check({shape,rise:.2,taper:.8,segments:12});
    check({shape:'roof',ridge:.45});
    check({shape:'box',bevel:.002});
    assert.throws(()=>check({shape:'star',rise:0}),/invalid_profile/);
    assert.throws(()=>check({shape:'beam',rise:.6}),/invalid_rise/);
    assert.throws(()=>check({shape:'beam',ridge:.5}),/invalid_ridge/);
    assert.throws(()=>check({shape:'box',bevel:.005}),/invalid_bevel/);
    assert.throws(()=>check({shape:'cord',bevel:.001}),/invalid_bevel/);
    assert.throws(()=>check({shape:'roof',taper:0}));
    assert.throws(()=>check({shape:'beam',segments:5000}));
    assert.equal(spec.details[0].turn,0);
    assert.equal(spec.require_connected,false);
    validateSpec(item,parse({details:[{...detail,segments:8}],require_connected:true}));
    assert.throws(()=>parse({details:[{...detail,segments:9}]}));
    assert.throws(()=>validateSpec(item,parse({details:[{...detail,shape:'star',segments:8}]})),/invalid_segments/);
    assert.throws(()=>validateSpec(undefined,spec),/unknown_asset/);
    assert.throws(()=>validateSpec(item,parse({details:[{...detail,material:'Stone'}]})),/invalid_detail/);
    assert.throws(()=>validateSpec(item,parse({finishes:[finish,finish]})),/invalid_finish/);
    for(const changes of [{path:'anything'},{details:Array(65).fill(detail)},
        {details:[{...detail,size:[0,1,1]}]},{finishes:[{...finish,glow:{...finish.glow,strength:4}}]}]){
        assert.throws(()=>parse(changes));
    }
});
const mat={name:'Roof',rgb:[.05,.14,.4],emission:[0,0,0],roughness:.5,metallic:.3};
const mesh={triangles:800,bounds_mm:[-1,0,-1,1,500,1],materials:[mat],open_edges:0,degenerate:0};
const engine={...mesh,meshes:1,uv:true,surfaces:1};
test('import differences and topology violations block acceptance',()=>{
    assert.deepEqual(evaluate(item,mesh,engine),[]);
    for(const [key,change] of Object.entries({triangle_budget:{triangles:1201},triangle_mismatch:{triangles:1},
        surface_budget:{surfaces:3},uv_missing:{uv:false},material_count:{materials:[]},engine_bounds:{bounds_mm:[-1,0,-1,1,503,1]}})){
        assert.ok(evaluate(item,mesh,{...engine,...change}).includes(key));
    }
    for(const change of [{name:'Other'},{roughness:.55},{metallic:.4},{rgb:[.2,.14,.4]},{emission:[0,.1,0]},{rgb:[]}]){
        assert.ok(evaluate(item,mesh,{...engine,materials:[{...mat,...change}]}).includes('material_drift:Roof'));
    }
    for(const key of ['degenerate','open_edges'])assert.ok(evaluate(item,{...mesh,[key]:1},engine).includes('topology'));
});
