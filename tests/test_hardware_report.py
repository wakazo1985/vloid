import unittest
from roadmap02_hardware import native_report_status

def report():
    return {"schema":"vroid-native-domains-v1","status":"pass","model_token_present":True,
            "checks":[{"domain":x,"status":"pass"} for x in ("face-body","clothing-wear","texture-makeup","hair","vrm")]}

class NativeReportTests(unittest.TestCase):
    def test_all_domains_pass(self):
        self.assertEqual(native_report_status(report()),"passed")
    def test_missing_vrm_is_partial(self):
        r=report();r["checks"][-1]["status"]="skipped"
        self.assertEqual(native_report_status(r),"partial")
    def test_missing_required_domain(self):
        r=report();r["checks"].pop(0)
        with self.assertRaises(RuntimeError):native_report_status(r)
    def test_duplicate_domain(self):
        r=report();r["checks"][0]=r["checks"][1]
        with self.assertRaises(RuntimeError):native_report_status(r)
    def test_skipped_required_domain(self):
        r=report();r["checks"][0]["status"]="skipped"
        with self.assertRaises(RuntimeError):native_report_status(r)
    def test_missing_model(self):
        r=report();r["model_token_present"]=False
        with self.assertRaises(RuntimeError):native_report_status(r)
    def test_failed_domain(self):
        r=report();r["checks"][0]["status"]="fail"
        with self.assertRaises(RuntimeError):native_report_status(r)
    def test_blocked_upstream(self):
        r=report();r["status"]="blocked"
        with self.assertRaises(RuntimeError):native_report_status(r)
if __name__=="__main__":unittest.main()
