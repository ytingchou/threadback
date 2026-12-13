"""Repeatable synthetic Qt/SQLite benchmark; no real user data."""
import argparse, ctypes, json, os, pathlib, platform, statistics, sys, tempfile, time
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from PySide6 import QtCore as C, QtWidgets as W
from threadback.store import Store
from threadback.ui import Main


def memory():
    if sys.platform=='win32':
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
        c=Counters();c.cb=ctypes.sizeof(c);ctypes.windll.kernel32.GetCurrentProcess.restype=wintypes.HANDLE
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
        ctypes.windll.psapi.GetProcessMemoryInfo.restype=wintypes.BOOL
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(c),c.cb):return {'working_set_mib':round(c.WorkingSetSize/2**20,2),'private_mib':round(c.PrivateUsage/2**20,2)}
    elif sys.platform.startswith('linux'):
        lines=dict(line.split(':',1) for line in pathlib.Path('/proc/self/status').read_text().splitlines() if ':' in line);return {'working_set_mib':round(int(lines['VmRSS'].split()[0])/1024,2)}
    return {}

def p95(values):return round(sorted(values)[min(len(values)-1,int(len(values)*.95))],2)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--count',type=int,default=10000);parser.add_argument('--output',type=pathlib.Path);args=parser.parse_args()
    app=W.QApplication([])
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)/'bench.db';s=Store(path)
        with s.tx():
            ids=[s._new(f'查詢效能 SQL trace {i}\n'+('example context note '*20),'work',f'Note {i}',f'Project {i%20}') for i in range(args.count)]
        s.close();t=time.perf_counter();s=Store(path);w=Main(s);w.show();app.processEvents();startup=round((time.perf_counter()-t)*1000,2)
        times=[];search=[]
        for i in range(100):
            t=time.perf_counter();w.load(ids[i%len(ids)]);app.processEvents();times.append((time.perf_counter()-t)*1000)
            t=time.perf_counter();s.summaries('查詢效能');search.append((time.perf_counter()-t)*1000)
        editing=memory();w.hide();app.processEvents();start=time.process_time();wall=time.perf_counter();loop=C.QEventLoop();C.QTimer.singleShot(3000,loop.quit);loop.exec();idle=round((time.process_time()-start)/(time.perf_counter()-wall)*100,3)
        result={'platform':platform.platform(),'qt_platform':app.platformName(),'notes':args.count,'sqlite_fts_trigram':s.fts,'workspace_open_ms':startup,'switch_p95_ms':p95(times),'search_p95_ms':p95(search),'editing_memory':editing,'hidden_memory':memory(),'hidden_cpu_percent_one_core_3s':idle,'note':'Synthetic offscreen Qt, warm process; not a company VM or full cold start.'}
        w.allow_exit=True;w.close();s.close()
    out=json.dumps(result,indent=2,ensure_ascii=False);print(out)
    if args.output:args.output.write_text(out,encoding='utf-8')
if __name__=='__main__':main()
