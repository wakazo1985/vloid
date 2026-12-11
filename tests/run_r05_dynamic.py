"""Trace evaluated MCP call sites in actual Python fixture tests, not hand-built call samples."""
import json,sys,unittest
from pathlib import Path
from audit_native_calls14 import audit,ROOT
sys.path.insert(0,str(ROOT))
catalog=json.loads((ROOT/"docs/03-tool-catalog.json").read_text(encoding="utf8"))
tools={t["name"]:t for t in catalog["tools"]}
static=audit()
locations={r["location"] for r in static["dynamic"]}
observed={key:set() for key in locations}
source_locations={(str(ROOT/file),int(line)):key for key in locations for file,line in [key.rsplit(":",1)]}
problems=set()
def tracer(frame,event,arg):
    if event!="call":return None
    caller=frame.f_back
    if caller is None:return None
    location=source_locations.get((caller.f_code.co_filename,caller.f_lineno))
    if location is None:return None
    values=frame.f_locals
    name,args=values.get("name"),values.get("args")
    if not isinstance(name,str) or not isinstance(args,dict):return None
    signature=name+"("+",".join(sorted(args))+")"
    observed[location].add(signature)
    if name not in tools:
        problems.add(location+": unknown "+name);return None
    p=tools[name]["parameters"]
    unknown=set(args)-{v["name"] for v in p}
    missing={v["name"] for v in p if v["required"]}-set(args)
    if unknown or missing:problems.add(location+": "+signature+" missing="+str(sorted(missing))+" unknown="+str(sorted(unknown)))
    try:json.dumps(args,allow_nan=False)
    except (TypeError,ValueError):problems.add(location+": invalid JSON arguments")
    return None

def main():
    suite=unittest.TestSuite()
    patterns=("test_face_body_fit.py","test_hair*.py","test_outfit_fit.py","test_texture*.py","test_assembly.py","test_review_fit.py","test_appearance_fit.py","test_raster_accessory_review.py","test_r05_remaining.py","test_native_output.py","test_native_validation.py","test_cold_validation.py","test_physics_repair.py")
    for pattern in patterns:suite.addTests(unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern=pattern))
    sys.settrace(tracer)
    try:result=unittest.TextTestRunner(verbosity=1).run(suite)
    finally:sys.settrace(None)
    missing=sorted(k for k,v in observed.items() if not v)
    # Branch-specific evidence, beyond mere line coverage.
    by_file={}
    for key,values in observed.items():by_file.setdefault(key.rsplit(":",1)[0],set()).update(values)
    def require(file,tool,keys):
        want=set(keys)
        found=False
        for signature in by_file.get(file,set()):
            name,_,fields=signature.partition("(")
            if name==tool and set(fields[:-1].split(","))==want:found=True
        if not found:problems.add(file+": missing branch "+tool+" "+str(sorted(want)))
    require("face_body_fit.py","list_parameters",["domain","offset","limit"])
    require("face_body_fit.py","list_parameters",["domain","offset","limit","scope"])
    require("face_body_fit.py","list_parameters",["domain","offset","limit","scope","category"])
    require("outfit_fit.py","set_parameters",["expected_model","domain","changes"])
    require("outfit_fit.py","set_parameters",["expected_model","domain","changes","scope"])
    require("appearance_fit.py","set_parameters",["expected_model","domain","changes"])
    require("appearance_fit.py","set_parameters",["expected_model","domain","changes","scope","category"])
    require("physics_repair.py","set_parameters",["expected_model","domain","changes"])
    require("physics_repair.py","set_parameters",["expected_model","domain","changes","category"])
    require("physics_repair.py","set_parameters",["expected_model","domain","changes","scope"])
    for prefix in ("body","makeup"):
        require("texture_detail.py","preview_"+prefix+"_marks",["expected_model","mask_id","expected_mask_sha256","marks"])
        require("texture_detail.py","paint_"+prefix+"_marks",["expected_model","mask_id","expected_mask_sha256","marks","layer_name","opacity"])
    require("review_fit.py","capture_review",["expected_model","views","size","label","include_images"])
    require("review_fit.py","capture_review",["expected_model","views","size","label","include_images","baseline_id"])
    report={"revision":catalog["revision"],"tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
            "dynamic_locations":len(locations),"observed_locations":len(locations)-len(missing),
            "missing":missing,"catalog_errors":sorted(problems),"observations":{k:sorted(v) for k,v in sorted(observed.items())}}
    print(json.dumps(report,ensure_ascii=True,indent=2))
    return 0 if result.wasSuccessful() and not missing and not problems and not static["errors"] else 1

if __name__=="__main__":raise SystemExit(main())
