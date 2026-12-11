// R07 diagnostics only. Existing library handles posed geometry and intersection.
import {Matrix4} from 'three';
import {MeshBVH,StaticGeometryGenerator} from 'three-mesh-bvh';

export function createMeshMonitor(scene,joints){
 const meshes=[];scene.traverse(o=>{if(o.isMesh&&o.geometry?.attributes?.position)meshes.push(o)});
 const springBones=new Map();
 for(const [i,j] of joints.entries()){const row=springBones.get(j.bone)||[];row.push(i);springBones.set(j.bone,row);}
 const influences=bone=>{const ids=new Set();for(let p=bone;p;p=p.parent)for(const i of springBones.get(p)||[])ids.add(i);return ids;};
 const inventory=meshes.map((m,index)=>{
  const ix=m.geometry.getAttribute('skinIndex'),w=m.geometry.getAttribute('skinWeight');
  const used=new Set(),jointVertices=new Map(),rigid=influences(m);
  if(m.isSkinnedMesh&&ix&&w){
   for(let i=0;i<ix.count;i++){
    const vertexJoints=new Set();
    for(const k of ['getX','getY','getZ','getW']){
     if(w[k](i)>1e-6){const b=m.skeleton.bones[ix[k](i)];if(b){const ids=influences(b);if(ids.size)used.add(b);for(const id of ids)vertexJoints.add(id);}}
    }
    for(const id of vertexJoints)jointVertices.set(id,(jointVertices.get(id)||0)+1);
   }
  }
  return {index,name:m.name,spring_influenced:jointVertices.size>0||rigid.size>0,spring_bones:[...used].map(b=>b.name),vertex_count:m.geometry.attributes.position.count,
   joint_influences:[...new Set([...jointVertices.keys(),...rigid])].sort((a,b)=>a-b).map(joint_index=>({joint_index,weighted_vertices:jointVertices.get(joint_index)||0,rigid_ancestry:rigid.has(joint_index)}))};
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
 function coverage(chains){
  const jointTargets=joints.map((j,index)=>({index,name:j.bone.name,meshes:inventory.filter(m=>m.joint_influences.some(x=>x.joint_index===index)).map(m=>({index:m.index,name:m.name,...m.joint_influences.find(x=>x.joint_index===index)}))}));
  const chainTargets=chains.map(c=>({index:c.index,runtime_indices:c.runtime_indices,mesh_indices:[...new Set(c.runtime_indices.flatMap(i=>jointTargets[i]?.meshes.map(m=>m.index)||[]))],
   unassociated_joints:c.runtime_indices.filter(i=>!jointTargets[i]?.meshes.length)}));
  return {joint_targets:jointTargets,chain_targets:chainTargets,static_or_unassociated_meshes:inventory.filter(m=>!m.spring_influenced).map(m=>({index:m.index,name:m.name,reason:'No positive skin weight under a spring joint and no spring ancestor; native static intent is not established'})),
   status:jointTargets.every(j=>j.meshes.length)?'exported_joint_targets_observed':'unassociated_joints_present',
   scope:'Runtime object identity, hierarchy and positive vertex weights; native VRoid group ownership not inferred from names.'};
 }
 return {sample,report,coverage};
}
