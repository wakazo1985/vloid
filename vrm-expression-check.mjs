// R06: observe the actual three-vrm expression manager. Not a tracking engine.
const EPS=1e-5;
const mouths=['aa','ih','ou','ee','oh'],blinks=['blink','blinkLeft','blinkRight'];
const emotionNames=['happy','angry','sad','relaxed','surprised'];
const finite=a=>a.every(Number.isFinite);
const distance=(a,b)=>a.length===b.length?a.reduce((max,v,i)=>Math.max(max,Math.abs(v-b[i])),0):Infinity;
const delta=(a,b)=>a.map((v,i)=>v-b[i]);
const plus=(a,b)=>a.map((v,i)=>v+b[i]);
const scaled=(a,w)=>a.map(x=>x*w);
const binaryWeight=(expression,w)=>expression.isBinary?(w>.5?1:0):w;
const suppression=(expression,group,w)=>expression[group]==='block'?(w>0?0:1):expression[group]==='blend'?1-w:1;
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
   const changed=valid&&distance(full,a)>EPS;
   const halfOk=distance(delta(half,a),scaled(v,binaryWeight(expression,.5)))<EPS;
   const restoredOk=distance(restored,a)<EPS;
   const passed=changed&&halfOk&&restoredOk&&Math.abs(weight-1)<EPS;
   trials.push({name,weight,is_binary:expression.isBinary,morph_changed:changed,half_verified:halfOk,restored:restoredOk,passed});
   if(required.includes(name)&&!passed)failures.push('Required expression failed: '+name);
  }
  const left=vectors.get('blinkLeft'),right=vectors.get('blinkRight');
  const distinct=!!left&&!!right&&distance(left,right)>EPS;
  if(!distinct)failures.push('Left and right blink are not independently distinguishable');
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
  const gazeTrials=[],gazeVectors=[];
  let gazeMode='missing';
  if(gaze){
   gazeMode=gaze.applier?.constructor?.type||'unknown';
   const boneMode=gazeMode==='bone';
   const expressionMode=gazeMode==='expression';
   const initial=eyes.map(e=>e?.quaternion.clone());
   const baseline=state();
   for(const [direction,yaw,pitch] of [['left',15,0],['right',-15,0],['up',0,-15],['down',0,15]]){
    neutral();gaze.yaw=yaw;gaze.pitch=pitch;update();
    const changes=eyes.map((e,i)=>e&&initial[i]?initial[i].angleTo(e.quaternion):null);
    const morphDelta=distance(state(),baseline);
    const expectedName='look'+direction[0].toUpperCase()+direction.slice(1);
    const weight=expressionMode?manager.getValue(expectedName):null;
    const otherWeights=expressionMode?['lookLeft','lookRight','lookUp','lookDown'].filter(n=>n!==expectedName).map(n=>manager.getValue(n)):[];
    if(expressionMode)gazeVectors.push(delta(state(),baseline));
    else if(boneMode)gazeVectors.push(eyes.flatMap(e=>e?e.quaternion.toArray():[]));
    const moved=boneMode?changes.every(v=>Number.isFinite(v)&&v>EPS):expressionMode&&morphDelta>EPS&&Number.isFinite(weight)&&weight>EPS&&otherWeights.every(w=>w===0);
    neutral();
    const restored=boneMode?eyes.every((e,i)=>e&&initial[i]&&initial[i].angleTo(e.quaternion)<EPS):expressionMode&&distance(state(),baseline)<EPS;
    const passed=moved&&restored;
    gazeTrials.push({direction,yaw,pitch,bone_angles:changes,morph_delta:morphDelta,expression_weight:weight,restored,passed});
    if(!passed)failures.push('LookAt failed: '+direction);
   }
   if(gazeVectors.some((v,i)=>gazeVectors.slice(0,i).some(u=>distance(v,u)<EPS)))failures.push('LookAt directions are not distinct');
  }else failures.push('LookAt component missing');
  return {version,required,missing,trials,mixed,blink_distinct:distinct,look_at:{mode:gazeMode,trials:gazeTrials},failures,
   passed:missing.length===0&&failures.length===0&&mixed.length===2*(version===1?5:4)&&gazeTrials.length===4,
   scope:'Runtime morph weights and eye rotations; anatomical localization and actual camera/microphone tracking are separate acceptance checks.'};
 }finally{neutral();if(gaze)gaze.autoUpdate=auto;}
}
