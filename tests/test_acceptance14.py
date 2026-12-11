import tempfile,unittest,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from roadmap14_acceptance import cases,assess

class AcceptanceTests(unittest.TestCase):
    def test_requires_two_distinct_inputs_of_each_type(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);files=[]
            for i in range(4):
                x=p/f"{i}.png";x.write_bytes(bytes([i+1]));files.append(x)
            self.assertEqual(len(cases(files[:2],files[2:])),4)
            with self.assertRaises(ValueError):cases(files[:1],files[2:])
            with self.assertRaises(ValueError):cases(files[:2],[files[0],files[3]])
    def test_failure_never_certified(self):
        with tempfile.TemporaryDirectory() as d:
            r=assess(d,{"status":"failed","stage":"06","error":"fixture failure"})
            self.assertEqual(r["pipeline_status"],"failed")
            self.assertEqual(r["visual_quality"],"not_certified")
            self.assertEqual(r["last_stage"],"06")
    def test_success_requires_receipts(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):assess(d,{"status":"success","stage":"12"})
    def test_complete_report_distinguishes_unmeasured(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            reports={"stage09-assembly":"assembly_readback_verified","stage10-correction":"correction_reviewed","stage10-appearance":"appearance_reviewed","stage10-raster":"raster_reviewed","stage10-accessory":"accessory_reviewed","stage11-export":"native_pair_verified","stage12-validation":"native_reopen_and_reedit_verified","stage12-cold-reopen":"cold_reopen_verified"}
            for f,status in reports.items():
                (p/(f+".json")).write_text(json.dumps({"status":status,"final_errors":{"hair":None},"files":[]}))
            (p/"stage12-vrm-runtime.json").write_text(json.dumps({"passed":True}))
            r=assess(p,{"status":"success","stage":"12"})
            self.assertEqual(r["pipeline_status"],"verified")
            self.assertEqual(r["visual_quality"],"not_certified")
            self.assertIn("appearance_review/hair",r["unmeasured"])
if __name__=="__main__":unittest.main()
