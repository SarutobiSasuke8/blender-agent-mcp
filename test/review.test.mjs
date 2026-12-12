import test from 'node:test';
import assert from 'node:assert/strict';
import {z} from 'zod';
import {review,reviewFields} from '../src/review.mjs';
function model(id,triangles,editor){
    return {revision:id,spec:{asset:'sample'},views:editor?['studio','front']:['studio'],
        engine:{bounds_mm:[-12,0,-34,18,85,51],width_mm:30,height_mm:85,triangles,surfaces:4},imported:editor?{}:null};
}
test('reports separate geometry costs, signed changes and import evidence',()=>{
    const r=review({max_triangles:900,max_depth_mm:84,max_width_mm:30,require_editor:true},
        [model('first',1000,true),model('next',720,false)]);
    assert.equal(r.within_budget,false);
    assert.deepEqual(r.common_views,['studio']);
    assert.equal(r.rows[1].delta.triangles,-280);
    assert.deepEqual(r.rows[0].issues.map(i=>i.over),[100,1]);
    assert.deepEqual(r.rows[1].issues.map(i=>i.key),['depth_mm','editor_import_missing']);
    assert.equal(review({max_surfaces:4},[model('a',12,true)]).within_budget,true);
});
test('only accepts session IDs, known views and positive integer limits',()=>{
    const schema=z.strictObject(reviewFields);
    const valid={revisions:['pass-aAbBc0']};
    assert.ok(schema.safeParse(valid).success);
    for(const bad of [{max_surfaces:0},{view:'../a'},{max_triangles:1.5},{output:'elsewhere'},
        {revisions:[]},{revisions:['../../bad']},{revisions:Array(5).fill('pass-ab1234')}]){
        assert.ok(!schema.safeParse({...valid,...bad}).success);
    }
});
