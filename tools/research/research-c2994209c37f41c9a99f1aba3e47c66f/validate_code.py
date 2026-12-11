"""AER227 private code scan, compilation and focused public regressions."""
from pathlib import Path
import py_compile,subprocess,sys
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN="research-c2994209c37f41c9a99f1aba3e47c66f"
ART=ROOT/"artifacts/research-sessions"/RUN;CODE=ROOT/"tools/research"/RUN;REPORT=ROOT/"reports"/RUN
files=sorted(CODE.glob("*.py"));compiled=ART/"compiled-final";compiled.mkdir(parents=True,exist_ok=True)
for path in files:
 source=path.read_text(encoding="utf-8")
 assert not any(ord(c)<32 and c not in "\r\n\t" for c in source),path
 py_compile.compile(str(path),cfile=str(compiled/(path.stem+".pyc")),doraise=True)
for item in [f"AER227-{i:02d}" for i in range(1,6)]:
 assert (REPORT/"candidates"/item/"review.md").exists()
 assert (REPORT/"candidates"/item/"economic-review.json").exists()
progress=read_json(ART/"progress.json")
assert (progress["N"],progress["M"],progress["R"],progress["ready"])==(5,5,5,True)
temp=ART/"pytest-final";assert not temp.exists()
command=[sys.executable,"-B","-m","pytest","-q",
 "tests/test_aer_required_sleeve.py","tests/test_aer_development_gate.py",
 "tests/test_round_delivery_aer.py","tests/test_round9_numbering.py",
 "--basetemp",str(temp)]
run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding="utf-8")
write_json(REPORT/"receipts/verification.json",{"run_id":RUN,"control_character_scan":"passed",
 "py_compile_files":[str(p) for p in files],"py_compile_output":str(compiled),
 "pytest_command":command,"pytest_basetemp":str(temp),"pytest_exit_code":run.returncode,
 "pytest_stdout":run.stdout,"pytest_stderr":run.stderr,
 "progress":{"N":5,"M":5,"R":5,"ready":True},
 "environment":{"launcher":"D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3",
  "economic_python":sys.executable,"source_root":str(ROOT/"src"),
  "pythonpath_bound":True,"quant_contract_preflight":"passed"},
 "scope":"Current private AER227 scripts and four related public test files; no broad shared-suite rerun."})
print(run.stdout)
if run.stderr:print(run.stderr)
assert run.returncode==0