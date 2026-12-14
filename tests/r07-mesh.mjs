import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Group,Mesh,BoxGeometry,PlaneGeometry,MeshBasicMaterial,Object3D,BufferGeometry,Float32BufferAttribute} from 'three';
import {createMeshMonitor} from '../vrm-mesh-check.mjs';

test('actual BVH finds new surface intersection and distinguishes baseline contact',()=>{
 const scene=new Group(),bone=new Object3D();
 const a=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial());
 const b=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial());
 scene.add(bone,b);bone.add(a);b.position.x=2;scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);
 m.sample('neutral',0);b.position.x=.75;scene.updateMatrixWorld(true);m.sample('head',30);
 const r=m.report();assert.equal(r.errors.length,0,JSON.stringify(r.errors));assert.equal(r.pairs.length,1);assert.equal(r.pairs[0].neutral,false);assert.equal(r.pairs[0].new_intersection_samples,1);assert.equal(r.status,'new_intersections_observed');
});
test('no spring-controlled pairs are explicitly unmeasured',()=>{
 const scene=new Group();const m=createMeshMonitor(scene,[]);m.sample('neutral',0);assert.equal(m.report().status,'no_cross_mesh_pairs');
});

test('same-pose control distinguishes dynamic-only and shared intersections',()=>{
 const scene=new Group(),bone=new Object3D();
 const a=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial()),b=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial());
 scene.add(bone,b);bone.add(a);const m=createMeshMonitor(scene,[{bone}]);
 const move=(x,driver,frame,mode)=>{b.position.x=x;scene.updateMatrixWorld(true);m.sample(driver,frame,mode)};
 move(2,'neutral',0,'dynamic');move(.75,'head',15,'dynamic');move(2,'head',15,'control');
 move(.75,'head',45,'dynamic');move(.75,'head',45,'control');
 const p=m.report().pairs[0];assert.equal(p.dynamic_only.length,1);assert.equal(p.also_in_control.length,1);assert.equal(p.control_missing.length,0);
});

test('joint target association uses actual object ancestry, not names',()=>{
 const scene=new Group(),bone=new Object3D(),duplicate=new Object3D(),tail=new Object3D();
 bone.name=duplicate.name='same';scene.add(bone,duplicate);bone.add(tail);
 const moving=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial()),other=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial());
 tail.add(moving);duplicate.add(other);
 const monitor=createMeshMonitor(scene,[{bone},{bone:duplicate}]);
 const result=monitor.coverage([{index:0,runtime_indices:[0]},{index:1,runtime_indices:[1]}]);
 assert.equal(result.status,'exported_joint_targets_observed');
 assert.deepEqual(result.chain_targets.map(c=>c.mesh_indices),[[0],[1]]);
 assert.ok(result.joint_targets.every(j=>j.meshes[0].rigid_ancestry));
});

test('closed shell containment detects hidden inner mesh without surface crossing',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const inner=new Mesh(new BoxGeometry(.2,.2,.2),new MeshBasicMaterial()),outer=new Mesh(new BoxGeometry(2,2,2),new MeshBasicMaterial());
 bone.add(inner);scene.add(outer);inner.position.x=3;scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);inner.position.x=0;scene.updateMatrixWorld(true);m.sample('head',30);
 const r=m.report();assert.equal(r.errors.length,0,JSON.stringify(r.errors));assert.equal(r.pairs[0].observations[1].surface,false);assert.equal(r.pairs[0].observations[1].containment,'observed');assert.equal(r.pairs[0].new_intersection_samples,1);m.dispose();
});

test('exact pose cache reuses unchanged geometry and invalidates changed geometry',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const a=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial()),b=new Mesh(new BoxGeometry(1,1,1),new MeshBasicMaterial());
 bone.add(a);scene.add(b);b.position.x=2;scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);m.sample('head',1);
 b.position.x=.75;scene.updateMatrixWorld(true);m.sample('head',2);
 const r=m.report();assert.equal(r.errors.length,0);assert.equal(r.pairs[0].new_intersection_samples,1);
 assert.ok(r.performance.geometryReuse>=3);assert.ok(r.performance.pairReuse>=1);assert.equal(r.performance.dualBVH,true);m.dispose();
});

test('dual BVH detects changes with overlapping broad-phase bounds',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const a=new Mesh(new BoxGeometry(1,1,1,8,8,8),new MeshBasicMaterial());
 const b=new Mesh(new BoxGeometry(1,1,1,8,8,8),new MeshBasicMaterial());
 bone.add(a);scene.add(b);b.position.x=.75;scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);
 b.position.x=2;scene.updateMatrixWorld(true);m.sample('head',1);
 b.position.x=.75;scene.updateMatrixWorld(true);m.sample('head',2);
 const r=m.report();assert.equal(r.errors.length,0);assert.deepEqual(r.pairs[0].observations.map(x=>x.surface),[true,false,true]);assert.equal(r.performance.dualBVH,true);m.dispose();
});

test('neutral containment and persistent surface contact are distinguished',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const inner=new Mesh(new BoxGeometry(.2,.2,.2),new MeshBasicMaterial()),outer=new Mesh(new BoxGeometry(2,2,2),new MeshBasicMaterial());bone.add(inner);scene.add(outer);
 scene.updateMatrixWorld(true);const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);m.sample('head',1);
 assert.equal(m.report().pairs[0].baseline_classification,'neutral_containment_observed');m.dispose();
});

test('open mesh inside closed shell is detected without surface crossing',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const inner=new Mesh(new PlaneGeometry(.2,.2),new MeshBasicMaterial()),outer=new Mesh(new BoxGeometry(2,2,2),new MeshBasicMaterial());
 bone.add(inner);scene.add(outer);inner.position.x=3;scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);inner.position.x=0;scene.updateMatrixWorld(true);m.sample('head',1);
 const p=m.report().pairs[0];assert.equal(p.observations[1].surface,false);assert.equal(p.observations[1].containment,'observed');m.dispose();
});

test('proper interior crossing distinguishes intersecting surfaces from coplanar contact',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const a=new Mesh(new PlaneGeometry(1,1),new MeshBasicMaterial()),b=new Mesh(new PlaneGeometry(1,1),new MeshBasicMaterial());
 bone.add(a);scene.add(b);scene.updateMatrixWorld(true);
 const m=createMeshMonitor(scene,[{bone}]);m.sample('neutral',0);
 b.rotation.y=Math.PI/2;b.position.x=.1;b.position.y=.13;scene.updateMatrixWorld(true);m.sample('head',1);
 const p=m.report().pairs[0];assert.equal(p.neutral,true);assert.equal(p.neutral_crossing,false);assert.equal(p.observations[1].crossing,true);assert.equal(p.proper_crossing_samples,1);m.dispose();
});


test('self crossing is detected even with a pre-existing coplanar self contact',()=>{
 const scene=new Group(),bone=new Object3D();scene.add(bone);
 const g=new BufferGeometry();
 g.setAttribute('position',new Float32BufferAttribute([-1,-1,0,1,-1,0,0,1,0,-.7,-.3,0,.7,-.3,0,.1,.7,0],3));
 const m=new Mesh(g,new MeshBasicMaterial());bone.add(m);scene.updateMatrixWorld(true);
 const monitor=createMeshMonitor(scene,[{bone}]);monitor.sample('neutral',0);
 const p=g.attributes.position;p.setZ(3,-.5);p.setZ(4,.5);p.setZ(5,.5);p.needsUpdate=true;
 monitor.sample('head',1);
 const r=monitor.report();assert.equal(r.errors.length,0,JSON.stringify(r.errors));
 const self=r.self_intersections[0];assert.equal(self.neutral,true);assert.equal(self.neutral_crossing,false);
 assert.equal(self.new_intersection_samples,0);assert.equal(self.proper_crossing_samples,1);monitor.dispose();g.dispose();
});
