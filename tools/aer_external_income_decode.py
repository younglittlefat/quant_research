"""Decode actual Source156 workbooks in the existing bundled read-only runtime."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-external-income-source-v1'


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path, obj): path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def main():
    wheel = OUT/'decoder-dependency/xlrd-2.0.2-py2.py3-none-any.whl'
    proof = load(OUT/'decoder-dependency/provenance.json')
    assert digest(wheel) == proof['object_ref']['sha256'] == 'ea762c3d29f4cca48d82df517b6d89fbce4db3107f9d78713e48cd321d5c9aa9'
    sys.path.insert(0, str(wheel)); import xlrd
    import aer_gold_workbook_decode as decoder
    assert str(xlrd.__file__).startswith(str(wheel))
    calls = load(OUT/'network-calls.json')['calls']; assert all(c.get('finished_at') for c in calls)
    selected = []
    for c in calls:
        if c.get('status') != 200: continue
        path = Path(c['body_ref']['path']); raw = path.read_bytes(); assert digest(path) == c['body_ref']['sha256']
        if raw.startswith(b'PK') or raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
            selected.append({**c, 'status': 'received', 'http_status': 200, 'file': path.relative_to(OUT).as_posix(), 'sha256': c['body_ref']['sha256']})
    assert selected
    write(OUT/'capture-receipt.json', {'sources': selected, 'basis': 'Actual binary signatures projected to the unchanged read-only source69 decoder. Original GET receipts retained.'})
    write(OUT/'decoder-invocation.json', {'driver_ref': {'path': str(Path(__file__)), 'sha256': digest(Path(__file__))},
        'decoder_ref': {'path': decoder.__file__, 'sha256': digest(Path(decoder.__file__))}, 'python': sys.executable,
        'python_version': sys.version, 'xlrd_loaded_from': xlrd.__file__, 'xlrd_wheel_sha256': digest(wheel),
        'overrides': {'OUT': str(OUT), 'WHEEL': str(wheel)}, 'new_source_requests': 0})
    decoder.OUT = OUT; decoder.WHEEL = wheel; decoder.decode()
    (OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())


if __name__ == '__main__': main()
