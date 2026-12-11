from pathlib import Path
import json,py_compile,subprocess,sys
from quant_research.adapters.storage import write_json
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN
files=[CODE/'aggregate_audit_correction.py',Path(__file__)]
for path in files:
 content=path.read_text(encoding='utf-8-sig')
 assert not any(ord(c)<32 and c not in '\n\r\t' for c in content)
 py_compile.compile(str(path),doraise=True)
command=[sys.executable,'-m','pytest','tests/test_round_delivery_aer.py','-q']
r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
write_json(REPORT/'receipts/validation-correction.json',{'control_character_scan':'passed','compiled_files':[str(p) for p in files],'pytest_command':command,'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr,'scope':'Append-only aggregate correction compiled and existing one-case delivery regression repeated; zero provider or financial changes, no additional distinct tests claimed.'})
print(r.stdout);print(r.stderr);assert r.returncode==0
