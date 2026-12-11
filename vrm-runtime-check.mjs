// VLOID stage 12 — isolated actual pixiv three-vrm loader, pose, expression, spring update.
import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFile,writeFile,stat } from 'node:fs/promises';
import { resolve,dirname,extname,sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
const root=dirname(fileURLToPath(import.meta.url));
const [file,reportPath]=process.argv.slice(2);
if(!file||!reportPath)throw Error('Expected VRM path and report path');
const data=await readFile(file);
const sha256=createHash('sha256').update(data).digest('hex');
const html=`<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/","@pixiv/three-vrm":"/node_modules/@pixiv/three-vrm/lib/three-vrm.module.js"}}</script>`;
const server=createServer(async(req,res)=>{
 try {
  const p=new URL(req.url,'http://127.0.0.1').pathname;
  if(p==='/'){res.setHeader('Content-Type','text/html');res.end(html);return}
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
 const report=await page.evaluate(async()=>{
  const THREE=await import('three');
  const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
  const {VRMLoaderPlugin}=await import('@pixiv/three-vrm');
  const loader=new GLTFLoader();loader.register(p=>new VRMLoaderPlugin(p));
  const gltf=await loader.loadAsync('/avatar.vrm');
  const vrm=gltf.userData.vrm;
  if(!vrm||!vrm.humanoid||!vrm.expressionManager)throw Error('VRM runtime components missing');
  let meshes=0,skinned=0,morphs=0,materials=0;
  const objects=[];
  vrm.scene.traverse(o=>{if(o.isMesh){meshes++;if(o.material)materials++;if(o.isSkinnedMesh)skinned++;if(o.morphTargetInfluences){morphs+=o.morphTargetInfluences.length;objects.push(o)}}});
  const required=['hips','spine','head','leftUpperArm','rightUpperArm','leftLowerArm','rightLowerArm','leftHand','rightHand','leftUpperLeg','rightUpperLeg','leftLowerLeg','rightLowerLeg','leftFoot','rightFoot'];
  const missing=required.filter(k=>!vrm.humanoid.getNormalizedBoneNode(k)||!vrm.humanoid.getRawBoneNode(k));
  if(missing.length||!skinned||!materials)throw Error('Required imported bones or meshes missing: '+missing.join(','));
  const manager=vrm.expressionManager;
  const names=Object.keys(manager.expressionMap);
  const morphState=()=>objects.flatMap(o=>Array.from(o.morphTargetInfluences));
  const expressionTrials=[];
  for(const name of names){
    manager.resetValues();vrm.update(1/60);const a=morphState();
    manager.setValue(name,1);vrm.update(1/60);const b=morphState();
    const changed=a.some((x,i)=>Math.abs(x-b[i])>1e-5);
    expressionTrials.push({name,weight:manager.getValue(name),morph_changed:changed});
  }
  manager.resetValues();vrm.update(1/60);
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
  return {engine:'@pixiv/three-vrm',meshes,skinned,materials,morphs,missing,
    expression_trials:expressionTrials,expression_morph_observed:expressionTrials.some(r=>r.morph_changed&&Math.abs(r.weight-1)<1e-6),
    raw_arm_rotation:rawAngle,raw_arm_restored:restored,
    spring_joints:joints.length,spring_max_local_rotation:maxSpring,spring_finite:finite,
    spring_motion_observed:joints.length>0&&finite&&maxSpring>.001,
    passed:rawAngle>.01&&restored<.001&&expressionTrials.some(r=>r.morph_changed&&Math.abs(r.weight-1)<1e-6)&&finite&&(joints.length===0||maxSpring>.001)};
 });
 report.sha256=sha256;
 report.scope='CPU scene update; actual loader, morph and spring joints, not visual rendering or collision certification';
 await writeFile(reportPath,JSON.stringify(report,null,2));
 if(!report.passed)process.exitCode=4;
}catch(err){
 console.error(err.stack||String(err));
 await writeFile(reportPath,JSON.stringify({passed:false,sha256,error:String(err),stack:err.stack},null,2));
 process.exitCode=4;
}finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
