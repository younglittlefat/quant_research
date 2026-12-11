"""Final AER225 private-code and focused public-contract checks."""
from pathlib import Path
import json
import py_compile
import subprocess
import sys

from quant_research.adapters.storage import read_json, write_json

ROOT = Path.cwd().resolve()
RUN = "research-33a4760ad59d4a6aae66a38d947b3687"
ART = ROOT / "artifacts/research-sessions" / RUN
CODE = ROOT / "tools/research" / RUN
REPORT = ROOT / "reports" / RUN
files = sorted(CODE.glob("*.py"))
compiled = ART / "compiled-final"
compiled.mkdir(parents=True, exist_ok=True)
for path in files:
    source = path.read_text(encoding="utf-8")
    assert not any(ord(char) < 32 and char not in "\r\n\t" for char in source), path
    py_compile.compile(str(path), cfile=str(compiled / (path.stem + ".pyc")), doraise=True)
for item in range(1, 6):
    name = "AER225-" + str(item).zfill(2)
    assert (REPORT / "candidates" / name / "review.md").exists()
    assert (REPORT / "candidates" / name / "economic-review.json").exists()
progress = read_json(ART / "progress.json")
assert (progress["N"], progress["M"], progress["R"], progress["ready"]) == (5, 5, 5, True)
temp = ART / "pytest-final"
assert not temp.exists()
command = [sys.executable, "-B", "-m", "pytest", "-q",
           "tests/test_aer_required_sleeve.py", "tests/test_aer_development_gate.py",
           "tests/test_round_delivery_aer.py", "--basetemp", str(temp)]
run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
write_json(REPORT / "receipts/verification.json", {
    "run_id": RUN,
    "control_character_scan": "passed",
    "py_compile_files": [str(path) for path in files],
    "py_compile_output": str(compiled),
    "pytest_command": command,
    "pytest_basetemp": str(temp),
    "pytest_exit_code": run.returncode,
    "pytest_stdout": run.stdout,
    "pytest_stderr": run.stderr,
    "progress": {"N": 5, "M": 5, "R": 5, "ready": True},
    "environment": {
        "launcher": "D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3",
        "economic_python": sys.executable,
        "source_root": str(ROOT / "src"),
        "pythonpath_bound": True,
        "quant_contract_preflight": "passed",
        "runtime_sha256": "f7ee65e871dd85ad08da6645a6069915c3492830b717c66d5eb7579d6fad89aa"
    },
    "before_economic_environment_note": "Bare mxd_yolo3 lacked pyarrow; no account ran there. Frozen quant interpreter was invoked within conda launcher without changing either environment.",
})
print(run.stdout)
if run.stderr:
    print(run.stderr)
assert run.returncode == 0