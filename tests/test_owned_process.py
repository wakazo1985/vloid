import os,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
from owned_process import run_owned,Cancelled

class OwnedTests(unittest.TestCase):
    def run_tree(self,timeout=False):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ready=root/"ready";beats=root/"beats";events=[];cancel=threading.Event()
            child="import time,sys;from pathlib import Path;p=Path(sys.argv[1]);p.touch();\nwhile True:\n with p.open('ab') as f:f.write(b'x');f.flush()\n time.sleep(.05)"
            parent="import sys,subprocess,time;from pathlib import Path;p=subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2]]);Path(sys.argv[3]).touch();time.sleep(60)"
            outsider=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"])
            errors=[]
            def worker():
                try:
                    with (root/"worker.log").open("wb") as f:
                        run_owned([sys.executable,"-c",parent,child,str(beats),str(ready)],cwd=root,stdout=f,timeout=5 if timeout else 30,cancel=cancel,notify=lambda name,**fields:events.append((name,fields)))
                except BaseException as exc:errors.append(exc)
            t=threading.Thread(target=worker)
            try:
                t.start()
                end=time.monotonic()+10
                while (not ready.exists() or not beats.exists()) and t.is_alive() and time.monotonic()<end:time.sleep(.05)
                self.assertTrue(beats.exists(),errors)
                if not timeout:cancel.set()
                t.join(15);self.assertFalse(t.is_alive())
                self.assertIsInstance(errors[0],subprocess.TimeoutExpired if timeout else Cancelled)
                size=beats.stat().st_size;time.sleep(.4)
                self.assertEqual(beats.stat().st_size,size)
                self.assertIsNone(outsider.poll())
                self.assertEqual(events[-1][0],"owned_stopped")
                if os.name=="nt":self.assertEqual(events[-1][1]["active_processes"],0)
            finally:
                cancel.set();t.join(15);outsider.kill();outsider.wait()
    def test_cancel_tree_not_unrelated_process(self):self.run_tree()
    def test_timeout_tree_not_unrelated_process(self):self.run_tree(True)
    def test_cancel_before_spawn(self):
        event=threading.Event();event.set()
        with self.assertRaises(Cancelled):run_owned(["must-not-start"],cwd=".",stdout=None,timeout=1,cancel=event,notify=lambda *a,**k:None)
    def test_normal_exit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"log";events=[]
            with p.open("wb") as f:
                r=run_owned([sys.executable,"-c","print('hello')"],cwd=d,stdout=f,timeout=10,cancel=threading.Event(),notify=lambda n,**kw:events.append(n))
            self.assertEqual(r.returncode,0);self.assertIn(b"hello",p.read_bytes());self.assertEqual(events,["owned_started","owned_stopped"])
    @unittest.skipUnless(os.name=="nt","Windows Job Object kill-on-close test")
    def test_parent_forced_exit_stops_owned_tree(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);beats=root/"beats"
            child="import time,sys;from pathlib import Path;p=Path(sys.argv[1]);\nwhile True:\n with p.open('ab') as f:f.write(b'x');f.flush()\n time.sleep(.05)"
            source="import sys,threading;from pathlib import Path;from owned_process import run_owned;\nwith open(sys.argv[2],'wb') as log:\n run_owned([sys.executable,'-c',sys.argv[1],sys.argv[3]],cwd=Path(sys.argv[2]).parent,stdout=log,timeout=60,cancel=threading.Event(),notify=lambda *a,**kw:None)"
            parent=subprocess.Popen([sys.executable,"-c",source,child,str(root/"worker.log"),str(beats)],cwd=Path(__file__).resolve().parents[1])
            try:
                end=time.monotonic()+15
                while not beats.exists() and parent.poll() is None and time.monotonic()<end:time.sleep(.05)
                self.assertTrue(beats.exists())
                parent.kill();parent.wait(timeout=10)
                time.sleep(.5);size=beats.stat().st_size;time.sleep(.5)
                self.assertEqual(beats.stat().st_size,size)
            finally:
                if parent.poll() is None:parent.kill();parent.wait(timeout=10)
if __name__=="__main__":unittest.main()
