"""Image-to-editable avatar experiment using Ollama, Qwen3-VL, Pydantic AI and native VRoid MCP."""
import argparse
import asyncio
import contextlib
import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from shutil import copy2

ROOT = Path(__file__).resolve().parent
MODEL = "qwen3-vl:8b-instruct"
OLLAMA = ROOT/"runtime/ollama/ollama.exe"
LAB = ROOT/"engine/vroid-lab"
UP = ROOT/"engine/VRoid-Character-MCP"
EDIT = frozenset(("set_face_params","set_body_params","set_parameters",
                  "apply_preset","apply_hair_preset","apply_clothing_preset",
                  "set_clothing_params"))
READ = frozenset(("get_status","list_face_params","list_body_params",
                  "list_parameters","list_presets","preview_presets","list_hair_presets",
                  "list_clothing_presets","list_clothing_params","list_parts","screenshot"))
ALLOWED = EDIT | READ | {"create_from_menu","new_character","save_as","export_vrm","capture_review"}

def scope_args(name, args, stem):
    if name not in ALLOWED:
        raise ValueError("Tool outside allowlist")
    args = dict(args)
    if name == "save_as":
        args["filename"] = stem+".vroid"
    if name == "export_vrm":
        args["filename"] = stem+".vrm"
        args["title"] = stem
        args["version"] = 1
    if name == "create_from_menu":
        args["confirm_attached"] = False
    if name == "new_character":
        args["discard_unsaved"] = True  # dedicated copy only; attach is not exposed
    if name == "capture_review":
        args["label"] = stem
        args["size"] = 640
    return args

def local_env():
    env = dict(os.environ)
    for k in list(env):
        if k.lower() in ("http_proxy","https_proxy","all_proxy","openai_api_key"):
            env.pop(k)
    home = ROOT/"runtime/ai-home"
    home.mkdir(parents=True,exist_ok=True)
    env.update(HOME=str(home), USERPROFILE=str(home),
               APPDATA=str(home/"AppData/Roaming"), LOCALAPPDATA=str(home/"AppData/Local"),
               OLLAMA_MODELS=str(ROOT/"models/ollama"), OLLAMA_NO_CLOUD="1",
               OLLAMA_CONTEXT_LENGTH="16384", OLLAMA_NUM_PARALLEL="1",
               OLLAMA_MAX_LOADED_MODELS="1", NO_PROXY="127.0.0.1,localhost",
               TEMP=str(ROOT/"runtime/temp"), TMP=str(ROOT/"runtime/temp"),
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return env

@contextlib.contextmanager
def server(job=None):
    if not OLLAMA.is_file():
        raise RuntimeError("Run setup-ai.cmd first")
    for d in ("logs","runtime/temp","models/ollama"):
        (ROOT/d).mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    host=f"127.0.0.1:{port}"
    env=local_env()
    env["OLLAMA_HOST"]=host
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with (Path(job)/"ollama.log" if job is not None else ROOT/"logs/ollama.log").open("ab") as log:
        proc=subprocess.Popen([str(OLLAMA),"serve"],env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError("Ollama exited: "+str(proc.returncode)+"; see ollama.log")
                try:
                    with opener.open("http://"+host+"/api/version",timeout=1) as response:
                        if response.status==200:
                            break
                except OSError:
                    time.sleep(.5)
            else:
                raise RuntimeError("Local Ollama startup timed out")
            if job is not None:
                from detail_diagnostics import record,error
                target=Path(job)/"ollama-session.jsonl"
                try:
                    with opener.open("http://"+host+"/api/tags",timeout=10) as response:
                        models=json.load(response).get("models",[])
                    record(target,status="ready",pid=proc.pid,model=MODEL,models=[m for m in models if m.get("name")==MODEL or m.get("model")==MODEL])
                except Exception as exc:
                    record(target,status="metadata_unavailable",**error(exc))
            if job is not None:
                from detail_diagnostics import record,error
                path=Path(job)/"ollama-session.jsonl"
                try:
                    for endpoint in ("version",):
                        with opener.open("http://"+host+"/api/"+endpoint,timeout=10) as response:
                            data=json.load(response)
                        record(path,status="metadata",endpoint=endpoint,response=data)
                except Exception as exc:
                    record(path,status="metadata_failed",**error(exc))
            yield host,env
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            if job is not None:
                from detail_diagnostics import record
                record(Path(job)/"ollama-session.jsonl",status="exited",returncode=proc.returncode)

async def generate(image, out, host, version=1):
    from PIL import Image, ImageOps
    completed=["04"]
    def progress(stage,finish=None):
        if finish and finish not in completed:completed.append(finish)
        from job_diagnostics import atomic_json
        atomic_json(out/"progress.json",{"stage":stage,"completed":completed})
    progress("05")
    from fastmcp.client.transports import StdioTransport
    from pydantic_ai.mcp import MCPToolset
    py=UP/".venv/Scripts/python.exe"
    if not (py.is_file() and (UP/"launch.py").is_file() and LAB.is_dir()):
        raise RuntimeError("Run setup-vroid.cmd first")
    with Image.open(image) as im:
        if im.width*im.height>25_000_000:
            raise ValueError("Image too large")
        im=ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1280,1280))
        im.save(out/"reference.png")
    from reference_pipeline import visual_evidence
    evidence, sheets = visual_evidence(out, ROOT)
    env=local_env()
    env["PATH"]=str(ROOT/"runtime/node-v22.16.0-win-x64")+os.pathsep+env.get("PATH","")
    from face_body_fit import fit,plan_via_ollama,choose_variant,save_json
    template=await asyncio.to_thread(choose_variant,host,MODEL,out/"reference.png",evidence)
    save_json(out/"stage05-template.json",template)
    toolset=MCPToolset(StdioTransport(command=str(py),
        args=[str(UP/"launch.py"),"--lab",str(LAB),"--variant",template["variant"]],cwd=str(UP),env=env,
        keep_alive=False),tool_error_behavior="error",read_timeout=1200)
    from checked_mcp import CheckedSession,logged_session
    async with logged_session(toolset,out/"mcp-calls.jsonl"):
        native_call=await CheckedSession.connect(toolset,ROOT,out/"mcp-calls.jsonl")
        from assembly import assemble
        from hair_fit import fit_hair,proposer
        from outfit_fit import fit_outfit,proposer as outfit_proposer
        from texture_fit import fit_textures,proposer as texture_proposer
        from texture_detail import extend_textures,proposer as detail_texture_proposer
        stages={
            "face":lambda call:fit(call,lambda domain,rows:plan_via_ollama(host,MODEL,domain,rows,out/"reference.png",evidence),out,evidence),
            "hair":lambda call:fit_hair(call,proposer(host,MODEL,out/"reference.png",out),out/"reference.png",out),
            "outfit":lambda call:fit_outfit(call,outfit_proposer(host,MODEL,out/"reference.png",evidence),out),
            "texture":lambda call:fit_textures(call,texture_proposer(host,MODEL,out/"reference.png"),out,LAB,evidence),
            "texture_detail":lambda call:extend_textures(call,detail_texture_proposer(host,MODEL,out/"reference.png"),out,LAB,evidence)}
        async def tracked(name,fn,call):
            stage={"face":"05","hair":"06","outfit":"07","texture":"08","texture_detail":"08"}[name]
            progress(stage)
            return await fn(call)
        stages={name:(lambda call,n=name,f=fn:tracked(n,f,call)) for name,fn in stages.items()}
        def verified(name):
            stage={"face":"05","hair":"06","outfit":"07","texture_detail":"08"}.get(name)
            if stage:progress(stage,stage)
        assembly_report=await assemble(native_call,stages,out,on_verified=verified)
        progress("09")
        if assembly_report["status"]!="assembly_readback_verified":
            raise RuntimeError("Native assembly incomplete")
        progress("10","09")
        from review_fit import correct,detect,proposer as review_proposer
        source=json.loads((out/"evidence.json").read_text(encoding="utf8"))
        correction_report=await correct(native_call,
            review_proposer(host,MODEL,out/"reference.png"),
            lambda image,mode:detect(ROOT,image,mode),source,out,LAB,rounds=3)
        if correction_report["status"]!="correction_reviewed":
            raise RuntimeError("Correction review incomplete")
        from appearance_fit import refine,proposer as appearance_proposer
        appearance_report=await refine(native_call,
            appearance_proposer(host,MODEL,out/"reference.png"),
            lambda image,mode:detect(ROOT,image,mode),source,out,LAB)
        if appearance_report["status"]!="appearance_reviewed":
            raise RuntimeError("Appearance review incomplete")
        from raster_review import refine_rasters,proposer as raster_proposer
        from accessory_review import refine_accessory,proposer as accessory_proposer
        raster_report=await refine_rasters(native_call,
            raster_proposer(host,MODEL,out/"reference.png"),lambda image,mode:detect(ROOT,image,mode),source,out,LAB)
        if raster_report["status"]!="raster_reviewed":
            raise RuntimeError("Raster review incomplete")
        accessory_report=await refine_accessory(native_call,
            accessory_proposer(host,MODEL,out/"input.png"),lambda image,mode:detect(ROOT,image,mode),source,out,LAB)
        if accessory_report["status"]!="accessory_reviewed":
            raise RuntimeError("Accessory review incomplete")
        progress("11","10")
        from physics_repair import repair_native_physics
        await repair_native_physics(native_call,ROOT,out,LAB,env,version)
        from native_output import export_pair,inspect_vrm
        export_report=await export_pair(native_call,out,LAB,
            lambda path,allow:inspect_vrm(path,UP,out,env,allow),version=version)
        if export_report["status"]!="native_pair_verified":
            raise RuntimeError("Native output incomplete")
        progress("12","11")
        from native_validation import verify_reopen
        validation=await verify_reopen(native_call,out,LAB,export_report)
        if validation["status"]!="native_reopen_and_reedit_verified":
            raise RuntimeError("Native reopen validation incomplete")
        from cold_validation import prepare_cold,verify_cold
        before,exit_receipt=await prepare_cold(native_call,out,LAB)
    saved_path=LAB/"saves"/(out.name+".vroid")
    cold=MCPToolset(StdioTransport(command=str(py),
        args=[str(UP/"launch.py"),"--lab",str(LAB),"--model",str(saved_path)],cwd=str(UP),env=env,
        keep_alive=False),tool_error_behavior="error",read_timeout=1200)
    async with logged_session(cold,out/"mcp-cold-calls.jsonl"):
        cold_call=await CheckedSession.connect(cold,ROOT,out/"mcp-cold-calls.jsonl")
        cold_report=await verify_cold(cold_call,out,LAB,before,exit_receipt,export_report["save_receipt"]["sha256"])
        if cold_report["status"]!="cold_reopen_verified":
            raise RuntimeError("Cold reopen validation incomplete")
    from runtime_validation import verify_vrm_runtime
    runtime_report=await asyncio.to_thread(verify_vrm_runtime,ROOT,out,export_report,env)
    print(json.dumps({"status":"draft_exported","directory":out.relative_to(ROOT).as_posix(),
                      "warning":"Native and external runtime checks passed; visual fidelity and collision-free behavior are not certified."}))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--setup",action="store_true")
    p.add_argument("--check-imports",action="store_true")
    p.add_argument("--image",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--vrm-version",type=int,choices=(0,1),default=1)
    a=p.parse_args()
    if a.check_imports:
        import httpx2
        import psutil
        from fastmcp.client.transports import StdioTransport
        from pydantic_ai.mcp import MCPToolset
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider
        from pydantic_ai.usage import UsageLimits
        from psd_tools import PSDImage
        from skimage.transform import PiecewiseAffineTransform, warp
        import sys
        MCPToolset(StdioTransport(command=sys.executable,args=["-c","pass"],keep_alive=False),tool_error_behavior="error",read_timeout=1200)
        print("Agent framework, MCP transport constructor, PSD and UV warp library imports OK")
        return
    if a.setup:
        from PIL import Image
        from face_body_fit import request_image_json
        from job_diagnostics import atomic_json
        from tempfile import TemporaryDirectory
        receipt=ROOT/"logs"/"ai-setup-inference.json"
        receipt.parent.mkdir(parents=True,exist_ok=True)
        report={"status":"incomplete","model":MODEL}
        atomic_json(receipt,report)
        try:
            with server() as (host,env):
                subprocess.run([str(OLLAMA),"pull",MODEL],env=env,cwd=ROOT,check=True)
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open("http://"+host+"/api/version",timeout=10) as response:
                    report["ollama"]=json.load(response)
                with opener.open("http://"+host+"/api/tags",timeout=10) as response:
                    models=json.load(response).get("models",[])
                matches=[m for m in models if m.get("name")==MODEL or m.get("model")==MODEL]
                if len(matches)!=1 or not matches[0].get("digest"):
                    raise RuntimeError("Downloaded local model identity is missing")
                report["model_identity"]=matches[0]
                print("Actual local multimodal structured-response check",flush=True)
                with TemporaryDirectory(dir=ROOT/"runtime/temp") as d:
                    image=Path(d)/"setup-probe.png"
                    Image.new("RGB",(128,128),(255,0,0)).save(image)
                    result=request_image_json(host,MODEL,image,{"type":"object","required":["color"],"additionalProperties":False,"properties":{"color":{"type":"string","enum":["red","blue"]}}},"Identify the dominant color of this image. Return only the requested JSON.",{"task":"local vision setup probe"})
                    if result!={"color":"red"}:raise RuntimeError("Local vision probe failed: "+repr(result))
                report.update(status="passed",probe=result)
        except BaseException as exc:
            report.update(status="failed",error=repr(exc))
            raise
        finally:
            atomic_json(receipt,report)
        return
    if not a.image or not a.out:
        p.error("--image and --out required")
    out=a.out.resolve()
    if not out.is_relative_to(ROOT/"output") or out.parent != ROOT/"output":
        raise ValueError("Output must be a direct child of output/")
    if not a.image.resolve().is_relative_to(out):
        raise ValueError("Input must be inside the output job")
    from reference_pipeline import verify_reference
    verify_reference(a.image,out)
    from detail_diagnostics import native_runs,collect_native
    os.environ["VLOID_JOB_DIR"]=str(out)
    prior=native_runs(LAB)
    try:
        with server(out) as (host,env):
            asyncio.run(generate(a.image,out,host,a.vrm_version))
    finally:
        collect_native(LAB,out,prior)

if __name__=="__main__":
    main()
