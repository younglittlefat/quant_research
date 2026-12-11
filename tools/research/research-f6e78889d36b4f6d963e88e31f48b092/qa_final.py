"""Final private code QA with isolated targeted pytest and retained receipts."""
from datetime import datetime, timezone
from pathlib import Path
import json
import py_compile
import subprocess
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-f6e78889d36b4f6d963e88e31f48b092'
CODE = ROOT / 'tools/research' / RUN
REPORT = ROOT / 'reports' / RUN
QA = ROOT / 'artifacts/research-sessions' / RUN / 'qa'
sys.path.insert(0, str(ROOT / 'tools'))
from quant_research.adapters.storage import write_json

code = sorted(CODE.glob('*.py'))
texts = code + [p for p in REPORT.rglob('*') if p.is_file() and p.suffix in ('.md', '.json')]
violations = {}
for path in texts:
    bad = [i for i, byte in enumerate(path.read_bytes()) if byte < 32 and byte not in (9, 10, 13)]
    if bad:
        violations[str(path)] = bad[:10]
assert not violations, violations
compiled = QA / 'compiled-final'
assert not compiled.exists()
compiled.mkdir(parents=True)
for path in code:
    py_compile.compile(str(path), cfile=str(compiled / (path.stem + '.pyc')), doraise=True)
write_json(QA / 'code-final.json', {
    'checked_at_utc': datetime.now(timezone.utc).isoformat(),
    'launcher': 'D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3 D:/git/quant-research/.venv/Scripts/python.exe -B ' + str(Path(__file__).relative_to(ROOT)),
    'environment_python': sys.executable,
    'control_scan_files': len(texts), 'control_violations': 0,
    'py_compile_files': len(code), 'compiled_path': str(compiled), 'exit_code': 0,
})
base = QA / 'pytest-aer242-final-001'
assert not base.exists(), 'pytest --basetemp must be unique'
tests = ['tests/test_aer_development_gate.py', 'tests/test_round_delivery_aer.py',
         'tests/test_aer_actual.py', 'tests/test_aer_required_sleeve.py']
cmd = ['D:/miniconda3/Scripts/conda.exe', 'run', '-n', 'mxd_yolo3', sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--basetemp=' + str(base), *tests]
start = datetime.now(timezone.utc)
run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')
end = datetime.now(timezone.utc)
output = QA / 'pytest-final-001.txt'
output.write_text(run.stdout + run.stderr, encoding='utf-8', newline='\n')
receipt = {'started_at_utc': start.isoformat(), 'ended_at_utc': end.isoformat(),
           'launcher': 'D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3 ' + str(Path(__file__).relative_to(ROOT)),
           'argv': cmd, 'basetemp': str(base), 'output_path': str(output),
           'exit_code': run.returncode, 'output_tail': (run.stdout + run.stderr)[-5000:]}
write_json(QA / 'pytest-final-001.json', receipt)
print(json.dumps({'scan': len(texts), 'compiled': len(code), 'pytest_exit': run.returncode,
                  'tail': receipt['output_tail']}, ensure_ascii=False))
sys.exit(run.returncode)
