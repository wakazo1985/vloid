// R07 measure real SpringBone runtime, not a replacement physics solver.
import {Vector3,Quaternion} from 'three';
const angle=(a,b)=>a.clone().normalize().angleTo(b.clone().normalize());
const finite=a=>a.every(Number.isFinite);
const EPS=.001;
export const MESH_SAMPLE_FRAMES=[15,30,45,60,75,90,105,119,239];
// Use the actual three-vrm collision distance API; do not duplicate its solver.
export function measureJointColliders(j){
 const point=j.child?j.child.getWorldPosition(new Vector3()):j.bone.localToWorld(j.initialLocalChildPosition.clone());
 const colliders=[...new Set(j.colliderGroups.flatMap(g=>g.colliders))];
 return colliders.map(c=>{
  c.updateWorldMatrix(true,false);
  const distance=c.shape.calculateCollision(c.colliderMatrix,point,j.settings.hitRadius,new Vector3());
  return {name:c.name,type:c.shape.type,distance:Number.isFinite(distance)?distance:null};
 });
}
export async function checkSprings(vrm,gltf,version,onSample=null,allFrames=false){
 const manager=vrm.springBoneManager,joints=[...(manager?.joints||[])],h=vrm.humanoid,scene=vrm.scene;
 const ext=gltf.parser.json.extensions||{};
 const chains=[],failures=[];
 // VRM1 imports each adjacent pair, not the final tail as another simulated
 // joint. VRM0 imports the descendants of each declared root.
 if(version===1){
  for(const [index,s] of (ext.VRMC_springBone?.springs||[]).entries()){
   const ids=(s.joints||[]).map(j=>j.node),mapped=[],missing=[];
   for(let i=0;i<ids.length-1;i++){
    const a=await gltf.parser.getDependency('node',ids[i]),b=await gltf.parser.getDependency('node',ids[i+1]);
    const found=joints.map((j,k)=>j.bone===a&&j.child===b?k:-1).filter(k=>k>=0);
    if(found.length!==1)missing.push([ids[i],ids[i+1]]);else mapped.push(found[0]);
   }
   chains.push({index,name:s.name||'',declared_nodes:ids,runtime_indices:mapped,missing_pairs:missing,collider_groups:s.colliderGroups||[]});
   if(ids.length<2||missing.length)failures.push('Incomplete VRM1 spring chain '+index);
  }
 }else{
  for(const [index,s] of (ext.VRM?.secondaryAnimation?.boneGroups||[]).entries()){
   const mapped=new Set(),missing=[];
   for(const id of s.bones||[]){
    const root=await gltf.parser.getDependency('node',id);
    let count=0;
    for(const [i,j] of joints.entries()){
     for(let p=j.bone;p;p=p.parent)if(p===root){mapped.add(i);count++;break;}
    }
    if(!count)missing.push(id);
   }
   chains.push({index,name:s.comment||'',declared_roots:s.bones||[],runtime_indices:[...mapped],missing_roots:missing,collider_groups:s.colliderGroups||[]});
   if(!s.bones?.length||missing.length)failures.push('Incomplete VRM0 spring group '+index);
  }
 }
 const mapped=new Set(chains.flatMap(s=>s.runtime_indices));
 if(mapped.size!==joints.length)failures.push('Unmapped runtime spring joints');
 const rows=joints.map((j,i)=>{
  const s=j.settings;
  const values=[s.hitRadius,s.dragForce,s.gravityPower,s.stiffness,...s.gravityDir.toArray()];
  const valid=finite(values)&&s.hitRadius>=0&&s.dragForce>=0&&s.dragForce<=1&&s.stiffness>=0;
  if(!valid)failures.push('Invalid spring settings: '+i);
  return {index:i,name:j.bone.name,child:j.child?.name??null,settings:{hit_radius:s.hitRadius,drag:s.dragForce,gravity:s.gravityPower,stiffness:s.stiffness,gravity_dir:s.gravityDir.toArray()},collider_groups:j.colliderGroups.length,settings_valid:valid,max_rotation:0,max_tail_displacement:0,max_final_step:0,finite:true,collision_samples:0,penetrating_samples:0,max_penetration:0,invalid_collision_samples:0,collider_trials:[],drivers:{}};
 });
 const original=h.getNormalizedPose();
 const axis=new Vector3(0,0,1),y=new Vector3(0,1,0),v=new Vector3(1,0,0);
 const update=dt=>{vrm.update(dt);scene.updateMatrixWorld(true);};
 const tip=j=>j.child?j.child.getWorldPosition(new Vector3()):j.bone.localToWorld(j.initialLocalChildPosition.clone());
 try{
  for(const name of ['head','spine','hips']){
   const node=h.getNormalizedBoneNode(name);if(!node)continue;
   h.setNormalizedPose(original);update(0);manager?.reset();update(0);
   const b=node.quaternion.clone(),base=joints.map(j=>j.bone.quaternion.clone());
   const positions=joints.map(tip),last=joints.map(j=>j.bone.quaternion.clone());
   const controlFrames=new Set(MESH_SAMPLE_FRAMES);
   for(let frame=0;frame<240;frame++){
    const w=frame<120?Math.sin(frame/120*Math.PI*4)*.35:0;
    const a=frame<40?axis:frame<80?y:v;
    node.quaternion.copy(b).multiply(new Quaternion().setFromAxisAngle(a,w));update(1/60);
    if(onSample&&(allFrames||MESH_SAMPLE_FRAMES.includes(frame))){const hit=onSample(name,frame,'dynamic');if(hit)controlFrames.add(frame);}
    for(let i=0;i<joints.length;i++){
     const q=joints[i].bone.quaternion,point=tip(joints[i]),r=rows[i];
     const rot=angle(base[i],q),step=angle(last[i],q),dist=point.distanceTo(positions[i]);
     r.finite&&=finite([...q.toArray(),...point.toArray(),rot,step,dist]);
     r.max_rotation=Math.max(r.max_rotation,rot);
     r.max_tail_displacement=Math.max(r.max_tail_displacement,dist);
     const d=r.drivers[name]??(r.drivers[name]={max_rotation:0,max_tail_displacement:0,frames:0,max_final_step:0});
     d.frames++;d.max_rotation=Math.max(d.max_rotation,rot);d.max_tail_displacement=Math.max(d.max_tail_displacement,dist);
     if(frame>=230)d.max_final_step=Math.max(d.max_final_step,step);
     if(frame>=230)r.max_final_step=Math.max(r.max_final_step,step);
     for(const [index,c] of measureJointColliders(joints[i]).entries()){
      const t=r.collider_trials[index]??(r.collider_trials[index]={index,name:c.name,type:c.type,samples:0,penetrating_samples:0,max_penetration:0,invalid_samples:0});
      t.samples++;r.collision_samples++;
      if(c.distance===null){t.invalid_samples++;r.invalid_collision_samples++;continue;}
      if(c.distance<-.001){t.penetrating_samples++;r.penetrating_samples++;}
      if(-c.distance>t.max_penetration)t.worst_frame={driver:name,frame,phase:frame<120?'motion':'settling'};
      t.max_penetration=Math.max(t.max_penetration,-c.distance);
      r.max_penetration=Math.max(r.max_penetration,-c.distance);
     }
     last[i].copy(q);
    }
   }
   if(onSample){
    for(const frame of [...controlFrames].sort((a,b)=>a-b)){
     h.setNormalizedPose(original);update(0);
     const w=frame<120?Math.sin(frame/120*Math.PI*4)*.35:0;
     const a=frame<40?axis:frame<80?y:v;
     node.quaternion.copy(b).multiply(new Quaternion().setFromAxisAngle(a,w));update(0);
     manager?.reset();update(0);
     onSample(name,frame,'control');
    }
   }
   h.setNormalizedPose(original);update(0);manager?.reset();update(0);
  }
 }finally{h.setNormalizedPose(original);update(0);manager?.reset();update(0);}
 for(const r of rows){
  r.motion=r.finite&&r.max_rotation>EPS?'observed':r.finite?'unconfirmed':'invalid';
  r.settled=r.finite&&r.max_final_step<.01;
  if(!r.finite)failures.push('Nonfinite spring joint '+r.index);
  if(r.invalid_collision_samples)failures.push('Nonfinite collider distance '+r.index);
  r.collision_status=r.invalid_collision_samples?'invalid':!r.collision_samples?'no_colliders':r.penetrating_samples?'penetration_observed':'no_penetration_over_1mm_observed';
 }
 for(const s of chains){
  s.motion_observed=s.runtime_indices.filter(i=>rows[i].motion==='observed').length;
  s.unconfirmed=s.runtime_indices.filter(i=>rows[i].motion!=='observed');
  s.unsettled=s.runtime_indices.filter(i=>!rows[i].settled);
  s.collision_status=s.runtime_indices.some(i=>rows[i].collision_status==='invalid')?'invalid':s.runtime_indices.some(i=>rows[i].collision_status==='penetration_observed')?'penetration_observed':s.runtime_indices.every(i=>rows[i].collision_samples>0)?'no_penetration_over_1mm_observed':'coverage_incomplete';
  s.motion_status=s.runtime_indices.length&&s.unconfirmed.length===0&&s.unsettled.length===0?'observed':'unconfirmed';
 }
 const colliders=(manager?.colliders||[]).map((c,index)=>({index,name:c.name,shape:c.shape?.constructor?.name||'unknown',finite:c.matrixWorld.elements.every(Number.isFinite)}));
 if(colliders.some(c=>!c.finite))failures.push('Invalid collider transform');
 return {version,chains,joints:rows,colliders,failures,structure_passed:!failures.length,
  motion_status:!chains.length?'no_springs_declared':chains.every(s=>s.motion_status==='observed')?'observed':'unconfirmed',
  collision_status:rows.some(r=>r.collision_status==='invalid')?'invalid':rows.some(r=>r.collision_status==='penetration_observed')?'penetration_observed':!rows.length?'no_springs_declared':rows.every(r=>r.collision_samples>0)?'no_penetration_over_1mm_observed':'coverage_incomplete',
  mesh_sampling:allFrames?'all_240_frames_per_driver':'selected_frames',collision_threshold_m:0.001,collision_scope:'Per-frame spring tail sphere versus configured runtime colliders using three-vrm calculateCollision. Not mesh-to-mesh penetration.',
  scope:'Actual engine updates at 60Hz, three pose drivers, per-joint/chain response, settling and collider distance. Native target ownership and mesh-level penetration remain separate.'};
}
