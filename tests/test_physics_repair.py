import asyncio,unittest
from physics_repair import bounded_trials,motion_preserved,candidates,exported_stiffness_changes,expected_native_state,cumulative_trials,improves,general_candidates,exported_control_changes,GENERAL_ERROR_REDUCTION,GENERAL_AMPLITUDES,map_hair_targets,hair_mapping_options

def report(clear,rot=.2,stiffness=None):
    if stiffness is None:stiffness=.6 if clear else .5
    return {"passed":True,"rig":{"passed":True},"spring":{"collision_status":"no_penetration_over_1mm_observed" if clear else "penetration_observed","joints":[{"index":0,"name":"hair","motion":"observed","finite":True,"settled":True,"max_rotation":rot,"settings":{"stiffness":stiffness,"drag":.4}}]},"mesh_intersections":{"status":"no_intersections_at_sampled_frames","errors":[],"pairs":[]}}

def full_evidence(r):
    # Synthetic complete report domain for API-contract fixtures, not a model test.
    r["mode"]="physics-full";r["spring"]["mesh_sampling"]="all_240_frames_per_driver"
    frames=[{"driver":"neutral","frame":0,"mode":"dynamic"}]+[{"driver":d,"frame":i,"mode":"dynamic"} for d in ("head","spine","hips") for i in range(240)]
    exported=r.get("export_inventory",{}).get("meshes")
    inventory=[{"index":m["index"],"spring_influenced":bool(m["joint_keys"])} for m in exported] if exported else [{"index":0,"spring_influenced":True}]
    moving={m["index"] for m in inventory if m["spring_influenced"]}
    r["mesh_intersections"].update(frames=frames,inventory=inventory,
        pairs=[{"a":a["index"],"b":b["index"],"samples":721,"neutral":False,"new_intersection_samples":0,"observations":[{**f,"hit":False} for f in frames]} for a in inventory for b in inventory if a["index"]<b["index"] and (a["index"] in moving or b["index"] in moving)],
        self_intersections=[{"index":i,"samples":721,"neutral":False,"new_intersection_samples":0} for i in sorted(moving)])
    return r

class RepairTests(unittest.IsolatedAsyncioTestCase):
    async def test_reject_then_accept_without_retaining_bad_trial(self):
        state=[];records=[]
        async def apply(o):state.append(o)
        async def restore(o):self.assertEqual(state.pop(),o)
        async def measure(i):return report(i==2)
        r=await bounded_trials(report(False),[1,2,3],apply,measure,restore,records.append)
        self.assertEqual(r["status"],"candidate_accepted");self.assertEqual(state,[2]);self.assertEqual(len(records),2)
    async def test_failure_restores(self):
        state=[]
        async def apply(o):state.append(o)
        async def restore(o):state.pop()
        async def measure(i):raise RuntimeError("native error")
        with self.assertRaises(RuntimeError):await bounded_trials(report(False),[1],apply,measure,restore,lambda x:None)
        self.assertEqual(state,[])
    async def test_motion_loss_not_accepted(self):
        self.assertFalse(motion_preserved(report(False),report(True,.02)))
    def test_only_bounded_editable_stiffness(self):
        rows=[{"id":"hair_bones/a/Stiffness","value":.5,"min":0,"max":1,"editable":True},{"id":"hair_bones/a/Gravity","value":.5,"min":0,"max":1,"editable":True}]
        r=list(candidates("HairFront",rows));self.assertEqual(len(r),4);self.assertAlmostEqual(r[0]["new"],.6);self.assertEqual({x["property"] for x in r},{"stiffness","gravity"})

    async def test_no_exported_change_is_not_accepted(self):
        state=[];records=[]
        async def apply(o):state.append(o)
        async def restore(o):state.pop()
        async def measure(i):return report(True,stiffness=.5)
        r=await bounded_trials(report(False),[1],apply,measure,restore,records.append)
        self.assertEqual(r["status"],"unresolved");self.assertEqual(state,[]);self.assertEqual(records[0]["exported_stiffness_changes"],[])
    def test_exported_settings_change_isolated(self):
        a,b=report(False),report(True)
        self.assertEqual(len(exported_stiffness_changes(a,b)),1)
        b["spring"]["joints"][0]["settings"]["drag"]=.6
        self.assertEqual(exported_stiffness_changes(a,b),[])
    def test_native_expected_state_only_changes_selected_control(self):
        a={"hair_physics":{"HairFront":{"parameters":{"x":.5,"y":.8}}},"hair":[1]}
        o={"category":"HairFront","id":"x","old":.5,"new":.6}
        b=expected_native_state(a,o,"new")
        self.assertEqual(a["hair_physics"]["HairFront"]["parameters"]["x"],.5)
        self.assertEqual(b["hair_physics"]["HairFront"]["parameters"],{"x":.6,"y":.8})
        with self.assertRaises(RuntimeError):expected_native_state(a,{**o,"old":.1},"new")

    async def test_cumulative_repairs_keep_two_improvements_or_restore_all(self):
        def measured(n):
            r=report(n==2,stiffness=.5+.1*n)
            r["spring"]["joints"][0].update(max_penetration=.006*(2-n)/2,penetrating_samples=2-n,collision_samples=10)
            return r
        for succeeds in (True,False):
            state=[];records=[]
            async def apply(o):state.append(o)
            async def restore(o):self.assertEqual(state.pop(),o)
            async def measure(i):return measured(len(state) if succeeds else 1)
            r=await cumulative_trials(measured(0),[1,2],apply,measure,restore,records.append)
            self.assertEqual(r["status"],"candidate_accepted" if succeeds else "unresolved")
            self.assertEqual(state,[1,2] if succeeds else [])
    def test_improvement_cannot_hide_new_collision_or_reduce_coverage(self):
        a,b=report(False),report(False)
        a["spring"]["joints"][0].update(max_penetration=.006,penetrating_samples=2,collision_samples=10)
        b["spring"]["joints"][0].update(max_penetration=.003,penetrating_samples=1,collision_samples=10)
        self.assertTrue(improves(a,b))
        b["spring"]["joints"][0]["collision_samples"]=5
        self.assertFalse(improves(a,b))
        b["spring"]["joints"][0]["collision_samples"]=10
        a["mesh_intersections"]["pairs"]=[{"a":0,"b":1,"samples":28,"new_intersection_samples":0}]
        b["mesh_intersections"]["pairs"]=[{"a":0,"b":1,"samples":28,"new_intersection_samples":1}]
        self.assertFalse(improves(a,b))

    async def test_clear_result_with_missing_coverage_rejected(self):
        before=report(False);before["spring"]["joints"][0].update(max_penetration=.006,penetrating_samples=2,collision_samples=10)
        after=report(True);after["spring"]["joints"][0].update(max_penetration=0,penetrating_samples=0,collision_samples=0)
        state=[]
        async def apply(o):state.append(o)
        async def restore(o):state.pop()
        async def measure(i):return after
        r=await cumulative_trials(before,[1],apply,measure,restore,lambda x:None)
        self.assertEqual(r["status"],"unresolved");self.assertEqual(state,[])

    def test_general_native_controls_have_exact_ids_and_keep_amplitude_positive(self):
        aid=sorted(GENERAL_AMPLITUDES)[0]
        rows=[{"id":aid,"editable":True,"value":50,"min":0,"max":100},{"id":GENERAL_ERROR_REDUCTION,"editable":True,"value":False},{"id":"general/Other/Amplitude","editable":True,"value":50,"min":0,"max":100}]
        opts=list(general_candidates(rows))
        self.assertEqual(len(opts),2)
        self.assertEqual(opts[0]["new"],40)
        self.assertIs(opts[1]["new"],True)
        expected=expected_native_state({"general":{GENERAL_ERROR_REDUCTION:False,"unrelated":1}},opts[1],"new")
        self.assertIs(expected["general"][GENERAL_ERROR_REDUCTION],True)
        self.assertEqual(expected["general"]["unrelated"],1)
        rows[0]["value"]=5
        self.assertFalse(any(x["id"]==aid for x in general_candidates(rows)))

    def test_general_control_requires_actual_exported_change(self):
        a,b=report(False),report(False)
        opt={"property":"amplitude"}
        self.assertEqual(exported_control_changes(a,b,opt),[])
        b["spring"]["joints"][0]["settings"]["drag"]=.5
        self.assertEqual(exported_control_changes(a,b,opt)[0]["settings"],{"drag":{"before":.4,"after":.5}})


    async def test_complete_native_repair_call_path(self):
        """Run the production orchestration against a native API fixture.
        VRoid and browser execution are mocked, not native acceptance.
        """
        import copy,json,tempfile,zipfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from native_output import digest
        from physics_repair import repair_native_physics
        hair_id="hair_bones/t/g/Stiffness"
        amp_id=sorted(GENERAL_AMPLITUDES)[0]
        for succeeds,with_accessory,with_hair_guide in ((True,False,False),(False,False,False),(False,True,False),(False,False,True)):
            with self.subTest(succeeds=succeeds,with_accessory=with_accessory,with_hair_guide=with_hair_guide),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);out=root/"out";out.mkdir();lab=root/"lab";(lab/"saves").mkdir(parents=True)
                state={"general":{amp_id:50},"hair_physics":{"HairFront":{"groups":["t/g"],"parameters":{hair_id:.5}}},"hair":[{"category":"HairFront","type":"brush","strand_count":1}]}
                accessory_id="accessories/a/PartOriginLocalPosition"
                if with_accessory:state["accessories"]={"a":{accessory_id:[0,0,0]}}
                guide_id="hair/t/g/guide/Position"
                if with_hair_guide:state["hair_guides"]={"t/g":{"category":"HairFront","parameters":{guide_id:[0,0,0]}}}
                baseline=copy.deepcopy(state);calls=[]
                def control(domain):
                    if domain=="hair":return {"id":guide_id,"value":state["hair_guides"]["t/g"]["parameters"][guide_id],"type":"vector3","units":"meters","editable":True}
                    if domain=="accessories":return {"id":accessory_id,"value":state["accessories"]["a"][accessory_id],"type":"vector3","units":"meters","editable":True}
                    if domain=="general":return {"id":amp_id,"value":state["general"][amp_id],"type":"float","min":0,"max":100,"editable":True}
                    return {"id":hair_id,"value":state["hair_physics"]["HairFront"]["parameters"][hair_id],"type":"float","min":0,"max":1,"editable":True}
                async def call(name,args):
                    calls.append((name,copy.deepcopy(args)))
                    b={"model_token":"token"}
                    if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                    if name=="list_hair_groups":return {**b,"groups":copy.deepcopy(state["hair"])}
                    if name=="list_groups":return {**b,"membership_complete":True,"groups":[]}
                    if name=="list_parameters":
                        domain=args["domain"]
                        self.assertIn(domain,("general","hair_bones","accessories","hair"))
                        if domain in ("hair_bones","hair"):self.assertEqual(args["category"],"HairFront")
                        else:self.assertNotIn("category",args)
                        return {**b,"domain":domain,"scope":args.get("scope"),"total":1,"next_offset":None,"parameters":[control(domain)]}
                    if name=="set_parameters":
                        self.assertEqual(args["expected_model"],"token")
                        domain=args["domain"];item=args["changes"][0]
                        self.assertEqual(item["id"],control(domain)["id"])
                        if domain=="general":
                            self.assertNotIn("category",args);state["general"][amp_id]=item["value"]
                        elif domain=="accessories":
                            self.assertEqual(args["scope"],"a");state["accessories"]["a"][accessory_id]=item["value"]
                        elif domain=="hair":
                            self.assertEqual(args["scope"],"t/g");self.assertEqual(args["category"],"HairFront");state["hair_guides"]["t/g"]["parameters"][guide_id]=item["value"]
                        else:
                            self.assertEqual(args["category"],"HairFront");state["hair_physics"]["HairFront"]["parameters"][hair_id]=item["value"]
                        return {**b,"ok":True,"settled":True,"applied":[item]}
                    if name=="save_as":
                        p=lab/"saves"/args["filename"]
                        with zipfile.ZipFile(p,"w") as z:z.writestr("model",json.dumps(state)*10)
                        return {**b,"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p),"attached_copy":False}
                    if name=="export_vrm":
                        self.assertEqual(args["version"],1)
                        p=lab/"saves"/args["filename"];p.write_bytes((json.dumps(state)*10).encode())
                        return {**b,"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p),"exported":True,"left_export_screen":True,"self_contained":True,"format":"VRM1"}
                    raise AssertionError(name)
                async def collect(call,token):return copy.deepcopy(state)
                def run(argv,**kw):
                    p,dest=map(Path,argv[-3:-1])
                    g=state["general"][amp_id]!=50;h=state["hair_physics"]["HairFront"]["parameters"][hair_id]!=.5
                    faults=2-int(g)-int(h and succeeds)
                    r=report(faults==0,stiffness=state["hair_physics"]["HairFront"]["parameters"][hair_id])
                    r["sha256"]=digest(p)
                    j=r["spring"]["joints"][0]
                    j["settings"]["drag"]=.5 if g else .4
                    j.update(max_penetration=.003*faults,penetrating_samples=faults,collision_samples=10)
                    # Match the real loader: mapping has no rig or collision results.
                    if argv[-1]=="mapping":
                        r={"passed":True,"sha256":r["sha256"],"mode":"mapping","spring":{"joints":[{"index":j["index"],"name":j["name"],"child":j.get("child"),"settings":j["settings"]}]}}
                    else:full_evidence(r)
                    dest.write_text(json.dumps(r),encoding="utf8")
                    return SimpleNamespace(returncode=0)
                with patch("physics_repair.collect",collect),patch("physics_repair.subprocess.run",run):
                    if succeeds:
                        r=await repair_native_physics(call,root,out,lab,{},1)
                        self.assertEqual(r["status"],"candidate_accepted");self.assertEqual(len(r["result"]["options"]),2)
                    else:
                        with self.assertRaisesRegex(RuntimeError,"unresolved"):await repair_native_physics(call,root,out,lab,{},1)
                        self.assertEqual(state,baseline)
                writes=[args for name,args in calls if name=="set_parameters"]
                self.assertEqual({x["domain"] for x in writes},{"general","hair_bones"}|({"accessories"} if with_accessory else set())|({"hair"} if with_hair_guide else set()))
                self.assertGreaterEqual(len(writes),4)
                if succeeds:
                    self.assertEqual(r["hair_mapping"]["status"],"all_hair_controls_observed")
                    modes={x["trial"]:x["mode"] for x in r["trial_timings"]}
                    self.assertEqual(modes["final-physics-baseline"],"physics-full")
                    self.assertEqual(modes["map-1"],"mapping")
                    self.assertEqual(modes["restore-1"],"mapping")
                receipt=json.loads((out/"stage11-physics-trials"/"report.json").read_text())
                self.assertTrue(Path(receipt["original_recovery_checkpoint"]["path"]).is_file())
                self.assertEqual(digest(receipt["original_recovery_checkpoint"]["path"]),receipt["original_recovery_checkpoint"]["sha256"])
                self.assertEqual(calls[0][0],"get_status")
                self.assertLess([n for n,_ in calls].index("save_as"),[n for n,_ in calls].index("set_parameters"))

    async def test_native_hair_mapping_records_ambiguity_and_restores_every_probe(self):
        state={"hair_physics":{"HairFront":{"groups":["a","b"],"parameters":{"hair_bones/a/Stiffness":.5,"hair_bones/b/Stiffness":.95}}}}
        opts=list(hair_mapping_options(state))
        self.assertAlmostEqual(opts[1]["new"],.85)
        active=[];records=[]
        async def apply(o):active.append(o)
        async def restore(o):self.assertEqual(active.pop(),o)
        async def measure(i):return report(True,stiffness=active[-1]["new"] if active else .5)
        r=await map_hair_targets(report(True,stiffness=.5),opts,apply,measure,restore,records.append)
        self.assertEqual(active,[])
        self.assertEqual(r["status"],"incomplete")
        self.assertTrue(all(x["status"]=="shared_or_ambiguous_control_response" for x in r["groups"]))
        self.assertTrue(all(x["restored_export_verified"] for x in r["groups"]))

    async def test_budget_exhaustion_restores_retained_changes(self):
        import time
        state=[]
        async def apply(o):state.append(o)
        async def restore(o):state.pop()
        async def measure(i):return report(True)
        r=await cumulative_trials(report(False),[1,2],apply,measure,restore,lambda x:None,deadline=time.monotonic()-1)
        self.assertEqual(r["status"],"budget_exhausted");self.assertEqual(state,[])

    def test_self_intersection_cannot_worsen_while_collider_improves(self):
        a,b=report(False),report(False)
        a["spring"]["joints"][0].update(max_penetration=.006,penetrating_samples=2,collision_samples=10)
        b["spring"]["joints"][0].update(max_penetration=.003,penetrating_samples=1,collision_samples=10)
        a["mesh_intersections"]["self_intersections"]=[{"index":0,"samples":28,"new_intersection_samples":0,"neutral":False}]
        b["mesh_intersections"]["self_intersections"]=[{"index":0,"samples":28,"new_intersection_samples":1,"neutral":False}]
        self.assertFalse(improves(a,b))

    async def test_worn_target_response_and_checkpoint_restore(self):
        from physics_repair import probe_worn_targets
        import copy
        base={"export_inventory":{"joints":[{"key":"hair","index":0},{"key":"coat","index":1}],"meshes":[{"key":"hairmesh","index":0,"joint_keys":["hair"]},{"key":"coatmesh","index":1,"joint_keys":["coat"]},{"key":"rigid","index":2,"joint_keys":[]}]}}
        state=copy.deepcopy(base);records=[]
        async def remove(target):
            key=target["id"];state["export_inventory"]["meshes"]=[x for x in state["export_inventory"]["meshes"] if x["key"]!=key]
            if key=="coatmesh":state["export_inventory"]["joints"]=[x for x in state["export_inventory"]["joints"] if x["key"]!="coat"]
        async def measure(i):return copy.deepcopy(state)
        async def reopen():state.clear();state.update(copy.deepcopy(base))
        rows=await probe_worn_targets([{"kind":"clothing","id":"coatmesh","removable":True},{"kind":"accessory","id":"rigid","removable":True}],base,remove,measure,reopen,records.append)
        self.assertEqual(rows[0]["status"],"observed_removed_target")
        self.assertEqual(rows[1]["status"],"static_export_evidence")
        self.assertTrue(all(r["restored_export_verified"] for r in rows))
        self.assertEqual(state,base)

    def test_native_geometry_candidates_and_exported_effect(self):
        from physics_repair import geometry_candidates,exported_control_changes,expected_native_state
        ident="accessories/x/PartOriginLocalPosition"
        options=list(geometry_candidates("accessories",[{"id":ident,"value":[0,0,0],"units":"meters","type":"vector3","editable":True}],"x"))
        self.assertEqual(len(options),6)
        state={"accessories":{"x":{ident:[0,0,0]}}}
        self.assertEqual(expected_native_state(state,options[0],"new")["accessories"]["x"][ident],[-.005,0,0])
        a=report(False);b=report(True,stiffness=.5)
        a["export_inventory"]={"joints":[{"key":"j","index":0}],"meshes":[{"key":"m","index":0,"bones":["j"],"joint_keys":["j"],"vertices":3,"rest_world_sha256":"a"}]}
        import copy
        b["export_inventory"]=copy.deepcopy(a["export_inventory"])
        self.assertEqual(exported_control_changes(a,b,options[0]),[])
        b["export_inventory"]["meshes"][0]["rest_world_sha256"]="b"
        self.assertEqual(exported_control_changes(a,b,options[0])[0]["mesh_key"],"m")
        b["export_inventory"]["meshes"][0]["vertices"]=5
        self.assertEqual(exported_control_changes(a,b,options[0]),[])

    def test_native_target_inventory_no_unconditional_clothing_placeholder(self):
        from runtime_validation import native_physics_inventory
        r=native_physics_inventory({"before":{"hair_targets":[],"worn_clothing":[],"accessories":{}}},{"chains":[]})
        self.assertEqual(r["native_targets"],[])

    def test_preserve_actual_tail_displacement_not_only_rotation(self):
        a,b=report(False),report(True)
        a["spring"]["joints"][0]["max_tail_displacement"]=.04
        b["spring"]["joints"][0]["max_tail_displacement"]=.005
        self.assertFalse(motion_preserved(a,b))

    def test_candidate_round_robin_and_bounded_multiscale_values(self):
        from physics_repair import expand_candidates
        a={"category":"HairFront","id":"a","old":.5,"new":.6,"min":0,"max":1,"property":"stiffness"}
        b={**a,"id":"b"}
        r=expand_candidates([a,b])
        self.assertEqual([x["id"] for x in r],["a","b","a","b","a","b"])
        self.assertAlmostEqual(r[2]["new"],.525);self.assertAlmostEqual(r[4]["new"],.75)
    async def test_budget_records_untried_candidates(self):
        import time
        r=await cumulative_trials(report(False),[1,2],None,None,None,lambda x:None,deadline=time.monotonic()-1)
        self.assertEqual(r["untried"],[1,2])
    def test_driver_specific_motion_loss_is_not_hidden_by_other_drivers(self):
        a,b=report(False),report(True)
        good={"frames":240,"max_rotation":.2,"max_tail_displacement":.04,"max_final_step":.001}
        a["spring"]["joints"][0]["drivers"]={"head":good,"spine":good}
        b["spring"]["joints"][0]["drivers"]={"head":good,"spine":{**good,"max_rotation":.01}}
        self.assertFalse(motion_preserved(a,b))

    def test_shared_joint_is_observed_only_with_retained_mesh_influence(self):
        from physics_repair import removed_target_response
        import copy
        base={"export_inventory":{"joints":[{"key":"j","index":0}],"meshes":[{"key":"a","index":0,"joint_keys":["j"]},{"key":"b","index":1,"joint_keys":["j"]}]}}
        trial=copy.deepcopy(base);trial["export_inventory"]["meshes"].pop()
        r=removed_target_response(base,trial)
        self.assertEqual(r["status"],"observed_shared_target");self.assertEqual(r["shared_joint_keys"],["j"])
        trial["export_inventory"]["meshes"][0]["joint_keys"]=[]
        self.assertEqual(removed_target_response(base,trial)["status"],"ambiguous_export_changes")

    def test_new_interior_crossing_cannot_be_hidden_by_baseline_contact(self):
        a,b=report(False),report(False)
        a["spring"]["joints"][0].update(max_penetration=.006,penetrating_samples=2,collision_samples=10)
        b["spring"]["joints"][0].update(max_penetration=.003,penetrating_samples=1,collision_samples=10)
        pair={"a":0,"b":1,"samples":28,"new_intersection_samples":0,"neutral":True,"proper_crossing_samples":0}
        a["mesh_intersections"]["pairs"]=[pair];b["mesh_intersections"]["pairs"]=[{**pair,"proper_crossing_samples":1}]
        self.assertFalse(improves(a,b))

    async def test_actual_worn_probe_orchestration_and_checkpoint_restoration(self):
        """Production orchestration with a native API simulator and file/hash
        receipts. Actual browser/VRoid execution remains separately measured."""
        import copy,json,tempfile,zipfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from native_output import digest
        from physics_repair import repair_native_physics
        for fail in (False,True):
            with self.subTest(fail=fail),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);out=root/"out";out.mkdir();lab=root/"lab";(lab/"saves").mkdir(parents=True)
                hair_id="hair_bones/t/b/Stiffness"
                hair={"scope":"t/h","category":"HairFront","type":"brush","transferable_id":"t","group_id":"h","strand_count":1,"owner":{"id":"hair-owner"}}
                coat={"id":"coat","type":"TransferableGroupType.N00.Level1.Tops","active":True,"active_leaf":True,"removable":True}
                base={"hair":True,"coat":True,"acc":True,"stiffness":.5}
                state=copy.deepcopy(base);session={"token":"t0","counter":0};saved={};calls=[]
                def native_state():
                    return {"hair_physics":{"HairFront":{"groups":["t/b"],"parameters":{hair_id:state["stiffness"]}}} if state["hair"] else {},
                            "hair_targets":[{**{k:v for k,v in hair.items() if k!="owner"},"owner_id":"hair-owner"}] if state["hair"] else [],
                            "accessories":{"glasses":{}} if state["acc"] else {},
                            "worn_clothing":[{"id":"coat","type":coat["type"],"removable":True}] if state["coat"] else [],"general":{}}
                async def collect(call,token):
                    self.assertEqual(token,session["token"]);return native_state()
                def groups():
                    return [coat] if state["coat"] else []
                async def call(name,args):
                    token=session["token"];calls.append((name,copy.deepcopy(args)))
                    b={"model_token":token}
                    if "expected_model" in args:self.assertEqual(args["expected_model"],token)
                    if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                    if name=="list_groups":return {**b,"membership_complete":True,"groups":groups()}
                    if name=="list_hair_nodes":return {**b,"nodes":[{"id":"t/h","parent":None}] if state["hair"] else []}
                    if name=="list_hair_groups":return {**b,"groups":[hair] if state["hair"] else []}
                    if name=="list_accessories":return {**b,"instances":[{"id":"glasses"}] if state["acc"] else []}
                    if name=="list_parameters":
                        self.assertEqual(args["domain"],"hair_bones")
                        p={"id":hair_id,"value":state["stiffness"],"type":"float","min":0,"max":1,"editable":True}
                        return {**b,"domain":"hair_bones","scope":args.get("scope"),"parameters":[p],"total":1,"next_offset":None}
                    if name=="set_parameters":
                        self.assertEqual(args["domain"],"hair_bones");state["stiffness"]=args["changes"][0]["value"]
                        return {**b,"ok":True,"settled":True,"applied":args["changes"]}
                    if name=="save_as":
                        p=lab/"saves"/args["filename"];saved[p.name]=copy.deepcopy(state)
                        with zipfile.ZipFile(p,"w") as z:z.writestr("model",json.dumps(state)*10)
                        return {**b,"attached_copy":False,"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p)}
                    if name=="open_character":
                        self.assertTrue(args["discard_unsaved"])
                        state.clear();state.update(copy.deepcopy(saved[args["filename"]]))
                        session["counter"]+=1;session["token"]="t"+str(session["counter"])
                        return {"model_token":session["token"]}
                    if name=="remove_items":
                        self.assertEqual(args["group"],"coat");state["coat"]=False
                        return {**b,"ok":not fail,"partial":False,"outcomes":[{"group_id":"coat","removed":not fail}]}
                    if name=="edit_accessories":
                        self.assertEqual(args["instance_id"],"glasses");self.assertEqual(args["action"],"remove");state["acc"]=False;return b
                    if name=="edit_hair_structure":
                        self.assertEqual(args["node_id"],"t/h");self.assertEqual(args["action"],"remove");state["hair"]=False;return {**b,"settled":True}
                    if name=="export_vrm":
                        p=lab/"saves"/args["filename"];p.write_bytes((json.dumps(state)*10).encode())
                        return {**b,"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p),"exported":True,"left_export_screen":True,"self_contained":True,"format":"VRM1"}
                    raise AssertionError(name)
                def run(argv,**kw):
                    p,dest=map(Path,argv[-3:-1])
                    r=report(True,stiffness=state["stiffness"]);r["sha256"]=digest(p)
                    joints=[];meshes=[{"key":"body","index":0,"joint_keys":[]}]
                    if state["hair"]:
                        joints.append({"key":"hair-j","index":len(joints)})
                        meshes.append({"key":"hair-m","index":len(meshes),"joint_keys":["hair-j"]})
                    else:r["spring"]["joints"]=[]
                    if state["coat"]:
                        joints.append({"key":"coat-j","index":len(joints)})
                        meshes.append({"key":"coat-m","index":len(meshes),"joint_keys":["coat-j"]})
                    if state["acc"]:meshes.append({"key":"glasses-m","index":len(meshes),"joint_keys":[],"rigid_humanoid_binding":"head"})
                    template=r["spring"]["joints"][0] if r["spring"]["joints"] else {"settings":{"stiffness":.5,"drag":.4}}
                    r["spring"]["joints"]=[]
                    for j in joints:
                        j.update(name=j["key"],child=None)
                        r["spring"]["joints"].append({**copy.deepcopy(template),"index":j["index"],"name":j["name"],"child":None,"settings":{"stiffness":state["stiffness"] if j["key"]=="hair-j" else .5,"drag":.4}})
                    r["export_inventory"]={"joints":joints,"meshes":meshes}
                    if argv[-1]=="mapping":
                        r={"passed":True,"sha256":r["sha256"],"mode":"mapping","export_inventory":r["export_inventory"],"spring":{"joints":[{k:j[k] for k in ("index","name","child","settings")} for j in r["spring"]["joints"]]}}
                    else:full_evidence(r)
                    dest.write_text(json.dumps(r),encoding="utf8");return SimpleNamespace(returncode=0)
                with patch("physics_repair.collect",collect),patch("physics_repair.subprocess.run",run):
                    if fail:
                        with self.assertRaisesRegex(RuntimeError,"Native result failed or uncertain"):await repair_native_physics(call,root,out,lab,{},1)
                        self.assertEqual(session["counter"],1)
                    else:
                        r=await repair_native_physics(call,root,out,lab,{},1)
                        rows={x["kind"]:x for x in r["worn_mapping"]}
                        self.assertEqual(rows["clothing"]["status"],"observed_removed_target")
                        self.assertEqual(rows["accessory"]["status"],"static_export_evidence")
                        self.assertEqual(rows["hair_geometry"]["status"],"observed_removed_target")
                        self.assertTrue(all(x["restored_export_verified"] for x in rows.values()))
                        self.assertEqual(session["counter"],3)
                        modes={x["trial"]:x["mode"] for x in r["trial_timings"]}
                        self.assertEqual(modes["final-physics-baseline"],"physics-full")
                        self.assertTrue(all(mode=="mapping" for trial,mode in modes.items() if isinstance(trial,str) and trial.startswith(("map-","restore-","item-"))))
                self.assertEqual(state,base)
                self.assertIn("open_character",[n for n,_ in calls])
                if not fail:
                    self.assertTrue({"remove_items","edit_accessories","edit_hair_structure"}<={n for n,_ in calls})

    def test_self_crossing_cannot_worsen_while_collider_improves(self):
        a,b=report(False),report(False)
        a["spring"]["joints"][0].update(max_penetration=.006,penetrating_samples=2,collision_samples=10)
        b["spring"]["joints"][0].update(max_penetration=.003,penetrating_samples=1,collision_samples=10)
        row={"index":0,"samples":28,"new_intersection_samples":0,"neutral":True,"neutral_crossing":False,"proper_crossing_samples":0}
        a["mesh_intersections"]["self_intersections"]=[row]
        b["mesh_intersections"]["self_intersections"]=[{**row,"proper_crossing_samples":1}]
        self.assertFalse(improves(a,b))

    async def test_retained_control_can_be_refined_and_rolled_back_in_order(self):
        for succeeds in (True,False):
            state={"value":.5};records=[];writes=[]
            opt={"category":"HairFront","id":"hair_bones/a/Stiffness","property":"stiffness","old":.5,"new":.6,"min":0,"max":1}
            def measured():
                v=state["value"];faults=2 if v==.5 else 1 if v==.6 else 0 if succeeds else 1
                r=report(faults==0,stiffness=v)
                r["spring"]["joints"][0].update(max_penetration=.003*faults,penetrating_samples=faults,collision_samples=10)
                return r
            async def apply(o):
                self.assertEqual(state["value"],o["old"]);state["value"]=o["new"];writes.append(("apply",o["old"],o["new"]))
            async def restore(o):
                self.assertEqual(state["value"],o["new"]);state["value"]=o["old"];writes.append(("restore",o["new"],o["old"]))
            async def measure(i):return measured()
            r=await cumulative_trials(measured(),[opt,{**opt,"new":.75}],apply,measure,restore,records.append)
            self.assertEqual(r["status"],"candidate_accepted" if succeeds else "unresolved")
            self.assertEqual(r["trials"],2);self.assertEqual(records[1]["option"]["old"],.6)
            if succeeds:
                self.assertEqual(state["value"],.75);self.assertEqual([x["old"] for x in r["options"]],[.5,.6])
            else:
                self.assertEqual(state["value"],.5);self.assertEqual(writes[-2:],[("restore",.75,.6),("restore",.6,.5)])

    def test_native_scale_and_morph_candidates_use_exact_controls_and_preserve_topology(self):
        from physics_repair import geometry_candidates,expand_candidates,expected_native_state
        import copy
        ident="hair/t/g/guide/Scale";row={"id":ident,"type":"vector3","value":[1.,1.,1.],"editable":True}
        opts=list(geometry_candidates("hair",[row,{**row,"id":"hair/other/guide/Scale"}],"t/g","HairFront"))
        self.assertEqual(len(opts),6);self.assertTrue(all(o["geometry_kind"]=="scale" for o in opts))
        self.assertTrue(all(0<x<=100 and abs(x-1)<=.1 for o in expand_candidates(opts) for x in o["new"]))
        self.assertEqual(expected_native_state({"hair_guides":{"t/g":{"parameters":{ident:[1.,1.,1.]}}}},opts[0],"new")["hair_guides"]["t/g"]["parameters"][ident],opts[0]["new"])
        ci="clothing/exact";morph={"id":ci,"type":"float","value":.5,"min":0,"max":1,"editable":True}
        choices=list(geometry_candidates("clothing",[morph,{**morph,"alias_of":"other"}]))
        self.assertEqual(len(choices),2);self.assertEqual(expected_native_state({"shape":{"clothing":{ci:.5}}},choices[0],"new")["shape"]["clothing"][ci],choices[0]["new"])
        a=report(False);b=copy.deepcopy(a)
        a["export_inventory"]={"joints":[{"key":"j","index":0}],"meshes":[{"key":"m","index":0,"vertices":3,"bones":["j"],"joint_keys":["j"],"topology_sha256":"t","skin_sha256":"s","rest_world_sha256":"a"}]}
        b["export_inventory"]=copy.deepcopy(a["export_inventory"]);m=b["export_inventory"]["meshes"][0];m["rest_world_sha256"]="b"
        self.assertTrue(exported_control_changes(a,b,opts[0]))
        for k in ("topology_sha256","skin_sha256"):
            old=m[k];m[k]="changed";self.assertFalse(exported_control_changes(a,b,opts[0]));m[k]=old
        b["spring"]["joints"][0]["settings"]["drag"]=.8;self.assertFalse(exported_control_changes(a,b,opts[0]))
