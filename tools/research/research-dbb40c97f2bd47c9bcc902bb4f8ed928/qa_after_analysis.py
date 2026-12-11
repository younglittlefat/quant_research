"""Pre-account source, syntax and control-character checks with retained evidence."""
from datetime import datetime, timezone
from pathlib import Path
import json
import py_compile
from quant_research.adapters.storage import write_json
ROOT = Path.cwd().resolve()
RUN = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
CODE = ROOT / 'tools/research' / RUN
QA = ROOT / 'artifacts/research-sessions' / RUN / 'qa-pre-analysis'
QA.mkdir(parents=True, exist_ok=True)
code = sorted(CODE.glob('*.py'))
texts = code + [CODE / 'design-definitions.json']
violations = {str(p): [i for i, b in enumerate(p.read_bytes()) if b < 32 and b not in (9, 10, 13)][:10]
              for p in texts}
violations = {k: v for k, v in violations.items() if v}
assert not violations, violations
json.loads((CODE / 'design-definitions.json').read_text(encoding='utf-8-sig'))
compiled = QA / 'compiled'
compiled.mkdir(exist_ok=True)
for p in code:
    py_compile.compile(str(p), cfile=str(compiled / (p.stem + '.pyc')), doraise=True)
write_json(QA / 'pre-account-qa.json', {'time_utc': datetime.now(timezone.utc).isoformat(),
           'files_scanned': len(texts), 'compiled': len(code), 'json_valid': True,
           'control_violations': violations, 'exit_code': 0})
print(json.dumps({'scanned': len(texts), 'compiled': len(code), 'json_valid': True}))

