import asyncio,unittest
from physics_repair import bounded_trials,motion_preserved,candidates,exported_stiffness_changes,expected_native_state,cumulative_trials,improves,general_candidates,exported_control_changes,GENERAL_ERROR_REDUCTION,GENERAL_AMPLITUDES

def report(clear,rot=.2,stiffness=None):
    if stiffness is None:stiffness=.6 if clear else .5
    return {"passed":True,"rig":{"passed":True},"spring":{"collision_status":"no_penetration_over_1mm_observed" if clear else "penetration_observed","joints":[{"index":0,"name":"hair","motion":"observed","finite":True,"settled":True,"max_rotation":rot,"settings":{"stiffness":stiffness,"drag":.4}}]},"mesh_intersections":{"status":"no_intersections_at_sampled_frames","errors":[],"pairs":[]}}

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
        r=list(candidates("HairFront",rows));self.assertEqual(len(r),1);self.assertAlmostEqual(r[0]["new"],.6)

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
