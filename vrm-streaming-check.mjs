// R08 actual MToon/Three.js draw and compositing evidence; not streaming app FPS.
import * as THREE from 'three';

export async function checkStreamingRender(vrm,gltf,version){
 const scene=new THREE.Scene(),avatar=vrm.scene;
 const parent=avatar.parent;scene.add(avatar);
 const light=new THREE.DirectionalLight(0xffffff,2);
 scene.add(new THREE.AmbientLight(0xffffff,1.5),light,light.target);
 const frames=[],views=[],errors=[],materials=[],seen=new Set(),times=[];
 const pose=vrm.humanoid.getNormalizedPose(),manager=vrm.expressionManager;
 let renderer;
 try{
  avatar.traverse(o=>{
   if(!o.isMesh)return;
   for(const m of Array.isArray(o.material)?o.material:[o.material]){
    if(!m||seen.has(m))continue;seen.add(m);
    const textures=new Set();
    for(const x of Object.values(m))if(x?.isTexture)textures.add(x);
    for(const x of Object.values(m.uniforms||{}))if(x?.value?.isTexture)textures.add(x.value);
    const invalidTextures=[...textures].filter(t=>{
     const i=t.image||t.source?.data;
     return !i||!(i.width>0&&i.height>0);
    }).length;
    materials.push({name:m.name,type:m.type,mtoon:m.isMToonMaterial===true,transparent:m.transparent===true,alpha_test:m.alphaTest,texture_count:textures.size,invalid_textures:invalidTextures});
   }
  });
  const defs=gltf.parser.json.materials||[];
  const mtoonDeclared=version===1?defs.filter(m=>m.extensions?.VRMC_materials_mtoon).length:(gltf.parser.json.extensions?.VRM?.materialProperties||[]).filter(m=>m.shader==='VRM/MToon').length;
  const mtoonLoaded=materials.filter(m=>m.mtoon).length;
  if(mtoonDeclared>0&&mtoonLoaded===0)errors.push('Declared MToon was not loaded');
  if(!materials.length||materials.some(m=>m.invalid_textures||!Number.isFinite(m.alpha_test)))errors.push('Invalid material or texture');
  renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true});
  const gl=renderer.getContext(),debug=gl.getExtension('WEBGL_debug_renderer_info');
  const backend={renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),vendor:debug?gl.getParameter(debug.UNMASKED_VENDOR_WEBGL):gl.getParameter(gl.VENDOR),version:gl.getParameter(gl.VERSION)};
  const width=640,height=360;renderer.setPixelRatio(1);renderer.setSize(width,height,false);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  manager.resetValues();vrm.update(0);scene.updateMatrixWorld(true);
  const box=new THREE.Box3().setFromObject(avatar,true),size=box.getSize(new THREE.Vector3()),center=box.getCenter(new THREE.Vector3());
  if(![...size.toArray(),...center.toArray()].every(Number.isFinite)||size.y<=0)throw Error('Invalid render bounds');
  const span=Math.max(size.y,size.x/(width/height),size.z/(width/height))*1.18;
  const camera=new THREE.OrthographicCamera(-span*width/height/2,span*width/height/2,span/2,-span/2,.001,Math.max(20,span*20));
  const front=version===1?1:-1;
  const setView=(x,z)=>{camera.position.copy(center).add(new THREE.Vector3(x,0,z).multiplyScalar(span*3));camera.lookAt(center);light.position.copy(camera.position);light.target.position.copy(center);};
  const scratch=document.createElement('canvas');scratch.width=width;scratch.height=height;
  const ctx=scratch.getContext('2d',{willReadFrequently:true});
  function pixels(){
   ctx.clearRect(0,0,width,height);ctx.drawImage(renderer.domElement,0,0);
   const data=ctx.getImageData(0,0,width,height).data;let clear=0,opaque=0,partial=0,green=0,visible=0;
   for(let i=0;i<data.length;i+=4){
    if(data[i+3]===0)clear++;else {visible++;if(data[i+3]===255)opaque++;else partial++;}
    if(data[i]===0&&data[i+1]===255&&data[i+2]===0&&data[i+3]===255)green++;
   }
   return {clear,opaque,partial,green,visible};
  }
  const capture=(name,background)=>{
   if(background==='green')renderer.setClearColor(0x00ff00,1);else renderer.setClearColor(0,0);
   renderer.render(scene,camera);gl.finish();
   const p=pixels(),info=renderer.info.render;
   const passed=background==='green'?p.green>0&&p.green<width*height&&p.clear===0:p.clear>0&&p.visible>0&&p.opaque>0;
   if(!passed||!info.calls||!info.triangles)errors.push('Invalid '+name+' rendering');
   views.push({name,background,width,height,...p,draw_calls:info.calls,triangles:info.triangles,passed});
   frames.push({name,png:renderer.domElement.toDataURL('image/png')});
  };
  for(const [name,x,z] of [['front',0,front],['right',1,0],['back',0,-front],['left',-1,0]]){setView(x,z);capture(name,'transparent');}
  setView(0,front);capture('chroma-green','green');renderer.setClearColor(0,0);
  const head=vrm.humanoid.getNormalizedBoneNode('head'),arm=vrm.humanoid.getNormalizedBoneNode('leftUpperArm');
  const h=head.quaternion.clone(),a=arm.quaternion.clone(),axis=new THREE.Vector3(0,0,1);
  // Fixed simulation delta. Wall clock is draw+update+GPU sync on this backend,
  // not a claim about display refresh or end-user GPU performance.
  for(let i=0;i<70;i++){
   const t=performance.now(),w=Math.sin(i/60*2*Math.PI)*.2;
   head.quaternion.copy(h).multiply(new THREE.Quaternion().setFromAxisAngle(axis,w));
   arm.quaternion.copy(a).multiply(new THREE.Quaternion().setFromAxisAngle(axis,w));
   vrm.update(1/60);renderer.render(scene,camera);gl.finish();
   if(i>=10)times.push(performance.now()-t);
  }
  const sorted=[...times].sort((a,b)=>a-b);
  const workload={frames:times.length,warmup_frames:10,width,height,simulation_hz:60,median_ms:sorted[Math.floor(sorted.length/2)],p95_ms:sorted[Math.ceil(sorted.length*.95)-1],max_ms:sorted.at(-1),draw_calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,textures:renderer.info.memory.textures,geometries:renderer.info.memory.geometries,backend,scope:'headless synchronized render and update cost; not capture FPS or native GPU VRAM'};
  if(gl.getError()!==gl.NO_ERROR||gl.isContextLost()||!times.every(x=>Number.isFinite(x)&&x>=0))errors.push('Rendering error or invalid timings');
  return {report:{passed:errors.length===0,version,errors,materials,mtoon_declared:mtoonDeclared,mtoon_loaded:mtoonLoaded,views,workload,scope:'three-vrm rendering only; Warudo/VSeeFace/Streamlabs acceptance pending R09'},frames};
 }finally{
  vrm.humanoid.setNormalizedPose(pose);manager.resetValues();vrm.springBoneManager?.reset();vrm.update(0);
  if(renderer){renderer.dispose();renderer.forceContextLoss();}
  scene.remove(avatar);if(parent)parent.add(avatar);
 }
}
