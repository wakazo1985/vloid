// R07 diagnostics only. Existing library handles posed geometry and intersection.
import {Matrix4,Vector3,Ray,DoubleSide,Line3} from 'three';
import {MeshBVH,StaticGeometryGenerator} from 'three-mesh-bvh';

const identity=new Matrix4();
function topology(g){
 const p=g.attributes.position,index=g.index,ids=[],keys=new Map();
 for(let i=0;i<p.count;i++){
  const key=[p.getX(i),p.getY(i),p.getZ(i)].join(',');
  if(!keys.has(key))keys.set(key,keys.size);
  ids.push(keys.get(key));
 }
 const triangles=[],edges=new Map(),n=index?index.count:p.count;
 const parent=Array.from({length:keys.size},(_,i)=>i);
 const find=i=>{while(parent[i]!==i){parent[i]=parent[parent[i]];i=parent[i];}return i;};
 const join=(a,b)=>{const x=find(a),y=find(b);if(x!==y)parent[y]=x;};
 for(let i=0;i<n;i+=3){
  const tri=[0,1,2].map(k=>ids[index?index.getX(i+k):i+k]);triangles.push(tri);join(tri[0],tri[1]);join(tri[0],tri[2]);
  for(let k=0;k<3;k++){const a=tri[k],b=tri[(k+1)%3],key=a<b?a+':'+b:b+':'+a;edges.set(key,(edges.get(key)||0)+1);}
 }
 const representatives=new Map();
 for(let i=0;i<ids.length;i++){const root=find(ids[i]);if(!representatives.has(root))representatives.set(root,i);}
 return {triangles,representatives:[...representatives.values()],closed:edges.size>0&&triangles.every(t=>new Set(t).size===3)&&[...edges.values()].every(n=>n===2)};
}
// Existing BVH/ExtendedTriangle determines the intersection; classify
// strict noncoplanar interior crossing separately from touching/coincidence.
function strictCrossing(x,y,line){
 const epsilon=1e-6;
 if(line.distance()<=epsilon)return false;
 const straddles=(tri,plane)=>{
  const d=[tri.a,tri.b,tri.c].map(v=>plane.distanceToPoint(v));
  return Math.min(...d)<-epsilon&&Math.max(...d)>epsilon;
 };
 return straddles(x,y.plane)&&straddles(y,x.plane);
}
export function properCrossing(a,b){
 const line=new Line3();
 return a.bvhcast(b,identity,{intersectsTriangles:(x,y)=>x.intersectsTriangle(y,line,true)&&strictCrossing(x,y,line)});
}
export function selfIntersectionDetails(bvh,topo){
 const line=new Line3();let hit=false;
 const crossing=bvh.bvhcast(bvh,identity,{intersectsTriangles:(a,b,i,j)=>{
  const x=bvh.resolveTriangleIndex(i),y=bvh.resolveTriangleIndex(j);
  if(x>=y||topo.triangles[x].some(v=>topo.triangles[y].includes(v)))return false;
  if(!a.intersectsTriangle(b,line,true))return false;
  hit=true;
  return strictCrossing(a,b,line);
 }});
 return {hit,crossing:!!crossing};
}
export function selfIntersection(bvh,topo){return selfIntersectionDetails(bvh,topo).hit;}
function interior(point,bvh){
 // A closed triangulated shell is required. Use library raycasts, not a
 // replacement intersection solver. Three independent directions reduce
 // edge/vertex degeneracy; disagreement remains indeterminate.
 const votes=[new Vector3(1,.371,.127),new Vector3(.173,1,.419),new Vector3(.293,.217,1)].map(d=>{
  const hits=bvh.raycast(new Ray(point,d.normalize()),DoubleSide).map(h=>h.distance).filter(d=>d>1e-7).sort((a,b)=>a-b);
  const unique=hits.filter((d,i)=>!i||d-hits[i-1]>1e-7);
  return unique.length%2===1;
 });
 return votes.every(v=>v===votes[0])?votes[0]:null;
}
export function containment(a,b){
 if(!a.topo.closed&&!b.topo.closed)return 'not_closed';
 const votes=[];
 for(const [source,target] of [[a,b],[b,a]])if(target.topo.closed){
  for(const i of source.topo.representatives)votes.push(interior(new Vector3().fromBufferAttribute(source.g.attributes.position,i),target.bvh));
 }
 return votes.some(v=>v===true)?'observed':votes.some(v=>v===null)?'indeterminate':'not_observed_at_test_points';
}
export function createMeshMonitor(scene,joints){
 const meshes=[];scene.traverse(o=>{if(o.isMesh&&o.geometry?.attributes?.position)meshes.push(o)});
 const springBones=new Map();
 for(const [i,j] of joints.entries()){const row=springBones.get(j.bone)||[];row.push(i);springBones.set(j.bone,row);}
 const influences=bone=>{const ids=new Set();for(let p=bone;p;p=p.parent)for(const i of springBones.get(p)||[])ids.add(i);return ids;};
 const inventory=meshes.map((m,index)=>{
  const ix=m.geometry.getAttribute('skinIndex'),w=m.geometry.getAttribute('skinWeight');
  const used=new Set(),jointVertices=new Map(),rigid=influences(m);
  if(m.isSkinnedMesh&&ix&&w){
   for(let i=0;i<ix.count;i++){
    const vertexJoints=new Set();
    for(const k of ['getX','getY','getZ','getW']){
     if(w[k](i)>1e-6){const b=m.skeleton.bones[ix[k](i)];if(b){const ids=influences(b);if(ids.size)used.add(b);for(const id of ids)vertexJoints.add(id);}}
    }
    for(const id of vertexJoints)jointVertices.set(id,(jointVertices.get(id)||0)+1);
   }
  }
  return {index,name:m.name,spring_influenced:jointVertices.size>0||rigid.size>0,spring_bones:[...used].map(b=>b.name),vertex_count:m.geometry.attributes.position.count,
   joint_influences:[...new Set([...jointVertices.keys(),...rigid])].sort((a,b)=>a-b).map(joint_index=>({joint_index,weighted_vertices:jointVertices.get(joint_index)||0,rigid_ancestry:rigid.has(joint_index)}))};
 });
 const pairs=[];
 for(let i=0;i<meshes.length;i++)for(let j=i+1;j<meshes.length;j++)if(inventory[i].spring_influenced||inventory[j].spring_influenced)pairs.push({a:i,b:j,samples:0,neutral:null,intersecting_samples:0,new_intersection_samples:0,first_new_intersection:null,observations:[]});
 const errors=[],frames=[],cache=new Map(),pairCache=new Map();
 let geometryUpdates=0,geometryReuse=0,pairReuse=0;
 const equal=(a,b)=>a&&b&&a.length===b.length&&a.every((v,i)=>v===b[i]);
 const state=m=>{m.skeleton?.update();return [...m.matrixWorld.elements,...(m.skeleton?.boneMatrices||[]),...(m.morphTargetInfluences||[]),m.geometry.attributes.position.version,m.geometry.index?.version??0];};
 const selfRows=inventory.filter(m=>m.spring_influenced).map(m=>({index:m.index,neutral:null,neutral_crossing:false,samples:0,new_intersection_samples:0,proper_crossing_samples:0,first_new_intersection:null,first_crossing:null}));
 function sample(driver,frame,mode='dynamic'){
  const required=new Set([...pairs.flatMap(p=>[p.a,p.b]),...selfRows.map(p=>p.index)]);
  const geometries=cache;
  try{
   for(const i of required){
    let item=cache.get(i);const signature=state(meshes[i]);
    if(item&&equal(item.signature,signature)){geometryReuse++;continue;}
    geometryUpdates++;
    // Rebuild posed positions on any actual matrix or morph change.
    const generator=new StaticGeometryGenerator(meshes[i]);
    generator.attributes=['position'];generator.useGroups=false;generator.applyWorldTransforms=true;
    if(!item){
     const g=generator.generate(),topo=topology(g),bvh=new MeshBVH(g,{indirect:true});
     g.computeBoundingBox();g.boundsTree=bvh;item={g,topo,bvh,signature,revision:1};cache.set(i,item);
    }else{
     generator.generate(item.g);item.g.computeBoundingBox();item.bvh.refit();item.signature=signature;item.revision++;
    }
   }
   for(const p of pairs){
    const a=geometries.get(p.a),b=geometries.get(p.b);
    const key=p.a+':'+p.b;let test=pairCache.get(key);
    if(test&&test.a===a.revision&&test.b===b.revision)pairReuse++;
    else{
     const disjoint=!a.g.boundingBox.intersectsBox(b.g.boundingBox);
     // Both geometries have an upstream BVH: intersectsGeometry uses the
     // other tree's shapecast instead of enumerating every triangle.
     const surface=!disjoint&&a.bvh.intersectsGeometry(b.g,identity);
     const enclosed=surface?'surface_intersects':disjoint?'disjoint_bounds':containment(a,b);
     const crossing=surface&&properCrossing(a.bvh,b.bvh);
     test={a:a.revision,b:b.revision,surface,enclosed,crossing,hit:surface||enclosed==='observed'};pairCache.set(key,test);
    }
    const {surface,enclosed,crossing,hit}=test;
    if(driver==='neutral'){p.neutral=hit;p.neutral_containment=enclosed;p.neutral_crossing=crossing;}
    p.observations.push({driver,frame,mode,hit,surface,crossing,containment:enclosed});
    if(mode!=='control'){p.samples++;if(hit)p.intersecting_samples++;
    if(hit&&p.neutral===false){p.new_intersection_samples++;p.first_new_intersection??={driver,frame};}}
   }
   for(const p of selfRows){
    const item=cache.get(p.index);
    if(item.selfRevision!==item.revision){item.selfHit=selfIntersectionDetails(item.bvh,item.topo);item.selfRevision=item.revision;}
    const {hit,crossing}=item.selfHit;
    if(driver==='neutral'){p.neutral=hit;p.neutral_crossing=crossing;}
    if(mode!=='control'){
     p.samples++;
     if(hit&&p.neutral===false){p.new_intersection_samples++;p.first_new_intersection??={driver,frame};}
     if(crossing&&driver!=='neutral'){p.proper_crossing_samples++;p.first_crossing??={driver,frame};}
    }
   }
   frames.push({driver,frame,mode});
   return pairs.some(p=>p.observations.at(-1)?.hit&&p.neutral===false)||selfRows.some(p=>p.first_new_intersection?.driver===driver&&p.first_new_intersection?.frame===frame);
  }catch(error){errors.push({driver,frame,error:String(error)});return true;}
 }
 function report(){
  for(const p of pairs){
   const controls=new Map(p.observations.filter(o=>o.mode==='control').map(o=>[o.driver+':'+o.frame,o.hit]));
   p.dynamic_only=[];p.also_in_control=[];p.control_missing=[];
   const dynamic=p.observations.filter(o=>o.mode==='dynamic'&&o.driver!=='neutral');
   p.baseline_classification=!p.neutral?'no_neutral_contact':p.neutral_containment==='observed'?'neutral_containment_observed':p.neutral_crossing?'neutral_interior_crossing_observed':dynamic.some(o=>!o.hit)?'neutral_contact_varies_with_pose':'persistent_neutral_contact_unclassified';
   p.proper_crossing_samples=dynamic.filter(o=>o.crossing).length;
   p.baseline_containment_samples=dynamic.filter(o=>o.containment==='observed').length;
   p.containment_indeterminate_samples=dynamic.filter(o=>o.containment==='indeterminate').length;
   for(const o of p.observations.filter(o=>o.mode==='dynamic'&&o.driver!=='neutral'&&o.hit&&p.neutral===false)){
    const key=o.driver+':'+o.frame, entry={driver:o.driver,frame:o.frame};
    if(!controls.has(key))p.control_missing.push(entry);else if(controls.get(key))p.also_in_control.push(entry);else p.dynamic_only.push(entry);
   }
  }
  return {engine:'three-mesh-bvh@0.9.8',inventory,pairs,self_intersections:selfRows,frames,errors,performance:{geometryUpdates,geometryReuse,pairReuse,dualBVH:[...cache.values()].every(x=>x.g.boundsTree===x.bvh)},
   status:errors.length?'failed':!pairs.length&&!selfRows.length?'no_cross_mesh_pairs':[...pairs,...selfRows].some(p=>p.new_intersection_samples)?'new_intersections_observed':[...pairs,...selfRows].some(p=>p.neutral)?'baseline_intersections_observed':'no_intersections_at_sampled_frames',
   scope:'Sampled cross-mesh triangle surface intersection with same-pose reset-spring control; neutral contacts may be intentional. Control is a diagnostic comparison, not proof of cause. Includes non-adjacent triangle self-intersection and component containment against a closed shell; open-open containment, baseline contacts and unsampled frames remain unclassified. Not a penetration-depth measurement.'};
 }
 function coverage(chains){
  const jointTargets=joints.map((j,index)=>({index,name:j.bone.name,meshes:inventory.filter(m=>m.joint_influences.some(x=>x.joint_index===index)).map(m=>({index:m.index,name:m.name,...m.joint_influences.find(x=>x.joint_index===index)}))}));
  const chainTargets=chains.map(c=>({index:c.index,runtime_indices:c.runtime_indices,mesh_indices:[...new Set(c.runtime_indices.flatMap(i=>jointTargets[i]?.meshes.map(m=>m.index)||[]))],
   unassociated_joints:c.runtime_indices.filter(i=>!jointTargets[i]?.meshes.length)}));
  return {joint_targets:jointTargets,chain_targets:chainTargets,static_or_unassociated_meshes:inventory.filter(m=>!m.spring_influenced).map(m=>({index:m.index,name:m.name,reason:'No positive skin weight under a spring joint and no spring ancestor; native static intent is not established'})),
   status:jointTargets.every(j=>j.meshes.length)?'exported_joint_targets_observed':'unassociated_joints_present',
   scope:'Runtime object identity, hierarchy and positive vertex weights; native VRoid group ownership not inferred from names.'};
 }
 function dispose(){for(const item of cache.values()){item.g.boundsTree=null;item.g.dispose();}cache.clear();pairCache.clear();}
 return {sample,report,coverage,dispose};
}
