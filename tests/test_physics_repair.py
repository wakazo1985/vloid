import asyncio,unittest
from physics_repair import bounded_trials,motion_preserved,candidates

def report(clear,rot=.2):
    return {"passed":True,"rig":{"passed":True},"spring":{"collision_status":"no_penetration_over_1mm_observed" if clear else "penetration_observed","joints":[{"index":0,"name":"hair","motion":"observed","finite":True,"settled":True,"max_rotation":rot}]},"mesh_intersections":{"status":"no_intersections_at_sampled_frames","errors":[],"pairs":[]}}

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
