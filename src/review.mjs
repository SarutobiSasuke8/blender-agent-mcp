import {z} from 'zod';

const cap=z.number().int().positive().max(10000000).optional();
export const reviewFields={
    revisions:z.array(z.string().regex(/^pass-[a-zA-Z0-9]{6}$/)).min(1).max(4),
    max_triangles:cap, max_surfaces:cap, max_height_mm:cap, max_width_mm:cap,
    max_depth_mm:cap, require_editor:z.boolean().default(false),
    view:z.enum(['studio','godot','distance','front','front_right','right','back_right','back','back_left','left','front_left','detail','profile','portrait','daylight','candle','moonlight','lowest']).optional()
};

// The first model is the baseline. Return costs even for models over budget.
export function review(spec, models){
    const rows=models.map(model=>{
        const {engine,revision}=model;
        const b=engine.bounds_mm;
        const cost={triangles:engine.triangles,surfaces:engine.surfaces,
            height_mm:engine.height_mm,width_mm:engine.width_mm,depth_mm:b[5]-b[2]};
        const issues=[];
        for(const [key,value] of Object.entries(cost)){
            const limit=spec['max_'+key];
            if(limit!==undefined && value>limit)issues.push({key,value,limit,over:value-limit});
        }
        if(spec.require_editor&&!model.imported)issues.push({key:'editor_import_missing'});
        return {revision,asset:model.spec.asset,editor_checked:Boolean(model.imported),
            ...(model.packed?{lowest_triangles:model.packed.lowest_triangles,collision:model.packed.shape}:{}),cost,issues,within_budget:issues.length===0};
    });
    for(const row of rows){
        row.delta=Object.fromEntries(Object.keys(row.cost).map(k=>[k,row.cost[k]-rows[0].cost[k]]));
    }
    const common_views=models[0].views.filter(v=>models.every(m=>m.views.includes(v)));
    return {baseline:rows[0].revision,rows,common_views,within_budget:rows.every(r=>r.within_budget),
        note:'Deltas use the first revision. Dimensions include bases and ornaments. Inspect silhouettes and materials separately. Surface count is not measured frame time.'};
}
