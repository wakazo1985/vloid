import tempfile,threading,unittest,json
from pathlib import Path
from ui_jobs import Jobs,STAGES

class UIJobTests(unittest.TestCase):
    def test_results_gated_and_paths_confined(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);j=Jobs(root,threading.Lock(),None)
            ident="avatar-test";folder=root/"output"/ident;folder.mkdir(parents=True)
            (folder/(ident+".vrm")).write_bytes(b"draft")
            (folder/"generation.log").write_text("log")
            j.jobs[ident]={"id":ident,"status":"running","stage":"04","completed":[]}
            (folder/"progress.json").write_text(json.dumps({"stage":"06","completed":["04","05"]}))
            self.assertEqual(j.get(ident)["stage"],"06")
            with self.assertRaises(KeyError):j.file(ident,ident+".vrm")
            with self.assertRaises(KeyError):j.file(ident,"../../secret")
            self.assertEqual(j.file(ident,"generation.log").read_text(),"log")
            j.update(ident,status="success",completed=[k for k,_ in STAGES])
            self.assertEqual(j.file(ident,ident+".vrm").read_bytes(),b"draft")
    def test_invalid_input_and_unknown_job(self):
        with tempfile.TemporaryDirectory() as d:
            j=Jobs(Path(d),threading.Lock(),None)
            with self.assertRaises(ValueError):j.start(b"x","wrong")
            with self.assertRaises(ValueError):j.start(b"x","photo",2)
            with self.assertRaises(KeyError):j.get("other")
    def test_setup_missing(self):
        with tempfile.TemporaryDirectory() as d:
            j=Jobs(Path(d),threading.Lock(),None)
            with self.assertRaises(RuntimeError):j.start(b"x","photo")
    def test_no_person_never_launches_native_worker(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock=threading.Lock();lock.acquire()
            ident="avatar-empty";folder=root/"output"/ident;folder.mkdir(parents=True)
            j=Jobs(root,lock,lambda *args:{"status":"no_detection","face":[],"pose":[]})
            j.jobs[ident]={"id":ident,"status":"running","stage":"04","completed":[]}
            with patch("ui_jobs.subprocess.run") as worker:
                j.run(ident,folder,root/"python.exe",b"fixture","photo",1)
                worker.assert_not_called()
            self.assertEqual(j.get(ident)["status"],"failed")
            self.assertEqual(j.get(ident)["stage"],"04")
            self.assertFalse(lock.locked())
if __name__=="__main__":unittest.main()
