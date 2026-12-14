// VLOID stage 12 — isolated actual pixiv three-vrm loader, pose, expression, spring update.
import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFile,writeFile,stat,mkdir } from 'node:fs/promises';
import { resolve,dirname,extname,sep,basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
const root=dirname(fileURLToPath(import.meta.url));
const [file,reportPath,mode='standard']=process.argv.slice(2);
if(!['standard','mapping','physics','physics-full','full'].includes(mode))throw Error('Unknown runtime mode');
if(!file||!reportPath)throw Error('Expected VRM path and report path');
const data=await readFile(file);
const sha256=createHash('sha256').update(data).digest('hex');
const html=`<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/","@pixiv/three-vrm":"/node_modules/@pixiv/three-vrm/lib/three-vrm.module.js","three-mesh-bvh":"/node_modules/three-mesh-bvh/build/index.module.js"}}</script>`;
const server=createServer(async(req,res)=>{
 try {
  const p=new URL(req.url,'http://127.0.0.1').pathname;
  if(p==='/'){res.setHeader('Content-Type','text/html');res.end(html);return}
  if(p==='/mesh-check.mjs'){res.setHeader('Content-Type','text/javascript');res.end(await readFile(resolve(root,'vrm-mesh-check.mjs')));return}
  if(p==='/rig-check.mjs'||p==='/spring-check.mjs'){res.setHeader('Content-Type','text/javascript');res.end(await readFile(resolve(root,p==='/rig-check.mjs'?'vrm-rig-check.mjs':'vrm-spring-check.mjs')));return}
  if(p==='/streaming-check.mjs'){res.setHeader('Content-Type','text/javascript');res.end(await readFile(resolve(root,'vrm-streaming-check.mjs')));return}
  if(p==='/expression-check.mjs'){res.setHeader('Content-Type','text/javascript');res.end(await readFile(resolve(root,'vrm-expression-check.mjs')));return}
  if(p==='/avatar.vrm'){res.setHeader('Content-Type','application/octet-stream');res.end(data);return}
  const path=resolve(root,'.'+decodeURIComponent(p));
  if(!path.startsWith(resolve(root,'node_modules')+sep)||!['.js','.mjs'].includes(extname(path)))throw Error('outside allowed module paths');
  res.setHeader('Content-Type','text/javascript');res.end(await readFile(path));
 } catch (err) {console.error('Local VRM module request failed:',req.url,err.stack||String(err));res.statusCode=404;res.end()}
});
await new Promise((ok,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',ok)});
let browser;
try {
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage();
 page.on('console',msg=>console.log('[browser '+msg.type()+'] '+msg.text()));
 page.on('pageerror',err=>console.error('[browser exception]',err.stack||String(err)));
 page.on('pageerror',err=>console.error('Browser error:',err.stack||String(err)));
 page.on('requestfailed',req=>console.error('Request failed:',req.url(),req.failure()?.errorText));
 const origin='http://127.0.0.1:'+server.address().port;
 await page.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort());
 await page.goto(origin);
 const report=await page.evaluate(async(mode)=>{
  const started=performance.now(),timings={};
  const THREE=await import('three');
  const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
  const {VRMLoaderPlugin}=await import('@pixiv/three-vrm');
  const loader=new GLTFLoader();loader.register(p=>new VRMLoaderPlugin(p));
  const gltf=await loader.loadAsync('/avatar.vrm');
  const vrm=gltf.userData.vrm;
  if(!vrm||!vrm.humanoid||!vrm.expressionManager)throw Error('VRM runtime components missing');
  const extensions=gltf.parser.json.extensions||{};
  if(Boolean(extensions.VRM)===Boolean(extensions.VRMC_vrm))throw Error('Expected exactly one VRM format extension');
  let meshes=0,skinned=0,morphs=0,materials=0;
  const objects=[];
  vrm.scene.traverse(o=>{if(o.isMesh){meshes++;if(o.material)materials++;if(o.isSkinnedMesh)skinned++;if(o.morphTargetInfluences){morphs+=o.morphTargetInfluences.length;objects.push(o)}}});
  const required=['hips','spine','head','leftUpperArm','rightUpperArm','leftLowerArm','rightLowerArm','leftHand','rightHand','leftUpperLeg','rightUpperLeg','leftLowerLeg','rightLowerLeg','leftFoot','rightFoot'];
  const missing=required.filter(k=>!vrm.humanoid.getNormalizedBoneNode(k)||!vrm.humanoid.getRawBoneNode(k));
  if(missing.length||!skinned||!materials)throw Error('Required imported bones or meshes missing: '+missing.join(','));
  const {checkExpressions}=await import('/expression-check.mjs');
  const version=gltf.parser.json.extensions?.VRMC_vrm?1:0;
  const exportPath=o=>{const path=[];for(let n=o;n&&n!==vrm.scene;n=n.parent)path.push(n.name);return JSON.stringify(path.reverse());};
  const jointObjects=[...(vrm.springBoneManager?.joints||[])];
  // Compare actual runtime collider shapes and group memberships.
  const colliderDescriptor=c=>{
   const shape=c.shape;
   if(!['sphere','capsule'].includes(shape.type))throw Error('Unsupported collider shape: '+shape.type);
   const row={parent:c.parent?exportPath(c.parent):null,type:shape.type,radius:shape.radius,offset:shape.offset.toArray(),tail:shape.type==='capsule'?shape.tail.toArray():null,inside:shape.inside===true,position:c.position.toArray(),quaternion:c.quaternion.toArray(),scale:c.scale.toArray()};
   if(![row.radius,...row.offset,...(row.tail||[]),...row.position,...row.quaternion,...row.scale].every(Number.isFinite)||row.radius<0)throw Error('Invalid runtime collider evidence');
   return row;
  };
  const sortedJSON=rows=>rows.map(x=>JSON.stringify(x)).sort();
  const jointIdentities=jointObjects.map((j,index)=>({index,key:JSON.stringify([exportPath(j.bone),j.child?exportPath(j.child):null]),name:j.bone.name,child:j.child?.name??null,center:j.center?exportPath(j.center):null,collider_groups:sortedJSON(j.colliderGroups.map(g=>sortedJSON(g.colliders.map(colliderDescriptor))))}));
  async function exportInventory(){
   vrm.scene.updateMatrixWorld(true);
   const {canonicalSkinData}=await import('/rig-check.mjs');
   const rows=[],boneRows=new Map();
   const humanoidRoles=new Map(Object.entries(vrm.humanoid.rawHumanBones).map(([role,x])=>[x.node,role]));
   const humanoidRaw=new Set(humanoidRoles.keys());
   const objects=[];vrm.scene.traverse(o=>{if(o.isMesh&&o.geometry?.attributes?.position)objects.push(o);});
   const jointByBone=new Map();
   for(const [index,j] of jointObjects.entries()){const ids=jointByBone.get(j.bone)||[];ids.push(jointIdentities[index].key);jointByBone.set(j.bone,ids);}
   for(const [index,o] of objects.entries()){
    const g=o.geometry,p=g.attributes.position,w=g.attributes.skinWeight,ix=g.attributes.skinIndex;
    const canonical=canonicalSkinData(o,exportPath);
    const hash=async a=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a.buffer))).map(x=>x.toString(16).padStart(2,'0')).join('');
    const hex=await hash(canonical.values);
    const topology=new Uint32Array(g.index?Array.from({length:g.index.count},(_,i)=>g.index.getX(i)):Array.from({length:p.count},(_,i)=>i));
    const skinValues=new Float64Array(w&&ix&&o.skeleton?p.count*8:0);
    if(skinValues.length)for(let i=0;i<p.count;i++)skinValues.set(canonical.values.subarray(2+i*11+3,2+i*11+11),i*8);
    const topologyHash=await hash(topology),skinHash=await hash(skinValues);
    const world=new Float32Array(p.count*3),v=new THREE.Vector3();
    for(let i=0;i<p.count;i++){o.getVertexPosition(i,v);v.applyMatrix4(o.matrixWorld);world.set(v.toArray(),i*3);}
    const worldHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',world.buffer))).map(x=>x.toString(16).padStart(2,'0')).join('');
    const used=new Set(),influence=b=>{for(let q=b;q;q=q.parent)for(const key of jointByBone.get(q)||[])used.add(key);};
    influence(o);const weighted=new Set();
    if(w&&ix&&o.skeleton)for(let i=0;i<w.count;i++)for(const k of ['getX','getY','getZ','getW'])if(w[k](i)>1e-6)weighted.add(ix[k](i));
    let rigidBone=null;
    if(o.isSkinnedMesh&&weighted.size===1&&w&&ix){
     const i=[...weighted][0],b=o.skeleton.bones[i];
     if(humanoidRaw.has(b)&&Array.from({length:w.count},(_,n)=>['getX','getY','getZ','getW'].reduce((sum,k)=>sum+(ix[k](n)===i?w[k](n):0),0)).every(s=>Math.abs(s-1)<=.001))rigidBone=b;
    }else if(!o.isSkinnedMesh){
     for(let p=o.parent;p;p=p.parent)if(humanoidRaw.has(p)){rigidBone=p;break;}
    }
    for(const i of weighted){
     const bone=o.skeleton.bones[i];influence(bone);
     const key=exportPath(bone);
     const row=boneRows.get(bone)||{key,name:bone.name,ancestors:[],mesh_indices:[]};
     if(!row.ancestors.length)for(let q=bone.parent;q&&q!==vrm.scene;q=q.parent)row.ancestors.push(exportPath(q));
     row.mesh_indices.push(index);boneRows.set(bone,row);
    }
    rows.push({index,key:exportPath(o),name:o.name,vertices:p.count,geometry_sha256:hex,topology_sha256:topologyHash,skin_sha256:skinHash,rest_world_sha256:worldHash,rigid_humanoid_binding:rigidBone?exportPath(rigidBone):null,rigid_humanoid_role:rigidBone?humanoidRoles.get(rigidBone):null,bones:canonical.bones,ambiguous_bone_paths:canonical.ambiguous,joint_keys:[...used].sort()});
   }
   return {joints:jointIdentities,meshes:rows,weighted_bones:[...boneRows.values()]};
  }
  const exportedInventory=await exportInventory();
  timings.load_and_inventory_ms=performance.now()-started;
  const springRun=async(full=false)=>{
   const start=performance.now();
   const {checkSprings}=await import('/spring-check.mjs');
   const {createMeshMonitor}=await import('/mesh-check.mjs');
   const monitor=createMeshMonitor(vrm.scene,[...(vrm.springBoneManager?.joints||[])]);
   try{
    vrm.springBoneManager?.reset();vrm.update(0);vrm.scene.updateMatrixWorld(true);
    monitor.sample('neutral',0);
    const spring=await checkSprings(vrm,gltf,version,monitor.sample,full);
    const mesh_intersections=monitor.report(),spring_targets=monitor.coverage(spring.chains);
    timings.spring_and_mesh_ms=performance.now()-start;
    return {spring,mesh_intersections,spring_targets};
   }finally{monitor.dispose();}
  };
  if(mode==='mapping'){
   const joints=jointObjects;
   const rows=joints.map((j,index)=>({index,name:j.bone.name,child:j.child?.name??null,settings:{hit_radius:j.settings.hitRadius,drag:j.settings.dragForce,gravity:j.settings.gravityPower,stiffness:j.settings.stiffness,gravity_dir:j.settings.gravityDir.toArray()}}));
   const passed=rows.every(j=>Object.values(j.settings).flat().every(Number.isFinite));
   return {engine:'@pixiv/three-vrm',mode:'mapping',passed,spring:{joints:rows},export_inventory:exportedInventory,scope:'Loaded native export settings only; no dynamics, rig or mesh acceptance'};
  }
  if(mode==='physics'||mode==='physics-full'){
   const {inspectSkin}=await import('/rig-check.mjs');
   const skins=[];vrm.scene.traverse(o=>{if(o.isSkinnedMesh)skins.push(o)});
   const t=performance.now(),skin=inspectSkin(skins);
   timings.skin_structure_ms=performance.now()-t;
   const physics=await springRun(mode==='physics-full');
   const passed=skin.passed&&physics.spring.structure_passed&&['observed','no_springs_declared'].includes(physics.spring.motion_status)&&physics.mesh_intersections.errors.length===0;
   return {engine:'@pixiv/three-vrm',mode,passed,rig:{passed:skin.passed,scope:'Skin structure only; final full rig/face check separate'},export_inventory:exportedInventory,...physics,timings,scope:'Actual native export spring/mesh trial'};
  }
  const faceStart=performance.now();
  const facial=checkExpressions(vrm,objects,version);
  const expressionTrials=facial.trials;
  const faceEvidence=[];
  let faceRender={status:'unmeasured'};
  try{
   const manager=vrm.expressionManager,gaze=vrm.lookAt,oldAuto=gaze?.autoUpdate;
   const scene=new THREE.Scene();scene.add(vrm.scene);scene.add(new THREE.AmbientLight(0xffffff,1.5));
   const light=new THREE.DirectionalLight(0xffffff,2);scene.add(light);
   const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:true});
   renderer.setSize(512,512,false);renderer.setClearColor(0x808080,1);
   renderer.outputColorSpace=THREE.SRGBColorSpace;
   try{
    const neutral=()=>{manager.resetValues();if(gaze){gaze.autoUpdate=false;gaze.yaw=0;gaze.pitch=0;}vrm.update(1/60);scene.updateMatrixWorld(true);};
    neutral();const head=vrm.humanoid.getRawBoneNode('head');
    const left=vrm.humanoid.getRawBoneNode('leftEye'),right=vrm.humanoid.getRawBoneNode('rightEye');
    const box=new THREE.Box3().setFromObject(vrm.scene),height=box.max.y-box.min.y;
    if(!head||!Number.isFinite(height)||height<=0)throw Error('Invalid head or model bounds');
    const center=head.getWorldPosition(new THREE.Vector3());
    let eyeSeparation=null;
    if(left&&right){const a=left.getWorldPosition(new THREE.Vector3()),b=right.getWorldPosition(new THREE.Vector3());eyeSeparation=a.distanceTo(b);center.copy(a).add(b).multiplyScalar(.5);center.y-=eyeSeparation*.3;}
    else center.y+=height*.035;
    const span=Math.max(height*.24,(eyeSeparation||0)*7);
    const front=new THREE.Vector3(0,0,version===1?1:-1);
    const camera=new THREE.OrthographicCamera(-span/2,span/2,span/2,-span/2,.001,height*10);
    camera.position.copy(center).addScaledVector(front,height*2);camera.lookAt(center);
    light.position.copy(camera.position);light.target.position.copy(center);scene.add(light.target);
    const capture=name=>{renderer.render(scene,camera);const png=renderer.domElement.toDataURL('image/png');faceEvidence.push({name,png});};
    capture('neutral');neutral();capture('neutral-repeat');
    for(const name of facial.required){if(!manager.getExpression(name))continue;neutral();manager.setValue(name,1);vrm.update(1/60);capture(name);}
    neutral();capture('neutral-restored');
    faceRender={status:'captured',size:512,view:'front',span,eye_separation:eyeSeparation,scope:'Visual evidence only; requires anatomical review'};
   }finally{manager.resetValues();if(gaze){gaze.yaw=0;gaze.pitch=0;gaze.autoUpdate=oldAuto;}vrm.update(1/60);scene.remove(vrm.scene);renderer.dispose();}
  }catch(err){faceRender={status:'failed',error:String(err)};}

  timings.face_ms=performance.now()-faceStart;
  const rigStart=performance.now();
  const {checkRig}=await import('/rig-check.mjs');
  const rig=checkRig(vrm,version,gltf.parser.json.extensions?.VRM?.humanoid?.humanBones||[]);
  timings.rig_ms=performance.now()-rigStart;
  const {spring,mesh_intersections,spring_targets}=await springRun(mode==='full');
  const arm=vrm.humanoid.getNormalizedBoneNode('leftUpperArm');
  const raw=vrm.humanoid.getRawBoneNode('leftUpperArm');
  const base=arm.quaternion.clone(),rawBase=raw.quaternion.clone();
  arm.quaternion.copy(base).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1),.35));
  vrm.update(1/60);const rawAngle=rawBase.angleTo(raw.quaternion);
  arm.quaternion.copy(base);vrm.update(1/60);const restored=rawBase.angleTo(raw.quaternion);
  const joints=[...(vrm.springBoneManager?.joints||[])];
  const head=vrm.humanoid.getNormalizedBoneNode('head');
  const headBase=head.quaternion.clone();
  let maxSpring=0,finite=true;
  vrm.springBoneManager?.reset();
  vrm.update(1/60);
  const poses=joints.map(j=>j.bone.quaternion.clone());
  for(let frame=0;frame<180;frame++){
    const angle=frame<120?Math.sin(frame/120*Math.PI*4)*.35:0;
    head.quaternion.copy(headBase).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1),angle));
    vrm.update(1/60);
    for(let i=0;i<joints.length;i++){
      const q=joints[i].bone.quaternion;
      finite=finite&&q.toArray().every(Number.isFinite);
      maxSpring=Math.max(maxSpring,poses[i].angleTo(q));
    }
  }
  head.quaternion.copy(headBase);vrm.update(1/60);
  const {checkStreamingRender}=await import('/streaming-check.mjs');
  const streaming=await checkStreamingRender(vrm,gltf,version);
  return {engine:'@pixiv/three-vrm',mode,timings,meshes,skinned,materials,morphs,missing,export_inventory:exportedInventory,streaming_render:streaming.report,streaming_evidence:streaming.frames,
    expression_trials:expressionTrials,expression_morph_observed:expressionTrials.some(r=>r.morph_changed&&Math.abs(r.weight-1)<1e-6),facial,face_render:faceRender,face_evidence:faceEvidence,
    rig,spring,mesh_intersections,spring_targets,raw_arm_rotation:rawAngle,raw_arm_restored:restored,
    spring_joints:joints.length,spring_max_local_rotation:maxSpring,spring_finite:finite,
    spring_motion_observed:joints.length>0&&finite&&maxSpring>.001,
    passed:streaming.report.passed&&rawAngle>.01&&restored<.001&&facial.passed&&finite&&rig.passed&&spring.structure_passed&&(spring.motion_status==="observed"||spring.motion_status==="no_springs_declared")};
 },mode);
 const frames=report.face_evidence||[];delete report.face_evidence;
 const directory=resolve(dirname(reportPath),'stage12-face-evidence');
 if(frames.length){
  await mkdir(directory,{recursive:true});
  report.face_render.files=[];
  for(const frame of frames){
   if(!/^[a-zA-Z0-9_-]+$/.test(frame.name)||!frame.png.startsWith('data:image/png;base64,'))throw Error('Invalid face evidence');
   const bytes=Buffer.from(frame.png.slice('data:image/png;base64,'.length),'base64');
   const name=frame.name+'.png';await writeFile(resolve(directory,name),bytes,{flag:'wx'});
   report.face_render.files.push({name:frame.name,path:'stage12-face-evidence/'+name,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')});
  }
 }
 const streamingFrames=report.streaming_evidence||[];delete report.streaming_evidence;
 if(streamingFrames.length){
  const dir=resolve(dirname(reportPath),'stage12-streaming-evidence');await mkdir(dir,{recursive:true});report.streaming_render.files=[];
  for(const frame of streamingFrames){
   if(!/^[a-z-]+$/.test(frame.name)||!frame.png.startsWith('data:image/png;base64,'))throw Error('Invalid streaming render evidence');
   const bytes=Buffer.from(frame.png.slice('data:image/png;base64,'.length),'base64'),name=frame.name+'.png';
   await writeFile(resolve(dir,name),bytes,{flag:'wx'});
   report.streaming_render.files.push({name:frame.name,path:'stage12-streaming-evidence/'+name,sha256:createHash('sha256').update(bytes).digest('hex'),bytes:bytes.length});
  }
 }
 report.sha256=sha256;
 if(mode==='standard'||mode==='full')report.scope='Actual loader, facial morphs, individual humanoid bone and skin checks, per-chain spring motion; not collision certification or native target coverage';
 console.log('Runtime timings:',JSON.stringify(report.timings||{}));
 await writeFile(reportPath,JSON.stringify(report,null,2));
 if(!report.passed)process.exitCode=4;
}catch(err){
 console.error(err.stack||String(err));
 await writeFile(reportPath,JSON.stringify({passed:false,sha256,error:String(err),stack:err.stack},null,2));
 process.exitCode=4;
}finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
