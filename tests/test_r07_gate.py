import unittest
from runtime_validation import verify_rig_evidence,native_physics_inventory,verify_collider_quality,verify_mesh_quality

class RigGateTests(unittest.TestCase):
    def report(self):
        return {"rig":{"version":1,"passed":True,"skin":{"passed":True},"failures":[]},"spring":{"version":1,"structure_passed":True,"failures":[],"motion_status":"observed","chains":[{"motion_status":"observed","unconfirmed":[],"unsettled":[]}]}}

    def test_valid_report_distinguishes_unmeasured_collision(self):
        r=verify_rig_evidence(self.report(),1,1)
        self.assertEqual(r["collision_free"],"unconfirmed")
        self.assertEqual(r["native_target_coverage"],"unconfirmed")

    def test_rejects_failed_rig_skin_spring_and_missing_coverage(self):
        for section,key,value in [("rig","passed",False),("rig","skin",{"passed":False}),("spring","structure_passed",False),("spring","chains",[]),("spring","motion_status","unconfirmed"),("rig","version",0)]:
            with self.subTest(section=section,key=key):
                r=self.report();r[section][key]=value
                with self.assertRaises(RuntimeError):verify_rig_evidence(r,1,1)

    def test_single_unconfirmed_chain_fails(self):
        r=self.report();r["spring"]["chains"].append({"motion_status":"unconfirmed","unconfirmed":[1],"unsettled":[]})
        with self.assertRaises(RuntimeError):verify_rig_evidence(r,1,2)

    def test_detected_penetration_is_not_accepted(self):
        spring={"collision_status":"penetration_observed","joints":[{"index":1,"name":"hair","collision_status":"penetration_observed","max_penetration":.006}]}
        r=verify_collider_quality(spring)
        self.assertFalse(r["passed"])
        self.assertEqual(r["failed_joints"][0]["max_penetration_m"],.006)

    def test_partial_collider_coverage_is_not_mesh_certification(self):
        r=verify_collider_quality({"collision_status":"coverage_incomplete","joints":[]})
        self.assertEqual(r["mesh_collision"],"unconfirmed")
        with self.assertRaises(RuntimeError):verify_collider_quality({})

    def test_new_mesh_intersection_blocks_success(self):
        r=verify_mesh_quality({"status":"new_intersections_observed","errors":[],"pairs":[{"a":1,"b":2,"new_intersection_samples":1}]})
        self.assertFalse(r["passed"])
        self.assertEqual(r["failed_pairs"][0]["a"],1)
        self.assertEqual(r["full_mesh_collision_certification"],"unconfirmed")

    def test_baseline_overlap_is_not_certified(self):
        r=verify_mesh_quality({"status":"baseline_intersections_observed","errors":[],"pairs":[]})
        self.assertEqual(r["full_mesh_collision_certification"],"unconfirmed")
        with self.assertRaises(RuntimeError):verify_mesh_quality({"status":"failed","errors":["bad geometry"]})

    def test_native_ids_are_not_guessed_or_exempted(self):
        native={"before":{"hair_physics":{"HairFront":{"groups":["abc"],"parameters":{"hair_bones/abc/BoneCount":3}}},"accessories":{"x":{}}}}
        r=native_physics_inventory(native,{"chains":[{"index":0,"name":"abc"}]})
        self.assertEqual(r["status"],"unconfirmed")
        self.assertEqual(r["native_targets"][0]["bone_count"],3)
        self.assertEqual(r["native_targets"][0]["status"],"unmapped")
        self.assertEqual(r["static_exemptions"],[])

    def test_no_springs_is_not_claimed_as_motion(self):
        r=self.report();r["spring"].update(chains=[],motion_status="no_springs_declared")
        self.assertEqual(verify_rig_evidence(r,1,0)["spring"],"no_springs_declared")

if __name__=="__main__":unittest.main()

class AdditionalQualityTests(unittest.TestCase):
    def test_self_intersection_is_not_passed(self):
        r=verify_mesh_quality({"status":"new_intersections_observed","errors":[],"pairs":[],"self_intersections":[{"index":1,"new_intersection_samples":2}]})
        self.assertFalse(r["passed"]);self.assertEqual(len(r["failed_self_intersections"]),1)

class NativeBoneCorrespondenceTests(unittest.TestCase):
    def test_exact_weighted_ancestry_and_ambiguous_names(self):
        from runtime_validation import compare_native_weighted_bones
        native={"nodes":[{"id":0,"name":"root","parent":None},{"id":1,"name":"hip","parent":0},{"id":2,"name":"knee","parent":1}],"meshes":[{"bone_nodes":[1,2],"weights":[{"indices":[0,1],"weights":[.5,.5]}]}]}
        exp={"weighted_bones":[{"name":"hip","key":"h","ancestors":["root"]},{"name":"knee","key":"k","ancestors":["h","root"]}]}
        self.assertEqual(compare_native_weighted_bones(native,exp)["status"],"observed")
        exp["weighted_bones"][1]["ancestors"]=["root"]
        self.assertEqual(compare_native_weighted_bones(native,exp)["status"],"unconfirmed")
        exp["weighted_bones"].append({"name":"hip","key":"h2","ancestors":[]})
        self.assertEqual(compare_native_weighted_bones(native,exp)["status"],"unconfirmed")

class CoverageIntentTests(unittest.TestCase):
    def test_missing_spring_and_unowned_joint_not_exempted(self):
        from runtime_validation import classify_target_coverage
        inv={"native_targets":[{"kind":"hair","id":"t/b","category":"HairFront","bone_count":3,"status":"unmapped"},{"kind":"hair_geometry","category":"HairFront","native":{"transferable_id":"t"},"status":"static_export_evidence"}]}
        r=classify_target_coverage(inv,{"spring":{"joints":[{"index":7,"motion":"observed","settled":True}]}})
        self.assertEqual([x["status"] for x in r["unresolved_targets"]],["expected_spring_unmapped","static_conflicts_with_native_spring_owner"])
        self.assertEqual(r["unowned_runtime_joints"],[7])
    def test_shared_control_requires_independent_geometry_evidence(self):
        from runtime_validation import classify_target_coverage
        inv={"native_targets":[{"kind":"hair","category":"HairFront","id":"t/a","status":"shared_control_pending","runtime_joints":[0]},{"kind":"hair_geometry","category":"HairFront","native":{"transferable_id":"t"},"status":"observed_control_response","runtime_joints":[0]}]}
        r=classify_target_coverage(inv,{"spring":{"joints":[{"index":0,"motion":"observed","settled":True}]}})
        self.assertEqual(r["unresolved_targets"],[]);self.assertEqual(inv["native_targets"][0]["ownership"],"shared_control_corroborated_by_isolated_geometry")
    def test_neutral_containment_rejected(self):
        r=verify_mesh_quality({"status":"baseline_intersections_observed","errors":[],"pairs":[{"a":0,"b":1,"neutral":True,"baseline_classification":"neutral_containment_observed","new_intersection_samples":0}]})
        self.assertFalse(r["passed"])

    def test_baseline_interior_crossing_is_rejected(self):
        r=verify_mesh_quality({"status":"baseline_intersections_observed","errors":[],"pairs":[{"a":0,"b":1,"neutral":True,"neutral_crossing":True,"new_intersection_samples":0}]})
        self.assertFalse(r["passed"]);self.assertEqual(len(r["interior_crossing_failures"]),1)

class FinalPhysicsIdentityTests(unittest.TestCase):
    def test_final_export_requires_same_geometry_and_settings_not_same_index(self):
        import copy
        from runtime_validation import physics_export_signature,verify_final_physics_signature
        a={"export_inventory":{"joints":[{"key":"j","index":0,"name":"hair","child":None}],"meshes":[{"key":"m","index":1,"geometry_sha256":"a","joint_keys":["j"]}]},"spring":{"joints":[{"index":0,"name":"hair","child":None,"settings":{"stiffness":.5}}]}}
        trial={"status":"not_needed","final_export_signature":physics_export_signature(a)}
        b=copy.deepcopy(a)
        b["spring"]["joints"][0]["index"]=3;b["export_inventory"]["joints"][0]["index"]=3;b["export_inventory"]["meshes"][0]["index"]=4
        self.assertEqual(verify_final_physics_signature(trial,b)["status"],"observed")
        b["spring"]["joints"][0]["settings"]["stiffness"]=.7
        with self.assertRaises(RuntimeError):verify_final_physics_signature(trial,b)
        b["spring"]["joints"][0]["settings"]["stiffness"]=.5;b["export_inventory"]["meshes"][0]["geometry_sha256"]="b"
        with self.assertRaises(RuntimeError):verify_final_physics_signature(trial,b)
        with self.assertRaises(RuntimeError):verify_final_physics_signature({"status":"unresolved"},a)


class SelfCrossingTests(unittest.TestCase):
    def test_preexisting_self_contact_does_not_hide_interior_crossing(self):
        for row in ({"neutral_crossing":True},{"proper_crossing_samples":1}):
            r=verify_mesh_quality({"status":"baseline_intersections_observed","errors":[],"pairs":[],"self_intersections":[{"index":0,"neutral":True,"new_intersection_samples":0,**row}]})
            self.assertFalse(r["passed"]);self.assertEqual(len(r["failed_self_intersections"]),1)


class FullMeshCoverageTests(unittest.TestCase):
    def test_frame_pair_and_self_coverage_must_be_complete(self):
        import copy
        from runtime_validation import verify_full_mesh_evidence
        frames=[{"driver":"neutral","frame":0,"mode":"dynamic"}]+[{"driver":d,"frame":i,"mode":"dynamic"} for d in ("head","spine","hips") for i in range(240)]
        report={"mode":"full","spring":{"mesh_sampling":"all_240_frames_per_driver"},"mesh_intersections":{"errors":[],"frames":frames,"inventory":[{"index":0,"spring_influenced":True},{"index":1,"spring_influenced":False}],"pairs":[{"a":0,"b":1,"samples":721,"neutral":False,"observations":[{**f,"hit":False} for f in frames]}],"self_intersections":[{"index":0,"samples":721,"neutral":False}]}}
        self.assertEqual(verify_full_mesh_evidence(report)["dynamic_frames"],720)
        for key in ("missing_frame","duplicate_frame","missing_pair","missing_self","short_pair","short_self","missing_observation"):
            r=copy.deepcopy(report);m=r["mesh_intersections"]
            if key=="missing_frame":m["frames"].pop()
            elif key=="duplicate_frame":m["frames"].append(m["frames"][1])
            elif key=="missing_pair":m["pairs"].clear()
            elif key=="missing_self":m["self_intersections"].clear()
            elif key=="short_pair":m["pairs"][0]["samples"]=720
            elif key=="short_self":m["self_intersections"][0]["samples"]=720
            elif key=="missing_observation":m["pairs"][0]["observations"].pop()
            with self.subTest(key=key),self.assertRaises(RuntimeError):verify_full_mesh_evidence(r)


class ColliderIdentityTests(unittest.TestCase):
    def test_final_identity_rejects_collider_membership_and_skin_changes(self):
        import copy
        from runtime_validation import physics_export_signature,verify_final_physics_signature
        a={"export_inventory":{"joints":[{"key":"j","index":0,"name":"hair","child":None,"center":"head","collider_groups":["sphere-a"]}],"meshes":[{"key":"m","index":0,"skin_sha256":"s","topology_sha256":"t"}]},"spring":{"joints":[{"index":0,"name":"hair","child":None,"settings":{"stiffness":.5}}]}}
        trial={"status":"not_needed","final_export_signature":physics_export_signature(a)}
        for group,key,value in (("joints","collider_groups",["sphere-b"]),("joints","center","other"),("meshes","skin_sha256","other"),("meshes","topology_sha256","other")):
            b=copy.deepcopy(a);b["export_inventory"][group][0][key]=value
            with self.subTest(key=key),self.assertRaises(RuntimeError):verify_final_physics_signature(trial,b)


class RigidHairEvidenceTests(unittest.TestCase):
    def test_only_isolated_head_rigid_hair_without_native_spring_owner_is_exempt(self):
        import copy
        from runtime_validation import classify_target_coverage
        target={"kind":"hair_geometry","id":"t/g","category":"HairFront","native":{"transferable_id":"t"},"status":"static_export_evidence","runtime_meshes":[0],"runtime_joints":[],"static_evidence":{"isolated_removal_restored":True,"rigid_humanoid_role":"head","rigid_humanoid_binding":"head/path"}}
        inv={"native_targets":[copy.deepcopy(target)],"hair_physics_categories":["HairFront"],"static_exemptions":[]}
        result=classify_target_coverage(inv,{"spring":{"joints":[]}})
        self.assertEqual(result["unresolved_targets"],[]);self.assertEqual(inv["native_targets"][0]["status"],"static_verified");self.assertEqual(len(inv["static_exemptions"]),1)
        for fault in ("missing_category","not_head","not_restored","has_spring_owner"):
            t=copy.deepcopy(target);i={"native_targets":[t],"hair_physics_categories":["HairFront"],"static_exemptions":[]}
            if fault=="missing_category":i["hair_physics_categories"]=[]
            elif fault=="not_head":t["static_evidence"]["rigid_humanoid_role"]="hips"
            elif fault=="not_restored":t["static_evidence"]["isolated_removal_restored"]=False
            else:i["native_targets"].append({"kind":"hair","category":"HairFront","id":"t/b","bone_count":2,"status":"unmapped"})
            with self.subTest(fault=fault):
                self.assertTrue(classify_target_coverage(i,{"spring":{"joints":[]}})["unresolved_targets"]);self.assertNotEqual(t["status"],"static_verified")
