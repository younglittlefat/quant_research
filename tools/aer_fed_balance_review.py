"""Archive and verify source75/76 evidence and unchanged scientific boundaries."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import argparse
import ast
import json
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_history_inspect import date_text

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-fed-balance-review-v1'
KEY = 'adaptive_etf_rotation/fed-balance-source-v29'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-fed-balance-source.md', 'docs/adaptive-etf-fed-history-source.md',
    'tools/aer_fed_balance_source.py', 'tools/aer_fed_balance_inspect.py',
    'tools/aer_fed_history_source.py', 'tools/aer_fed_history_inspect.py', 'tools/aer_fed_balance_review.py',
    'reports/aer-fed-balance-source.json', 'reports/aer-fed-history-source.json', 'reports/aer-fed-balance-review.md']


def project_check(destination, names):
    checks = []
    for name in names:
        path = ROOT / name; text = path.read_text(encoding='utf-8')
        assert '\ufffd' not in text and '\x00' not in text
        if path.suffix == '.py': ast.parse(text, filename=name)
        if path.suffix == '.json': json.loads(text)
        target = destination / name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path, target)
        checks.append({'path': name, 'sha256': file_hash(path), 'utf8_healthy': True})
    return checks


def main():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and before['sha256'] == read_json(ROOT/'reports/aer-fed-history-source.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['new_trials'] == 76 and handoff['next_round'] == 206
    assert handoff['plan_allocation'] == {'engineering': 61, 'research': 15}
    assert handoff['budget_remaining']['trials'] == handoff['budget_remaining']['attempts'] == 0
    assert handoff['budget_remaining']['data_calls'] == 14
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    for name in ['aer-fed-history-preflight-v1', 'aer-fed-clock-discovery-v1']:
        path = ROOT/'artifacts'/name; assert not (path/'artifact_bundle.json').exists(); store.freeze_tree(path)
    bundles = []
    for name in ['aer-history-v29', 'aer-fed-balance-preparation-v1', 'aer-fed-balance-source-v1',
            'aer-fed-history-preflight-v1', 'aer-fed-history-preparation-v1', 'aer-fed-history-resume-v1',
            'aer-fed-history-source-v1', 'aer-fed-clock-discovery-v1']:
        path = ROOT/'artifacts'/name; sha = file_hash(path/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(path/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            local = path/rel; actual = store.resolve(obj['sha256'])
            assert file_hash(local) == obj['sha256'] and actual.stat().st_size == obj['byte_size']
            assert actual.read_bytes() == local.read_bytes()
        bundles.append({'bundle': name, 'sha256': sha, 'members_verified': len(manifest['files'])})
        print(json.dumps({'verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    initial = read_json(ROOT/'artifacts/aer-history-v29/lane-before.json')['state']
    for key, value in initial['trials'].items(): assert before['state']['trials'][key] == value
    for key in ['rounds', 'confirmations']: assert before['state'][key] == initial[key]
    assert before['state']['exposures'][:len(initial['exposures'])] == initial['exposures']
    for key, delta in [('trials', 2), ('attempts', 2), ('data_calls', 294)]: assert before['state']['used'][key] - initial['used'][key] == delta
    assert before['state']['versions'][:-2] == initial['versions']
    old = ledger.mandate(initial); new = deepcopy(ledger.mandate(before['state']))
    assert new['budget']['trials'] - old['budget']['trials'] == 2
    assert new['budget']['attempts'] - old['budget']['attempts'] == 2
    assert new['budget']['data_calls'] - old['budget']['data_calls'] == 308
    for key in ['seconds', 'storage_bytes']: assert new['budget'][key] == old['budget'][key]
    for key in ['budget', 'plan_allocation', 'requirements_ref']: new[key] = old[key]
    assert new == old
    queries = []
    for i in range(16):
        saved = read_json(ROOT/f'artifacts/aer-history-v29/{i:02}-search.json'); r = saved['result']; scan = r['legacy']['external_scan']
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209 and len(scan['skipped_documents']) == 10
        queries.append({'query': saved['query'], 'results_truncated': r['legacy']['results_truncated'],
            'external_documents': 233, 'verified_objects': 209, 'external_gaps': 10})
    assert [q['query'] for q in queries if q['results_truncated']] == ['dividend']
    exact = []
    for path in sorted((ROOT/'artifacts/aer-history-v29').glob('2026*.json')):
        doc = read_json(path); assert store.legacy_document(doc['run_id'], doc['logical_name']) == doc
        exact.append({k: doc[k] for k in ['run_id', 'logical_name', 'sha256']})
    assert len(exact) == 2
    records = read_json(ROOT/'artifacts/aer-fed-history-source-v1/parsed-reports.json')['reports']
    assert len(records) == 289
    for record in records:
        h = record['headers']; assert len(h) == 6
        for j in [0, 3]:
            assert h[j][1] == 'Averages of daily figures' and h[j][2].startswith('Wednesday')
            asof = date_text(h[j][2][len('Wednesday'):]); assert asof.isoformat() == record['report_date']
            assert h[j+1][0].startswith('Week ended') and h[j+1][1] == 'Change from week ended'
            assert date_text(h[j+1][0][len('Week ended'):]) == asof
            assert (asof-date_text(h[j+2][0])).days == 7 and date_text(h[j+2][1]) < asof
    source = ROOT/'tools/aer_fed_history_source.py'; frozen = ROOT/'artifacts/aer-fed-history-source-v1/aer_fed_history_source.py'
    assert source.read_text(encoding='utf-8') == frozen.read_text(encoding='utf-8').replace('lease_seconds=7200', 'lease_seconds=3600')
    original_plan = before['state']['trials']['AER-FED-HISTORY-SOURCE-76']
    assert file_hash(frozen) == original_plan['diagnostic_code_ref']['sha256']
    assert read_json(ROOT/'artifacts/aer-fed-history-source-v1/operational-resume.json')['source_capture_body_ast_identical']
    checks = project_check(OUT/'project', PROJECT)
    evidence = {'bundles': bundles, 'queries': queries, 'exact_documents': exact,
        'old74_trials_exactly_preserved': True, 'old_exposure_prefix_rounds_confirmations_preserved': True,
        'scientific_rules_and_other_resource_ceilings_preserved': True,
        'field_header_semantics_checked_reports': 289, 'new_temporary_fixture_directories': False,
        'frozen_execution_source_preserved_current_lease_only_fix': True, 'project_files': checks}
    write_json(OUT/'validation.json', evidence); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    result = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review', 'review_bundle': bundle,
        'finding': 'Source75/76 retain289weekly H.4.1 reports with complete selected-field parsing; full historical knowability and first-vintage qualification remain unresolved. No A206 formula or candidate accounts.',
        'source_ready_for_development': False, 'complete_retained_table_parse': True, 'candidate_returns': None,
        'new_economic_trials': 0, 'next_economic_round': 206, 'source_bundles': bundles,
        'numeric_cells': 10404, 'accounting_checks': 2312, 'field_header_semantics_checked_reports': 289,
        'prior_ledger_sha256': before['sha256'], 'deployment_allowed': False,
        'next_source_route': 'https://www.federalreserve.gov/feeds/h41.xml',
        'source_review_keeps_prior_failures_and_scientific_gates': True}
    revision = store.seed('history_review', KEY, result)
    ledger.decide({'mode': 'broad_search',
        'reason': '75／76 号完整取得并解析289期H.4.1保留表；实际日度时点及首发资格仍未通过，没有A206。旧失败和所有科学门槛保留。',
        'next_action': '先在同账本有界登记官方RSS XML时间核对，再验证完整Base的保守可用时点；新策略设计必须等待真实数据可回测。不要重跑75／76或用固定周四、固定三天延迟替代原公布日期。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (result, revision)
    result.update(history_review_revision=revision, ledger_sha256=after['sha256'], handoff=ledger.handoff(compact=True),
        review_preserved_trials_budgets_versions_exposures_confirmations=True)
    path = ROOT/'reports/aer-fed-balance-review.json'; write_json(path, result)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == result
    print(json.dumps({'review_bundle': bundle, 'source_members_verified': sum(x['members_verified'] for x in bundles),
        'ledger_sha256': after['sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    destination = ROOT/'artifacts/aer-fed-final-checks-v1'; assert not destination.exists()
    names = PROJECT + ['reports/aer-fed-balance-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(names)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-fed-balance-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    destination.mkdir(); checks = project_check(destination/'project', names)
    write_json(destination/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(destination)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (destination/rel).read_bytes()
    print(json.dumps({'final_checks_bundle': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--final-checks', action='store_true'); args = parser.parse_args()
    (final_checks if args.final_checks else main)()
