"""Final AER226 control-character, compilation and focused public tests."""
from pathlib import Path
import py_compile
import subprocess
import sys
from quant_research.adapters.storage import read_json, write_json
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN
files=sorted(CODE.glob('*.py'));compiled=ART/'compiled-final';compiled.mkdir(parents=True,exist_ok=True)
for path in files:
 source=path.read_text(encoding='utf-8')
 assert not any(ord(c)<32 and c not in '\r\n\t' for c in source),path
 py_compile.compile(str(path),cfile=str(compiled/(path.stem+'.pyc')),doraise=True)
for item in ('AER226-01','AER226-02','AER226-03','AER226-04','AER226-06-R1','AER226-07'):
 assert (REPORT/'candidates'/item/'review.md').exists()
 assert (REPORT/'candidates'/item/'economic-review.json').exists()
assert (REPORT/'candidates/AER226-06/review-initial-failure.md').exists()
assert (REPORT/'candidates/AER226-06/economic-review-initial-failure.json').exists()
progress=read_json(ART/'progress.json')
assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,6,6,True)
temp=ART/'pytest-final';assert not temp.exists()
command=[sys.executable,'-B','-m','pytest','-q','tests/test_aer_required_sleeve.py','tests/test_aer_development_gate.py','tests/test_round_delivery_aer.py','tests/test_round9_numbering.py','--basetemp',str(temp)]
run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
write_json(REPORT/'receipts/verification.json',{'run_id':RUN,'control_character_scan':'passed','py_compile_files':[str(p) for p in files],'py_compile_output':str(compiled),'pytest_command':command,'pytest_basetemp':str(temp),'pytest_exit_code':run.returncode,'pytest_stdout':run.stdout,'pytest_stderr':run.stderr,'progress':{'N':5,'M':6,'R':6,'ready':True},'environment':{'launcher':'D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3','economic_python':sys.executable,'source_root':str(ROOT/'src'),'pythonpath_bound':True,'quant_contract_preflight':'passed'},'before_economic_environment_note':'Bare mxd_yolo3 lacked pyarrow; no account ran there. Frozen quant interpreter was invoked within conda launcher without changing either environment.'})
print(run.stdout)
if run.stderr:print(run.stderr)
assert run.returncode==0
