"""Bounded native-client capture of two exact failed source-37 references."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-commodity-native-source-v1'
PREP = ROOT / 'artifacts/aer-commodity-native-preparation-v1'
HISTORY = ROOT / 'artifacts/aer-commodity-native-history-v1'
TRIAL = 'AER-COMMODITY-NATIVE-SOURCE-102'
DIRECTION = 'commodity-original37-native-source'
CAP = 16777216
RESPONSE_CAP = 4194304
CURL = Path('C:/Windows/System32/curl.exe')
SOURCES = [
    ('shfe_old_nickel_notice.pdf', 'https://tsite.shfe.com.cn/upload/20210803/1627953694720.pdf'),
    ('dce_old_method.pdf', 'https://www.dfitc.com.cn/zhishu/resource/cms/article/365701/365915/2019070316303520537.pdf'),
]


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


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
    assert before['sha256'] == '4efcbded85d64f0faac74fbf10b2d1d51e5f5d3b8d1a90d1319df2d34a3190c8'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 101
    assert state['used']['attempts'] == old['budget']['attempts'] == 100
    assert state['used']['data_calls'] == old['budget']['data_calls'] == 3567
    assert old['plan_allocation'] == {'engineering': 83, 'research': 18}
    assert old['budget']['storage_bytes'] - state['used']['storage_bytes'] >= CAP
    assert old['budget']['seconds'] - state['used']['seconds'] >= 1200
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    failures = read(HISTORY / 'exact-failed-sources.json')
    receipt = read(store.resolve(failures['receipt_object']['sha256']))
    assert [row for row in receipt['sources'] if row.get('url') in dict(SOURCES).values()] == failures['sources']
    assert {row['url'] for row in failures['sources']} == set(dict(SOURCES).values())
    assert all(row['status'] == 'unavailable' and row['error_type'] == 'URLError' for row in failures['sources'])
    contract = ref(ROOT / 'docs/adaptive-etf-commodity-native-source.md')
    runtime = subprocess.run([str(CURL), '--version'], capture_output=True, text=True, timeout=10)
    assert runtime.returncode == 0 and 'Schannel' in runtime.stdout and '8.21.0' in runtime.stdout
    PREP.mkdir()
    protected = {key: digest(state[key]) for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']}
    save(PREP / 'lane-before-protection.json', {'ledger_sha256': before['sha256'], 'mandate': old,
        'protected_fields_sha256': protected, 'old_versions_sha256': digest(state['versions']),
        'trial_ids': list(state['trials']), 'exposure_count': len(state['exposures']),
        'used': state['used'], 'handoff': ledger.handoff(compact=True)})
    save(PREP / 'curl-runtime.json', {'executable': ref(CURL), 'version': runtime.stdout})
    for path in [Path(__file__), Path(contract['path'])]:
        shutil.copyfile(path, PREP / path.name)
    history_bundle = store.freeze_tree(HISTORY)
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1
    mandate['budget']['attempts'] += 1
    mandate['budget']['data_calls'] += 2
    mandate['plan_allocation'] = {'engineering': 84, 'research': 18}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']:
        restored[key] = old[key]
    assert restored == old
    assert all(mandate['budget'][key] == old['budget'][key] for key in ['seconds', 'storage_bytes'])
    assert ledger.status() == before
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Inspect two exact source37 failures through the independently observed native TLS client; add one engineering plan, one attempt and two requests, retaining all prior state and cost.'})
    after = ledger.status()
    for key in protected:
        assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    save(PREP / 'revision-preservation.json', {'revision_sha256': revision['sha256'],
        'before_ledger_sha256': before['sha256'], 'after_ledger_sha256': after['sha256'],
        'protected_fields_same_sha256': protected, 'old_versions_preserved': True,
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 2},
        'time_storage_science_unchanged': True})
    prep_bundle = store.freeze_tree(PREP)
    refs = [history_bundle, prep_bundle, contract,
        ref(ROOT / 'artifacts/aer-shfe-source-review-v1/artifact_bundle.json')]
    memory = 'Preserve original37 failures, all source38-40 results, source99 conditional input, source100 failure and source101 version evidence. This is transport/source identity work only; all original three-ETF and 60-month R07 input gaps remain.'
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '两个原37号附件的来源与客户端检查',
        'difference': 'One native Schannel request per still-failed exact URL; distinguish host-specific errors and actual content identity.',
        'scope': {'assets': ['159980.SZ', '159981.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'No source bytes or a document identity/applicability mismatch.',
        'priority_reason': 'A distinct installed client successfully retrieved the previous source; two exact method references remain unrecovered.',
        'memory_query': 'I193-R07', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Original37 URLError is retained; the source101 native transport provides a concrete alternative client to test once.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Check the two exact still-failed source references.',
        'next_action': 'Send each fixed native request once, then inspect actual source bytes or preserve specific transport failures.'})
    arguments = []
    for name, url in SOURCES:
        arguments.append([str(CURL), '--silent', '--show-error', '--proto', '=https', '--http1.1',
            '--retry', '0', '--connect-timeout', '15', '--max-time', '30', '--max-redirs', '0',
            '--max-filesize', str(RESPONSE_CAP), '--user-agent', 'Mozilla/5.0',
            '--header', 'Accept: application/pdf,*/*', '--dump-header', str(OUT / (name + '.headers.txt')),
            '--output', str(OUT / name), '--write-out', '%{http_code}\n%{size_download}\n%{url_effective}\n%{num_redirects}', url])
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The independent native client may recover the two original references; content and historical applicability remain separate gates.',
        'falsifier': 'Transport fails or actual document identity and full applicability remain unresolved.',
        'resources': {'seconds': 1200., 'data_calls': 2, 'storage_bytes': CAP},
        'diagnostic_question': 'What actual bytes or specific native-client errors do these two exact source37 URLs return?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'sources': SOURCES, 'client_arguments': arguments, 'requests': 2,
            'retries': 0, 'redirects': 0, 'response_byte_cap_each': RESPONSE_CAP,
            'normal_certificate_verification': True, 'candidate_designed': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-commodity-native', lease_seconds=1200)['token']
    OUT.mkdir()
    save(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    save(OUT / 'plan.json', plan)
    for path in [Path(__file__), Path(contract['path'])]:
        shutil.copyfile(path, OUT / path.name)
    rows = []
    for (name, url), args in zip(SOURCES, arguments):
        started = time.perf_counter()
        row = {'url': url, 'file': name, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': True}
        try:
            process = subprocess.run(args, capture_output=True, text=True, timeout=45)
            row.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
            fields = process.stdout.strip().splitlines()
            if len(fields) == 4:
                row.update(http_status=int(fields[0]), reported_size=fields[1], final_url=fields[2], redirects=int(fields[3]))
            path = OUT / name
            if path.exists():
                row.update(sha256=ref(path)['sha256'], bytes=path.stat().st_size)
            assert process.returncode == 0 and row.get('http_status') == 200 and row.get('redirects') == 0
            assert path.stat().st_size <= RESPONSE_CAP and path.read_bytes().startswith(b'%PDF')
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:700])
        row['seconds'] = time.perf_counter() - started
        rows.append(row)
        save(OUT / 'capture-receipt.json', {'sources': rows, 'calls': len(rows), 'complete': len(rows) == len(SOURCES)})
        print(json.dumps(row, ensure_ascii=False), flush=True)


def inspect():
    import pypdf
    import pdfplumber
    receipt = read(OUT / 'capture-receipt.json')
    assert receipt['complete'] and not (OUT / 'inspection.json').exists()
    inspected = []
    for row in receipt['sources']:
        if row['status'] != 'received':
            continue
        path = OUT / row['file']
        reader = pypdf.PdfReader(path)
        pypdf_pages = [page.extract_text() or '' for page in reader.pages]
        with pdfplumber.open(path) as document:
            plumber_pages = [page.extract_text() or '' for page in document.pages]
        assert len(pypdf_pages) == len(plumber_pages)
        details = {'source': ref(path), 'pypdf_pages': pypdf_pages, 'pdfplumber_pages': plumber_pages,
            'page_count': len(pypdf_pages), 'metadata': {str(k): str(v) for k, v in (reader.metadata or {}).items()},
            'extractor_versions': {'pypdf': pypdf.__version__, 'pdfplumber': pdfplumber.__version__}}
        save(OUT / (path.stem + '-pages.json'), details)
        inspected.append({'file': row['file'], 'pages': len(pypdf_pages), 'sha256': ref(path)['sha256'],
            'both_extractors_all_pages_nonempty': all(text.strip() for text in pypdf_pages + plumber_pages)})
    save(OUT / 'inspection.json', {'sources': inspected, 'source_ready_for_development': False,
        'first_vintage_certified': False, 'candidate_designed': False})
    print(json.dumps(inspected, ensure_ascii=False))


def finish():
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read(OUT / 'review.json')
    execution = read(OUT / 'execution.json')
    receipt = read(OUT / 'capture-receipt.json')
    assert receipt['calls'] == 2 and receipt['complete']
    assert review['status'] in ['blocked_qualification', 'infrastructure_failure']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT)
    manifest = read(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT / name).read_bytes()
    size = sum(p.stat().st_size for directory in [OUT, PREP, HISTORY] for p in directory.rglob('*') if p.is_file())
    assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc) - datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': 2, 'storage_bytes': size},
        reflection={key: review[key] for key in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-commodity-native-source.json'
    save(path, report)
    obj = store.stage_object(path)
    store.register_objects([obj])
    assert store.resolve(obj['sha256']).read_bytes() == path.read_bytes()
    print(json.dumps({'evidence_ref': bundle, 'verified_members': len(manifest['files']), 'bytes': size,
        'handoff': report['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['capture', 'inspect', 'finish'])
    action = parser.parse_args().action
    {'capture': capture, 'inspect': inspect, 'finish': finish}[action]()
