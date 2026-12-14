"""Invoke local three-vrm runtime and verify its report belongs to the output."""
import json,subprocess
from pathlib import Path
from native_output import digest

def verify_face_evidence(out,report):
    out=Path(out).resolve()
    facial=report["facial"];render=report.get("face_render",{})
    expected={"neutral","neutral-repeat","neutral-restored",*facial["required"]}
    files=render.get("files",[])
    if render.get("status")!="captured" or len(files)!=len(expected) or {f.get("name") for f in files}!=expected:
        raise RuntimeError("Required front-face render evidence missing")
    from PIL import Image
    for f in files:
        name=f["name"];relative="stage12-face-evidence/"+name+".png"
        p=out/relative
        if f.get("path")!=relative or p.is_symlink() or not p.resolve().is_relative_to(out) or not p.is_file() or digest(p)!=f.get("sha256") or p.stat().st_size!=f.get("bytes"):
            raise RuntimeError("Face evidence identity mismatch: "+name)
        with Image.open(p) as im:
            if im.format!="PNG" or im.size!=(512,512):raise RuntimeError("Invalid face evidence image: "+name)
            im.verify()
    return render

def verify_rig_evidence(report,version,declared_chains):
    rig=report.get("rig",{})
    spring=report.get("spring",{})
    if rig.get("version")!=version or rig.get("passed") is not True or rig.get("skin",{}).get("passed") is not True or rig.get("failures")!=[]:
        raise RuntimeError("Humanoid or skin validation failed")
    if rig.get("unweighted_required"):
        raise RuntimeError("Required humanoid bone has no descendant skin-weight evidence: "+str(rig["unweighted_required"]))
    if spring.get("version")!=version or spring.get("structure_passed") is not True or spring.get("failures")!=[]:
        raise RuntimeError("Spring structure validation failed")
    chains=spring.get("chains",[])
    if len(chains)!=declared_chains:
        raise RuntimeError("Spring chain coverage differs from export inspection")
    if chains:
        if spring.get("motion_status")!="observed" or any(c.get("motion_status")!="observed" or c.get("unconfirmed")!=[] or c.get("unsettled")!=[] for c in chains):
            raise RuntimeError("One or more spring chains lack motion or settling evidence")
    elif spring.get("motion_status")!="no_springs_declared":
        raise RuntimeError("Missing explicit no-springs status")
    return {"rig":"observed","spring":"observed" if chains else "no_springs_declared",
            "native_target_coverage":"unconfirmed","collision_free":"unconfirmed",
            "collider_measurement":[{"index":c.get("index"),"status":c.get("collision_status","unmeasured")} for c in chains]}

def verify_deformation_sweep(rig):
    policy=rig.get("deformation_policy",{})
    if policy.get("individual_angles_rad")!=[-.5,-.25,.25,.5] or policy.get("combined_angles_rad")!=[-.7,-.35,.35,.7]:
        raise RuntimeError("Deformation sweep evidence missing")
    failures=[]
    for t in rig.get("trials",[]):
        if t.get("status")=="missing":continue
        if len(t.get("axes",[]))!=12 or any(not x.get("finite") for x in t["axes"]):
            failures.append({"bone":t["name"],"reason":"incomplete individual rotation sweep"})
    for p in rig.get("combined",[]):
        if p.get("status")=="not_available":continue
        if len(p.get("steps",[]))!=4:failures.append({"pose":p["label"],"reason":"incomplete combined sweep"})
        for step in p.get("steps",[]):
            for m in step["triangles"]:
                if m.get("invalid") or m.get("new_near_collapse"):failures.append({"pose":p["label"],"radians":step["radians"],"mesh":m["mesh_index"],"invalid":m["invalid"],"near_collapse":m["new_near_collapse"]})
    return {"passed":not failures,"failures":failures,"scope":"Numerical stress test; not anatomical joint-range certification"}

def verify_collider_quality(spring):
    status=spring.get("collision_status")
    if status not in ("no_penetration_over_1mm_observed","coverage_incomplete","no_springs_declared","penetration_observed","invalid"):
        raise RuntimeError("Collider measurement status missing")
    failed=[{"index":j.get("index"),"name":j.get("name"),"max_penetration_m":j.get("max_penetration"),"trials":j.get("collider_trials",[])}
            for j in spring.get("joints",[]) if j.get("collision_status") in ("penetration_observed","invalid")]
    return {"status":status,"failed_joints":failed,"mesh_collision":"unconfirmed",
            "passed":status not in ("penetration_observed","invalid") and not failed}

def verify_full_mesh_evidence(report):
    """Check the complete recorded measurement domain, not just frame labels.

    A successful detector execution is not a collision-free certification.
    """
    if report.get("mode") not in ("physics-full","full") or report.get("spring",{}).get("mesh_sampling")!="all_240_frames_per_driver":
        raise RuntimeError("Full physics measurement mode required")
    mesh=report.get("mesh_intersections",{})
    if mesh.get("errors")!=[]:raise RuntimeError("Mesh measurement errors or missing error record")
    drivers=("head","spine","hips")
    expected={("neutral",0,"dynamic")} | {(d,f,"dynamic") for d in drivers for f in range(240)}
    def frame_key(f):
        if type(f.get("frame")) is not int:raise RuntimeError("Invalid mesh frame index")
        return (f.get("driver"),f["frame"],f.get("mode"))
    frames=[frame_key(f) for f in mesh.get("frames",[])]
    frame_set=set(frames)
    if len(frames)!=len(frame_set) or {f for f in frames if f[2]=="dynamic"}!=expected or any(f[2] not in ("dynamic","control") or (f[2]=="control" and (f[0] not in drivers or not 0<=f[1]<240)) for f in frames):
        raise RuntimeError("Missing, duplicate or unexpected full mesh frames")
    inventory=mesh.get("inventory")
    if not isinstance(inventory,list) or not inventory:
        raise RuntimeError("Missing mesh measurement inventory")
    if any(type(m.get("index")) is not int or type(m.get("spring_influenced")) is not bool for m in inventory):
        raise RuntimeError("Invalid mesh measurement inventory")
    ids=[m["index"] for m in inventory]
    if ids!=list(range(len(ids))):raise RuntimeError("Invalid or duplicate mesh indices")
    moving={m["index"] for m in inventory if m["spring_influenced"]}
    expected_pairs={(a,b) for a in ids for b in ids if a<b and (a in moving or b in moving)}
    pairs=mesh.get("pairs",[])
    observed_pairs=[(p.get("a"),p.get("b")) for p in pairs]
    if len(observed_pairs)!=len(set(observed_pairs)) or set(observed_pairs)!=expected_pairs:
        raise RuntimeError("Missing, duplicate or unexpected mesh pair measurement")
    self_rows=mesh.get("self_intersections",[])
    self_ids=[p.get("index") for p in self_rows]
    if len(self_ids)!=len(set(self_ids)) or set(self_ids)!=moving:
        raise RuntimeError("Missing, duplicate or unexpected mesh self measurement")
    for p in pairs+self_rows:
        if p.get("samples")!=721 or type(p.get("neutral")) is not bool:
            raise RuntimeError("Incomplete per-mesh dynamic measurements")
    for p in pairs:
        if [frame_key(f) for f in p.get("observations",[])]!=frames or any(type(f.get("hit")) is not bool for f in p.get("observations",[])):
            raise RuntimeError("Incomplete per-pair frame observations")
    return {"status":"observed","dynamic_frames":720,"neutral_frames":1,"control_frames":len(frames)-721,"pairs":len(pairs),"self_meshes":len(self_rows)}

def verify_mesh_quality(mesh):
    status=mesh.get("status")
    if status not in ("no_cross_mesh_pairs","new_intersections_observed","baseline_intersections_observed","no_intersections_at_sampled_frames") or mesh.get("errors")!=[]:
        raise RuntimeError("Mesh intersection measurement failed or missing")
    failed=[{"a":p["a"],"b":p["b"],"new_intersection_samples":p["new_intersection_samples"],
             "dynamic_only":p.get("dynamic_only",[]),"also_in_control":p.get("also_in_control",[]),"control_missing":p.get("control_missing",[])}
            for p in mesh.get("pairs",[]) if p.get("new_intersection_samples",0)>0]
    self_failed=[p for p in mesh.get("self_intersections",[]) if p.get("new_intersection_samples",0)>0 or p.get("neutral_crossing") or p.get("proper_crossing_samples",0)>0]
    baseline=[{"a":p["a"],"b":p["b"],"classification":p.get("baseline_classification","unclassified")} for p in mesh.get("pairs",[]) if p.get("neutral") is True]
    contained=[p for p in mesh.get("pairs",[]) if p.get("baseline_classification")=="neutral_containment_observed" or p.get("baseline_containment_samples",0)>0]
    crossing=[p for p in mesh.get("pairs",[]) if p.get("neutral_crossing") or p.get("proper_crossing_samples",0)>0]
    return {"status":status,"failed_pairs":failed,"failed_self_intersections":self_failed,"baseline_contacts":baseline,"containment_failures":[{"a":p["a"],"b":p["b"]} for p in contained],"interior_crossing_failures":[{"a":p["a"],"b":p["b"],"neutral":p.get("neutral_crossing"),"samples":p.get("proper_crossing_samples",0)} for p in crossing],"passed":status!="new_intersections_observed" and not failed and not self_failed and not contained and not crossing,
            "full_mesh_collision_certification":"unconfirmed"}

def native_physics_inventory(native,spring,exported_targets=None):
    # Native IDs and exported glTF node IDs are distinct namespaces. No
    # inferred name matching or automatic static exemption is permitted.
    before=native.get("before",{})
    targets=[]
    for category,entry in before.get("hair_physics",{}).items():
        for gid in entry["groups"]:
            count=entry["parameters"].get(f"hair_bones/{gid}/BoneCount")
            targets.append({"kind":"hair","category":category,"id":gid,"bone_count":count,"status":"unmapped"})
    if "hair_targets" in before:
        for group in before["hair_targets"]:
            targets.append({"kind":"hair_geometry","id":group["scope"],"category":group["category"],"native":group,"status":"unmapped"})
    else:
        for group in before.get("hair",[]):targets.append({"kind":"hair_geometry","native":group,"status":"unmapped"})
    for ident,params in before.get("accessories",{}).items():
        targets.append({"kind":"accessory","id":ident,"parameters":params,"status":"unclassified"})
    if "worn_clothing" in before:
        for item in before["worn_clothing"]:targets.append({"kind":"clothing_item","id":item["id"],"native_type":item["type"],"status":"unclassified"})
    elif before.get("group_counts"):
        targets.append({"kind":"clothing_inventory_unknown","group_counts":before["group_counts"],"status":"unclassified"})
    return {"status":"unconfirmed","native_targets":targets,"exported_chains":spring.get("chains",[]),
            "static_exemptions":[],"hair_physics_categories":sorted(before.get("hair_physics",{})),"exported_target_associations":exported_targets or {},"reason":"Native-to-export identity and mesh collision evidence required"}

def compare_native_weighted_bones(native,export):
    nodes={n["id"]:n for n in native.get("nodes",[])}
    weighted=set()
    for mesh in native.get("meshes",[]):
        for row in mesh.get("weights",[]):
            for i,w in zip(row["indices"],row["weights"]):
                if w>1e-6:weighted.add(mesh["bone_nodes"][i])
    runtime=export.get("weighted_bones",[])
    rows=[];matched={}
    for ident in sorted(weighted):
        node=nodes.get(ident)
        if not node:raise RuntimeError("Native weighted bone missing from snapshot")
        candidates=[r for r in runtime if r["name"]==node["name"]]
        native_names=[n for n in nodes.values() if n["name"]==node["name"] and n["id"] in weighted]
        row={"native_id":ident,"native_name":node["name"],"status":"unmatched"}
        if len(candidates)==1 and len(native_names)==1:
            matched[ident]=candidates[0];row.update(status="name_and_weight_observed",export_key=candidates[0]["key"])
        elif candidates:row["status"]="ambiguous"
        rows.append(row)
    for row in rows:
        ident=row["native_id"]
        if ident not in matched:continue
        parent=nodes[ident].get("parent")
        visited=set()
        while parent is not None and parent not in matched:
            if parent in visited or parent not in nodes:raise RuntimeError("Invalid native bone ancestry")
            visited.add(parent);parent=nodes[parent].get("parent")
        if parent is not None and matched[parent]["key"] not in matched[ident]["ancestors"]:
            row["status"]="ancestry_mismatch"
        else:row["status"]="weighted_hierarchy_observed"
    return {"status":"observed" if rows and all(r["status"]=="weighted_hierarchy_observed" for r in rows) else "unconfirmed","bones":rows,
            "scope":"Unique exact native body bone names, positive skin influence and matched ancestor relationships; not complete hair/accessory identity or bind-pose equivalence"}

def classify_target_coverage(inventory,report):
    targets=inventory["native_targets"]
    springs={j["index"]:j for j in report["spring"].get("joints",[])}
    # Native bone groups explicitly specify the intention to animate.
    # A geometry-only removal with a matching owner and no spring influence
    # contradicts that intention. No length-based guess about short hair.
    for t in targets:
        if t["kind"]=="hair" and isinstance(t.get("bone_count"),int) and t["bone_count"]>0 and not t.get("runtime_joints"):
            t["status"]="expected_spring_unmapped"
        if t["kind"]=="hair_geometry" and t.get("status")=="static_export_evidence":
            native=t.get("native",{});transferable=native.get("transferable_id")
            related=[h for h in targets if h["kind"]=="hair" and h.get("category")==t.get("category") and isinstance(transferable,str) and h["id"].startswith(transferable+"/")]
            evidence=t.get("static_evidence",{})
            if related:t["status"]="static_conflicts_with_native_spring_owner"
            elif (isinstance(transferable,str) and transferable and
                  t.get("category") in inventory.get("hair_physics_categories",[]) and
                  evidence.get("isolated_removal_restored") is True and
                  evidence.get("rigid_humanoid_role")=="head" and
                  evidence.get("rigid_humanoid_binding") and t.get("runtime_meshes") and
                  t.get("runtime_joints")==[]):
                # Positive rigid head construction and verified absence of a
                # native spring owner in the enumerated category. No length
                # heuristic, no removal of springs and no guess at author intent.
                t["status"]="static_verified"
                evidence["intent"]="native_ungrouped_rigid_head_construction"
                inventory.setdefault("static_exemptions",[]).append({"kind":t["kind"],"id":t["id"],**evidence})
            else:t["status"]="static_intent_unconfirmed"
        if t.get("status")=="observed_control_response":
            indices=t.get("runtime_joints",[])
            if not indices or any(i not in springs or springs[i].get("motion")!="observed" or not springs[i].get("settled") for i in indices):
                t["status"]="dynamic_evidence_incomplete"
    # Shared control is supported if every native group maps to the actual
    # same exported target, not just by matching names or assuming exclusivity.
    for t in targets:
        if t["kind"]!="hair" or t.get("status")!="shared_control_pending":continue
        indices=set(t.get("runtime_joints",[]))
        related=[g for g in targets if g["kind"]=="hair_geometry" and g.get("category")==t.get("category") and g.get("status")=="observed_control_response" and set(g.get("runtime_joints",[]))==indices and isinstance(g.get("native",{}).get("transferable_id"),str) and t["id"].startswith(g["native"]["transferable_id"]+"/")]
        if len(related)==1 and indices and all(i in springs and springs[i].get("motion")=="observed" and springs[i].get("settled") for i in indices):
            t["status"]="observed_control_response"
            t["ownership"]="shared_control_corroborated_by_isolated_geometry"
    # Do not silently mark unsupported static items as verified.
    unresolved=[t for t in targets if t.get("status") not in ("observed_control_response","static_verified")]
    covered={i for t in targets if t.get("status")=="observed_control_response" for i in t.get("runtime_joints",[])}
    return {"unresolved_targets":unresolved,"unowned_runtime_joints":sorted(set(springs)-covered)}

def physics_export_signature(report):
    inventory=report.get("export_inventory",{})
    def unique(rows):
        out={}
        for row in rows:
            key=row["key"]
            if key in out or row.get("ambiguous_bone_paths"):
                raise RuntimeError("Ambiguous physics export identity: "+key)
            out[key]={k:v for k,v in row.items() if k!="index"}
        return out
    joints=unique(inventory.get("joints",[]))
    meshes=unique(inventory.get("meshes",[]))
    if not meshes:raise RuntimeError("Missing physics export mesh evidence")
    rows=report["spring"]["joints"]
    indexed={j["index"]:j for j in inventory.get("joints",[])}
    settings={}
    for row in rows:
        ident=indexed.get(row["index"])
        if ident is None or ident["key"] in settings:raise RuntimeError("Unmatched or duplicate physics spring identity")
        if any(ident.get(k)!=row.get(k) for k in ("name","child")):raise RuntimeError("Physics joint identity differs")
        settings[ident["key"]]=row["settings"]
    if settings.keys()!=joints.keys():raise RuntimeError("Missing physics spring settings")
    return {"joints":joints,"meshes":meshes,"settings":settings}

def verify_final_physics_signature(trial,report):
    if trial.get("status") not in ("not_needed","candidate_accepted"):
        raise RuntimeError("Native physics trial did not succeed")
    expected=trial.get("final_export_signature")
    if not isinstance(expected,dict) or expected!=physics_export_signature(report):
        raise RuntimeError("Final VRM differs from verified native physics export")
    return {"status":"observed","meshes":len(expected["meshes"]),"joints":len(expected["joints"])}

def _verify_vrm_runtime(root,out,export_report,env):
    root=Path(root);out=Path(out)
    vrm=out/(out.name+".vrm")
    expected=export_report["vrm_receipt"]["sha256"]
    if digest(vrm)!=expected:raise RuntimeError("Exported VRM hash mismatch")
    dest=root/"runtime/vrm-check";node=root/"runtime/node-v22.16.0-win-x64/node.exe"
    script=dest/"vrm-runtime-check.mjs";report=out/"stage12-vrm-runtime.json"
    if not all(p.is_file() for p in (node,script,dest/"vrm-expression-check.mjs",dest/"vrm-rig-check.mjs",dest/"vrm-spring-check.mjs",dest/"vrm-mesh-check.mjs",dest/"vrm-streaming-check.mjs")):raise RuntimeError("Local VRM runtime setup missing")
    if report.exists():raise RuntimeError("Runtime report already exists")
    with (out/"stage12-vrm-runtime.log").open("wb") as log:
        subprocess.run([str(node),str(script),str(vrm),str(report),"full"],cwd=dest,
            env={**env,"PLAYWRIGHT_BROWSERS_PATH":str(dest/"browsers")},stdout=log,stderr=subprocess.STDOUT,timeout=1200,check=True)
    r=json.loads(report.read_text(encoding="utf8"))
    if r.get("sha256")!=expected or digest(vrm)!=expected or r.get("passed") is not True:
        raise RuntimeError("VRM runtime report invalid")
    if r.get("facial",{}).get("passed") is not True or r["facial"].get("version")!=export_report["vrm_version_requested"]:
        raise RuntimeError("Required facial expressions or lookAt failed")
    from streaming_validation import verify_streaming_evidence
    r["streaming_acceptance"]=verify_streaming_evidence(out,r,export_report["vrm_version_requested"])
    r["rig_acceptance"]=verify_rig_evidence(r,export_report["vrm_version_requested"],export_report["inspection"]["spring_bone"]["chains"])
    r["deformation_sweep"]=verify_deformation_sweep(r["rig"])
    from job_diagnostics import atomic_json
    atomic_json(report,r)
    if not r["deformation_sweep"]["passed"]:raise RuntimeError("Near-collapsed triangle or incomplete deformation stress test; see runtime report")
    native=json.loads((out/"stage12-validation.json").read_text(encoding="utf8"))
    r["native_body_correspondence"]=compare_native_weighted_bones(json.loads((out/"stage12-rig-before.json").read_text(encoding="utf8")),r.get("export_inventory",{}))
    r["native_physics_inventory"]=native_physics_inventory(native,r["spring"],r.get("spring_targets"))
    trial_path=out/"stage11-physics-trials"/"report.json"
    if not trial_path.is_file():raise RuntimeError("Missing native physics trial evidence")
    if trial_path.is_file():
        trial=json.loads(trial_path.read_text(encoding="utf8"))
        r["native_physics_inventory"]["final_export_verification"]=verify_final_physics_signature(trial,r)
        r["native_physics_inventory"]["correction_evidence"]={"status":trial.get("status"),"accepted_options":trial.get("result",{}).get("options",[]),
            "observed_control_changes":[{"option":x.get("option"),"exported_changes":x.get("exported_control_changes",[]),"retained":x.get("retained",False)} for x in trial.get("trials",[])],
            "scope":"Empirical export-setting response, not exclusive mesh ownership"}
        r["native_physics_inventory"]["worn_mapping"]=trial.get("worn_mapping",[])
        mapping=trial.get("hair_mapping",{})
        r["native_physics_inventory"]["hair_mapping"]=mapping
        chains=r["spring"].get("chains",[])
        joint_targets={j["index"]:j for j in r.get("spring_targets",{}).get("joint_targets",[])}
        groups={(g.get("category"),g.get("group_id")):g for g in mapping.get("groups",[])}
        item_map={(m.get("kind"),m.get("id")):m for m in trial.get("worn_mapping",[])}
        final_export=r.get("export_inventory",{})
        joint_by_key={x["key"]:x for x in final_export.get("joints",[])}
        mesh_by_key={x["key"]:x for x in final_export.get("meshes",[])}
        for target in r["native_physics_inventory"]["native_targets"]:
            kind=target["kind"]
            if kind in ("clothing_item","accessory","hair_geometry") and "id" in target:
                item=item_map.get(("clothing" if kind=="clothing_item" else kind,target["id"]))
                if item and item.get("restored_export_verified") and item.get("status") in ("observed_removed_target","observed_shared_target","static_export_evidence"):
                    if all(k in joint_by_key for k in item["joint_keys"]) and item["mesh_keys"] and all(k in mesh_by_key for k in item["mesh_keys"]):
                        target["status"]="observed_control_response" if item["joint_keys"] else "static_export_evidence"
                        target["runtime_joints"]=[joint_by_key[k]["index"] for k in item["joint_keys"]]
                        target["runtime_meshes"]=[mesh_by_key[k]["index"] for k in item["mesh_keys"]]
                        if not item["joint_keys"]:
                            target["static_evidence"]={"reason":"Exact native target removal eliminated only non-spring-influenced geometry; all remaining export identities and checkpoint restoration verified","intent":"not_established"}
                            rigid=[mesh_by_key[k].get("rigid_humanoid_binding") for k in item["mesh_keys"]]
                            roles=[mesh_by_key[k].get("rigid_humanoid_role") for k in item["mesh_keys"]]
                            if rigid and all(rigid) and len(set(rigid))==1 and roles and all(roles) and len(set(roles))==1:
                                target["static_evidence"].update(isolated_removal_restored=True,rigid_humanoid_binding=rigid[0],rigid_humanoid_role=roles[0])
                            # A single common humanoid attachment on every
                            # removed mesh is positive evidence of a rigid item.
                            if kind in ("clothing_item","accessory") and rigid and all(rigid) and len(set(rigid))==1:
                                target["status"]="static_verified"
                                target["static_evidence"].update(intent="rigid_construction_observed",rigid_humanoid_binding=rigid[0])
                                r["native_physics_inventory"]["static_exemptions"].append({"kind":kind,"id":target["id"],**target["static_evidence"]})
            if kind!="hair":continue
            g=groups.get((target["category"],target["id"]))
            if not g or g.get("status") not in ("observed_control_response","shared_or_ambiguous_control_response") or not g.get("restored_export_verified"):continue
            if any(not j.get("key") or j["key"] not in joint_by_key for j in g["joints"]):continue
            indices=[joint_by_key[j["key"]]["index"] for j in g["joints"]]
            if not indices or any(i not in joint_targets or not joint_targets[i]["meshes"] for i in indices):continue
            target["status"]="shared_control_pending" if g["status"]=="shared_or_ambiguous_control_response" else "observed_control_response"
            target["runtime_joints"]=indices
            target["runtime_chains"]=[c["index"] for c in chains if set(indices)&set(c["runtime_indices"])]
            target["runtime_meshes"]=sorted({m["index"] for i in indices for m in joint_targets[i]["meshes"]})
    from job_diagnostics import atomic_json
    # Persist and explicitly distinguish coverage from structural engine success.
    inventory=r["native_physics_inventory"]
    inventory.update(classify_target_coverage(inventory,r))
    no_collider=[]
    r["full_mesh_evidence"]=verify_full_mesh_evidence(r)
    full_frames=True
    for j in r["spring"].get("joints",[]):
        if j.get("collision_status")!="no_colliders":continue
        affected=next((x["meshes"] for x in r.get("spring_targets",{}).get("joint_targets",[]) if x["index"]==j["index"]),[])
        indices=[m["index"] for m in affected]
        pairs=[p for p in r["mesh_intersections"]["pairs"] if p["a"] in indices or p["b"] in indices]
        self_rows=[p for p in r["mesh_intersections"].get("self_intersections",[]) if p["index"] in indices]
        checked=full_frames and bool(indices) and bool(pairs) and {p["index"] for p in self_rows}==set(indices) and all(p["samples"]==721 and p.get("neutral") is False and not p["new_intersection_samples"] for p in pairs+self_rows)
        no_collider.append({"index":j["index"],"affected_meshes":indices,"status":"mesh_test_clear" if checked else "unconfirmed",
            "reason":"Collider groups optional; require full tested motion without neutral or dynamic mesh intersection, not proof beyond tested poses"})
    r["r07_coverage"]={"status":"unconfirmed" if not full_frames or inventory["unresolved_targets"] or inventory["unowned_runtime_joints"] or any(x["status"]!="mesh_test_clear" for x in no_collider) or r.get("spring_targets",{}).get("status")=="unassociated_joints_present" or r["native_body_correspondence"]["status"]!="observed" else "observed",
        "collider_absence":no_collider,
        "unresolved_target_count":len(inventory["unresolved_targets"]),
        "unowned_runtime_joints":inventory["unowned_runtime_joints"],
        "collider_status":r["spring"].get("collision_status"),
        "full_mesh_collision_certification":"unconfirmed"}
    atomic_json(report,r)
    verify_face_evidence(out,r)
    from detail_diagnostics import run_capture
    python=root/"runtime/venv/Scripts/python.exe"
    landmark_report=out/"stage12-face-landmarks.json"
    trial=run_capture(out,"face-landmarks",[str(python),str(root/"face_landmark_validation.py"),"--folder",str(out/"stage12-face-evidence"),"--model",str(root/"models/face_landmarker.task"),"--report",str(landmark_report)],cwd=root,env=env,timeout=300)
    if trial.returncode:raise RuntimeError("Face landmark analysis failed; see face-landmarks log")
    observed=json.loads(landmark_report.read_text(encoding="utf8"))
    if observed.get("status") not in ("observed","not_confirmed","unmeasured"):raise RuntimeError("Invalid face landmark report")
    from face_landmark_validation import MOUTHS,BLINKS
    expected_frames={"neutral","neutral-repeat","neutral-restored",*MOUTHS,*BLINKS}
    if set(observed.get("frames",{}))!=expected_frames:raise RuntimeError("Incomplete face landmark evidence")
    for name,frame in observed["frames"].items():
        if frame.get("sha256")!=digest(out/"stage12-face-evidence"/(name+".png")):raise RuntimeError("Face landmark evidence identity mismatch")
    r["landmark_observation"]={"status":observed["status"],"report":landmark_report.name,"sha256":digest(landmark_report),"anatomical_review_required":True}
    from job_diagnostics import atomic_json
    r["collider_quality"]=verify_collider_quality(r["spring"])
    try:
        r["mesh_quality"]=verify_mesh_quality(r.get("mesh_intersections",{}))
    finally:
        atomic_json(report,r)
    if not r["mesh_quality"]["passed"]:
        raise RuntimeError("New mesh intersection detected; see stage12-vrm-runtime.json. Native geometry or physics review required.")
    if not r["collider_quality"]["passed"]:
        raise RuntimeError("Spring collider penetration detected; see stage12-vrm-runtime.json. Native settings require review and re-export.")
    if export_report["inspection"]["spring_bone"]["chains"]>0 and r.get("spring_motion_observed") is not True:
        raise RuntimeError("Exported springs did not move in external runtime")
    if r["r07_coverage"]["status"]!="observed":
        raise RuntimeError("R07 native target or collider coverage incomplete; exported files are unverified drafts")
    return r

def verify_vrm_runtime(root,out,export_report,env):
    from detail_diagnostics import error
    from job_diagnostics import atomic_json
    try:return _verify_vrm_runtime(root,out,export_report,env)
    except Exception as exc:
        atomic_json(Path(out)/"stage12-vrm-runtime-failure.json",{"passed":False,"sha256":export_report.get("vrm_receipt",{}).get("sha256"),**error(exc)})
        raise
