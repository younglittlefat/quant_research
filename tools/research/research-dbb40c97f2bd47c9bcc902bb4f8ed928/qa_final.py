"""Final AER244 source/receipt hygiene and focused regression checks."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import py_compile
import subprocess
import sys
import time
from quant_research.adapters.storage import write_json

root = Path.cwd().resolve()
run = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
code_dir = root / 'tools/research' / run
report_dir = root / 'reports' / run
qa = root / 'artifacts/research-sessions' / run / 'qa-final'
qa.mkdir(parents=True, exist_ok=True)
code = sorted(code_dir.glob('*.py'))
texts = code + [code_dir / 'design-definitions.json'] + sorted(report_dir.rglob('*.md')) + sorted(report_dir.rglob('*.json'))
violations = {str(p.relative_to(root)): [i for i, b in enumerate(p.read_bytes()) if b < 32 and b not in (9, 10, 13)][:10]
              for p in texts}
violations = {key: value for key, value in violations.items() if value}
assert not violations, violations
json_files = [code_dir / 'design-definitions.json'] + sorted(report_dir.rglob('*.json'))
for path in json_files:
    json.loads(path.read_text(encoding='utf-8-sig'))
compiled = qa / 'compiled'
compiled.mkdir(exist_ok=True)
for path in code:
    py_compile.compile(str(path), cfile=str(compiled / (path.stem + '.pyc')), doraise=True)
tests = ('tests/test_research_session.py', 'tests/test_research_evolution.py',
         'tests/test_aer_treasury_auction_provider.py')
command = [sys.executable, '-B', '-m', 'pytest', '-q', '--basetemp', str(qa / ('pytest-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f'))), *tests]
start = time.monotonic()
environment = dict(os.environ)
environment['PYTHONPATH'] = os.pathsep.join((str(root / 'src'), str(root / 'tools')))
result = subprocess.run(command, cwd=root, env=environment, text=True, encoding='utf-8', errors='replace', capture_output=True)
receipt = {'time_utc': datetime.now(timezone.utc).isoformat(), 'files_scanned': len(texts),
           'compiled': len(code), 'json_validated': len(json_files), 'control_violations': violations,
           'tests': list(tests), 'command': command, 'pytest_exit_code': result.returncode,
           'pytest_seconds': round(time.monotonic() - start, 3),
           'pytest_stdout': result.stdout[-12000:], 'pytest_stderr': result.stderr[-4000:]}
write_json(qa / 'final-qa.json', receipt)
print(json.dumps({key: receipt[key] for key in ('files_scanned', 'compiled', 'json_validated', 'pytest_exit_code', 'pytest_seconds')}, ensure_ascii=False))
print(result.stdout[-2000:])
if result.returncode:
    print(result.stderr[-2000:], file=sys.stderr)
    raise SystemExit(result.returncode)