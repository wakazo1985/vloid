// R07 diagnostics only. Existing library handles posed geometry and intersection.
import {Matrix4} from 'three';
import {MeshBVH,StaticGeometryGenerator} from 'three-mesh-bvh';

export function createMeshMonitor(scene,joints){
 const meshes=[];scene.traverse(o=>{if(o.isMesh&&o.geometry?.attributes?.position)meshes.push(o)});
 const springBones=new Set(joints.map(j=>j.bone));
 const controlled=bone=>{for(let p=bone;p;p=p.parent)if(springBones.has(p))return true;return false;};
 const inventory=meshes.map((m,index)=>{
  const ix=m.geometry.getAttribute('skinIndex'),w=m.geometry.getAttribute('skinWeight');
  const used=new Set();
  if(m.isSkinnedMesh&&ix&&w){
   for(let i=0;i<ix.count;i++)for(const k of ['getX','getY','getZ','getW']){
    if(w[k](i)>1e-6){const b=m.skeleton.bones[ix[k](i)];if(b&&controlled(b))used.add(b);}
   }
  }
  return {index,name:m.name,spring_influenced:used.size>0||controlled(m),spring_bones:[...used].map(b=>b.name),vertex_count:m.geometry.attributes.position.count};
 });
 const pairs=[];
 for(let i=0;i<meshes.length;i++)for(let j=i+1;j<meshes.length;j++)if(inventory[i].spring_influenced||inventory[j].spring_influenced)pairs.push({a:i,b:j,samples:0,neutral:null,intersecting_samples:0,new_intersection_samples:0,first_new_intersection:null,observations:[]});
 const errors=[],frames=[];
 function sample(driver,frame,mode='dynamic'){
  const required=new Set(pairs.flatMap(p=>[p.a,p.b]));
  const geometries=new Map();
  try{
   for(const i of required){
    const generator=new StaticGeometryGenerator(meshes[i]);
    generator.attributes=['position'];generator.useGroups=false;generator.applyWorldTransforms=true;
    const g=generator.generate();geometries.set(i,g);
    g.boundsTree=new MeshBVH(g);
   }
   for(const p of pairs){
    const a=geometries.get(p.a),b=geometries.get(p.b);
    const hit=a.boundsTree.intersectsGeometry(b,new Matrix4());
    if(driver==='neutral')p.neutral=hit;
    p.observations.push({driver,frame,mode,hit});
    if(mode!=='control'){p.samples++;if(hit)p.intersecting_samples++;
    if(hit&&p.neutral===false){p.new_intersection_samples++;p.first_new_intersection??={driver,frame};}}
   }
   frames.push({driver,frame,mode});
  }catch(error){errors.push({driver,frame,error:String(error)});}
  finally{for(const g of geometries.values())g.dispose();}
 }
 function report(){
  for(const p of pairs){
   const controls=new Map(p.observations.filter(o=>o.mode==='control').map(o=>[o.driver+':'+o.frame,o.hit]));
   p.dynamic_only=[];p.also_in_control=[];p.control_missing=[];
   for(const o of p.observations.filter(o=>o.mode==='dynamic'&&o.driver!=='neutral'&&o.hit&&p.neutral===false)){
    const key=o.driver+':'+o.frame, entry={driver:o.driver,frame:o.frame};
    if(!controls.has(key))p.control_missing.push(entry);else if(controls.get(key))p.also_in_control.push(entry);else p.dynamic_only.push(entry);
   }
  }
  return {engine:'three-mesh-bvh@0.9.8',inventory,pairs,frames,errors,
   status:errors.length?'failed':!pairs.length?'no_cross_mesh_pairs':pairs.some(p=>p.new_intersection_samples)?'new_intersections_observed':pairs.some(p=>p.neutral)?'baseline_intersections_observed':'no_intersections_at_sampled_frames',
   scope:'Sampled cross-mesh triangle surface intersection with same-pose reset-spring control; neutral contacts may be intentional. Control is a diagnostic comparison, not proof of cause. Does not measure penetration depth, containment, same-mesh self-intersection or unsampled frames.'};
 }
 return {sample,report};
}
