"""Archive source77/78 findings without changing source78's failed qualification."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-fed-clock-input-review-v1'
KEY = 'adaptive_etf_rotation/fed-clock-input-source-v1'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-fed-clock-source.md', 'docs/adaptive-etf-fed-input-validation.md',
    'tools/aer_fed_clock_source.py', 'tools/aer_fed_input_validation.py', 'tools/aer_fed_clock_input_review.py',
    'reports/aer-fed-clock-source.json', 'reports/aer-fed-input-validation.json', 'reports/aer-fed-clock-input-review.md']


def main():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-input-validation.json')['handoff']['ledger_sha256']
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials']
    assert not handoff['work_counts']['reflection_missing']
    assert handoff['new_trials'] == 78 and handoff['next_round'] == 206
    assert handoff['plan_allocation'] == {'engineering': 63, 'research': 15}
    assert handoff['budget_remaining']['trials'] == handoff['budget_remaining']['attempts'] == 0
    assert handoff['budget_remaining']['data_calls'] == 12
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    bundles = []
    for name in ['aer-fed-clock-start-v1', 'aer-fed-clock-preparation-v1', 'aer-fed-clock-source-v1',
            'aer-fed-input-preparation-v1', 'aer-fed-input-validation-v1']:
        path = ROOT/'artifacts'/name; sha = file_hash(path/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(path/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            local = path/rel; actual = store.resolve(obj['sha256'])
            assert file_hash(local) == obj['sha256'] and actual.stat().st_size == obj['byte_size']
            assert actual.read_bytes() == local.read_bytes()
        bundles.append({'bundle': name, 'sha256': sha, 'members_verified': len(manifest['files'])})
        print(json.dumps({'verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    initial = read_json(ROOT/'artifacts/aer-fed-clock-start-v1/lane-before.json')['state']
    current = before['state']
    assert len(initial['trials']) == 76
    for key, value in initial['trials'].items(): assert current['trials'][key] == value
    for key in ['rounds', 'confirmations']: assert current[key] == initial[key]
    assert current['exposures'][:len(initial['exposures'])] == initial['exposures']
    for key in ['trials', 'attempts', 'data_calls']: assert current['used'][key]-initial['used'][key] == 2
    assert current['versions'][:-2] == initial['versions']
    old = ledger.mandate(initial); new = deepcopy(ledger.mandate(current))
    for key in ['trials', 'attempts']: assert new['budget'][key]-old['budget'][key] == 2
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert new['budget'][key] == old['budget'][key]
    for key in ['budget', 'plan_allocation', 'requirements_ref']: new[key] = old[key]
    assert new == old
    clock = ROOT/'artifacts/aer-fed-clock-source-v1'
    source = ROOT/'artifacts/aer-fed-input-validation-v1'
    rss = read_json(clock/'xml-inspection.json'); items = rss['items']; assert len(items) == 120
    assert all(x['dc_date'] == x['occurrence_date'] for x in items)
    by_id = {x['id']: x for x in items}
    assert by_id['3710']['dc_date'] == '2025-04-17T16:35:00-04:00'
    assert 'now available' in by_id['3710']['title'] and 'delayed' in by_id['3628']['title']
    alignment = read_json(clock/'notice-alignment.json')['aligned_notices']
    assert len(alignment) == 120
    assert all(x['title_equal'] and x['body_characters_equal_ignoring_whitespace'] and x['html_date_matches_xml_utc_date'] for x in alignment)
    original = read_json(source/'review.json'); comparisons = read_json(source/'adjacent-release-comparisons.json')
    conflicts = original['observed']['contradictions']; diagnostic = read_json(source/'conflict-source-review.json')
    assert len(comparisons) == 2592 and len(conflicts) == 81
    assert [x for x in comparisons if not x['within_rounding']] == conflicts
    assert diagnostic['summary']['original_review_sha256'] == file_hash(source/'review.json')
    assert diagnostic['summary']['raw_reports_reparsed'] == 44 and len(diagnostic['comparisons']) == 81
    assert all(abs(x['difference_from_treasury_currency_residual']) <= 2 for x in diagnostic['comparisons'])
    assert not original['source_ready_for_development'] and not original['candidate_designed'] and original['candidate_returns'] is None
    assert not (source/'daily-known-input.parquet').exists() and not (source/'release-based-input.parquet').exists()
    for name, trial, directory in [('aer_fed_clock_source.py', 'AER-FED-CLOCK-SOURCE-77', clock),
            ('aer_fed_input_validation.py', 'AER-FED-INPUT-VALIDATION-78', source)]:
        assert file_hash(ROOT/'tools'/name) == file_hash(directory/name) == current['trials'][trial]['diagnostic_code_ref']['sha256']
    checks = project_check(OUT/'project', PROJECT)
    validation = {'bundles': bundles, 'project_files': checks, 'old76_trials_exactly_preserved': True,
        'old_exposure_prefix_rounds_confirmations_and_scientific_rules_preserved': True,
        'budget_delta': {'engineering_plans': 2, 'attempts': 2}, 'actual_new_network_requests': 2,
        'original_source78_failure_and_all_fields_preserved': True, 'conflict_summary': diagnostic['summary'],
        'new_temporary_fixture_directories': False}
    write_json(OUT/'validation.json', validation); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    result = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review', 'review_bundle': bundle,
        'finding': 'RSS provides actual April17restoration; January2remains unknown. Source78failed2592adjacent checks with81conflicts. Raw estimates explain the gaps but do not grant historical readiness or amend the failed trial.',
        'source_ready_for_development': False, 'daily_input_built': False, 'candidate_designed': False, 'candidate_returns': None,
        'new_economic_trials': 0, 'next_economic_round': 206, 'source_bundles': bundles,
        'clock_summary': read_json(clock/'review.json')['observed'], 'conflict_summary': diagnostic['summary'],
        'prior_ledger_sha256': before['sha256'], 'deployment_allowed': False,
        'source_review_keeps_prior_failures_and_scientific_gates': True}
    revision = store.seed('history_review', KEY, result)
    ledger.decide({'mode': 'broad_search',
        'reason': '77号证实部分恢复时刻；78号原跨期门槛失败。81处差异与原表估计量版本吻合，来源仍未准入，无A206。保留原结果、扣账和科学条件。',
        'next_action': '新来源计划可据44份原表证据显式保留每期版本及跨期修订差，再验证全部字段与真实Base1222日。不得改写78号、倒填旧值、删除冲突字段或直接授予资格；新计划须同账本有界登记。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (result, revision)
    result.update(history_review_revision=revision, ledger_sha256=after['sha256'], handoff=ledger.handoff(compact=True),
        review_preserved_trials_budgets_versions_exposures_confirmations=True)
    path = ROOT/'reports/aer-fed-clock-input-review.json'; write_json(path, result)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == result
    print(json.dumps({'review_bundle': bundle, 'source_members_verified': sum(x['members_verified'] for x in bundles),
        'ledger_sha256': after['sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    destination = ROOT/'artifacts/aer-fed-clock-input-final-checks-v1'; assert not destination.exists()
    names = PROJECT+['reports/aer-fed-clock-input-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(names)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-fed-clock-input-review.json')['ledger_sha256']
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
