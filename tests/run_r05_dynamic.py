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
problems=set()
def tracer(frame,event,arg):
    if event!="call":return None
    caller=frame.f_back
    if caller is None:return None
    location=Path(caller.f_code.co_filename).name+":"+str(caller.f_lineno)
    if location not in locations:return None
    if Path(caller.f_code.co_filename).resolve().parent!=ROOT:return None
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
    patterns=("test_face_body_fit.py","test_hair*.py","test_outfit_fit.py","test_texture*.py","test_assembly.py","test_review_fit.py","test_appearance_fit.py","test_raster_accessory_review.py","test_r05_remaining.py","test_native_output.py","test_native_validation.py","test_cold_validation.py")
    for pattern in patterns:suite.addTests(unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern=pattern))
    sys.settrace(tracer)
    try:result=unittest.TextTestRunner(verbosity=1).run(suite)
    finally:sys.settrace(None)
    missing=sorted(k for k,v in observed.items() if not v)
    report={"revision":catalog["revision"],"tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
            "dynamic_locations":len(locations),"observed_locations":len(locations)-len(missing),
            "missing":missing,"catalog_errors":sorted(problems),"observations":{k:sorted(v) for k,v in sorted(observed.items())}}
    print(json.dumps(report,ensure_ascii=True,indent=2))
    return 0 if result.wasSuccessful() and not missing and not problems and not static["errors"] else 1

if __name__=="__main__":raise SystemExit(main())
