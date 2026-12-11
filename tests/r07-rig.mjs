import assert from 'node:assert/strict';
import {test} from 'node:test';
import * as THREE from 'three';
import {inspectSkin,checkRig,canonicalSkinData,triangleDeformation} from '../vrm-rig-check.mjs';
import {checkSprings,measureJointColliders} from '../vrm-spring-check.mjs';
import {VRMHumanoid,VRMSpringBoneManager,VRMSpringBoneJoint,VRMSpringBoneCollider,VRMSpringBoneColliderShapeSphere,VRMSpringBoneColliderShapeCapsule} from '@pixiv/three-vrm';
function skinFixture(){
 const scene=new THREE.Group(),bone=new THREE.Bone();
 bone.name='root';scene.add(bone);
 const g=new THREE.BufferGeometry();
 g.setAttribute('position',new THREE.Float32BufferAttribute([1,0,0,0,1,0,0,0,1],3));
 g.setAttribute('skinIndex',new THREE.Uint16BufferAttribute([0,0,0,0,0,0,0,0,0,0,0,0],4));
 g.setAttribute('skinWeight',new THREE.Float32BufferAttribute([1,0,0,0,1,0,0,0,1,0,0,0],4));
 const mesh=new THREE.SkinnedMesh(g,new THREE.MeshBasicMaterial());
 scene.add(mesh);scene.updateMatrixWorld(true);mesh.bind(new THREE.Skeleton([bone]));
 return {scene,bone,mesh};
}
test('all three vertices have valid weights and a known bone',()=>{
 const {mesh,bone}=skinFixture();const r=inspectSkin([mesh]);assert.equal(r.passed,true);assert.equal(r.weightsByBone.get(bone),3);assert.equal(r.samples.get(bone).length,3);
});
test('bad weights, invalid joint index and nonfinite bind matrix fail',()=>{
 for(const fault of ['weight','index','inverse']){
  const {mesh}=skinFixture();
  if(fault==='weight')mesh.geometry.attributes.skinWeight.setX(0,.25);
  if(fault==='index')mesh.geometry.attributes.skinIndex.setX(0,1);
  if(fault==='inverse')mesh.skeleton.boneInverses[0].elements[0]=NaN;
  assert.equal(inspectSkin([mesh]).passed,false,fault);
 }
});
test('missing attributes and absent skinned mesh fail',()=>{
 const {mesh}=skinFixture();mesh.geometry.deleteAttribute('skinWeight');
 assert.equal(inspectSkin([mesh]).passed,false);
 assert.equal(inspectSkin([]).passed,false);
});
test('native spring chain mismatch is not passed, zero springs explicitly distinguished',async()=>{
 const scene=new THREE.Group(),head=new THREE.Object3D(),tail=new THREE.Object3D();head.add(tail);tail.position.y=-.1;scene.add(head);
 const poses={};const humanoid={getNormalizedPose:()=>poses,setNormalizedPose:()=>{},getNormalizedBoneNode:()=>null};
 const vrm={scene,humanoid,update:()=>{}};
 const parser={json:{extensions:{VRMC_springBone:{springs:[{joints:[{node:0},{node:1}]}]}}},getDependency:async(_,i)=>[head,tail][i]};
 const r=await checkSprings(vrm,{parser},1);assert.equal(r.structure_passed,false);assert.equal(r.chains[0].missing_pairs.length,1);
 parser.json.extensions.VRMC_springBone.springs=[];
 const z=await checkSprings(vrm,{parser},1);assert.equal(z.structure_passed,true);assert.equal(z.motion_status,'no_springs_declared');
});
test('real Three.js spring manager resolves adjacent head/tail pair',async()=>{
 const scene=new THREE.Group(),parent=new THREE.Object3D(),bone=new THREE.Object3D(),tail=new THREE.Object3D();
 scene.add(parent);parent.add(bone);bone.add(tail);bone.position.y=.2;tail.position.y=-.1;
 scene.updateMatrixWorld(true);
 const manager=new VRMSpringBoneManager();
 manager.addJoint(new VRMSpringBoneJoint(bone,tail,{hitRadius:0,dragForce:.4,gravityPower:.5,gravityDir:new THREE.Vector3(1,0,0),stiffness:.2},[]));manager.setInitState();
 const original=parent.quaternion.clone();
 const humanoid={getNormalizedPose:()=>({}),setNormalizedPose:()=>parent.quaternion.copy(original),getNormalizedBoneNode:n=>n==='head'?parent:null};
 const vrm={scene,humanoid,springBoneManager:manager,update:dt=>{scene.updateMatrixWorld(true);manager.update(dt)}};
 const parser={json:{extensions:{VRMC_springBone:{springs:[{joints:[{node:0},{node:1}]}]}}},getDependency:async(_,i)=>[bone,tail][i]};
 const r=await checkSprings(vrm,{parser},1);assert.equal(r.structure_passed,true,JSON.stringify(r));assert.equal(r.joints.length,1);assert.deepEqual(r.chains[0].runtime_indices,[0]);assert.equal(r.joints[0].finite,true);assert.equal(r.joints[0].motion,'observed');
});

test('upstream sphere and capsule distance detect penetrating and clear spring tails',()=>{
 const root=new THREE.Object3D(),bone=new THREE.Object3D(),tail=new THREE.Object3D();
 root.add(bone);bone.add(tail);tail.position.x=.05;
 const sphere=new VRMSpringBoneCollider(new VRMSpringBoneColliderShapeSphere({radius:.1}));
 const capsule=new VRMSpringBoneCollider(new VRMSpringBoneColliderShapeCapsule({radius:.1,tail:new THREE.Vector3(0,.2,0)}));
 root.add(sphere,capsule);root.updateMatrixWorld(true);
 const j=new VRMSpringBoneJoint(bone,tail,{hitRadius:.01},[{colliders:[sphere,capsule]}]);
 const a=measureJointColliders(j);assert.equal(a.length,2);assert.ok(a.every(x=>x.distance<0));
 tail.position.x=.5;root.updateMatrixWorld(true);
 assert.ok(measureJointColliders(j).every(x=>x.distance>0));
 j.colliderGroups=[];assert.deepEqual(measureJointColliders(j),[]);
});

test('all positive weighted vertex references retained beyond old 32-vertex cap',()=>{
 const {mesh,bone}=skinFixture();const n=120;
 mesh.geometry.setAttribute('position',new THREE.Float32BufferAttribute(new Float32Array(n*3),3));
 mesh.geometry.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(new Uint16Array(n*4),4));
 const w=new Float32Array(n*4);for(let i=0;i<n;i++)w[i*4]=1;
 mesh.geometry.setAttribute('skinWeight',new THREE.Float32BufferAttribute(w,4));
 const r=inspectSkin([mesh]);assert.equal(r.passed,true);assert.equal(r.samples.get(bone).length,n);
});

test('actual spring solver and collider measurement distinguish an unavoidable overlap from a cleared fixture',async()=>{
 const run=async(radius)=>{
  const scene=new THREE.Group(),parent=new THREE.Object3D(),bone=new THREE.Object3D(),tail=new THREE.Object3D();
  scene.add(parent);parent.add(bone);bone.add(tail);tail.position.y=-.1;
  const collider=new VRMSpringBoneCollider(new VRMSpringBoneColliderShapeSphere({radius}));
  bone.add(collider);scene.updateMatrixWorld(true);
  const manager=new VRMSpringBoneManager();
  const joint=new VRMSpringBoneJoint(bone,tail,{hitRadius:.01,dragForce:.4,gravityPower:.2,gravityDir:new THREE.Vector3(1,0,0),stiffness:.3},[{colliders:[collider]}]);
  manager.addJoint(joint);manager.setInitState();
  const base=parent.quaternion.clone(),h={getNormalizedPose:()=>({}),setNormalizedPose:()=>parent.quaternion.copy(base),getNormalizedBoneNode:n=>n==='head'?parent:null};
  const vrm={scene,humanoid:h,springBoneManager:manager,update:dt=>{scene.updateMatrixWorld(true);manager.update(dt)}};
  const parser={json:{extensions:{VRMC_springBone:{springs:[{joints:[{node:0},{node:1}]}]}}},getDependency:async(_,i)=>[bone,tail][i]};
  return checkSprings(vrm,{parser},1);
 };
 const a=await run(.11),b=await run(.05);
 assert.equal(a.collision_status,'penetration_observed');assert.equal(b.collision_status,'no_penetration_over_1mm_observed');
 assert.ok(a.joints[0].max_penetration>.01);assert.equal(b.joints[0].drivers.head.frames,240);assert.equal(b.joints[0].motion,'observed');
});

test('canonical positive skin identity survives unused bone removal and bone-index reorder',()=>{
 const {mesh,bone}=skinFixture(),unused=new THREE.Bone();unused.name='unused';
 const path=b=>b.name;
 const original=canonicalSkinData(mesh,path);
 mesh.skeleton=new THREE.Skeleton([unused,bone]);
 for(let i=0;i<3;i++)mesh.geometry.attributes.skinIndex.setX(i,1);
 const reordered=canonicalSkinData(mesh,path);
 assert.deepEqual(reordered.bones,original.bones);assert.deepEqual(reordered.values,original.values);
 mesh.geometry.attributes.skinWeight.setX(0,.5);
 assert.notDeepEqual(canonicalSkinData(mesh,path).values,original.values);
});

test('triangle deformation detects a newly collapsed triangle, not a neutral degenerate face',()=>{
 const {scene,mesh}=skinFixture();scene.updateMatrixWorld(true);
 const base=triangleDeformation([mesh]).areas;
 mesh.geometry.attributes.position.setXYZ(2,.5,.5,0);
 const r=triangleDeformation([mesh],base).results[0];assert.equal(r.new_near_collapse,1);assert.equal(r.invalid,0);
});
