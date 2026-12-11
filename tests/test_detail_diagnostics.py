import asyncio,json,sys,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
from detail_diagnostics import clean,run_capture,collect_native,native_runs,record
from checked_mcp import CheckedSession,logged_session
from face_body_fit import request_image_json
from urllib.error import HTTPError
import io

class Details(unittest.TestCase):
    def test_exclude_images_and_credentials(self):
        r=clean({"images":{"front":{"path":"x.png"}},"api_key":"SECRET","data":"A"*500,"args":[{"value":.3}]})
        self.assertEqual(r["images"]["front"]["path"],"x.png")
        self.assertEqual(r["api_key"],"[excluded]")
        self.assertEqual(r["data"],"[excluded]")
        self.assertEqual(r["args"][0]["value"],.3)
    def test_subprocess_complete_output_and_exit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);r=run_capture(p,"fixture",[sys.executable,"-c","import sys;print('first');print('failure line\\n'*500,file=sys.stderr);sys.exit(3)"],timeout=30)
            row=json.loads((p/"fixture-calls.jsonl").read_text().splitlines()[-1])
            self.assertEqual(r.returncode,3);self.assertEqual(row["returncode"],3)
            self.assertEqual((p/row["stderr"]).read_text().count("failure line"),500)
    def test_timeout_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with self.assertRaises(subprocess.TimeoutExpired):
                run_capture(p,"fixture",[sys.executable,"-c","import time;print('before timeout',flush=True);time.sleep(10)"],timeout=2)
            row=json.loads((p/"fixture-calls.jsonl").read_text().splitlines()[-1])
            self.assertEqual(row["status"],"failed")
            self.assertIn("before timeout",(p/row["stdout"]).read_text())
    def test_connection_failure(self):
        class Broken:
            async def __aenter__(self):raise RuntimeError("connection rejected")
            async def __aexit__(self,*args):pass
        async def run(log):
            async with logged_session(Broken(),log):pass
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"mcp.jsonl"
            with self.assertRaises(RuntimeError):asyncio.run(run(p))
            r=json.loads(p.read_text().splitlines()[-1])
            self.assertEqual(r["status"],"session_failed")
            self.assertIn("connection rejected",r["traceback"])
            first=json.loads(p.read_text().splitlines()[0]);self.assertEqual(first["call_id"],r["call_id"])
    def test_native_logs_only_new_runs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"out";out.mkdir()
            old=lab/"runs/20261211-111111-abcdef";old.mkdir(parents=True)
            (old/"Player.log").write_text("old")
            prior=native_runs(lab)
            new=lab/"runs/20261211-222222-abcdef";new.mkdir()
            (new/"Player.log").write_text("new")
            collect_native(lab,out,prior)
            m=json.loads((out/"native-log-manifest.json").read_text())
            self.assertTrue(m["player_log_found"]);self.assertEqual(len(m["files"]),1)
            self.assertEqual((out/m["files"][0]).read_text(),"new")
            self.assertEqual(m["missing"],[{"run":new.name,"file":"bridge.jsonl"}])
            self.assertEqual(m["new_run_count"],1)
    def test_http_error_and_malformed_output(self):
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self):return b'{"done":true,"message":{"content":"not JSON"},"eval_count":3}'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);image=p/"input.png";image.write_bytes(b"image")
            with patch("face_body_fit.urllib.request.build_opener") as make:
                make.return_value.open.return_value=Response()
                with self.assertRaises(ValueError):request_image_json("127.0.0.1:1","model",image,{},"instruction",{})
                make.return_value.open.side_effect=HTTPError("http://127.0.0.1",503,"failed",{},io.BytesIO(b"backend failure"))
                with self.assertRaises(HTTPError):request_image_json("127.0.0.1:1","model",image,{},"instruction",{})
            rows=[json.loads(x) for x in (p/"ai-calls.jsonl").read_text().splitlines()]
            self.assertEqual(rows[1]["body"]["eval_count"],3)
            self.assertEqual(rows[-1]["body"],"backend failure")
            self.assertEqual(rows[-1]["http_status"],503)
    def test_job_stage_and_progress(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"job-state.json").write_text('{"stage":"04"}')
            log=p/"calls.jsonl";record(log,status="started")
            (p/"progress.json").write_text('{"stage":"08"}')
            record(log,status="sent")
            rows=[json.loads(x) for x in log.read_text().splitlines()]
            self.assertEqual([r["stage"] for r in rows],["04","08"])
            self.assertEqual(rows[0]["job_id"],p.name)
if __name__=="__main__":unittest.main()
