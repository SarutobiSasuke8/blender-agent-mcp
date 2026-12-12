import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {z} from 'zod';
import {studyFields,validateSpec,StudyError} from './study.mjs';

const id=z.string().regex(/^[a-z][a-z0-9_-]{0,39}$/);
const hex=z.string().regex(/^#[0-9A-Fa-f]{6}$/);
const preset=z.strictObject({id,boards:hex,frame:hex,trim:hex,enamel:hex,jewel:hex});
export const families=Object.freeze({
    voyager:{object:'Voyager',triangles:3500,surfaces:5,description:'Barrel-lid chest with a compass clasp'},
    stall:{object:'Stall',triangles:4800,surfaces:5,description:'Striped market stall with tea jars and hanging lanterns'},
    cart:{object:'Cart',triangles:4200,surfaces:5,description:'Handcart with spoked wheels and cloth rolls'},
    beacon:{object:'Beacon',triangles:3500,surfaces:5,description:'Standing silk lamp with bells and tiered eaves'}
});
const builtins=[
    {id:'festival',boards:'#197A7A',frame:'#22243B',trim:'#EBA043',enamel:'#C9A273',jewel:'#FF9232'},
    {id:'tide',boards:'#197777',frame:'#162439',trim:'#E9A64E',enamel:'#143A58',jewel:'#59F4E3'},
    {id:'ember',boards:'#993C23',frame:'#362235',trim:'#FFBC5F',enamel:'#6D1F2D',jewel:'#FF7541'},
    {id:'grove',boards:'#704326',frame:'#143533',trim:'#D59A42',enamel:'#136C48',jewel:'#B5F878'}
];
const dataFile=(name,schema)=>{
    if(!name)return [];
    if(!path.isAbsolute(name)||fs.statSync(name).size>512*1024)throw new StudyError('invalid_catalogue_path');
    const data=JSON.parse(fs.readFileSync(name,'utf8').replace(/^\uFEFF/,''));
    return z.array(schema).max(32).parse(data);
};
function index(rows){
    const map=new Map(rows.map(r=>[r.id,r]));
    if(map.size!==rows.length)throw new StudyError('duplicate_id');
    return map;
}
export function catalogues(env,library){
    const styles=index([...builtins,...dataFile(env.BLENDER_STYLES,preset)]);
    const refs=index(dataFile(env.BLENDER_REFERENCES,z.strictObject({
        id:id.refine(s=>!/^(com\d|lpt\d|aux|con|prn|nul)$/i.test(s)),
        sha256:z.string().regex(/^[a-f0-9]{64}$/)
    })));
    const recipes=index(dataFile(env.BLENDER_RECIPES,z.strictObject({id,spec:z.strictObject(studyFields)})));
    for(const {spec} of recipes.values())validateSpec(library.get(spec.asset),spec);
    return {styles,recipes,refs};
}
export function pinnedPng(config,refs,id){
    const row=refs.get(id);
    if(!row)throw new StudyError('unknown_reference');
    const base=path.dirname(fs.realpathSync.native(config));
    const file=path.join(base,id+'.png');
    const st=fs.lstatSync(file);
    if(!st.isFile()||st.nlink!==1||st.size>8388608||st.size<48||
        path.dirname(fs.realpathSync.native(file))!==base)throw new StudyError('unsafe_reference');
    const data=fs.readFileSync(file);
    if(createHash('sha256').update(data).digest('hex')!==row.sha256)throw new StudyError('reference_changed');
    if(data.toString('hex',0,8)!=='89504e470d0a1a0a'||data.toString('ascii',12,16)!=='IHDR'||
        [16,20].some(i=>data.readUInt32BE(i)<32||data.readUInt32BE(i)>2048))throw new StudyError('invalid_reference');
    return data;
}
export const designFields={
    resolution:z.union([z.literal(512),z.literal(1024)]).default(512),
    wear:z.number().min(0).max(1).default(0),
    family:z.enum(Object.keys(families)).default('voyager'),side_reference:id.optional(),
    style:id.default('tide'),scale:z.number().min(.4).max(2).default(1),
    bake:z.boolean().default(true),reference:id.optional(),
    rounds:z.number().int().min(0).max(2).default(2),sample_colour:z.boolean().default(false)
};
export function designSpec(options,styles){
    const p=styles.get(options.style);
    if(options.side_reference&&!options.reference)throw new StudyError('front_reference_required');
    if(options.side_reference&&options.reference===options.side_reference)throw new StudyError('distinct_views_required');
    if(!p)throw new StudyError('unknown_style');
    if(options.sample_colour&&!options.reference)throw new StudyError('reference_required');
    function swatch(material,color,metallic,roughness,texture){
        return {material,color,metallic,roughness,...(options.bake?{texture}:{})};
    }
    const finishes=[swatch('Boards',p.boards,.02,.56,'timber'),
        swatch('Iron',p.frame,.38,.45,'lacquer'),swatch('Gilt',p.trim,.56,.32,'brass'),
        swatch('Enamel',p.enamel,.2,.26,'lacquer'),
        {...swatch('Jewel',p.jewel,.05,.22,'lacquer'),glow:{color:p.jewel,strength:.48}}];
    if(!options.bake&&(options.wear||options.resolution!==512))throw new StudyError('bake_required');
    const family=options.family;
    if(['cart','stall'].includes(family)){
        finishes[3].roughness=.74;
        finishes[3].metallic=0;
        if(options.bake)finishes[3].texture='cloth';
    }
    return {asset:family,generator:family,...options,finishes,details:[],require_connected:true};
}
