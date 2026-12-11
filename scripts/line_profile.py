"""Measure Python source line execution using the stdlib tracing API on CPython 3.12+."""
import dis
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def possible(code):
    locations = {line for _,line in dis.findlinestarts(code) if line and line>0}
    for value in code.co_consts:
        if isinstance(value,types.CodeType):
            locations.update(possible(value))
    return locations


def main():
    # sitecustomize registers sys.monitoring in this test runner and its Python subprocesses.
    # Isolated workers launched with -I intentionally ignore the measurement hook.
    with tempfile.TemporaryDirectory() as tmp:
        probe=Path(tmp)
        (probe/"sitecustomize.py").write_text("""
import atexit,json,os,sys
from pathlib import Path
root=os.environ["SIDE_PROFILE_SRC"]+os.sep
seen={}
def hit(code,line):
    path=code.co_filename
    if path.startswith(root):
        seen.setdefault(path,set()).add(line)
    return sys.monitoring.DISABLE
sys.monitoring.use_tool_id(3,"side-line-profile")
sys.monitoring.register_callback(3,sys.monitoring.events.LINE,hit)
sys.monitoring.set_events(3,sys.monitoring.events.LINE)
@atexit.register
def dump():
    p=Path(os.environ["SIDE_PROFILE_TMP"])/(str(os.getpid())+".json")
    p.write_text(json.dumps({k:sorted(v) for k,v in seen.items()}))
""",encoding="utf-8")
        env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(probe),str(SRC)]),
                 SIDE_PROFILE_SRC=str(SRC),SIDE_PROFILE_TMP=str(probe))
        ret=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests"],env=env,cwd=ROOT)
        if ret.returncode:
            raise SystemExit(ret.returncode)
        seen={}
        for f in probe.glob("*.json"):
            for path,lines in json.loads(f.read_text()).items():
                seen.setdefault(path,set()).update(lines)
    metrics={}
    for path in sorted(SRC.rglob("*.py")):
        executable=possible(compile(path.read_bytes(),str(path),"exec"))
        hit=executable & seen.get(str(path),set())
        metrics[str(path.relative_to(SRC))]={"hit":len(hit),"executable":len(executable)}
    total=sum(x["executable"] for x in metrics.values())
    hits=sum(x["hit"] for x in metrics.values())
    print(json.dumps({"method":"CPython line table, unittest plus non-isolated subprocesses",
                      "executed":hits,"executable":total,"fraction":hits/total,"modules":metrics},indent=2))


if __name__=="__main__":
    main()
