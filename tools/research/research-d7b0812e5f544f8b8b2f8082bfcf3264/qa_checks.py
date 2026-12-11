"""Control-byte and bytecode checks for this round's code and reports."""
from datetime import datetime, timezone
from pathlib import Path
import json
import py_compile
import sys
ROOT=Path.cwd().resolve();RUN='research-d7b0812e5f544f8b8b2f8082bfcf3264'
CODE=ROOT/'tools/research'/RUN
REPORT=ROOT/'reports'/RUN
ART=ROOT/'artifacts/research-sessions'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import write_json
code=sorted(CODE.glob('*.py'))
text=code+[p for p in REPORT.rglob('*') if p.is_file() and p.suffix in ('.md','.json')]
violations={}
for path in text:
    data=path.read_bytes()
    bad=[{'offset':i,'byte':n} for i,n in enumerate(data) if n<32 and n not in (9,10,13)]
    if bad:violations[str(path)]=bad[:10]
assert not violations,violations
compiled=ART/'qa'/'compiled'
compiled.mkdir(parents=True,exist_ok=True)
for path in code:
    py_compile.compile(str(path),cfile=str(compiled/(path.stem+'.pyc')),doraise=True)
receipt={'checked_at_utc':datetime.now(timezone.utc).isoformat(),
    'command':'conda run -n mxd_yolo3 D:/git/quant-research/.venv/Scripts/python.exe -B tools/research/'+RUN+'/qa_checks.py',
    'environment_python':sys.executable,'control_scan_files':len(text),
    'control_violations':0,'py_compile_files':len(code),'exit_code':0,
    'compiled_path':str(compiled)}
write_json(ART/'qa'/'code-qa.json',receipt)
print(json.dumps(receipt,ensure_ascii=False))