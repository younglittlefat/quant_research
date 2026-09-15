"""Use the existing read-only workbook decoder on four verified source152 files."""
from pathlib import Path
import hashlib
import json
import sys

import aer_gold_workbook_decode as decoder

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-safe-conversion-source-v1'


def main():
    load = lambda p: json.loads(p.read_text(encoding='utf-8'))
    provenance = load(OUT/'decoder-dependency/provenance.json')
    wheel = Path(provenance['destination'])
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    assert digest(wheel) == provenance['object_ref']['sha256'] == digest(decoder.WHEEL)
    calls = load(OUT/'network-calls.json')['calls']; assert len(calls) == 8 and all(r['status'] == 200 for r in calls)
    selected = [r for r in calls if r['url'].lower().endswith(('.xls','.xlsx'))]; assert len(selected) == 4
    sources = []
    for r in selected:
        path = Path(r['body_ref']['path']); assert digest(path) == r['body_ref']['sha256']
        sources.append({**r, 'status': 'received', 'http_status': r['status'], 'file': path.relative_to(OUT).as_posix(), 'sha256': r['body_ref']['sha256']})
    (OUT/'capture-receipt.json').write_text(json.dumps({'sources': sources, 'basis': 'Projection of original152GET receipts for the unchanged source69 workbook decoder; original HTTP status and raw bytes retained.'}, ensure_ascii=False, indent=2), encoding='utf-8')
    original = {'decoder_file': decoder.__file__, 'decoder_sha256': digest(Path(decoder.__file__)),
        'xlrd_loaded_from': decoder.xlrd.__file__, 'old_wheel_hash': digest(decoder.WHEEL),
        'overrides': {'OUT': str(OUT), 'WHEEL': str(wheel)}, 'driver_sha256': digest(Path(__file__))}
    (OUT/'decoder-invocation.json').write_text(json.dumps(original, ensure_ascii=False, indent=2), encoding='utf-8')
    decoder.OUT = OUT; decoder.WHEEL = wheel; decoder.decode()
    (OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())


if __name__ == '__main__': main()
