"""Stage 06 extended hair authoring using only pinned upstream MCP operations."""
import asyncio
import math
from face_body_fit import payload,number,equal_value
from hair_fit import checked,schema,STR,NUM,XYZ

def array(items,n):return {"type":"array","items":items,"maxItems":n}
DETAIL=schema({
 "procedural":array(schema({"scope":STR,"length":NUM,"hair_count":{"type":"integer"}}),8),
 "clone":array(schema({"scope":STR,"offset":XYZ}),4),
 "new_guides":array(schema({"anchor_id":STR,"points":{"type":"array","items":XYZ,"minItems":2,"maxItems":64},"width":NUM,"thickness":NUM}),4),
 "note":STR})
MATERIAL=schema({"assign":array(schema({"anchor_id":STR,"material_id":STR}),8),
 "colors":array(schema({"material_id":STR,"key":STR,"rgba":{"type":"array","items":NUM,"minItems":4,"maxItems":4}}),16),"note":STR})

def vector(v,n):
    return isinstance(v,list) and len(v)==n and all(number(x) for x in v)

def shape(plan,fields,limits):
    if not isinstance(plan,dict) or set(plan)!=set(fields)|{"note"} or not isinstance(plan["note"],str):
        raise ValueError("Invalid detail plan")
    for k,limit in zip(fields,limits):
        if not isinstance(plan[k],list) or len(plan[k])>limit:raise ValueError("Invalid action count")
    return plan

def validate_details(plan,groups,anchors):
    from hair_fit import validate_edits
    shape(plan,("procedural","clone","new_guides"),(8,4,4))
    seen=set()
    for e in plan["procedural"]:
        if not isinstance(e,dict) or set(e)!={"scope","length","hair_count"} or not isinstance(e["scope"],str) or e["scope"] not in groups or e["scope"] in seen:
            raise ValueError("Unknown or duplicate procedural scope")
        g=groups[e["scope"]];old=g.get("configured",{})
        if g.get("type")!="procedural" or not number(old.get("length")) or not number(e["length"]) or not 0<e["length"]<=max(old["length"]*2,0.01) or type(e["hair_count"])!=int or not 1<=e["hair_count"]<=min(256,max(1,old.get("hair_count",0)*2)):
            raise ValueError("Invalid procedural proposal")
        seen.add(e["scope"])
    for e in plan["clone"]:
        if not isinstance(e,dict) or set(e)!={"scope","offset"} or not isinstance(e["scope"],str) or e["scope"] not in groups or e["scope"] in seen or groups[e["scope"]].get("type")!="brush" or not vector(e["offset"],3) or math.hypot(*e["offset"])>.03:
            raise ValueError("Invalid clone proposal")
        seen.add(e["scope"])
    validate_edits({"scales":[],"draw":plan["new_guides"],"note":plan["note"]},{},anchors)
    return plan

def validate_materials(plan,anchors,catalog,materials):
    shape(plan,("assign","colors"),(8,16))
    seen=set();bindings=set()
    for e in plan["assign"]:
        if not isinstance(e,dict) or set(e)!={"anchor_id","material_id"} or not isinstance(e["anchor_id"],str) or e["anchor_id"] not in anchors or e["anchor_id"] in seen or not isinstance(e["material_id"],str) or e["material_id"] not in catalog.get(anchors[e["anchor_id"]]["category"],set()):
            raise ValueError("Unknown strand or material")
        seen.add(e["anchor_id"])
    for e in plan["colors"]:
        if not isinstance(e,dict) or set(e)!={"material_id","key","rgba"} or not isinstance(e["material_id"],str) or not isinstance(e["key"],str):
            raise ValueError("Invalid material edit")
        row=materials.get((e["material_id"],e["key"]))
        if not row or row["binding_id"] in bindings or not vector(e["rgba"],4) or not all(0<=v<=1 for v in e["rgba"]):
            raise ValueError("Unknown, unreadable or overlapping material channel")
        bindings.add(row["binding_id"])
    return plan

async def guide_values(call,token,category,scope):
    args={"domain":"hair","category":category,"scope":scope}
    rows=[];offset=0
    while True:
        r=checked(await call("list_parameters",{**args,"offset":offset,"limit":200}),token)
        if r.get("domain")!="hair" or r.get("scope")!=scope:raise RuntimeError("Wrong guide scope")
        rows.extend(r["parameters"])
        n=r.get("next_offset")
        if n is None:
            if r.get("total")!=len(rows):raise RuntimeError("Incomplete guide catalog")
            break
        if type(n)!=int or n<=offset or n>10000:raise RuntimeError("Guide pagination invalid")
        offset=n
    result={}
    for key,typ,size in (("Position","vector3",3),("Rotation","quaternion",4),("Scale","vector3",3)):
        matches=[p for p in rows if p.get("id")=="hair/"+scope+"/guide/"+key and p.get("type")==typ and p.get("editable") is True and vector(p.get("value"),size)]
        if len(matches)!=1:raise RuntimeError("Exact native guide transform unavailable")
        result[key]=matches[0]
    return result

async def scan_anchors(call,token,groups):
    anchors={}
    for category in sorted({g["category"] for g in groups if g.get("type")=="brush"}):
        nodes=checked(await call("list_hair_nodes",{"category":category}),token)["nodes"]
        parents=set()
        for n in nodes:
            parent=n.get("parent")
            if not parent or parent in parents or n.get("kind")!="BrushHairStrandNodeViewModel":continue
            if len(anchors)>=8:break
            r=checked(await call("list_hair_strand_points",{"expected_model":token,"category":category,"node_id":n["id"]}),token)
            pts=[p["point"] for p in r["points"]]
            if 2<=len(pts)<=64:
                anchors[category+"/"+n["id"]]={"category":category,"group_id":parent,"node_id":n["id"],"points":pts}
                parents.add(parent)
    return anchors

async def detail_fit(call,propose,token,record):
    async def inventory():
        return checked(await call("list_hair_groups",{"expected_model":token}),token)["groups"]
    before=await inventory();groups={g["scope"]:g for g in before}
    anchors=await scan_anchors(call,token,before)
    brief=[{k:g[k] for k in ("scope","category","type","configured","strand_count","control_point_polyline_length","guide") if k in g} for g in before]
    plan=validate_details(await asyncio.to_thread(propose,"detail",{"groups":brief,"anchors":anchors}),groups,anchors)
    record("detail_plan",plan)
    affected=set();count=0
    for e in plan["procedural"]:
        g=groups[e["scope"]];args={"expected_model":token,"category":g["category"],"scope":e["scope"]}
        # The upstream setter checks exact live/native UI bounds before executing.
        r=checked(await call("set_procedural_hair",{**args,"length":float(e["length"]),"hair_count":e["hair_count"]}),token)
        record("set_procedural_hair",r)
        if r.get("ok") is not True or r.get("settled") is not True:raise RuntimeError("Procedural edit unconfirmed")
        actual=next((p.get("configured",{}) for p in await inventory() if p["scope"]==e["scope"]),{})
        if not equal_value(actual.get("length"),e["length"]) or actual.get("hair_count")!=e["hair_count"]:raise RuntimeError("Procedural readback mismatch")
        affected.add(g["category"]);count+=1
    for e in plan["clone"]:
        g=groups[e["scope"]]
        old={p["scope"] for p in await inventory()}
        r=checked(await call("clone_brush_hair",{"expected_model":token,"category":g["category"],"scope":e["scope"],"offset":[float(x) for x in e["offset"]]}),token)
        record("clone_brush_hair",r)
        if r.get("ok") is not True or r.get("settled") is not True or not r.get("new_scope") or r["new_scope"] in old:raise RuntimeError("Clone unconfirmed")
        new=next((p for p in await inventory() if p["scope"]==r["new_scope"]),None)
        if not new or new.get("strand_count")!=g.get("strand_count"):raise RuntimeError("Cloned geometry missing")
        affected.add(g["category"]);count+=1
    for e in plan["new_guides"]:
        a=anchors[e["anchor_id"]];cat=a["category"]
        # Copy the real guide frame, rather than treating image pixels as native metres.
        source=await guide_values(call,token,cat,a["group_id"])
        old=checked(await call("list_hair_nodes",{"category":cat}),token)["nodes"]
        old_ids={n["id"] for n in old}
        r=checked(await call("edit_hair_structure",{"expected_model":token,"category":cat,"action":"add_brush"}),token)
        record("add_brush_guide",r)
        if r.get("settled") is not True:raise RuntimeError("Guide creation unsettled")
        new=checked(await call("list_hair_nodes",{"category":cat}),token)["nodes"]
        added=[n["id"] for n in new if n["id"] not in old_ids and not n.get("parent") and n["id"] in r.get("groups",[])]
        if len(added)!=1:raise RuntimeError("New guide identity ambiguous")
        scope=added[0];dest=await guide_values(call,token,cat,scope)
        changes=[{"id":dest[k]["id"],"value":source[k]["value"]} for k in source if not equal_value(dest[k]["value"],source[k]["value"])]
        if changes:
            r=checked(await call("set_parameters",{"expected_model":token,"domain":"hair","category":cat,"scope":scope,"changes":changes}),token)
            record("copy_guide_transform",r)
            if r.get("ok") is not True or r.get("settled") is not True:raise RuntimeError("Guide transform unconfirmed")
        dest=await guide_values(call,token,cat,scope)
        if any(not equal_value(dest[k]["value"],source[k]["value"]) for k in source):raise RuntimeError("Guide frame differs")
        points=[[float(x) for x in p] for p in e["points"]]
        r=checked(await call("draw_hair_strand",{"expected_model":token,"category":cat,"group_id":scope,"points":points,"width":float(e["width"]),"thickness":float(e["thickness"]),"name":"VLOID guide strand"}),token)
        record("draw_new_guide_strand",r)
        if r.get("ok") is not True or r.get("settled") is not True or not r.get("strand_id"):raise RuntimeError("New guide strand unconfirmed")
        actual=checked(await call("list_hair_strand_points",{"expected_model":token,"category":cat,"node_id":r["strand_id"]}),token)["points"]
        if len(actual)!=len(points) or any(math.dist(p["point"],q)>1e-5 for p,q in zip(actual,points)):raise RuntimeError("New guide points differ")
        affected.add(cat);count+=1
    # Re-discover exact identifiers after changes; shared materials can affect multiple strands.
    anchors=await scan_anchors(call,token,await inventory())
    catalog={}
    for cat in sorted({a["category"] for a in anchors.values()}):
        catalog[cat]=checked(await call("list_hair_materials",{"expected_model":token,"category":cat}),token)["materials"]
    def channels(inspected):
        result={};duplicates=set()
        for m in inspected.get("materials",[]):
            for c in m.get("colors",[]):
                if c.get("readback_available") is not True or not vector(c.get("value"),4) or not isinstance(c.get("binding_id"),str) or not isinstance(c.get("key"),str) or c["key"].startswith("base:"):continue
                key=(m["id"],c["key"])
                if key in result:duplicates.add(key)
                result[key]=c
        return {k:v for k,v in result.items() if k not in duplicates}
    inspection=checked(await call("inspect_hair_materials",{"expected_model":token}),token)
    if inspection.get("membership_complete") is not True:raise RuntimeError("Incomplete material ownership")
    materials=channels(inspection)
    plan=validate_materials(await asyncio.to_thread(propose,"material",{"anchors":anchors,"catalog":catalog,
        "channels":[{"material_id":k[0],**v} for k,v in materials.items()]}),anchors,{k:{x["id"] for x in v} for k,v in catalog.items()},materials)
    record("material_plan",plan)
    for e in plan["assign"]:
        a=anchors[e["anchor_id"]]
        r=checked(await call("set_hair_material",{"expected_model":token,"category":a["category"],"node_id":a["node_id"],"shared_material_id":e["material_id"]}),token)
        record("set_hair_material",r)
        if r.get("applied") is not True or r.get("settled") is not True or r.get("material_id")!=e["material_id"]:raise RuntimeError("Material assignment not confirmed")
    for e in plan["colors"]:
        live=channels(checked(await call("inspect_hair_materials",{"expected_model":token}),token))
        key=(e["material_id"],e["key"]);current=live.get(key)
        if not current or current["binding_id"]!=materials[key]["binding_id"]:raise RuntimeError("Material channel changed")
        color=list(e["rgba"]);color[3]=current["value"][3]
        r=checked(await call("set_hair_material_color",{"expected_model":token,"material_id":key[0],"key":key[1],"color":[float(x) for x in color]}),token)
        record("set_hair_material_color",r)
        if r.get("readback_verified") is not True or not equal_value(r.get("after"),color):raise RuntimeError("Material color not confirmed")
    return {"affected":sorted(affected),"geometry_edits":count,"assignments":len(plan["assign"]),"color_edits":len(plan["colors"])}
