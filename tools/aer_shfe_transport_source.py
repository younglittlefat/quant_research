"""A single native TLS source retry in its own preserved ledger attempt."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import time

import aer_shfe_version_source as reader
from aer_shfe_version_source import read, save, ref, URL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-shfe-transport-source-v1'
PREP = ROOT / 'artifacts/aer-shfe-transport-preparation-v1'
TRIAL = 'AER-SHFE-TRANSPORT-SOURCE-101'
DIRECTION = 'shfe-2024-native-source-transport'
CAP = 33554432
CURL = Path('C:/Windows/System32/curl.exe')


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
    assert before['sha256'] == 'b6c15ea15ae9f72cef25c95f5fb11eec38ce54e97431665fce9bcd3320b8a1bd'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 100
    assert state['used']['attempts'] == old['budget']['attempts'] == 99
    assert state['used']['data_calls'] == old['budget']['data_calls'] == 3566
    assert old['plan_allocation'] == {'engineering': 82, 'research': 18}
    assert old['budget']['storage_bytes'] - state['used']['storage_bytes'] >= CAP
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    prior = read(ROOT / 'reports/aer-shfe-version-source.json')
    bundle = prior['evidence_ref']
    manifest = read(store.resolve(bundle['sha256']))
    failed = read(store.resolve(manifest['files']['capture-receipt.json']['sha256']))
    assert failed['sources'][0]['error_type'] == 'RemoteDisconnected' and failed['calls'] == 1
    assert prior['result']['status'] == 'infrastructure_failure'
    reader_path = ROOT / 'tools/aer_shfe_version_source.py'
    assert ref(reader_path)['sha256'] == manifest['files']['aer_shfe_version_source.py']['sha256']
    contract = ref(ROOT / 'docs/adaptive-etf-shfe-transport-source.md')
    version = subprocess.run([str(CURL), '--version'], capture_output=True, text=True, timeout=10)
    assert version.returncode == 0 and 'Schannel' in version.stdout and '8.21.0' in version.stdout
    PREP.mkdir()
    save(PREP / 'lane-before.json', before)
    save(PREP / 'curl-runtime.json', {'executable_path': str(CURL), 'executable_sha256': ref(CURL)['sha256'],
        'version': version.stdout, 'normal_tls_verification': True})
    save(PREP / 'source100-failure.json', prior)
    for path in [Path(__file__), reader_path, Path(contract['path'])]:
        shutil.copyfile(path, PREP / path.name)
    mandate = deepcopy(old)
    for key in ['trials', 'attempts', 'data_calls']:
        mandate['budget'][key] += 1
    mandate['plan_allocation'] = {'engineering': 83, 'research': 18}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']:
        restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'storage_bytes']:
        assert mandate['budget'][key] == old['budget'][key]
    assert ledger.status() == before
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'One native Schannel/curl attempt after100RemoteDisconnected; add1 engineering plan,1 attempt,1 request only, retaining all original failed transport and research state.'})
    after = ledger.status()
    protected = {}
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert after['state'][key] == state[key]
        protected[key] = hashlib.sha256(json.dumps(state[key], sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
    assert after['state']['versions'][:-1] == state['versions']
    save(PREP / 'revision-preservation.json', {'revision': revision, 'before_ledger_sha256': before['sha256'],
        'after_ledger_sha256': after['sha256'], 'protected_fields_same_sha256': protected,
        'old_versions_preserved': True, 'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 1},
        'time_storage_science_unchanged': True})
    prep_bundle = store.freeze_tree(PREP)
    refs = [bundle, prep_bundle, contract, ref(ROOT / 'artifacts/aer-history-v38/artifact_bundle.json')]
    memory = 'Retain100RemoteDisconnected and zero-retry contract, original99input qualification and all37-40R07gaps. Test only one distinct native TLS implementation; no research formula or return.'
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '上期所有界原件传输检查',
        'difference': 'Native Windows curl/Schannel transport after the preserved urllib/OpenSSL failure; same exact public source.',
        'scope': {'assets': ['159980.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'The native request also fails or returns invalid source bytes.',
        'priority_reason': 'An observed PDF may be retrievable through a different installed TLS client.',
        'memory_query': 'I193-R07', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': '100documented actual transport failure; this separately bounded attempt changes the client and preserves its cost.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Test the one distinct source transport.',
        'next_action': 'Run the native client once; compare full source content if received, otherwise stop this transport path.'})
    args = [str(CURL), '--silent', '--show-error', '--proto', '=https', '--http1.1', '--retry', '0',
        '--connect-timeout', '15', '--max-time', '30', '--max-redirs', '0', '--max-filesize', '8388608',
        '--user-agent', 'Mozilla/5.0', '--header', 'Accept: application/pdf,*/*',
        '--dump-header', str(OUT / 'response-headers.txt'), '--output', str(OUT / 'august-2024.pdf'),
        '--write-out', '%{http_code}\n%{size_download}\n%{url_effective}\n%{num_redirects}', URL]
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'A distinct native TLS client may retrieve the actual PDF; byte comparison still precedes any applicability decision.',
        'falsifier': 'No valid PDF or remaining full-text/identity/applicability gaps.',
        'resources': {'seconds': 1800., 'data_calls': 1, 'storage_bytes': CAP},
        'diagnostic_question': 'Can the single native TLS request retrieve this known primary version while preserving100failure?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'url': URL, 'client_arguments': args, 'requests': 1, 'retries': 0,
            'redirects': 0, 'response_byte_cap': 8388608, 'reader_ref': ref(reader_path),
            'normal_certificate_verification': True, 'candidate_designed': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-shfe-native', lease_seconds=1800)['token']
    OUT.mkdir()
    save(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    save(OUT / 'plan.json', plan)
    for path in [Path(__file__), reader_path, Path(contract['path'])]:
        shutil.copyfile(path, OUT / path.name)
    old_pdf = manifest['files']['july-2024.pdf']
    shutil.copyfile(store.resolve(old_pdf['sha256']), OUT / 'july-2024.pdf')
    save(OUT / 'source-reuse.json', {'bundle': bundle, 'source_member': 'july-2024.pdf', **old_pdf,
        'destination': 'july-2024.pdf', 'actual_nas_bytes_copied': True})
    started = time.perf_counter()
    row = {'url': URL, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': True}
    try:
        process = subprocess.run(args, capture_output=True, text=True, timeout=45)
        row.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
        fields = process.stdout.strip().splitlines()
        if len(fields) == 4:
            row.update(http_status=int(fields[0]), reported_size=fields[1], final_url=fields[2], redirects=int(fields[3]))
        path = OUT / 'august-2024.pdf'
        if path.exists():
            row.update(file=path.name, sha256=ref(path)['sha256'], bytes=path.stat().st_size)
        assert process.returncode == 0 and row.get('http_status') == 200 and row.get('redirects') == 0
        assert path.stat().st_size <= 8388608 and path.read_bytes().startswith(b'%PDF')
        row['status'] = 'received'
    except Exception as exc:
        row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:700])
    row['seconds'] = time.perf_counter() - started
    save(OUT / 'capture-receipt.json', {'sources': [row], 'calls': 1, 'complete': True})
    print(json.dumps({k: row.get(k) for k in ['status', 'returncode', 'http_status', 'bytes', 'sha256', 'error_type']}), flush=True)


def inspect():
    reader.OUT = OUT
    reader.inspect()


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
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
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
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'original100': read(ROOT / 'reports/aer-shfe-version-source.json'),
        'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-shfe-transport-source.json'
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
