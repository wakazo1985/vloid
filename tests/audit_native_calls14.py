"""Static MCP call-site validation against the pinned upstream catalog.
This checks literal call names/keywords; dynamically built requests are counted
separately, never considered proven by a syntax-only check.
"""
import ast,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILES=("face_body_fit.py","hair_fit.py","hair_detail.py","outfit_fit.py","texture_fit.py","texture_detail.py","hand_nail.py","assembly.py","review_fit.py","appearance_fit.py","raster_review.py","accessory_review.py","native_output.py","native_validation.py","cold_validation.py","physics_repair.py")
def audit(root=ROOT):
    root=Path(root)
    catalog=json.loads((root/"docs/03-tool-catalog.json").read_text(encoding="utf8"))
    tools={t["name"]:t for t in catalog["tools"]}
    checked=[];dynamic=[];errors=[]
    for filename in FILES:
        tree=ast.parse((root/filename).read_text(encoding="utf8"),filename)
        for node in ast.walk(tree):
            if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name) or node.func.id!="call" or len(node.args)<2:continue
            name,args=node.args[:2]
            location=f"{filename}:{node.lineno}"
            if not isinstance(name,ast.Constant) or not isinstance(name.value,str):
                dynamic.append({"location":location,"reason":"computed tool name"});continue
            n=name.value
            if n not in tools:
                errors.append(f"{location}: unknown tool {n}");continue
            if not isinstance(args,ast.Dict):
                dynamic.append({"location":location,"tool":n,"reason":"computed arguments"});continue
            keys={k.value for k in args.keys if isinstance(k,ast.Constant) and isinstance(k.value,str)}
            unknown=keys-{p["name"] for p in tools[n]["parameters"]}
            if unknown:errors.append(f"{location}: {n} unknown arguments {sorted(unknown)}")
            if any(k is None or not isinstance(k,ast.Constant) for k in args.keys):
                dynamic.append({"location":location,"tool":n,"reason":"dictionary expansion"});continue
            missing={p["name"] for p in tools[n]["parameters"] if p["required"]}-keys
            if missing:errors.append(f"{location}: {n} missing arguments {sorted(missing)}")
            checked.append({"location":location,"tool":n})
    return {"revision":catalog["revision"],"literal_checked":len(checked),"dynamic_unverified":len(dynamic),"errors":errors,"checked":checked,"dynamic":dynamic}
if __name__=="__main__":
    r=audit()
    print(json.dumps(r,ensure_ascii=True,indent=2))
    raise SystemExit(1 if r["errors"] else 0)
