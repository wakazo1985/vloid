import unittest
from unittest.mock import patch
import roadmap_gate as g

class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roadmap=g.git_text(g.BASE,g.ROADMAP)
        cls.issues=g.git_text(g.BASE,g.ISSUES)
        cls.phases,cls.locked=g.scope_check(cls.roadmap,cls.roadmap,cls.issues,cls.issues)
        cls.research=g.git_text(g.BASE,"docs/R01-research.md")
    def checks(self,run=lambda *_:("pass","fixture CI")):
        return g.evaluate(self.phases,self.locked,run,self.research)
    def test_original_scope_and_all_ten_phases(self):
        self.assertEqual(tuple(self.phases),g.PHASES)
        self.assertEqual(len(self.locked),30)
        self.assertTrue(all("合格：" in p for p in self.phases.values()))
    def test_scope_tampering_refused(self):
        for modified in (self.roadmap.replace("合格：","変更：",1),self.roadmap.replace("R09 Windows","R10 Windows",1),self.roadmap+"R09：完了\n"):
            with self.assertRaises(ValueError):g.scope_check(modified,self.roadmap,self.issues,self.issues)
    def test_fake_status_and_missing_row_refused(self):
        for modified in (self.issues.replace("native_unverified","automated_pass",1),self.issues.replace("07-30","07-31",1)):
            with self.assertRaises(ValueError):g.scope_check(self.roadmap,self.roadmap,modified,self.issues)
    def test_no_advance_or_completion_with_unresolved(self):
        rows=self.checks()
        r=[x for x in rows if x["phase"]=="R07" and x["item"].startswith("07-")]
        self.assertEqual(sum(x["status"]=="pass" for x in r),4)
        self.assertEqual(sum(x["status"]!="pass" for x in r),26)
        for action,phase in (("complete","R06"),("complete","R07"),("advance","R08"),("advance","R09"),("advance","R10"),("complete","R09"),("complete","R10")):
            self.assertFalse(g.decision(rows,phase,action)["allowed"],(action,phase))
    def test_missing_or_failed_ci_blocks(self):
        for status in ("fail","unverified"):
            rows=self.checks(lambda *_:(status,"test error"))
            self.assertFalse(g.decision(rows,"R02","complete")["allowed"])
        self.assertFalse(g.decision([],"R01","complete")["allowed"])
    def test_all_pass_logic_and_predecessor_order(self):
        rows=[g.verdict(p,"check","pass","fixture only") for p in g.PHASES]
        self.assertTrue(g.decision(rows,"R10","complete")["allowed"])
        rows[2]["status"]="unverified"
        self.assertFalse(g.decision(rows,"R04","advance")["allowed"])
    def test_repair_delta_and_first_blocked(self):
        rows=self.checks()
        self.assertEqual(g.progress(rows)["first_blocked_stage"],"R06")
        self.assertEqual(g.progress(rows)["completed_through"],"R05")
        prev={"checks":[g.verdict("R06","mouth-region-proxy","pass","false claim"),g.verdict("R07","07-01","fail","old")]}
        delta=g.repair_delta(rows,prev)
        self.assertIn(["R06","mouth-region-proxy"],delta["new_blockers"])
        self.assertIn(["R07","07-01"],delta["resolved"])
        self.assertFalse(g.decision(rows,"R09","complete")["allowed"])
    def test_current_revision_missing_or_changed_verifier(self):
        rid,name=g.RUNS["R02"][0]
        with patch("roadmap_gate.git_text",return_value="same"),patch("roadmap_gate.api",return_value={"workflow_runs":[]}):
            self.assertEqual(g.current_run(rid,name,"new-sha")[0],"unverified")
        with patch("roadmap_gate.git_text",side_effect=["changed","original"]):
            self.assertEqual(g.current_run(rid,name,"new-sha")[0],"unverified")
        with patch("roadmap_gate.git_text",return_value="same"),patch("roadmap_gate.api",return_value={"workflow_runs":[{"head_sha":"other","workflow_id":g.WORKFLOWS[rid][0],"name":name,"event":"push"}]}):
            self.assertEqual(g.current_run(rid,name,"new-sha")[0],"unverified")
    def test_actual_ci_identity(self):
        rid,name=g.RUNS["R02"][0]
        data={"id":rid,"name":name,"head_sha":g.BASE,"repository":{"full_name":g.REPO},"status":"completed","conclusion":"success"}
        good={"jobs":[{"status":"completed","conclusion":"success"}],"total_count":1}
        with patch("roadmap_gate.api",side_effect=[data,good]):self.assertEqual(g.verified_run(rid,name)[0],"pass")
        with patch("roadmap_gate.api",return_value={**data,"head_sha":"bad"}):self.assertEqual(g.verified_run(rid,name)[0],"fail")
        with patch("roadmap_gate.api",side_effect=[data,{"jobs":[],"total_count":1}]):self.assertEqual(g.verified_run(rid,name)[0],"unverified")
        with patch("roadmap_gate.api",side_effect=OSError("network")):self.assertEqual(g.verified_run(rid,name)[0],"unverified")
if __name__=="__main__":unittest.main()
