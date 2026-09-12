"""Capture the exact current SHFE attachments while preserving prior results."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import time
from aer_commodity_native_source import read, save, ref, digest, CURL, RESPONSE_CAP

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-shfe-supplement-source-v1'
PREP = ROOT / 'artifacts/aer-shfe-supplement-preparation-v1'
HISTORY = ROOT / 'artifacts/aer-shfe-supplement-history-v1'
TRIAL = 'AER-SHFE-SUPPLEMENT-SOURCE-103'
DIRECTION = 'shfe-existing-attachment-content-supplement'
CAP = 16777216
SOURCES = [
    ('nickel-2019-notice.pdf', 'https://www.shfe.com.cn/services/indexopt/notification/201907/P020240320683676587945.pdf'),
    ('shfe-2026-method.doc', 'https://www.shfe.com.cn/services/indexopt/indexcompile/202107/P020260805352669039858.doc'),
]


def capture():
    import aer_commodity_native_source as helper
    import quant_research.adapters.central as central_module
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    assert Path(helper.__file__).resolve() == ROOT / 'tools/aer_commodity_native_source.py'
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == 'cdcdb8e6c7d5bd82bc7dde0b7b5836b449d82cf4a0cdd183124aa315f6d0836d'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    for key, count in [('trials', 102), ('attempts', 101), ('data_calls', 3569)]:
        assert state['used'][key] == old['budget'][key] == count
    assert old['plan_allocation'] == {'engineering': 84, 'research': 18}
    assert old['budget']['storage_bytes'] - state['used']['storage_bytes'] >= CAP
    assert old['budget']['seconds'] - state['used']['seconds'] >= 1800
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    original102 = read(ROOT / 'reports/aer-commodity-native-source.json')
    original102_manifest = read(store.resolve(original102['evidence_ref']['sha256']))
    assert ref(helper.__file__)['sha256'] == original102_manifest['files']['aer_commodity_native_source.py']['sha256']
    assert original102['result']['status'] == 'infrastructure_failure'
    discovery = read(HISTORY / 'source-discovery.json')
    assert discovery['original37_html_already_contains_2026_doc_link'] and discovery['no_new_html_request_required']
    assert {row['url'] for row in discovery['sources']} == {url for _, url in SOURCES}
    original_page = store.resolve(discovery['prior37_html']['member']['sha256']).read_bytes()
    assert original_page == (HISTORY / 'original37-current-method-page.html').read_bytes()
    contract = ref(ROOT / 'docs/adaptive-etf-shfe-supplement-source.md')
    frozen_paths = [Path(__file__), Path(helper.__file__), ROOT / 'tools/read_shfe_source_word.ps1', Path(contract['path'])]
    runtime = subprocess.run([str(CURL), '--version'], capture_output=True, text=True, timeout=10)
    assert runtime.returncode == 0 and 'Schannel' in runtime.stdout and '8.21.0' in runtime.stdout
    PREP.mkdir()
    protection = {key: digest(state[key]) for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']}
    save(PREP / 'lane-before-protection.json', {'ledger_sha256': before['sha256'], 'mandate': old,
        'protected_fields_sha256': protection, 'old_versions_sha256': digest(state['versions']),
        'exposure_count': len(state['exposures']), 'used': state['used']})
    save(PREP / 'curl-runtime.json', {'executable': ref(CURL), 'version': runtime.stdout})
    for path in frozen_paths: shutil.copyfile(path, PREP / path.name)
    history_bundle = store.freeze_tree(HISTORY)
    mandate = deepcopy(old)
    for key, delta in [('trials', 1), ('attempts', 1), ('data_calls', 2)]: mandate['budget'][key] += delta
    mandate['plan_allocation'] = {'engineering': 85, 'research': 18}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    assert all(mandate['budget'][key] == old['budget'][key] for key in ['seconds', 'storage_bytes'])
    assert ledger.status() == before
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Capture one official nickel notice mirror and the already-known but unread source37 Word attachment; add one engineering plan, one attempt and two requests only.'})
    after = ledger.status()
    for key in protection: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    save(PREP / 'revision-preservation.json', {'revision_sha256': revision['sha256'],
        'before_ledger_sha256': before['sha256'], 'after_ledger_sha256': after['sha256'],
        'protected_fields_same_sha256': protection, 'old_versions_preserved': True,
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 2}, 'time_storage_science_unchanged': True})
    prep_bundle = store.freeze_tree(PREP)
    refs = [history_bundle, prep_bundle, contract, original102['evidence_ref']]
    memory = 'Preserve original37 recognition of the 2026 Word link and its unacquired content, all102 transport failures, source99 conditional input and 100/101 results. Retrospective source values are not earliest-publication evidence; keep every original R07 input requirement.'
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '官方替代公告和既知Word附件内容核验',
        'difference': 'New official nickel PDF path and first capture of an already recorded Word attachment; no repeated HTML or old failed source URL.',
        'scope': {'assets': ['159980.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Source bytes, full content or historical applicability cannot be verified.',
        'priority_reason': 'A current primary attachment may contain explicitly labelled historical weights; the nickel notice can resolve the old contract-list reference.',
        'memory_query': 'P020260805352669039858', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Use the exact official mirror and read the original37 attachment body for the first time; retain its previously documented date boundary.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Inspect the two fixed official attachment bodies.',
        'next_action': 'Capture each once and perform full source reading, immutable Word conversion and all-page visual checks.'})
    arguments = [[str(CURL), '--silent', '--show-error', '--proto', '=https', '--http1.1', '--retry', '0',
        '--connect-timeout', '15', '--max-time', '30', '--max-redirs', '0', '--max-filesize', str(RESPONSE_CAP),
        '--user-agent', 'Mozilla/5.0', '--header', 'Accept: application/pdf,application/msword,*/*',
        '--dump-header', str(OUT / (name + '.headers.txt')), '--output', str(OUT / name),
        '--write-out', '%{http_code}\n%{size_download}\n%{url_effective}\n%{num_redirects}', url] for name, url in SOURCES]
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The mirror may recover the nickel notice; the current Word attachment may add explicit historical rows while leaving historical application unproven.',
        'falsifier': 'Transport, document identity, complete reading or actual historical applicability remains unresolved.',
        'resources': {'seconds': 1800., 'data_calls': 2, 'storage_bytes': CAP},
        'diagnostic_question': 'What do these two exact primary attachments state, and which original input gaps remain?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'sources': SOURCES, 'requests': 2, 'client_arguments': arguments,
            'retries': 0, 'redirects': 0, 'response_byte_cap_each': RESPONSE_CAP,
            'word_reader_ref': ref(ROOT / 'tools/read_shfe_source_word.ps1'), 'helper_ref': ref(helper.__file__),
            'normal_certificate_verification': True, 'candidate_designed': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-shfe-supplement', lease_seconds=1800)['token']
    OUT.mkdir(); save(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()}); save(OUT / 'plan.json', plan)
    for path in frozen_paths: shutil.copyfile(path, OUT / path.name)
    rows = []
    for (name, url), args in zip(SOURCES, arguments):
        started = time.perf_counter(); row = {'url': url, 'file': name, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': True}
        try:
            process = subprocess.run(args, capture_output=True, text=True, timeout=45)
            row.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
            fields = process.stdout.strip().splitlines()
            if len(fields) == 4: row.update(http_status=int(fields[0]), reported_size=fields[1], final_url=fields[2], redirects=int(fields[3]))
            path = OUT / name
            if path.exists(): row.update(sha256=ref(path)['sha256'], bytes=path.stat().st_size)
            assert process.returncode == 0 and row.get('http_status') == 200 and row.get('redirects') == 0
            raw = path.read_bytes(); assert 0 < len(raw) <= RESPONSE_CAP
            if name.endswith('.pdf'): assert raw.startswith(b'%PDF')
            else: assert raw.startswith((bytes.fromhex('d0cf11e0a1b11ae1'), b'PK', b'{\\rtf', b'<?xml'))
            row.update(status='received', prefix_hex=raw[:12].hex())
        except Exception as exc: row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:700])
        row['seconds'] = time.perf_counter() - started; rows.append(row)
        save(OUT / 'capture-receipt.json', {'sources': rows, 'calls': len(rows), 'complete': len(rows) == 2})
        print(json.dumps(row, ensure_ascii=False), flush=True)


def finish():
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read(OUT / 'review.json'); execution = read(OUT / 'execution.json'); receipt = read(OUT / 'capture-receipt.json')
    assert receipt['complete'] and receipt['calls'] == 2
    assert review['status'] in ['infrastructure_failure', 'blocked_qualification']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT); manifest = read(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (OUT / name).read_bytes()
    size = sum(p.stat().st_size for directory in [OUT, PREP, HISTORY] for p in directory.rglob('*') if p.is_file()); assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc) - datetime.fromisoformat(execution['started_at'])).total_seconds(), 'data_calls': 2, 'storage_bytes': size},
        reflection={key: review[key] for key in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-shfe-supplement-source.json'; save(path, report)
    obj = store.stage_object(path); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes() == path.read_bytes()
    print(json.dumps({'evidence_ref': bundle, 'verified_members': len(manifest['files']), 'bytes': size, 'handoff': report['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish'])
    {'capture': capture, 'finish': finish}[parser.parse_args().action]()
