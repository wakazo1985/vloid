import copy,hashlib,io,tempfile,unittest
from PIL import Image
from pathlib import Path
from streaming_validation import verify_streaming_evidence,VIEWS
class StreamingEvidenceTests(unittest.TestCase):
    def test_evidence_and_failure_injections(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);d=out/"stage12-streaming-evidence";d.mkdir()
            # Synthetic image/contract fixtures, not actual VRM renders.
            views=[];files=[]
            for name in VIEWS:
                p=d/(name+".png");green=name=="chroma-green"
                img=Image.new("RGBA",(640,360),(0,255,0,255) if green else (0,0,0,0))
                img.paste((255,0,0,255),(0,0,400,76))
                img.save(p);png=p.read_bytes()
                views.append(dict(name=name,background="green" if green else "transparent",width=640,height=360,clear=0 if green else 200000,visible=230400 if green else 30400,opaque=230400 if green else 30400,partial=0,green=200000 if green else 0,draw_calls=4,triangles=100,passed=True))
                files.append(dict(name=name,path="stage12-streaming-evidence/"+p.name,bytes=len(png),sha256=hashlib.sha256(png).hexdigest()))
            r={"streaming_render":{"passed":True,"version":1,"errors":[],"materials":[{"invalid_textures":0}],"mtoon_declared":1,"mtoon_loaded":1,"views":views,"files":files,"workload":{"frames":60,"warmup_frames":10,"simulation_hz":60,"median_ms":2,"p95_ms":3,"max_ms":4,"backend":{"renderer":"fixture"},"draw_calls":4,"triangles":100}}}
            self.assertEqual(verify_streaming_evidence(out,r,1)["external_streaming_acceptance"],"R09_unverified")
            for fault in ("wrong_version","missing_view","opaque_background","bad_chroma","wrong_hash","wrong_path","no_shader","bad_texture","missing_frames","bad_timing","pixel_mismatch"):
                x=copy.deepcopy(r);s=x["streaming_render"]
                if fault=="wrong_version":s["version"]=0
                elif fault=="missing_view":s["views"].pop()
                elif fault=="opaque_background":s["views"][0].update(clear=0,visible=230400,opaque=230400)
                elif fault=="bad_chroma":s["views"][-1]["green"]=0
                elif fault=="wrong_hash":s["files"][0]["sha256"]="bad"
                elif fault=="wrong_path":s["files"][0]["path"]="../other.png"
                elif fault=="no_shader":s["mtoon_loaded"]=0
                elif fault=="bad_texture":s["materials"][0]["invalid_textures"]=1
                elif fault=="missing_frames":s["workload"]["frames"]=59
                elif fault=="pixel_mismatch":s["views"][0].update(clear=199999,visible=30401,opaque=30401)
                else:s["workload"]["p95_ms"]=1
                with self.subTest(fault=fault),self.assertRaises(RuntimeError):verify_streaming_evidence(out,x,1)
