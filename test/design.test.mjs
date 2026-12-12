import {test} from 'node:test';
import assert from 'node:assert/strict';
import {z} from 'zod';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {catalogues,designSpec,designFields,pinnedPng} from '../src/design.mjs';
import {evaluate,studyFields} from '../src/study.mjs';

const schema=z.strictObject(designFields);
test('procedural designs have independent colour, scale and work bounds',()=>{
    const {styles}=catalogues({},new Map());
    for(const style of ['tide','grove','ember']){
        const spec=designSpec(schema.parse({style}),styles);
        assert.equal(spec.finishes.length,5);
        assert.equal(spec.require_connected,true);
        assert.ok(spec.finishes.every(f=>f.texture));
    }
    assert.ok(designSpec(schema.parse({bake:false}),styles).finishes.every(f=>!f.texture));
    for(const arg of [{scale:3},{rounds:3},{reference:'../x'},{file:'script'},{generator:'other'}])
        assert.throws(()=>schema.parse(arg));
    assert.throws(()=>designSpec(schema.parse({style:'missing'}),styles),/unknown_style/);
    assert.throws(()=>designSpec(schema.parse({sample_colour:true}),styles),/reference_required/);
    assert.throws(()=>z.strictObject(studyFields).parse({asset:'gate',generator:'voyager'}));
    assert.throws(()=>z.strictObject(studyFields).parse({asset:'gate',finishes:[{material:'Roof',color:'#440000',texture:'../file'}]}));
});
test('operator references require pinned bytes and bounded PNG dimensions',t=>{
    const temp=fs.mkdtempSync(path.join(os.tmpdir(),'design-'));
    const config=path.join(temp,'refs.json'),file=path.join(temp,'sample.png');
    t.after(()=>{fs.unlinkSync(file);fs.unlinkSync(config);fs.rmdirSync(temp)});
    const data=Buffer.alloc(64);
    data.write('89504e470d0a1a0a','hex');data.write('IHDR',12);
    data.writeUInt32BE(128,16);data.writeUInt32BE(64,20);
    const pin=()=>{
        fs.writeFileSync(file,data);
        fs.writeFileSync(config,JSON.stringify([{id:'sample',sha256:createHash('sha256').update(data).digest('hex')}]));
        return catalogues({BLENDER_REFERENCES:config},new Map()).refs;
    };
    const refs=pin();
    assert.deepEqual(pinnedPng(config,refs,'sample'),data);
    assert.throws(()=>pinnedPng(config,refs,'unknown'),/unknown_reference/);
    data.writeUInt32BE(2049,16);
    const large=pin();
    assert.throws(()=>pinnedPng(config,refs,'sample'),/reference_changed/);
    assert.throws(()=>pinnedPng(config,large,'sample'),/invalid_reference/);
});
test('texture channel loss and wrong map size fail even if factors match',()=>{
    const mat={name:'Boards',rgb:[.5,.1,.2],metallic:0,roughness:.5,emission:[0,0,0]};
    const mesh={triangles:120,bounds_mm:[-1,0,-1,1,1,1],materials:[mat],bake:{materials:['Boards'],size:512}};
    const tex={...mat,rgb:[1,1,1],metallic:1,roughness:1,textures:Array(3).fill([512,512])};
    const check=material=>evaluate({triangles:200,surfaces:1},mesh,{...mesh,meshes:1,surfaces:1,uv:true,materials:[material]});
    assert.deepEqual(check(tex),[]);
    for(const textures of [[],[[],[],[]],[[512,512],[256,512],[512,512]]])
        assert.ok(check({...tex,textures}).includes('texture_missing:Boards'));
});

test('market families, texture options and orthographic view constraints',()=>{
    const {styles}=catalogues({},new Map());
    const parse=opts=>designSpec(schema.parse(opts),styles);
    assert.equal(parse({}).family,'voyager');
    assert.equal(parse({}).resolution,512);
    for(const family of ['stall','beacon','cart','voyager']){
        const s=parse({family,style:'festival',reference:'a',side_reference:'b',resolution:1024,wear:.55});
        assert.equal(s.generator,family);
        assert.equal(s.asset,family);
        assert.equal(s.finishes.length,5);
        assert.equal(s.finishes[3].texture,['stall','cart'].includes(family)?'cloth':'lacquer');
    }
    for(const args of [{family:'other'},{family:'__proto__'},{resolution:4096},{wear:-1},{wear:1.2},
        {bake:false,wear:.3},{bake:false,resolution:1024},{side_reference:'b'},{reference:'a',side_reference:'a'},
        {reference:'a',side_reference:'../b'}])assert.throws(()=>parse(args));
});
