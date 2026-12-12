import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {z} from 'zod';

const label=z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_. -]{0,62}$/);
const id=z.string().regex(/^[a-z][a-z0-9_-]{0,39}$/);
const filename=z.string().regex(/^[A-Za-z0-9_-]{1,60}\.blend$/i)
    .refine(f=>!/^(com\d|lpt\d|aux|con|prn|nul)\./i.test(f));
const entry=z.strictObject({
    id, file:filename, sha256:z.string().regex(/^[a-f0-9]{64}$/),
    object:label, slots:z.array(label).min(1).max(16),
    triangles:z.number().int().min(12).max(50000),
    surfaces:z.number().int().min(1).max(16),
});
export const catalog=z.array(entry).min(1).max(32).refine(rows=>
    new Set(rows.map(r=>r.id)).size===rows.length &&
    rows.every(r=>new Set(r.slots).size===r.slots.length && !r.slots.includes('Accent')));

const scalar=z.number().min(0).max(1);
const xyz=z.tuple(Array(3).fill(z.number().min(-100).max(100)));
const scale=z.tuple(Array(3).fill(z.number().min(.0005).max(100)));
const hex=z.string().regex(/^#[0-9a-f]{6}$/i);
const finish=z.strictObject({
    material:label, color:hex,
    texture:z.enum(['timber','lacquer','brass','stone','cloth']).optional(),
    glow:z.strictObject({color:hex,strength:z.number().min(0).max(3)}).optional(),
    metallic:scalar.optional(),roughness:scalar.optional()
});
const detail=z.strictObject({
    shape:z.enum(['box','disc','ring','star','band','pin','diamond','roof','beam','cord']),
    center:xyz, size:scale, material:label,
    rise:z.number().min(-10).max(10).optional(),
    ridge:z.number().min(.05).max(.65).optional(),
    taper:z.number().min(.5).max(1.5).optional(),
    bevel:z.number().min(.0001).max(.1).optional(),
    segments:z.union([z.literal(8),z.literal(12),z.literal(16)]).optional(), turn:z.number().min(-180).max(180).default(0)
});
export const studyFields={
    asset:id, require_connected:z.boolean().default(false), finishes:z.array(finish).max(16).default([]),
    details:z.array(detail).max(64).default([])
};
export class StudyError extends Error {}
function requireState(ok,code){if(!ok)throw new StudyError(code);}

export function readLibrary(config){
    if(!config)return new Map();
    requireState(path.isAbsolute(config),'absolute_manifest_required');
    const real=fs.realpathSync.native(config);
    requireState(fs.statSync(real).size<=65536,'oversize_manifest');
    const parsed=catalog.safeParse(JSON.parse(fs.readFileSync(real,'utf8')));
    requireState(parsed.success,'invalid_manifest');
    return new Map(parsed.data.map(row=>[row.id,{...row,base:path.dirname(real)}]));
}
export function readPinned(item){
    const file=path.join(item.base,item.file);
    const st=fs.lstatSync(file);
    requireState(st.isFile() && st.nlink===1 && st.size<=16*1024*1024 &&
        path.dirname(fs.realpathSync.native(file))===item.base,'unsafe_source');
    const data=fs.readFileSync(file);
    requireState(createHash('sha256').update(data).digest('hex')===item.sha256,'source_changed');
    return data;
}
export function validateSpec(item,spec){
    requireState(item,'unknown_asset');
    const allowed=new Set(item.slots);
    const seen=new Set();
    for(const f of spec.finishes){
        requireState(allowed.has(f.material) && !seen.has(f.material),'invalid_finish');
        seen.add(f.material);
    }
    for(const d of spec.details){
        requireState(allowed.has(d.material)||d.material==='Accent','invalid_detail_material');
        const swept=['roof','beam','cord'].includes(d.shape);
        requireState(swept||d.rise===undefined&&d.taper===undefined,'invalid_profile');
        requireState(d.ridge===undefined||d.shape==='roof','invalid_ridge');
        requireState(!swept||Math.abs(d.rise??0)<=d.size[0]/2,'invalid_rise');
        requireState(d.bevel===undefined||d.shape==='box'&&d.bevel<=Math.min(...d.size)*.4,'invalid_bevel');
        requireState(d.segments===undefined||swept||['ring','pin','band','disc'].includes(d.shape),'invalid_segments');
    }
}
export function evaluate(item,mesh,engine){
    const problems=[];
    if(!mesh.triangles||mesh.triangles!==engine.triangles)problems.push('triangle_mismatch');
    if(engine.triangles>item.triangles)problems.push('triangle_budget');
    if(engine.meshes!==1||!engine.surfaces||engine.surfaces>item.surfaces)problems.push('surface_budget');
    if(!engine.uv)problems.push('uv_missing');
    if(mesh.open_edges||mesh.degenerate)problems.push('topology');
    if(engine.bounds_mm?.length!==6||mesh.bounds_mm.some((n,i)=>!Number.isFinite(engine.bounds_mm[i])||Math.abs(n-engine.bounds_mm[i])>2))problems.push('engine_bounds');
    if(!engine.materials||engine.materials.length!==mesh.materials.length)problems.push('material_count');
    for(const m of mesh.materials){
        const imported=engine.materials?.find(row=>row.name===m.name);
        const near=(a,b)=>Number.isFinite(b)&&Math.abs(a-b)<=.015;
        const painted=mesh.bake?.materials.includes(m.name);
        if(painted && (imported?.textures?.length!==3 ||
            imported.textures.some(t=>t.length!==2||t.some(n=>n!==mesh.bake.size)))){
            problems.push('texture_missing:'+m.name);
        }
        if(!imported || !near(painted?1:m.metallic,imported.metallic) ||
           !near(painted?1:m.roughness,imported.roughness) ||
           m.rgb.some((v,i)=>!near(painted?1:v,imported.rgb?.[i])) ||
           m.emission.some((v,i)=>!near(v,imported.emission?.[i]))){
            problems.push('material_drift:'+m.name);
        }
    }
    return problems;
}
