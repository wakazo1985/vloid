import assert from 'node:assert/strict';
import {test} from 'node:test';
import * as THREE from 'three';
import {VRMExpression,VRMExpressionManager,VRMExpressionMorphTargetBind,VRMLookAt,VRMLookAtExpressionApplier,VRMLookAtRangeMap} from '@pixiv/three-vrm';
import {checkExpressions,localizeFace,regionPass} from '../vrm-expression-check.mjs';

const names=['aa','ih','ou','ee','oh','blink','blinkLeft','blinkRight','happy','angry','sad','relaxed','surprised','lookLeft','lookRight','lookUp','lookDown'];
function fixture({version=1,omit=[],sharedBlink=false,zero=[],override=true}={}){
 const manager=new VRMExpressionManager();
 const geometry=new THREE.BufferGeometry();
 geometry.setAttribute('position',new THREE.Float32BufferAttribute(new Float32Array(names.length*3),3));
 geometry.morphTargetsRelative=true;
 geometry.morphAttributes.position=names.map((n,i)=>{const p=new Float32Array(names.length*3);p[3*i]=.01;return new THREE.Float32BufferAttribute(p,3);});
 const mesh=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial());
 mesh.morphTargetInfluences=names.map(()=>0);
 for(const [i,name] of names.entries()){
  if(omit.includes(name)||version===0&&name==='surprised')continue;
  const expression=new VRMExpression(name);
  expression.isBinary=name==='blinkLeft';
  if(override&&name==='happy'){expression.overrideBlink='block';expression.overrideMouth='blend';expression.overrideLookAt='block';}
  if(override&&name==='angry')expression.isBinary=true;
  expression.addBind(new VRMExpressionMorphTargetBind({primitives:[mesh],index:sharedBlink&&name==='blinkRight'?names.indexOf('blinkLeft'):i,weight:zero.includes(name)?0:1}));
  manager.registerExpression(expression);
 }
 const head=new THREE.Object3D();
 const humanoid={getRawBoneNode:n=>n==='head'?head:null};
 const map=new VRMLookAtRangeMap(30,1);
 const lookAt=new VRMLookAt(humanoid,new VRMLookAtExpressionApplier(manager,map,map,map,map));
 const vrm={expressionManager:manager,humanoid,lookAt,update:dt=>{lookAt.update(dt);manager.update();}};
 return {vrm,mesh,version,run:()=>checkExpressions(vrm,[mesh],version)};
}
test('VRM1 facial motions, binary threshold, mixed override and gaze',()=>{
 const f=fixture();const r=f.run();
 assert.equal(r.passed,true,JSON.stringify(r));
 assert.equal(r.required.length,13);assert.equal(r.mixed.length,10);
 assert.equal(r.look_at.trials.length,4);assert.equal(r.look_at.mixed.length,10);
 assert.equal(r.look_at.mixed.find(t=>t.emotion==='happy'&&t.weight===.5).multiplier,0);
 const happy=r.mixed.find(t=>t.emotion==='happy'&&t.weight===.5);
 assert.equal(happy.mouth_multiplier,.5);assert.equal(happy.blink_multiplier,0);
 assert.ok(f.mesh.morphTargetInfluences.every(x=>x===0));
});
test('VRM0 normalized preset set omits surprised',()=>{
 const r=fixture({version:0,override:false}).run();assert.equal(r.passed,true,JSON.stringify(r));assert.equal(r.required.length,12);
});
test('missing or zero mouth must fail even when all other expressions move',()=>{
 for(const f of [fixture({omit:['ou']}),fixture({zero:['oh']})])assert.equal(f.run().passed,false);
});
test('same left/right blink fails',()=>assert.equal(fixture({sharedBlink:true}).run().passed,false));
test('nonzero weight without geometry fails',()=>{const f=fixture();f.mesh.geometry.morphAttributes.position[names.indexOf('aa')].array.fill(0);assert.equal(f.run().passed,false);});
test('different indices with identical geometry fail',()=>{const f=fixture();f.mesh.geometry.morphAttributes.position[names.indexOf('blinkRight')]=f.mesh.geometry.morphAttributes.position[names.indexOf('blinkLeft')];assert.equal(f.run().passed,false);});
test('missing eye direction fails',()=>assert.equal(fixture({omit:['lookUp']}).run().passed,false));
test('incorrect mixed gaze suppression fails',()=>{
 const f=fixture();const update=f.vrm.update;
 f.vrm.update=dt=>{update(dt);if(f.vrm.expressionManager.getValue('happy')===.5&&f.vrm.expressionManager.getValue('lookLeft')>0)f.mesh.morphTargetInfluences[names.indexOf('lookLeft')]=.5;};
 assert.equal(f.run().passed,false);
});
test('actual nonrestoring or incorrect blend response fails',()=>{
 const f=fixture();const update=f.vrm.update;
 f.vrm.update=dt=>{update(dt);if(f.vrm.expressionManager.getValue('aa')===1&&f.vrm.expressionManager.getValue('happy')===.5)f.mesh.morphTargetInfluences[0]=1;};
 assert.equal(f.run().passed,false);
});

test('eye anchored spatial probe detects swapped blinking and off-face mouth deformation',()=>{
 const root=new THREE.Group(),head=new THREE.Object3D(),left=new THREE.Object3D(),right=new THREE.Object3D();
 root.add(head);head.add(left,right);left.position.x=.05;right.position.x=-.05;
 const g=new THREE.BufferGeometry();
 g.setAttribute('position',new THREE.Float32BufferAttribute([.05,0,0,-.05,0,0,0,-.08,0,0,-.4,0],3));
 g.morphTargetsRelative=true;
 g.morphAttributes.position=[0,1,2,3].map(i=>{const a=new Float32Array(12);a[i*3+1]=.01;return new THREE.Float32BufferAttribute(a,3);});
 const mesh=new THREE.Mesh(g,new THREE.MeshBasicMaterial());root.add(mesh);root.updateMatrixWorld(true);
 const vrm={scene:root,humanoid:{getRawBoneNode:n=>({leftEye:left,rightEye:right}[n]),getNormalizedBoneNode:n=>n==='head'?head:null}};
 const neutral=[0,0,0,0];
 const probe=weights=>localizeFace(vrm,[mesh],neutral,weights);
 assert.equal(regionPass('blinkLeft',probe([1,0,0,0])),true);
 assert.equal(regionPass('blinkLeft',probe([0,1,0,0])),false);
 assert.equal(regionPass('blinkRight',probe([0,1,0,0])),true);
 assert.equal(regionPass('blink',probe([1,1,0,0])),true);
 assert.equal(regionPass('aa',probe([0,0,1,0])),true);
 assert.equal(regionPass('aa',probe([0,0,0,1])),false);
 assert.deepEqual(mesh.morphTargetInfluences,neutral);
 left.position.copy(right.position);root.updateMatrixWorld(true);
 assert.equal(probe([1,0,0,0]).status,'unmeasured');
});
