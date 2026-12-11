"""Real Qwen image + Pydantic AI tool call, without a VRoid installation."""
import asyncio
import io
import json
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from auto_generate import server, MODEL

async def run(host):
    import httpx2 as httpx
    from PIL import Image
    from pydantic_ai import Agent, BinaryContent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    from pydantic_ai.usage import UsageLimits
    calls=[]
    async with httpx.AsyncClient(trust_env=False,timeout=300) as http:
        model=OpenAIChatModel(MODEL,provider=OpenAIProvider(
            base_url="http://"+host+"/v1",api_key="local-only",http_client=http))
        agent=Agent(model,instructions="Inspect the reference image. Call record_color with its dominant color in English. After the tool result, report completion.")
        @agent.tool_plain
        def record_color(color: str) -> str:
            calls.append(color)
            return "Recorded"
        img=io.BytesIO()
        Image.new("RGB",(128,128),(255,0,0)).save(img,format="PNG")
        result=await agent.run(["Call record_color with the dominant color of this image.",
                    BinaryContent(data=img.getvalue(),media_type="image/png")],
                    usage_limits=UsageLimits(request_limit=4,tool_calls_limit=3),
                    model_settings={"temperature":0.0,"parallel_tool_calls":False})
    assert any(c.strip().lower()=="red" for c in calls),repr(calls)
    return {"calls":calls,"response":str(result.output)}

def main():
    out=ROOT/"output/roadmap02"
    out.mkdir(parents=True,exist_ok=True)
    report={"model":MODEL,"status":"failed"}
    start=time.perf_counter()
    try:
        with server() as (host,env):
            report.update(asyncio.run(run(host)))
            # Exercise the production structured vision API on a real image.
            import urllib.request
            from face_body_fit import choose_variant,plan_via_ollama,validate_plan
            photo=out/"portrait.jpg"
            with urllib.request.urlopen("https://storage.googleapis.com/mediapipe-assets/portrait.jpg",timeout=60) as response:
                photo.write_bytes(response.read())
            report["template"]=choose_variant(host,MODEL,photo,{"mode":"photo"})
            # Deliberately a test catalog, not native VRoid IDs or proof of appearance.
            rows={"fixture/face/width":{"id":"fixture/face/width","name":"Face width",
                "type":"float","value":0.0,"min":-1.0,"max":1.0,"editable":True}}
            plan=plan_via_ollama(host,MODEL,"face",rows,photo,{"mode":"photo"})
            report["structured_plan"]=plan
            report["validated_changes"]=validate_plan(plan,rows,"face")
            report["catalog_scope"]="synthetic test catalog; no native VRoid"
        report["status"]="passed"
    except Exception as exc:
        report["error"]=repr(exc)
        raise
    finally:
        report["elapsed_seconds"]=round(time.perf_counter()-start,2)
        (out/"local-ai-results.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
