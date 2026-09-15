"""Verify source81/82 NAS evidence and preserve research state in handoff."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import argparse
import json
import re
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-source-review-v1'
KEY = 'adaptive_etf_rotation/crop-retained-source-v31'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-crop-source-inspection.md', 'docs/adaptive-etf-crop-history-source.md',
    'tools/aer_crop_source_inspection.py', 'tools/aer_crop_history_source.py',
    'tools/aer_crop_history_inspect.py', 'tools/aer_crop_source_review.py',
    'reports/aer-crop-source-inspection.json', 'reports/aer-crop-history-source.json',
    'reports/aer-crop-source-review.md']


def main():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert before['sha256'] == read_json(ROOT/'reports/aer-crop-history-source.json')['handoff']['ledger_sha256']
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials']
    assert not handoff['work_counts']['reflection_missing']
    assert handoff['new_trials'] == 82 and handoff['next_round'] == 207
    assert handoff['plan_allocation'] == {'engineering': 66, 'research': 16}
    assert handoff['budget_remaining']['trials'] == handoff['budget_remaining']['attempts'] == 0
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    bundles = []; manifests = {}
    for name in ['aer-history-v31', 'aer-crop-source-preparation-v1', 'aer-crop-source-inspection-v1',
            'aer-crop-history-preparation-v1', 'aer-crop-history-source-v1']:
        path = ROOT/'artifacts'/name; sha = file_hash(path/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(path/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            actual = store.resolve(obj['sha256']); local = path/rel
            assert actual.read_bytes() == local.read_bytes()
            assert file_hash(actual) == obj['sha256'] and actual.stat().st_size == obj['byte_size']
        manifests[name] = manifest
        bundles.append({'bundle': name, 'sha256': sha, 'members_verified': len(manifest['files'])})
        print(json.dumps({'verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    history = ROOT/'artifacts/aer-history-v31'
    initial = read_json(history/'lane-before.json')['state']; current = before['state']
    assert len(initial['trials']) == 80
    for key, value in initial['trials'].items(): assert current['trials'][key] == value
    for key in ['rounds', 'confirmations']: assert current[key] == initial[key]
    assert current['exposures'][:len(initial['exposures'])] == initial['exposures']
    for key in ['trials', 'attempts']: assert current['used'][key]-initial['used'][key] == 2
    assert current['versions'][:-2] == initial['versions']
    old = ledger.mandate(initial); new = deepcopy(ledger.mandate(current))
    for key in ['trials', 'attempts']: assert new['budget'][key]-old['budget'][key] == 2
    assert new['budget']['data_calls']-old['budget']['data_calls'] == 499
    for key in ['seconds', 'storage_bytes']: assert new['budget'][key] == old['budget'][key]
    for key in ['budget', 'plan_allocation', 'requirements_ref']: new[key] = old[key]
    assert new == old
    queries = []
    for i in range(22):
        item = read_json(history/f'{i:02}-search.json'); result = item['result']; scan = result['legacy']['external_scan']
        assert result['source'] == 'shared_mysql' and not result['legacy']['results_truncated']
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209 and len(scan['skipped_documents']) == 10
        queries.append({'query': item['query'], 'searched_documents': 233, 'verified_objects': 209,
            'external_gaps': 10, 'results_truncated': False})
    exact_review = read_json(history/'exact-review.json'); exact = []
    for number, item in enumerate(exact_review['legacy_objects']):
        doc = read_json(history/f'exact-{number:02}-metadata.json')
        assert store.legacy_document(doc['run_id'], doc['logical_name']) == doc
        assert doc['sha256'] == item['declared_source_sha256']
        assert file_hash(history/item['saved_file']) == item['saved_file_sha256']
        if item['saved_file'].endswith('-original.txt'):
            assert item['saved_file_sha256'] == doc['sha256']
            assert store.resolve(doc['sha256']).read_bytes() == (history/item['saved_file']).read_bytes()
        else:
            assert read_json(history/item['saved_file']) == doc['body']
        exact.append({k: item[k] for k in ['run_id', 'logical_name', 'declared_source_sha256', 'saved_file_sha256', 'original_status']})
    assert len(exact) == 14 and len(exact_review['selected_aliases']) == 17
    assert sum('Actual NAS original' in x['original_status'] for x in exact) == 1
    for item in exact_review['related_current']:
        assert file_hash(ROOT/item['path']) == item['sha256']
        assert store.resolve(item['sha256']).read_bytes() == (history/'related-current'/item['path']).read_bytes()
    source81 = ROOT/'artifacts/aer-crop-source-inspection-v1'
    source82 = ROOT/'artifacts/aer-crop-history-source-v1'
    review81 = read_json(source81/'review.json'); review82 = read_json(source82/'review.json')
    capture81 = read_json(source81/'capture-receipt.json'); capture82 = read_json(source82/'capture-receipt.json')
    assert current['used']['data_calls']-initial['used']['data_calls'] == capture81['calls']+capture82['calls']
    assert capture81['calls'] == 11 and capture82['complete'] and not capture82['queue']
    for review in [review81, review82]:
        assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    for name, trial, directory in [('aer_crop_source_inspection.py', 'AER-CROP-SOURCE-INSPECTION-81', source81),
            ('aer_crop_history_source.py', 'AER-CROP-HISTORY-SOURCE-82', source82)]:
        assert file_hash(ROOT/'tools'/name) == file_hash(directory/name) == current['trials'][trial]['diagnostic_code_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_crop_history_inspect.py') == file_hash(source82/'aer_crop_history_inspect.py')
    # Separate readback: locate each saved source token row directly in its NAS text.
    manifest82 = manifests['aer-crop-history-source-v1']; native_sources = {s['url']: s for s in capture82['sources']}
    parsed = read_json(source82/'parsed-reports.json')['reports']; cell_count = 0; condition_sum_rows = 0
    corrections = []
    for report in parsed:
        source = native_sources[report['url']]; obj = manifest82['files'][source['file']]
        text = store.resolve(obj['sha256']).read_bytes().decode(source['encoding'])
        date_text = re.search(r'^Released (\w+ \d+, \d{4}),', text, re.M)[1]
        declared = datetime.strptime(date_text, '%B %d, %Y').date().isoformat()
        assert declared == report['declared_release_date']
        for table in report['soybean_tables']:
            section = table['original_section']; assert section in text
            for row in table['rows']:
                pattern = r'^'+re.escape(row['label'])+r'\s*\.+\s*:\s*(.*?)\s*$'
                found = re.findall(pattern, section, re.M); assert len(found) == 1
                tokens = found[0].split(); assert tokens == row['tokens']
                expected = [None if v == '(NA)' else 0 if v == '-' else int(v) for v in tokens]
                assert expected == row['values']; cell_count += len(tokens)
                if table['condition'] and None not in expected:
                    assert sum(expected) == 100; condition_sum_rows += 1
        corrections += [{'release': declared, 'text': value} for value in report['revision_mentions'] if re.search('corrected|correction|revised', value, re.I)]
    summary82 = read_json(source82/'catalog-inspection.json')['summary']
    assert cell_count == summary82['all_soybean_cells_read']
    assert len(parsed) == summary82['reports_parsed']
    failures81 = read_json(source81/'inspection-failures.json')
    assert review81['observed']['inspection_failures_preserved'] == failures81
    assert len(failures81['failures']) == 2 and not failures81['raw_sources_modified']
    assert not (source82/'daily-known-input.parquet').exists()
    checks = project_check(OUT/'project', PROJECT)
    validation = {'bundles': bundles, 'queries': queries, 'exact_legacy_documents': exact,
        'old80_trials_exactly_preserved': True, 'old_exposure_prefix_rounds_confirmations_and_scientific_rules_preserved': True,
        'budget_delta': {'engineering_plans': 2, 'attempts': 2, 'requests_ceiling': 499},
        'actual_new_requests': capture81['calls']+capture82['calls'], 'source82_token_cells_rechecked': cell_count,
        'source82_condition_rows_summing_100': condition_sum_rows, 'source82_raw_correction_mentions': corrections,
        'source81_failures_preserved': failures81, 'project_files': checks, 'new_temporary_fixture_directories': False}
    write_json(OUT/'validation.json', validation); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    result = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review',
        'review_bundle': bundle, 'source_bundles': bundles, 'history_queries': queries, 'exact_legacy_documents': exact,
        'source81': review81['observed'], 'source82': summary82,
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'new_economic_trials': 0, 'next_economic_round': 207, 'deployment_allowed': False,
        'prior_ledger_sha256': before['sha256'], 'source_review_preserves_prior_failures_and_scientific_gates': True}
    revision = store.seed('history_review', KEY, result)
    ledger.decide({'mode': 'broad_search',
        'reason': '81／82号已核对作物周报目录、保留原件、缺失值和版本边界；完整日度可知输入及首发尚未认证，无A207。旧来源失败与A206功效失败保留。',
        'next_action': '先查本轮明确的解析／目录／版本差异及日期时钟边界，再在同账本登记有界完整输入验证；8000积分内真实市场数据也须核对后才能设计独立机制。不得用零替换NA、把12UTC元数据当真实发布、重跑81／82或改写旧失败。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (result, revision)
    result.update(history_review_revision=revision, ledger_sha256=after['sha256'], handoff=ledger.handoff(compact=True),
        review_preserved_trials_budgets_versions_exposures_confirmations=True)
    path = ROOT/'reports/aer-crop-source-review.json'; write_json(path, result)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == result
    print(json.dumps({'review_bundle': bundle, 'source_members_verified': sum(x['members_verified'] for x in bundles),
        'source82_token_cells_rechecked': cell_count, 'ledger_sha256': after['sha256'],
        'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    destination = ROOT/'artifacts/aer-crop-source-final-checks-v1'; assert not destination.exists()
    names = PROJECT+['reports/aer-crop-source-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(names)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-crop-source-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    destination.mkdir(); checks = project_check(destination/'project', names)
    write_json(destination/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(destination)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (destination/rel).read_bytes()
    print(json.dumps({'final_checks_bundle': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--final-checks', action='store_true'); args = parser.parse_args()
    (final_checks if args.final_checks else main)()
