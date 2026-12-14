import hashlib,json,tempfile,unittest
from pathlib import Path
from r09_streaming_record import new_record,verify_record,CHECKS
class R09RecordTests(unittest.TestCase):
    def test_template_cannot_pass_and_format_matrix_and_evidence(self):
        for version in (0,1):
            with self.subTest(version=version),tempfile.TemporaryDirectory() as d:
                folder=Path(d);vrm=folder/(folder.name+".vrm");vrm.write_bytes(b"fixture");h=hashlib.sha256(b"fixture").hexdigest()
                (folder/"stage11-export.json").write_text(json.dumps({"status":"native_pair_verified","vrm_version_requested":version,"vrm_receipt":{"sha256":h}}))
                (folder/"stage12-vrm-runtime.json").write_text(json.dumps({"passed":True,"sha256":h,"streaming_acceptance":{"status":"observed"}}))
                r=new_record(folder);self.assertEqual(len(r["apps"]),2 if version==0 else 1)
                self.assertEqual(verify_record(folder,r)["status"],"incomplete")
                for i,row in enumerate(r["apps"]):
                    row.update({k:"fixture" for k in ("app_version","streamlabs_version","os","gpu","driver","camera","microphone")})
                    row.update(capture_method="Spout2",checks={k:"pass" for k in CHECKS},hand_tracking="not_available",full_body_tracking="not_available",duration_seconds=3600,average_fps=30,render_lag_percent=.1,encode_lag_percent=.2,dropped_percent=.2,peak_ram_mib=1,peak_vram_mib=1,recording=f"record{i}.mkv",stats_log=f"stats{i}.txt")
                    (folder/row["recording"]).write_bytes(f"fixture recording {i}".encode());(folder/row["stats_log"]).write_bytes(f"fixture stats {i}".encode())
                result=verify_record(folder,r)
                self.assertEqual(result["status"],"human_report_complete")
                self.assertEqual(len(result["evidence"]),2*len(r["apps"]))
                r["apps"][0]["dropped_percent"]=2
                self.assertEqual(verify_record(folder,r)["status"],"incomplete")
                r["apps"][0]["recording"]="../escape.mkv"
                self.assertIn(r["apps"][0]["app"]+"/recording",verify_record(folder,r)["issues"])
                r["vrm_sha256"]="bad"
                with self.assertRaises(RuntimeError):verify_record(folder,r)
