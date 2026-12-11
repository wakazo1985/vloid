// R06: observe the actual three-vrm expression manager. Not a tracking engine.
import {Vector3,Quaternion} from 'three';
const EPS=1e-5,GEOMETRY_EPS=1e-7;
const eyeAngle=(a,b)=>a.clone().normalize().angleTo(b.clone().normalize());
const mouths=['aa','ih','ou','ee','oh'],blinks=['blink','blinkLeft','blinkRight'];
const emotionNames=['happy','angry','sad','relaxed','surprised'];
const finite=a=>a.every(Number.isFinite);
const distance=(a,b)=>a.length===b.length?a.reduce((max,v,i)=>Math.max(max,Math.abs(v-b[i])),0):Infinity;
const delta=(a,b)=>a.map((v,i)=>v-b[i]);
const plus=(a,b)=>a.map((v,i)=>v+b[i]);
const scaled=(a,w)=>a.map(x=>x*w);
const binaryWeight=(expression,w)=>expression.isBinary?(w>.5?1:0):w;
const suppression=(expression,group,w)=>expression[group]==='block'?(w>0?0:1):expression[group]==='blend'?1-w:1;
// Read the existing Three.js geometry: sum POSITION morph displacements using
// the runtime-observed influence changes. No new avatar deformation is applied.
export function geometryChange(objects,weights){
 let offset=0,max=0,vertices=0,valid=true;
 for(const mesh of objects){
  const count=mesh.morphTargetInfluences.length;
  const local=weights.slice(offset,offset+count);offset+=count;
  const active=local.flatMap((w,i)=>Math.abs(w)>EPS?[[i,w]]:[]);
  if(!active.length)continue;
  const g=mesh.geometry,base=g?.getAttribute('position'),targets=g?.morphAttributes?.position||[];
  if(!base){valid=false;continue;}
  const binds=active.filter(([i])=>targets[i]);
  if(binds.some(([i])=>targets[i].count!==base.count)){valid=false;continue;}
  for(let vertex=0;vertex<base.count&&binds.length;vertex++){
   let x=0,y=0,z=0;
   for(const [index,weight] of binds){
    const t=targets[index];
    x+=weight*(t.getX(vertex)-(g.morphTargetsRelative?0:base.getX(vertex)));
    y+=weight*(t.getY(vertex)-(g.morphTargetsRelative?0:base.getY(vertex)));
    z+=weight*(t.getZ(vertex)-(g.morphTargetsRelative?0:base.getZ(vertex)));
   }
   const d=Math.hypot(x,y,z);if(!Number.isFinite(d)){valid=false;continue;}
   if(d>GEOMETRY_EPS)vertices++;
   max=Math.max(max,d);
  }
 }
 return {finite:valid&&finite(weights)&&offset===weights.length,changed_vertices:vertices,max_local_displacement:max};
}
// Geometric localization proxy, not anatomical segmentation. Use the actual
// humanoid eye anchors and Three.js' morphed/skinned vertex positions.
export function regionForPoint(x,y,z){
 if(![x,y,z].every(Number.isFinite))return 'invalid';
 if(Math.abs(z)>2||Math.abs(x)>1.5||y>1||y< -2)return 'outside';
 if(Math.abs(y)<=.5&&Math.abs(x-.5)<=.5)return 'leftEye';
 if(Math.abs(y)<=.5&&Math.abs(x+.5)<=.5)return 'rightEye';
 if(y< -.5&&y>=-1.5&&Math.abs(x)<=.7)return 'mouth';
 return 'otherFace';
}
export function localizeFace(vrm,objects,neutralWeights,activeWeights){
 const left=vrm.humanoid.getRawBoneNode('leftEye'),right=vrm.humanoid.getRawBoneNode('rightEye');
 const head=vrm.humanoid.getNormalizedBoneNode?.('head');
 if(!left||!right||!head)return {status:'unmeasured',reason:'Eye/head anchors unavailable'};
 vrm.scene?.updateMatrixWorld(true);
 const l=left.getWorldPosition(new Vector3()),r=right.getWorldPosition(new Vector3());
 const origin=l.clone().add(r).multiplyScalar(.5),scale=l.distanceTo(r);
 if(!Number.isFinite(scale)||scale<1e-6)return {status:'unmeasured',reason:'Invalid eye separation'};
 const xAxis=l.clone().sub(r).normalize();
 const yAxis=new Vector3(0,1,0).applyQuaternion(head.getWorldQuaternion(new Quaternion()));
 yAxis.addScaledVector(xAxis,-yAxis.dot(xAxis)).normalize();
 const zAxis=xAxis.clone().cross(yAxis).normalize();
 if(yAxis.lengthSq()<.9)return {status:'unmeasured',reason:'Degenerate head basis'};
 const bins=Object.fromEntries(['leftEye','rightEye','mouth','otherFace','outside'].map(k=>[k,{vertices:0,energy:0,max:0}]));
 let offset=0,valid=true;
 const neutral=new Vector3(),active=new Vector3(),p=new Vector3();
 for(const mesh of objects){
  const weights=mesh.morphTargetInfluences,count=weights.length,saved=Array.from(weights);
  const a=neutralWeights.slice(offset,offset+count),b=activeWeights.slice(offset,offset+count);offset+=count;
  if(!a.some((w,i)=>Math.abs(w-b[i])>EPS))continue;
  const n=mesh.geometry?.getAttribute('position')?.count;
  if(!n){valid=false;continue;}
  try{
   // Compare using the same current bone pose; only morph values change.
   // Restore the original influences before leaving the probe.
   for(let i=0;i<count;i++)weights[i]=a[i];
   const baseline=new Float64Array(n*3);
   for(let i=0;i<n;i++){
    mesh.getVertexPosition(i,neutral);mesh.localToWorld(neutral);
    neutral.toArray(baseline,3*i);
   }
   for(let i=0;i<count;i++)weights[i]=b[i];
   for(let i=0;i<n;i++){
    neutral.fromArray(baseline,3*i);mesh.getVertexPosition(i,active);mesh.localToWorld(active);
    const d=neutral.distanceTo(active)/scale;
    if(!Number.isFinite(d)){valid=false;continue;}
    if(d<1e-5)continue;
    p.copy(neutral).sub(origin).divideScalar(scale);
    const region=regionForPoint(p.dot(xAxis),p.dot(yAxis),p.dot(zAxis));
    if(region==='invalid'){valid=false;continue;}
    const bin=bins[region];bin.vertices++;bin.energy+=d*d;bin.max=Math.max(bin.max,d);
   }
  }finally{for(let i=0;i<count;i++)weights[i]=saved[i];}
 }
 return {status:valid&&offset===neutralWeights.length&&offset===activeWeights.length?'measured':'invalid',eye_separation:scale,bins,
  method:'eye-anchored geometric proxy; Three.js getVertexPosition; same pose; not semantic landmark segmentation'};
}
export function regionPass(name,probe){
 if(probe.status!=='measured')return null;
 const e=probe.bins;
 if(name==='blinkLeft')return e.leftEye.vertices>0&&e.leftEye.energy>1.5*e.rightEye.energy;
 if(name==='blinkRight')return e.rightEye.vertices>0&&e.rightEye.energy>1.5*e.leftEye.energy;
 if(name==='blink')return e.leftEye.vertices>0&&e.rightEye.vertices>0;
 if(mouths.includes(name))return e.mouth.vertices>0&&e.mouth.energy>e.outside.energy;
 return null;
}
export function checkExpressions(vrm,objects,version){
 const manager=vrm.expressionManager;
 const state=()=>objects.flatMap(o=>Array.from(o.morphTargetInfluences));
 const gaze=vrm.lookAt,auto=gaze?.autoUpdate;
 const names=Object.keys(manager.expressionMap);
 const required=[...mouths,...blinks,...emotionNames.filter(n=>version===1||n!=='surprised')];
 const missing=required.filter(n=>!manager.getExpression(n));
 const trials=[],mixed=[],vectors=new Map(),failures=[];
 const update=()=>vrm.update(1/60);
 const neutral=()=>{manager.resetValues();if(gaze){gaze.yaw=0;gaze.pitch=0;}update();};
 try{
  if(gaze)gaze.autoUpdate=false;
  neutral();const base=state();
  if(!finite(base)||base.length===0)failures.push('Missing or invalid morph state');
  for(const name of names){
   const expression=manager.getExpression(name);
   neutral();const a=state();
   manager.setValue(name,.5);update();const half=state();
   manager.setValue(name,1);update();const full=state();
   const weight=manager.getValue(name);
   manager.setValue(name,0);update();const restored=state();
   const v=delta(full,a);vectors.set(name,v);
   const valid=finite(half)&&finite(full)&&finite(restored);
   const geometry=geometryChange(objects,v);
   const localization=required.includes(name)?localizeFace(vrm,objects,a,full):{status:'not_required'};
   const region_verified=regionPass(name,localization);
   const changed=valid&&distance(full,a)>EPS;
   const actualGeometry=geometry.finite&&geometry.changed_vertices>0;
   const halfOk=distance(delta(half,a),scaled(v,binaryWeight(expression,.5)))<EPS;
   const restoredOk=distance(restored,a)<EPS;
   const passed=changed&&actualGeometry&&halfOk&&restoredOk&&Math.abs(weight-1)<EPS;
   trials.push({name,weight,is_binary:expression.isBinary,morph_changed:changed,geometry,localization,region_verified,half_verified:halfOk,restored:restoredOk,passed});
   if(required.includes(name)&&!passed)failures.push('Required expression failed: '+name);
  }
  const left=vectors.get('blinkLeft'),right=vectors.get('blinkRight');
  const distinct=!!left&&!!right&&geometryChange(objects,delta(left,right)).changed_vertices>0;
  if(!distinct)failures.push('Left and right blink are not independently distinguishable');
  for(let i=0;i<mouths.length;i++)for(let j=0;j<i;j++){
   const a=vectors.get(mouths[i]),b=vectors.get(mouths[j]);
   if(a&&b&&geometryChange(objects,delta(a,b)).changed_vertices===0)failures.push('Mouth shapes indistinguishable: '+mouths[i]+'/'+mouths[j]);
  }
  // Verify combined bind weights with the pinned upstream override semantics.
  for(const emotion of emotionNames.filter(n=>required.includes(n))){
   const e=manager.getExpression(emotion);
   if(!e||!vectors.has('aa')||!vectors.has('blink'))continue;
   for(const w of [.5,1]){
    neutral();const a=state();
    const eWeight=binaryWeight(e,w);
    const scaleFor=(name,group)=>{
      const target=manager.getExpression(name);
      // Include overrides from all active expressions, including their own settings.
      let factor=1;
      for(const [n,value] of [[emotion,eWeight],['aa',1],['blink',1]]){
       const expr=manager.getExpression(n);
       factor-=1-suppression(expr,group,value);
      }
      factor=Math.max(0,factor);
      return target.isBinary&&factor<1?0:factor;
    };
    const mouth=scaleFor('aa','overrideMouth'),blink=scaleFor('blink','overrideBlink');
    const expected=plus(plus(scaled(vectors.get(emotion),eWeight),scaled(vectors.get('aa'),mouth)),scaled(vectors.get('blink'),blink));
    manager.setValue(emotion,w);manager.setValue('aa',1);manager.setValue('blink',1);update();
    const actual=delta(state(),a);neutral();
    const error=distance(actual,expected),restored=distance(state(),a)<EPS;
    const passed=finite(actual)&&error<EPS&&restored;
    mixed.push({emotion,weight:w,mouth_multiplier:mouth,blink_multiplier:blink,max_error:error,restored,passed});
    if(!passed)failures.push('Mixed expression failed: '+emotion+' '+w);
   }
  }
  // Exercise the actual lookAt applier via yaw/pitch, not an invented eye controller.
  neutral();
  const eyes=['leftEye','rightEye'].map(n=>vrm.humanoid.getRawBoneNode(n));
  const gazeTrials=[],gazeVectors=[],gazeMixed=[];
  let gazeMode='missing';
  if(gaze){
   gazeMode=gaze.applier?.constructor?.type||'unknown';
   const boneMode=gazeMode==='bone';
   const expressionMode=gazeMode==='expression';
   const initial=eyes.map(e=>e?.quaternion.clone());
   const baseline=state();
   for(const [direction,yaw,pitch] of [['left',15,0],['right',-15,0],['up',0,-15],['down',0,15]]){
    neutral();gaze.yaw=yaw;gaze.pitch=pitch;update();
    const changes=eyes.map((e,i)=>e&&initial[i]?eyeAngle(initial[i],e.quaternion):null);
    const morphDelta=distance(state(),baseline);
    const geometry=geometryChange(objects,delta(state(),baseline));
    const expectedName='look'+direction[0].toUpperCase()+direction.slice(1);
    const weight=expressionMode?manager.getValue(expectedName):null;
    const otherWeights=expressionMode?['lookLeft','lookRight','lookUp','lookDown'].filter(n=>n!==expectedName).map(n=>manager.getValue(n)):[];
    if(expressionMode)gazeVectors.push(delta(state(),baseline));
    else if(boneMode)gazeVectors.push(eyes.flatMap(e=>e?e.quaternion.clone().normalize().toArray():[]));
    const moved=boneMode?changes.every(v=>Number.isFinite(v)&&v>EPS):expressionMode&&geometry.finite&&geometry.changed_vertices>0&&morphDelta>EPS&&Number.isFinite(weight)&&weight>EPS&&otherWeights.every(w=>w===0);
    neutral();
    const restored=boneMode?eyes.every((e,i)=>e&&initial[i]&&eyeAngle(initial[i],e.quaternion)<EPS):expressionMode&&distance(state(),baseline)<EPS;
    const passed=moved&&restored;
    gazeTrials.push({direction,yaw,pitch,bone_angles:changes,morph_delta:morphDelta,geometry,expression_weight:weight,restored,passed});
    if(!passed)failures.push('LookAt failed: '+direction);
   }
   if(gazeVectors.some((v,i)=>gazeVectors.slice(0,i).some(u=>distance(v,u)<EPS)))failures.push('LookAt directions are not distinct');
   if(expressionMode){
    // The pinned engine applies overrideLookAt to expression-based gaze, not
    // to bone rotations. Test each emotion at two weights with a real gaze input.
    for(const emotion of emotionNames.filter(n=>required.includes(n))){
     const e=manager.getExpression(emotion),look=manager.getExpression('lookLeft');
     if(!e||!look||!vectors.has(emotion))continue;
     for(const w of [.5,1]){
      neutral();gaze.yaw=15;update();
      const gazeOnly=delta(state(),baseline),gazeWeight=manager.getValue('lookLeft');
      const emotionWeight=binaryWeight(e,w);
      let scale=suppression(e,'overrideLookAt',emotionWeight);
      if(look.isBinary&&scale<1)scale=0;
      const expected=plus(scaled(gazeOnly,scale),scaled(vectors.get(emotion),emotionWeight));
      manager.setValue(emotion,w);update();
      const actual=delta(state(),baseline);neutral();
      const error=distance(actual,expected),restored=distance(state(),baseline)<EPS;
      const passed=finite(actual)&&error<EPS&&restored;
      gazeMixed.push({emotion,weight:w,gaze_weight:gazeWeight,multiplier:scale,max_error:error,restored,passed});
      if(!passed)failures.push('Mixed gaze override failed: '+emotion+' '+w);
     }
    }
    if(gazeMixed.length!==2*(version===1?5:4))failures.push('Incomplete mixed gaze tests');
   }
  }else failures.push('LookAt component missing');
  const regionTrials=trials.filter(t=>mouths.includes(t.name)||blinks.includes(t.name));
  const anatomical_proxy={status:regionTrials.length===8&&regionTrials.every(t=>t.region_verified===true)?'passed':regionTrials.some(t=>t.region_verified===false)?'failed':'unmeasured',trials:regionTrials.map(t=>({name:t.name,passed:t.region_verified}))};
  return {version,required,missing,trials,mixed,blink_distinct:distinct,anatomical_proxy,look_at:{mode:gazeMode,trials:gazeTrials,mixed:gazeMixed},failures,
   passed:missing.length===0&&failures.length===0&&mixed.length===2*(version===1?5:4)&&gazeTrials.length===4,
   scope:'Runtime morph weights, local POSITION vertex deformation and eye rotations; anatomical localization and actual camera/microphone tracking are separate acceptance checks.'};
 }finally{neutral();if(gaze)gaze.autoUpdate=auto;}
}
