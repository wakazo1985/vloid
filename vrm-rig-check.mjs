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
// Canonicalize only actual positive influences by hierarchy path. A VRM
// exporter may reorder the shared skin bone array after an item is removed.
export function canonicalSkinData(mesh,pathOf){
 const g=mesh.geometry,p=g.attributes.position,w=g.attributes.skinWeight,ix=g.attributes.skinIndex;
 const bonePaths=(mesh.skeleton?.bones||[]).map(pathOf),used=new Set(),usedObjects=new Set();
 const hasSkin=!!(w&&ix&&mesh.skeleton);
 if(hasSkin)for(let i=0;i<w.count;i++)for(const k of ['getX','getY','getZ','getW'])if(w[k](i)>0){
  const id=ix[k](i);if(!Number.isInteger(id)||id<0||id>=bonePaths.length)throw Error('Invalid positive skin index');
  used.add(bonePaths[id]);usedObjects.add(mesh.skeleton.bones[id]);
 }
 const bones=[...used].sort(),ordinal=new Map(bones.map((k,i)=>[k,i]));
 const stride=hasSkin?11:3,indices=g.index,values=new Float64Array(p.count*stride+2+(indices?.count||0));
 let n=0;values[n++]=p.count;values[n++]=indices?.count||0;
 for(let i=0;i<p.count;i++){
  values[n++]=p.getX(i);values[n++]=p.getY(i);values[n++]=p.getZ(i);
  if(hasSkin){
   const row=new Map();
   for(const k of ['getX','getY','getZ','getW'])if(w[k](i)>0){
    const j=ordinal.get(bonePaths[ix[k](i)]);row.set(j,(row.get(j)||0)+w[k](i));
   }
   const sorted=[...row].sort((a,b)=>a[0]-b[0]);
   for(let j=0;j<4;j++){values[n++]=sorted[j]?.[0]??-1;values[n++]=sorted[j]?.[1]??0;}
  }
 }
 if(indices)for(let i=0;i<indices.count;i++)values[n++]=indices.getX(i);
 if(!values.every(Number.isFinite))throw Error('Nonfinite canonical geometry');
 return {values,bones,ambiguous:usedObjects.size!==bones.length};
}

export function inspectSkin(meshes){
 const failures=[],rows=[],samples=new Map(),weightsByBone=new Map();
 const add=(bone,mesh,i)=>{
  weightsByBone.set(bone,(weightsByBone.get(bone)||0)+1);
  if(!samples.has(bone))samples.set(bone,[]);
  const a=samples.get(bone);
  if(!a.length||a[a.length-1].mesh!==mesh||a[a.length-1].index!==i)a.push({mesh,index:i});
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
export function checkRig(vrm,version,legacyLimits=[]){
 const h=vrm.humanoid,scene=vrm.scene,meshes=[];
 scene.traverse(o=>{if(o.isSkinnedMesh)meshes.push(o)});
 const skin=inspectSkin(meshes),failures=[...skin.failures],trials=[];
 const requiredNames=version===0?[...REQUIRED,'neck','chest']:REQUIRED;
 const names=[...new Set([...requiredNames,...Object.values(VRMHumanBoneName),...Object.keys(h.rawHumanBones)])];
 const pose=h.getNormalizedPose(),combined=[];
 const refresh=()=>{h.update();scene.updateMatrixWorld(true);};
 const position=({mesh,index},v)=>mesh.getVertexPosition(index,v).applyMatrix4(mesh.matrixWorld);
 const v=new Vector3();
 const capture=refs=>{const result=new Float64Array(refs.length*3);let finite=true;for(let i=0;i<refs.length;i++){position(refs[i],v);finite&&=finiteVector(v);result[i*3]=v.x;result[i*3+1]=v.y;result[i*3+2]=v.z;}return {result,finite};};
 const compare=(refs,baseline)=>{let max=0,invalid=0;for(let i=0;i<refs.length;i++){position(refs[i],v);if(!finiteVector(v)){invalid++;continue;}const d=Math.hypot(v.x-baseline[i*3],v.y-baseline[i*3+1],v.z-baseline[i*3+2]);if(!Number.isFinite(d))invalid++;else max=Math.max(max,d);}return {max,invalid};};
 const descendant=(node,parent)=>{for(let p=node;p;p=p.parent)if(p===parent)return true;return false;};
 try{
  refresh();
  for(const name of names){
   const raw=h.getRawBoneNode(name),normalized=h.getNormalizedBoneNode(name),required=requiredNames.includes(name);
   if(!raw||!normalized){if(required)failures.push('Required bone missing: '+name);trials.push({name,required,status:'missing'});continue;}
   const base=normalized.quaternion.clone(),rawBase=raw.quaternion.clone();
   const refs=[],seen=new Map();let weighted=0;
   for(const [bone,list] of skin.samples){
    if(!descendant(bone,raw))continue;
    weighted+=skin.weightsByBone.get(bone);
    for(const ref of list){let set=seen.get(ref.mesh);if(!set){set=new Set();seen.set(ref.mesh,set);}if(!set.has(ref.index)){set.add(ref.index);refs.push(ref);}}
   }
   const baseline=capture(refs);
   const axesResults=[];
   for(const axis of axes){
    normalized.quaternion.copy(base).multiply(new Quaternion().setFromAxisAngle(axis,.25));refresh();
    const changed=compare(refs,baseline.result),moved=changed.max;
    const rawRotation=angle(rawBase,raw.quaternion);
    normalized.quaternion.copy(base);refresh();
    const restored=angle(rawBase,raw.quaternion);
    const restoredVertices=compare(refs,baseline.result),restoreError=restoredVertices.max;
    const finite=[rawRotation,restored,moved,restoreError].every(Number.isFinite)&&baseline.finite&&!changed.invalid&&!restoredVertices.invalid;
    axesResults.push({axis:axis.toArray(),raw_rotation:rawRotation,raw_restored:restored,max_vertex_motion:moved,vertex_restore_error:restoreError,finite});
   }
   const rotation=axesResults.every(t=>t.finite&&t.raw_rotation>.01&&t.raw_restored<.001&&t.vertex_restore_error<1e-5);
   const deformation=refs.length?axesResults.some(t=>t.max_vertex_motion>EPS):null;
   const passed=rotation&&deformation!==false;
   const limit=legacyLimits.find(x=>x.bone===name);
   const declared_range=version===0&&limit?{useDefaultValues:limit.useDefaultValues??null,min:limit.min??null,max:limit.max??null,center:limit.center??null,axisLength:limit.axisLength??null,scope:'Unity HumanLimit metadata; not equivalent to normalized three-vrm rotation axes'}:{scope:'No declared anatomical range in VRM1 or missing legacy limit'};
   trials.push({name,required,status:!passed?'failed':refs.length?'observed':'bone_only_no_weighted_vertices',declared_range,weighted_vertex_references:weighted,sampled_vertices:refs.length,coverage:refs.length?'all_affected_vertices':'no_positive_descendant_weights',deformation,axes:axesResults});
   if(!passed)failures.push('Bone motion/restore failed: '+name);
  }
  const all=meshes.flatMap(mesh=>Array.from({length:mesh.geometry.attributes.position.count},(_,index)=>({mesh,index})));
  const base=capture(all);
  for(const [label,roles] of [
   ['upper_body',['spine','chest','neck','head','leftUpperArm','rightUpperArm','leftLowerArm','rightLowerArm','leftHand','rightHand']],
   ['lower_body',['hips','leftUpperLeg','rightUpperLeg','leftLowerLeg','rightLowerLeg','leftFoot','rightFoot']],
   ['hands',names.filter(n=>/Thumb|Index|Middle|Ring|Little/.test(n))]
  ]){
   const driven=[];
   for(const [i,name] of roles.entries()){
    const node=h.getNormalizedBoneNode(name);if(!node)continue;
    node.quaternion.multiply(new Quaternion().setFromAxisAngle(axes[i%3],(i%2?-.35:.35)));driven.push(name);
   }
   refresh();const changed=compare(all,base.result),maxMotion=changed.max;
   h.setNormalizedPose(pose);refresh();const restored=compare(all,base.result),maxRestore=restored.max;
   const invalid=changed.invalid+restored.invalid+(base.finite?0:1);
   combined.push({label,driven,vertices:all.length,invalid,maxMotion,maxRestore,status:!driven.length?'not_available':invalid||maxRestore>1e-5?'failed':'observed'});
   if(invalid||maxRestore>1e-5)failures.push('Combined pose failed: '+label);
  }
 }finally{h.setNormalizedPose(pose);refresh();}
 return {version,required:requiredNames,trials,combined,unweighted_required:trials.filter(t=>t.required&&t.status==='bone_only_no_weighted_vertices').map(t=>t.name),skin:{passed:skin.passed,meshes:skin.rows,failures:skin.failures},failures,passed:failures.length===0,
  scope:'All imported humanoid bones rotated individually on three axes; skin weights and all affected vertex positions checked, combined poses cover all skinned vertices. Unweighted bones are explicitly identified. Anatomical joint limits and visual quality are not certified.'};
}
