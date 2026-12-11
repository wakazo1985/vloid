import json,os,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from job_diagnostics import atomic_json,workspace_lease
from ui_jobs import Jobs,STAGES

def read(path):return json.loads(path.read_text(encoding="utf8"))
def ident():return "avatar-"+"a"*32
def seed(root,status="running"):
    name=ident();folder=root/"output"/name;folder.mkdir(parents=True)
    atomic_json(folder/"job-state.json",{"schema":1,"id":name,"status":status,"stage":"04","completed":[]})
    return name,folder

class DurableTests(unittest.TestCase):
    def test_atomic_write_preserves_previous_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json";atomic_json(p,{"old":1})
            with patch("job_diagnostics.os.replace",side_effect=PermissionError("fixture disk error")):
                with self.assertRaises(PermissionError):atomic_json(p,{"new":1})
            self.assertEqual(read(p),{"old":1});self.assertEqual(list(Path(d).iterdir()),[p])
            with self.assertRaises(ValueError):atomic_json(p,{"nan":float("nan")})
            self.assertEqual(read(p),{"old":1})
    def test_failure_before_worker_is_durable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);name,folder=seed(root);lock=threading.Lock();lock.acquire()
            def analyze(*args):raise ValueError("analysis fixture error")
            jobs=Jobs(root,lock,analyze);jobs.jobs[name]=read(folder/"job-state.json")
            with patch("ui_jobs.subprocess.run") as worker:
                jobs.run(name,folder,root/"python.exe",b"fixture","photo",1);worker.assert_not_called()
            self.assertEqual(read(folder/"job-state.json")["status"],"failed")
            self.assertEqual(read(folder/"job-state.json")["stage"],"04")
            self.assertIn("ValueError: analysis fixture error",(folder/"generation.log").read_text(encoding="utf8"))
            events=[json.loads(x) for x in (folder/"job-events.jsonl").read_text(encoding="utf8").splitlines()]
            self.assertEqual(events[0]["event"],"analysis_started")
            self.assertIn("Traceback",events[-1]["traceback"])
            self.assertFalse(lock.locked())
            recovered=Jobs(root,threading.Lock(),None);recovered.recover()
            self.assertEqual(recovered.get(name)["status"],"failed")
    def test_missing_setup_logs_before_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);jobs=Jobs(root,threading.Lock(),None)
            with self.assertRaises(RuntimeError):jobs.start(b"x","photo")
            folder=next((root/"output").iterdir())
            self.assertEqual(read(folder/"job-state.json")["status"],"failed")
            self.assertIn("セットアップ",(folder/"generation.log").read_text(encoding="utf8"))
    def test_recovery_interrupt_and_keeps_latest_stage(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);name,folder=seed(root)
            atomic_json(folder/"progress.json",{"stage":"08","completed":["04","05","06","07"]})
            (folder/(name+".vrm")).write_bytes(b"draft")
            jobs=Jobs(root,threading.Lock(),None)
            with workspace_lease(root):jobs.recover()
            state=jobs.get(name);self.assertEqual(state["status"],"interrupted")
            self.assertEqual(state["stage"],"08");self.assertEqual(read(folder/"job-state.json")["status"],"interrupted")
            with self.assertRaises(KeyError):jobs.file(name,name+".vrm")
    def test_corrupt_or_forged_success_not_exposed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);name,folder=seed(root)
            p=folder/"job-state.json";p.write_text("{broken",encoding="utf8")
            jobs=Jobs(root,threading.Lock(),None);jobs.recover()
            self.assertEqual(jobs.get(name)["status"],"failed");self.assertEqual(p.read_text(),"{broken")
            atomic_json(p,{"schema":1,"id":name,"status":"success","stage":"12","completed":[k for k,_ in STAGES]})
            (folder/(name+".vrm")).write_bytes(b"unverified")
            jobs=Jobs(root,threading.Lock(),None);jobs.recover()
            self.assertEqual(jobs.get(name)["status"],"failed")
            with self.assertRaises(KeyError):jobs.file(name,name+".vrm")
    def test_log_write_error_visible(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);name,folder=seed(root);lock=threading.Lock();lock.acquire()
            jobs=Jobs(root,lock,None);jobs.jobs[name]=read(folder/"job-state.json")
            with patch("ui_jobs.event",side_effect=PermissionError("disk fixture")):
                jobs.run(name,folder,root/"python.exe",b"x","photo",1)
            self.assertIn("ログ保存失敗",jobs.get(name)["log_error"])
            self.assertEqual(read(folder/"job-state.json")["status"],"failed")
    def test_state_write_error_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);name,folder=seed(root);lock=threading.Lock();lock.acquire()
            jobs=Jobs(root,lock,lambda *args:{"face":[{}]});jobs.jobs[name]=read(folder/"job-state.json")
            with patch("ui_jobs.atomic_json",side_effect=PermissionError("state disk fixture")),patch("ui_jobs.subprocess.run") as worker:
                jobs.run(name,folder,root/"python.exe",b"x","photo",1);worker.assert_not_called()
            self.assertEqual(jobs.get(name)["status"],"failed")
            self.assertIn("状態保存失敗",jobs.get(name)["log_error"])
            self.assertEqual(read(folder/"job-state.json")["status"],"running")
    def test_workspace_exclusive_and_released_after_process_death(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ready=root/"ready"
            code="from job_diagnostics import workspace_lease;from pathlib import Path;import sys,time\nwith workspace_lease(Path(sys.argv[1])):\n Path(sys.argv[2]).touch();time.sleep(60)"
            p=subprocess.Popen([sys.executable,"-c",code,str(root),str(ready)])
            try:
                deadline=time.monotonic()+10
                while not ready.exists() and time.monotonic()<deadline and p.poll() is None:time.sleep(.05)
                self.assertTrue(ready.exists())
                with self.assertRaises(RuntimeError):
                    with workspace_lease(root):pass
            finally:p.kill();p.wait(timeout=10)
            with workspace_lease(root):pass
if __name__=="__main__":unittest.main()
