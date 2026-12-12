import test from 'node:test';
import assert from 'node:assert/strict';
import {z} from 'zod';
import {prepareFields,preflight,inspect} from '../src/prepare.mjs';
const schema=z.strictObject(prepareFields);
const request={revision:'pass-sample',layers:[{material:'Band',finish:'antique_brass'}]};
const spec=schema.parse(request);
const mat=name=>({name,emission:[0,0,0],rgb:[.5,.4,.3],metallic:0,roughness:.5,textures:[[],[],[]],normal:[]});
const prior={passed:true,glbHash:'hash',engine:{triangles:420,surfaces:2,meshes:1,uv:true,
    bounds_mm:[-125,0,-50,125,420,50],sockets:['Socket_A'],materials:[mat('Band'),mat('Body')]}};
const game=structuredClone(prior.engine);
const tex=[512,512];
Object.assign(game.materials[0],{normal:tex,textures:[tex,tex,tex]});
const scene={shape:'BoxShape3D',bounds_mm:game.bounds_mm,triangles:420,lowest_triangles:250,ray_hit:true,sockets:['Socket_A'],
    surface_lods:[{material:'Band',maps:[tex,tex,tex,tex],triangles:220,lod_triangles:[115]},
                  {material:'Body',maps:[[],[],[],[]],triangles:200,lod_triangles:[135]}]};
test('prepare only accepts successful session parents, supported styles and distinct slots',()=>{
    for(const bad of [{revision:'../foo'},{file:'outside.glb'},{resolution:2048},{collision:'mesh'},
        {layers:[{material:'Band',finish:'walnut',path:'x'}]},{layers:Array(5).fill(request.layers[0])}])
        assert.equal(schema.safeParse({...request,...bad}).success,false);
    assert.equal(preflight(undefined,spec),'model_required');
    assert.equal(preflight({...prior,prepared:true},spec),'use_original_revision');
    assert.equal(preflight(prior,{...spec,layers:[...spec.layers,...spec.layers]}),'duplicate_material');
    assert.equal(preflight(prior,{...spec,layers:[{material:'missing'}]}),'unknown_material');
    assert.equal(preflight(prior,{...spec,side_reference:'side'}),'front_reference_required');
    assert.equal(preflight(prior,{...spec,reference:'same',side_reference:'same'}),'distinct_views_required');
    assert.equal(preflight(prior,spec),undefined);
});
test('editor and runtime each protect geometry, material slots, sockets and map dimensions',()=>{
    const check=(r,e)=>inspect(prior,spec,game,r,e,scene);
    assert.deepEqual(check(game,game),[]);
    for(const stage of ['runtime','editor']){
        const bad=structuredClone(game);
        bad.materials[1].metallic=.2;
        bad.materials[0].normal=[];
        bad.bounds_mm[1]=7;
        assert.deepEqual(check(stage==='runtime'?bad:game,stage==='editor'?bad:game),
            [stage+'_geometry',stage+'_maps:Band',stage+'_protected:Body',...(stage==='runtime'?['packed_maps:Band']:[])]);
    }
});
test('packed scenes must retain collision, textures, LODs and markers',()=>{
    const bad=structuredClone(scene);
    bad.ray_hit=false;bad.sockets=[];bad.shape='';bad.surface_lods[0].maps[1]=[];
    bad.surface_lods[1].lod_triangles=[201];
    assert.deepEqual(inspect(prior,spec,game,game,game,bad),
        ['collision','collision_probe','packed_sockets','lod_total','packed_maps:Band','lod:Body']);
});