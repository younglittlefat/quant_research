from pathlib import Path
import json,py_compile,subprocess,sys
from quant_research.adapters.storage import write_json
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN
files=list(CODE.glob('*.py'))
for p in files:
 data=p.read_text(encoding='utf-8-sig')
 assert not any(ord(c)<32 and c not in '\r\n\t' for c in data),p
 py_compile.compile(str(p),doraise=True)
command=[sys.executable,'-m','pytest',str(CODE/'test_provider.py'),'tests/test_aer_required_sleeve.py','tests/test_aer_development_gate.py','-q']
result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
write_json(REPORT/'receipts/validation-tests.json',{'control_character_scan':'passed','py_compile_files':[str(p) for p in files],'pytest_command':command,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
print(result.stdout);print(result.stderr);assert result.returncode==0
