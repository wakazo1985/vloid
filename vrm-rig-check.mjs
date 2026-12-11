// R07 independent rig diagnostics using the pinned Three.js and three-vrm runtime.
// No replacement skinning or animation engine.
import {Vector3,Quaternion} from 'three';
import {VRMHumanBoneName} from '@pixiv/three-vrm';
export const REQUIRED=['hips','spine','head','leftUpperArm','rightUpperArm','leftLowerArm','rightLowerArm','leftHand','rightHand','leftUpperLeg','rightUpperLeg','leftLowerLeg','rightLowerLeg','leftFoot','rightFoot'];
const axes=[new Vector3(1,0,0),new Vector3(0,1,0),new Vector3(0,0,1)];
const components=(a,i)=>[a.getX(i),a.getY(i),a.getZ(i),a.getW(i)];
const angle=(a,b)=>a.clone().normalize().angleTo(b.clone().normalize());
const finiteVector=v=>v.toArray().every(Number.isFinite);
const EPS=1e-6;
export function inspectSkin(meshes){
 const failures=[],rows=[],samples=new Map(),weightsByBone=new Map();
 const add=(bone,mesh,i)=>{
  weightsByBone.set(bone,(weightsByBone.get(bone)||0)+1);
  if(!samples.has(bone))samples.set(bone,[]);
  const a=samples.get(bone);
  if(a.length<32)a.push({mesh,index:i});
 };
 for(const [meshIndex,mesh] of meshes.entries()){
  const g=mesh.geometry,p=g?.getAttribute('position'),ix=g?.getAttribute('skinIndex'),w=g?.getAttribute('skinWeight');
  const bones=mesh.skeleton?.bones||[];
  const row={mesh_index:meshIndex,name:mesh.name,vertices:p?.count||0,bones:bones.length,invalid_vertices:0,max_weight_error:0};
  rows.push(row);
  if(!p||!ix||!w||ix.itemSize!==4||w.itemSize!==4||p.count!==ix.count||p.count!==w.count||!bones.length||mesh.skeleton.boneInverses.length!==bones.length){
   failures.push('Missing or inconsistent skin attributes: '+meshIndex);continue;
  }
  if(mesh.skeleton.boneInverses.some(m=>!m.elements.every(Number.isFinite)))failures.push('Invalid inverse bind matrix: '+meshIndex);
  for(let i=0;i<p.count;i++){
   const indices=components(ix,i),weights=components(w,i);
   const sum=weights.reduce((a,b)=>a+b,0),err=Math.abs(1-sum);
   const valid=indices.every(j=>Number.isInteger(j)&&j>=0&&j<bones.length)&&weights.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&err<=.001&&[p.getX(i),p.getY(i),p.getZ(i)].every(Number.isFinite);
   if(!valid){row.invalid_vertices++;continue;}
   row.max_weight_error=Math.max(row.max_weight_error,err);
   for(let k=0;k<4;k++)if(weights[k]>EPS)add(bones[indices[k]],mesh,i);
  }
  if(row.invalid_vertices)failures.push('Invalid skin vertices: '+meshIndex+' count='+row.invalid_vertices);
 }
 if(!rows.length)failures.push('No skinned meshes');
 return {passed:!failures.length,rows,failures,samples,weightsByBone};
}
export function checkRig(vrm,version){
 const h=vrm.humanoid,scene=vrm.scene,meshes=[];
 scene.traverse(o=>{if(o.isSkinnedMesh)meshes.push(o)});
 const skin=inspectSkin(meshes),failures=[...skin.failures],trials=[];
 const requiredNames=version===0?[...REQUIRED,'neck','chest']:REQUIRED;
 const names=[...new Set([...requiredNames,...Object.values(VRMHumanBoneName),...Object.keys(h.rawHumanBones)])];
 const pose=h.getNormalizedPose();
 const refresh=()=>{h.update();scene.updateMatrixWorld(true);};
 const position=({mesh,index})=>mesh.localToWorld(mesh.getVertexPosition(index,new Vector3()));
 const descendant=(node,parent)=>{for(let p=node;p;p=p.parent)if(p===parent)return true;return false;};
 try{
  refresh();
  for(const name of names){
   const raw=h.getRawBoneNode(name),normalized=h.getNormalizedBoneNode(name),required=requiredNames.includes(name);
   if(!raw||!normalized){if(required)failures.push('Required bone missing: '+name);trials.push({name,required,status:'missing'});continue;}
   const base=normalized.quaternion.clone(),rawBase=raw.quaternion.clone();
   const refs=[];let weighted=0;
   for(const [bone,list] of skin.samples){
    if(!descendant(bone,raw))continue;
    weighted+=skin.weightsByBone.get(bone);
    for(const ref of list){if(refs.length<96)refs.push(ref);}
   }
   const baseline=refs.map(position);
   const axesResults=[];
   for(const axis of axes){
    normalized.quaternion.copy(base).multiply(new Quaternion().setFromAxisAngle(axis,.25));refresh();
    const changed=refs.map(position);
    const moved=changed.reduce((m,v,i)=>Math.max(m,v.distanceTo(baseline[i])),0);
    const rawRotation=angle(rawBase,raw.quaternion);
    normalized.quaternion.copy(base);refresh();
    const restored=angle(rawBase,raw.quaternion);
    const restoredVertices=refs.map(position);
    const restoreError=restoredVertices.reduce((m,v,i)=>Math.max(m,v.distanceTo(baseline[i])),0);
    const finite=[rawRotation,restored,moved,restoreError].every(Number.isFinite)&&[...baseline,...changed,...restoredVertices].every(finiteVector);
    axesResults.push({axis:axis.toArray(),raw_rotation:rawRotation,raw_restored:restored,max_vertex_motion:moved,vertex_restore_error:restoreError,finite});
   }
   const rotation=axesResults.every(t=>t.finite&&t.raw_rotation>.01&&t.raw_restored<.001&&t.vertex_restore_error<1e-5);
   const deformation=refs.length?axesResults.some(t=>t.max_vertex_motion>EPS):null;
   const passed=rotation&&deformation!==false;
   trials.push({name,required,status:passed?'observed':'failed',weighted_vertex_references:weighted,sampled_vertices:refs.length,deformation,axes:axesResults});
   if(!passed)failures.push('Bone motion/restore failed: '+name);
  }
 }finally{h.setNormalizedPose(pose);refresh();}
 return {version,required:requiredNames,trials,skin:{passed:skin.passed,meshes:skin.rows,failures:skin.failures},failures,passed:failures.length===0,
  scope:'All imported humanoid bones rotated individually on three axes; skin weights checked on all vertices, deformation sampled on up to 96 weighted vertices per bone. Not visual joint quality or full body tracking certification.'};
}
