import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Group,Mesh,BoxGeometry,MeshBasicMaterial,Object3D} from 'three';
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
