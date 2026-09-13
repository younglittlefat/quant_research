"""Capture a frozen, explicit list of public source URLs without retries."""
from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
import argparse
import hashlib
import json
import shutil

import requests
from pypdf import PdfReader


def ref(path):
    path = Path(path)
    return dict(path=str(path.resolve()), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    plan = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    assert len({r['id'] for r in plan}) == len(plan)
    shutil.copyfile(__file__, root / Path(__file__).name)
    records = []
    for item in plan:
        name = item['id']
        assert name and all(c.isalnum() or c in '-_.' for c in name)
        record = dict(item, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            if item.get('method', 'GET') == 'POST':
                assert item['url'] == 'https://www.szse.cn/api/disc/announcement/annList'
                response = requests.post(item['url'], json=item['json'], headers=item.get('headers'), timeout=25)
            else:
                assert item.get('method', 'GET') == 'GET'
                response = requests.get(item['url'], headers=item.get('headers'), timeout=25)
            raw = response.content
            path = root / name
            path.write_bytes(raw)
            record.update(status_code=response.status_code, final_url=response.url, raw_ref=ref(path),
                          content_type=response.headers.get('Content-Type'), status='captured')
            response.raise_for_status()
            if raw.startswith(b'%PDF'):
                pdf = PdfReader(BytesIO(raw))
                text_path = root / (name + '.txt')
                text_path.write_text('\n\n'.join(p.extract_text() or '' for p in pdf.pages), encoding='utf-8')
                record.update(pages=len(pdf.pages), text_ref=ref(text_path))
        except Exception as exc:
            record.update(status='failed', error_type=type(exc).__name__, error=str(exc))
        records.append(record)
        body = dict(schema='trend_explicit_public_capture.v1', manifest_ref=ref(args.manifest),
                    code_ref=ref(__file__), records=records, public_source_requests=len(records),
                    provider_api_calls=0, candidate_returns_computed=0, source_admitted=False)
        (root / 'capture.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(dict(id=name, status=record['status'], bytes=record.get('raw_ref', {}).get('bytes'))), flush=True)


if __name__ == '__main__':
    main()
