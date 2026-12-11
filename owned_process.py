"""R04 owned process lifetime using Windows Job Objects and POSIX process groups."""
import ctypes,os,signal,subprocess,sys,time,threading
from pathlib import Path

class Cancelled(RuntimeError):pass

class WindowsJob:
    def __init__(self):
        from ctypes import wintypes as w
        class Basic(ctypes.Structure):
            _fields_=[("PerProcessUserTimeLimit",ctypes.c_longlong),("PerJobUserTimeLimit",ctypes.c_longlong),("LimitFlags",w.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",w.DWORD),("Affinity",ctypes.c_size_t),("PriorityClass",w.DWORD),("SchedulingClass",w.DWORD)]
        class IO(ctypes.Structure):
            _fields_=[(k,ctypes.c_ulonglong) for k in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
        class Extended(ctypes.Structure):
            _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",ctypes.c_size_t),("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),("PeakJobMemoryUsed",ctypes.c_size_t)]
        class Accounting(ctypes.Structure):
            _fields_=[(k,ctypes.c_longlong) for k in ("TotalUserTime","TotalKernelTime","ThisPeriodTotalUserTime","ThisPeriodTotalKernelTime")]+[(k,w.DWORD) for k in ("TotalPageFaultCount","TotalProcesses","ActiveProcesses","TotalTerminatedProcesses")]
        self.Accounting=Accounting
        self.k=ctypes.WinDLL("kernel32",use_last_error=True)
        for name,args,ret in [
            ("CreateJobObjectW",[ctypes.c_void_p,w.LPCWSTR],w.HANDLE),
            ("SetInformationJobObject",[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD],w.BOOL),
            ("AssignProcessToJobObject",[w.HANDLE,w.HANDLE],w.BOOL),
            ("TerminateJobObject",[w.HANDLE,w.UINT],w.BOOL),
            ("QueryInformationJobObject",[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD,ctypes.c_void_p],w.BOOL),
            ("CloseHandle",[w.HANDLE],w.BOOL)]:
            fn=getattr(self.k,name);fn.argtypes=args;fn.restype=ret
        self.handle=self.k.CreateJobObjectW(None,None)
        if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
        info=Extended();info.BasicLimitInformation.LimitFlags=0x2000 # KILL_ON_JOB_CLOSE
        try:self.check(self.k.SetInformationJobObject(self.handle,9,ctypes.byref(info),ctypes.sizeof(info)))
        except BaseException:self.close();raise
    def check(self,ok):
        if not ok:raise ctypes.WinError(ctypes.get_last_error())
    def assign(self,p):
        # Popen's process handle is held until the child is reaped.
        self.check(self.k.AssignProcessToJobObject(self.handle,int(p._handle)))
    def active(self):
        info=self.Accounting()
        self.check(self.k.QueryInformationJobObject(self.handle,1,ctypes.byref(info),ctypes.sizeof(info),None))
        return info.ActiveProcesses
    def stop(self):
        if self.active():self.check(self.k.TerminateJobObject(self.handle,1))
        until=time.monotonic()+10
        while self.active():
            if time.monotonic()>=until:raise RuntimeError("Owned Windows processes did not exit")
            time.sleep(.05)
    def close(self):
        if self.handle:
            self.check(self.k.CloseHandle(self.handle));self.handle=None

# The base Python waits for explicit permission before launching any target.
# No child code or user input is evaluated by the gate.
GATE="import sys,subprocess; ok=sys.stdin.buffer.read(1); sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL) if ok==b'1' else 125)"

def run_owned(args,*,cwd,stdout,timeout,cancel,notify):
    if cancel.is_set():raise Cancelled("処理を中断しました")
    group=WindowsJob() if os.name=="nt" else None
    p=None;assigned=False;reason="normal"
    try:
        base=getattr(sys,"_base_executable",None) or sys.executable
        p=subprocess.Popen([base,"-I","-S","-c",GATE,*map(str,args)],cwd=cwd,stdin=subprocess.PIPE,stdout=stdout,stderr=subprocess.STDOUT,
            **({} if group else {"start_new_session":True}))
        if group:group.assign(p);assigned=True
        notify("owned_started",pid=p.pid,mechanism="Windows Job Object" if group else "POSIX process group")
        if cancel.is_set():raise Cancelled("処理を中断しました")
        p.stdin.write(b"1");p.stdin.close()
        until=time.monotonic()+timeout
        while p.poll() is None:
            if cancel.wait(.1):reason="cancelled";raise Cancelled("処理を中断しました")
            if time.monotonic()>=until:reason="timeout";raise subprocess.TimeoutExpired(args,timeout)
        if cancel.is_set():reason="cancelled";raise Cancelled("処理を中断しました")
        return subprocess.CompletedProcess(args,p.returncode)
    finally:
        try:
            if p is not None:
                if group and assigned:
                    group.stop();p.wait(timeout=10)
                    notify("owned_stopped",pid=p.pid,reason=reason,active_processes=group.active(),returncode=p.returncode)
                elif group:
                    if p.poll() is None:p.kill()
                    p.wait(timeout=10)
                    notify("ownership_failed",pid=p.pid,returncode=p.returncode)
                else:
                    try:os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    p.wait(timeout=10)
                    # POSIX process group signal is not a Windows-style active-count proof.
                    notify("owned_stopped",pid=p.pid,reason=reason,returncode=p.returncode,active_processes=None)
        finally:
            if p is not None and p.stdin and not p.stdin.closed:p.stdin.close()
            if group:group.close()
