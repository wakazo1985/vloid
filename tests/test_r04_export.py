import json,tempfile,threading,unittest,zipfile
from pathlib import Path
from diagnostic_export import archive,tail
from ui_jobs import Jobs

class ExportTests(unittest.TestCase):
    def test_archive_only_selected_job_and_shared_logs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/"output"/"avatar-test";folder.mkdir(parents=True)
            (folder/"input.png").write_bytes(b"image")
            (folder/"avatar-test.vrm").write_bytes(b"model")
            (folder/"generation.log").write_text("first\nlast",encoding="utf8")
            (folder/"nested").mkdir();(folder/"nested/trace.json").write_text('{"api_key":"fixture-secret","value":1}')
            (root/"logs").mkdir();(root/"logs/app.log").write_text("shared")
            other=root/"output"/"avatar-other";other.mkdir();(other/"private.log").write_text("other")
            p=archive(root,folder,{"id":"avatar-test","status":"failed"})
            with zipfile.ZipFile(p) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()),{"job/generation.log","job/nested/trace.json","shared-logs/app.log","manifest.json"})
                self.assertNotIn(b"fixture-secret",z.read("job/nested/trace.json"))
                m=json.loads(z.read("manifest.json"));self.assertEqual(len(m["files"]),3)
                self.assertIn("job/input.png",m["excluded"])
            self.assertEqual(archive(root,folder,{"id":"avatar-test","status":"failed"}),p)
            with self.assertRaises(ValueError):archive(root,folder,{"id":"avatar-test","status":"running"})
    def test_tail_preserves_file_and_reports_limit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"generation.log").write_bytes(b"0123456789")
            self.assertEqual(tail(p,4),{"text":"6789","bytes":10,"truncated":True})
            self.assertEqual((p/"generation.log").read_bytes(),b"0123456789")
    def test_history_only_registered_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            j=Jobs(Path(d),threading.Lock(),None)
            j.jobs["avatar-one"]={"id":"avatar-one","status":"failed","error":"test","private":"hidden"}
            self.assertEqual(j.history(),[{"id":"avatar-one","status":"failed","error":"test"}])
            with self.assertRaises(KeyError):j.get("../")
    def test_analysis_only_recovers_without_model(self):
        import time
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);j=Jobs(root,threading.Lock(),lambda *args:{"face":[],"pose":[],"status":"no_detection"})
            name=j.start(b"fixture","photo",kind="analyze")
            deadline=time.monotonic()+5
            while j.get(name)["status"]=="running" and time.monotonic()<deadline:time.sleep(.02)
            self.assertEqual(j.get(name)["status"],"success")
            self.assertEqual(j.get(name)["completed"],["04"])
            self.assertTrue(j.file(name,"analysis-result.json").is_file())
            (j.folder(name)/(name+".vrm")).write_bytes(b"not generated")
            with self.assertRaises(KeyError):j.file(name,name+".vrm")
            recovered=Jobs(root,threading.Lock(),None);recovered.recover()
            self.assertEqual(recovered.get(name)["status"],"success")
    def test_psd_only_exception_preserves_job(self):
        import time
        def broken(*args):raise ValueError("fixture decomposition")
        with tempfile.TemporaryDirectory() as d:
            j=Jobs(Path(d),threading.Lock(),None,broken)
            name=j.start(b"x","anime",kind="decompose")
            deadline=time.monotonic()+5
            while j.get(name)["status"]=="running" and time.monotonic()<deadline:time.sleep(.02)
            self.assertEqual(j.get(name)["status"],"failed")
            self.assertIn("fixture decomposition",j.file(name,"generation.log").read_text(encoding="utf8"))
    def test_authenticated_ui_event_and_cancel(self):
        import app,http.client
        from unittest.mock import patch
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"logs").mkdir()
            jobs=Jobs(root,threading.Lock(),None,isolated=True)
            ident="avatar-"+"b"*32;folder=jobs.folder(ident);folder.mkdir(parents=True)
            jobs.jobs[ident]={"id":ident,"status":"running","stage":"04","completed":[]}
            jobs.cancellations[ident]=threading.Event()
            with patch.object(app,"ROOT",root),patch.object(app,"JOBS",jobs),ThreadingHTTPServer(("127.0.0.1",0),app.Handler) as server:
                t=threading.Thread(target=server.serve_forever);t.start()
                def request(path,data,token=app.TOKEN,origin=True):
                    c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                    try:
                        headers={"X-Vloid-Token":token,"Origin":f"http://127.0.0.1:{server.server_port}" if origin else "http://invalid"}
                        c.request("POST",path,json.dumps(data).encode(),headers);r=c.getresponse();r.read();return r.status
                    finally:c.close()
                try:
                    body={"job":ident,"operation":"preview","message":"api_key=fixture-secret"}
                    self.assertEqual(request("/ui-event",body,"wrong"),403)
                    self.assertEqual(request("/ui-event",body,origin=False),403)
                    self.assertFalse((folder/"ui-events.jsonl").exists())
                    self.assertEqual(request("/ui-event",body),200)
                    self.assertNotIn("fixture-secret",(folder/"ui-events.jsonl").read_text(encoding="utf8"))
                    path="/jobs/"+ident+"/cancel"
                    self.assertEqual(request(path,{},"wrong"),403)
                    self.assertFalse(jobs.cancellations[ident].is_set())
                    self.assertEqual(request(path,{}),202)
                    self.assertTrue(jobs.cancellations[ident].is_set())
                finally:server.shutdown();t.join()
if __name__=="__main__":unittest.main()
