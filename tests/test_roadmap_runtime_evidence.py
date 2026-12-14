import io,json,hashlib,unittest,zipfile
from unittest.mock import patch
import roadmap_runtime_evidence as e
class RuntimeGateTests(unittest.TestCase):
    def test_archive_identity_and_tamper(self):
        r={"sha256":e.MODEL_SHA[0],"engine":"@pixiv/three-vrm","mode":"full","rig":{"version":0},"facial":{"version":0},"spring":{"version":0}}
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("full-report.json",json.dumps(r))
        raw=buf.getvalue()
        a={"name":"full-runtime-vrm0","expired":False,"size_in_bytes":len(raw),"digest":"sha256:"+hashlib.sha256(raw).hexdigest(),"workflow_run":{"head_sha":"abc","id":123,"repository_id":1492354849,"head_repository_id":1492354849}}
        with patch.object(e,"verify_full_mesh_evidence",return_value={}):
            self.assertEqual(e.read_report(a,raw,"abc",123,0),r)
            for args in ((a,raw+b"x","abc",123,0),(a,raw,"wrong",123,0),(a,raw,"abc",124,0),(a,raw,"abc",123,1)):
                with self.assertRaises(ValueError):e.read_report(*args)
    def test_no_evidence_is_not_a_pass(self):
        with patch.object(e,"get_reports",side_effect=OSError("missing")):
            result=e.current_evidence("sha")
        self.assertEqual(set(result),set(e.DYNAMIC))
        self.assertTrue(all(v[0]=="unverified" for v in result.values()))
    def test_prior_failure_can_change_only_from_new_evidence(self):
        r=lambda v,passed:{"facial":{"anatomical_proxy":{"status":"passed" if passed else "failed","trials":[{"name":k,"passed":passed} for k in ("aa","ih","ou","ee","oh","blink","blinkLeft","blinkRight")]}},"rig":{"passed":True,"trials":[],"skin":{"passed":True,"meshes":[{"invalid_vertices":0}]},"unweighted_required":[]},"spring":{},"mesh_intersections":{}}
        with patch.object(e,"verify_deformation_sweep",return_value={"passed":True}),patch.object(e,"verify_collider_quality",return_value={"passed":True,"status":"no_penetration_over_1mm_observed"}),patch.object(e,"verify_mesh_quality",return_value={"passed":True,"status":"no_intersections_at_sampled_frames","baseline_contacts":[],"failed_self_intersections":[]}),patch.object(e,"verify_full_mesh_evidence",return_value={"dynamic_frames":720}):
            self.assertEqual(e.evaluate_reports({0:r(0,True),1:r(1,False)},1)["mouth-region-proxy"][0],"fail")
            self.assertEqual(e.evaluate_reports({0:r(0,True),1:r(1,True)},2)["mouth-region-proxy"][0],"pass")
if __name__=="__main__":unittest.main()
