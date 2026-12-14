import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import roadmap_gate as gate
import roadmap_recheck as r

class RecheckTests(unittest.TestCase):
    def test_dispatch_only_missing_and_deduplicate(self):
        checks=[gate.verdict("R02","CURRENT-49199543194","unverified","missing"),gate.verdict("R03","CURRENT-49199543194","unverified","same"),gate.verdict("R05","CURRENT-49199543490","fail","product failure")]
        tasks=r.plan("sha",checks,lambda *_:[],lambda *_:"same")
        self.assertEqual(list(tasks),[449821894])
        self.assertEqual(tasks[449821894]["action"],"dispatch")
    def test_running_not_restarted_and_changed_verifier_not_dispatched(self):
        checks=[gate.verdict("R02","CURRENT-49199543194","unverified","missing")]
        self.assertEqual(r.plan("sha",checks,lambda *_:[{"id":7,"status":"in_progress"}],lambda *_:"same")[449821894]["action"],"observe")
        self.assertEqual(r.plan("sha",checks,lambda *_:[],lambda ref,path:ref),{})
    def test_completed_failure_not_retried(self):
        self.assertEqual(r.plan("sha",[gate.verdict("R02","CURRENT-49199543194","unverified","failure")],lambda *_:[{"id":7,"status":"completed","conclusion":"failure"}],lambda *_:"same"),{})
    def test_real_loop_calls_dispatch_and_rechecks_then_refuses(self):
        import json
        check=gate.verdict("R02","CURRENT-49199543194","unverified","missing")
        fail=gate.verdict("R06","mouth-region-proxy","fail","real blocker")
        reports=[{"candidate_sha":"sha","allowed":False,"first_blocked_stage":"R02","blocked":[check,fail],"checks":[check,fail]},{"candidate_sha":"sha","allowed":False,"first_blocked_stage":"R06","blocked":[fail],"checks":[fail]}]
        calls=[]
        with tempfile.TemporaryDirectory() as d,patch("roadmap_recheck.gate.git_ref",return_value="sha"),patch("roadmap_recheck.gate.git_text",return_value="same"):
            result=r.run("branch",Path(d),audit=lambda **_:reports.pop(0),lookup=lambda *_:[],dispatch=lambda w,b:calls.append((w,b)),head=lambda _:"sha",wait=lambda _:None)
            state=json.loads((Path(d)/"controller-state.json").read_text())
            self.assertEqual(result,2)
            self.assertEqual(calls,[(449821894,"branch")])
            self.assertEqual(state["first_blocked_stage"],"R06")
            self.assertEqual(state["attempt"],2)
            self.assertEqual(state["state"],"repair_required")
    def test_ref_change_rejected_and_saved(self):
        import json
        with tempfile.TemporaryDirectory() as d,patch("roadmap_recheck.gate.git_ref",return_value="sha"):
            with self.assertRaises(RuntimeError):r.run("branch",Path(d),head=lambda _:"other")
            self.assertEqual(json.loads((Path(d)/"controller-state.json").read_text())["state"],"interrupted_or_blocked")
if __name__=="__main__":unittest.main()
