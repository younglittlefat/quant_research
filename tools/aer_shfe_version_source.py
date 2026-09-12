"""One fixed primary method capture and complete July/August source comparison."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-shfe-version-source-v1'
PREP = ROOT / 'artifacts/aer-shfe-version-preparation-v1'
TRIAL = 'AER-SHFE-VERSION-SOURCE-100'
DIRECTION = 'shfe-2024-method-version-source'
URL = 'https://www.shfe.com.cn/services/indexopt/indexcompile/202107/P020240809328105296664.pdf'
CAP = 50331648


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def capture():
    import quant_research.adapters.central as central_module
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()
    state = before['state']
    old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == '466a9717931b9c61f82d8092f3ac4507a5de9077389689cc39a35d1cadb212db'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 99
    assert state['used']['attempts'] == old['budget']['attempts'] == 98
    assert state['used']['data_calls'] == old['budget']['data_calls'] == 3565
    assert old['plan_allocation'] == {'engineering': 81, 'research': 18}
    assert old['budget']['storage_bytes'] - state['used']['storage_bytes'] >= CAP
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    history = read(ROOT / 'reports/aer-index-history-review.json')['history_bundle']
    discovery_manifest = read(store.resolve(history['sha256']))
    discovery = read(store.resolve(discovery_manifest['files']['web-source-discovery.json']['sha256']))
    assert discovery['shfe_august_2024']['url'] == URL
    old_bundle = ref(ROOT / 'artifacts/aer-commodity-method-source-v1/artifact_bundle.json')
    old_manifest = read(store.resolve(old_bundle['sha256']))
    old_pdf = old_manifest['files']['shfe_2024_method.pdf']
    old_path = store.resolve(old_pdf['sha256'])
    assert old_pdf['sha256'] == 'a4e3c3de9cb6b5693698dd7724263cdea5c4df257e983db95664cc974ce36e8c'
    contract = ref(ROOT / 'docs/adaptive-etf-shfe-version-source.md')
    PREP.mkdir()
    save(PREP / 'lane-before.json', before)
    save(PREP / 'real-provider-preflight.json', ledger.preflight())
    search = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'adaptive_etf_rotation', '--query', 'I193-R07', '--limit', '50'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    assert search.returncode == 0, search.stderr
    searched = json.loads(search.stdout)
    assert searched['continuous']['ledger_sha256'] == before['sha256']
    save(PREP / 'central-history-search.json', searched)
    for path in [Path(__file__), Path(contract['path'])]:
        shutil.copyfile(path, PREP / path.name)
    assert ledger.status() == before
    mandate = deepcopy(old)
    for key in ['trials', 'attempts', 'data_calls']:
        mandate['budget'][key] += 1
    mandate['plan_allocation'] = {'engineering': 82, 'research': 18}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']:
        restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'storage_bytes']:
        assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'One observed primary August2024 method with a concrete date difference; add1 engineering plan,1 attempt,1 request; preserve old failures, budget consumption and science.'})
    after = ledger.status()
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    save(PREP / 'lane-after-revision.json', after)
    save(PREP / 'preservation.json', {'revision_sha256': revision['sha256'],
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 1},
        'old_trials_use_science_exposures_confirmations_rounds_preserved': True,
        'time_and_storage_caps_unchanged': True})
    prep_bundle = store.freeze_tree(PREP)
    refs = [history, old_bundle, prep_bundle, contract]
    memory = ('37-40 already acquired the Esunny method,22CCWpanels and53rolls; v38 withdrew the duplicate six-module draft. '
        'Preserve the original60monthlyR07 definition, all3ETF inputs, FGconflict, missing2025-2026method and all earlier failures. '
        'This is a new exact primary version comparison, not a new economic mechanism or return test.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '上期有色金属2024年方法版本的原件差异核对',
        'difference': 'Actual observed August attachment against the archived July attachment; no change to economic formula.',
        'scope': {'assets': ['159980.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Unreadable source, no actual content delta, or missing effective applicability.',
        'priority_reason': 'A specific primary document may explain the preserved Sunday date anomaly.',
        'memory_query': 'I193-R07', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Specific official August2024 version identified by v38; original July bytes and qualification failures remain.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Verify the concrete method-version delta before further index input work.',
        'next_action': 'Capture one observed PDF, compare all original text and three tables, visually inspect material pages, and retain applicability gaps.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The actual August2024 version may clarify the July date anomaly without qualifying complete R07 inputs.',
        'falsifier': 'No readable exact source delta or missing effective method and state evidence.',
        'resources': {'seconds': 1800., 'data_calls': 1, 'storage_bytes': CAP},
        'diagnostic_question': 'Which complete-text and table differences exist between the primary July/August2024 versions, and what remains unqualified?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'url': URL, 'requests': 1, 'retries': 0, 'timeout_seconds': 30,
            'response_cap': 8388608, 'document_page_cap': 30, 'source_ready_for_development': False,
            'candidate_designed': False, 'first_vintage_certified': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-shfe-version', lease_seconds=1800)['token']
    OUT.mkdir()
    save(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    save(OUT / 'plan.json', plan)
    shutil.copyfile(old_path, OUT / 'july-2024.pdf')
    save(OUT / 'source-reuse.json', {'bundle': old_bundle, 'source_member': 'shfe_2024_method.pdf',
        **old_pdf, 'destination': 'july-2024.pdf', 'actual_nas_bytes_copied': True})
    for path in [Path(__file__), Path(contract['path'])]:
        shutil.copyfile(path, OUT / path.name)
    redirects = []

    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            parts = urlsplit(newurl)
            allowed = parts.scheme == 'https' and parts.hostname == 'www.shfe.com.cn'
            redirects.append({'from': req.full_url, 'to': newurl, 'code': code, 'allowed': allowed})
            assert allowed, 'Unexpected redirect'
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(Redirect())
    row = {'url': URL, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': True}
    started = time.perf_counter()
    try:
        request = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/pdf,*/*'})
        try:
            response = opener.open(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read(8388609)
            row.update(http_status=response.code, final_url=response.url,
                content_type=response.headers.get('Content-Type'), http_date=response.headers.get('Date'),
                http_last_modified=response.headers.get('Last-Modified'))
        path = OUT / 'august-2024.pdf'
        path.write_bytes(raw)
        row.update(file=path.name, sha256=ref(path)['sha256'], bytes=len(raw))
        assert len(raw) <= 8388608 and row['http_status'] == 200 and raw.startswith(b'%PDF')
        row['status'] = 'received'
    except Exception as exc:
        row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:700])
    row.update(seconds=time.perf_counter() - started, redirects=redirects)
    save(OUT / 'capture-receipt.json', {'sources': [row], 'calls': 1, 'complete': True})
    print(json.dumps({k: row.get(k) for k in ['status', 'http_status', 'bytes', 'sha256', 'error_type']}), flush=True)


def tables(text):
    result = {'historical_weights': [], 'selected_contract_months': [], 'roll_weights': []}
    for line in text.splitlines():
        cells = line.split()
        if not cells:
            continue
        if re.fullmatch(r'\d{8}', cells[0]) and len(cells) in [3, 4, 5, 7]:
            try:
                values = [str(Decimal(c)) for c in cells[1:]]
            except Exception:
                continue
            result['historical_weights'].append({'date': cells[0], 'weights': values})
        elif cells[0] in ['铜', '铝', '锌', '铅', '锡', '镍'] and len(cells) == 13:
            result['selected_contract_months'].append(cells)
        elif cells[0] in ['T-2', 'T-1', 'T', 'T+1', 'T+2'] and len(cells) == 3:
            result['roll_weights'].append([cells[0]] + [str(Decimal(c)) for c in cells[1:]])
    return result


def inspect():
    import pdfplumber
    from pypdf import PdfReader
    assert not (OUT / 'inspection.json').exists()
    receipt = read(OUT / 'capture-receipt.json')
    assert receipt['complete'] and receipt['calls'] == 1
    records = []
    for name in ['july-2024.pdf', 'august-2024.pdf']:
        path = OUT / name
        record = {'file': name}
        if not path.exists():
            record['status'] = 'unavailable'
            records.append(record)
            continue
        digest = ref(path)['sha256']
        record['sha256'] = digest
        try:
            pdf = PdfReader(path)
            assert 1 <= len(pdf.pages) <= 30
            meta = pdf.metadata
            record.update(pages=len(pdf.pages), metadata={str(k): str(v) for k, v in (meta or {}).items()})
            page_rows = []
            with pdfplumber.open(path) as other:
                for i, page in enumerate(pdf.pages):
                    first = page.extract_text() or ''
                    second = other.pages[i].extract_text(x_tolerance=2, y_tolerance=3) or ''
                    page_rows.append({'page_one_based': i + 1, 'pypdf': first, 'pdfplumber': second})
            save(OUT / (name + '.pages.json'), page_rows)
            first = '\n'.join(r['pypdf'] for r in page_rows)
            second = '\n'.join(r['pdfplumber'] for r in page_rows)
            parsed, independent = tables(first), tables(second)
            record.update(tables=parsed, second_extractor_tables=independent,
                table_extractors_equal=parsed == independent,
                all_text_extracted=all(r['pypdf'].strip() and r['pdfplumber'].strip() for r in page_rows),
                text_sha256=hashlib.sha256(first.encode('utf-8')).hexdigest(), status='read')
            assert ref(path)['sha256'] == digest
        except Exception as exc:
            record.update(status='inspection_failed', error_type=type(exc).__name__, error=str(exc)[:1200])
        records.append(record)
    if all(r['status'] == 'read' for r in records):
        documents = []
        for record in records:
            pages = read(OUT / (record['file'] + '.pages.json'))
            lines = [line for p in pages for line in p['pdfplumber'].splitlines()
                     if line.strip() != str(p['page_one_based'])]
            documents.append(re.sub(r'\s+', '', '\n'.join(lines)))
        matcher = difflib.SequenceMatcher(None, documents[0], documents[1], autojunk=False)
        differences = []
        for operation, a, b, c, d in matcher.get_opcodes():
            if operation != 'equal':
                differences.append({'operation': operation, 'old_offset': [a, b], 'new_offset': [c, d],
                    'old': documents[0][a:b], 'new': documents[1][c:d],
                    'old_context': documents[0][max(0, a - 60):b + 60],
                    'new_context': documents[1][max(0, c - 60):d + 60]})
        save(OUT / 'complete-text-diff.json', {'normalization': 'Whitespace and standalone printed page numbers only; no value or date corrections.',
            'source_files': [r['file'] for r in records], 'differences': differences})
    result = {'records': records, 'complete': len(records) == 2, 'source_ready_for_development': False,
        'candidate_designed': False, 'candidate_returns': None, 'reader_sha256': ref(__file__)['sha256']}
    save(OUT / 'inspection.json', result)
    print(json.dumps({'records': [{k: r.get(k) for k in ['file', 'status', 'pages', 'table_extractors_equal', 'error_type']} for r in records]}, ensure_ascii=False))


def finish():
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read(OUT / 'review.json')
    execution = read(OUT / 'execution.json')
    receipt = read(OUT / 'capture-receipt.json')
    assert receipt['calls'] == 1 and receipt['complete']
    assert review['status'] in ['blocked_qualification', 'infrastructure_failure']
    assert not review['source_ready_for_development'] and not review['candidate_designed']
    assert review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT)
    manifest = read(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT / name).read_bytes()
    size = sum(p.stat().st_size for directory in [OUT, PREP] for p in directory.rglob('*') if p.is_file())
    assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc) - datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': 1, 'storage_bytes': size},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'],
        'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-shfe-version-source.json'
    save(path, report)
    obj = store.stage_object(path)
    store.register_objects([obj])
    assert read(store.resolve(obj['sha256'])) == report
    print(json.dumps({'evidence_ref': bundle, 'verified_members': len(manifest['files']), 'bytes': size,
        'handoff': report['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['capture', 'inspect', 'finish'])
    args = parser.parse_args()
    {'capture': capture, 'inspect': inspect, 'finish': finish}[args.action]()
