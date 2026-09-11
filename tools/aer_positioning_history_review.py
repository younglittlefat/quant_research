"""Archive v28 exact history and CFTC timing boundaries, without a new trial."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'artifacts/aer-history-v28'
KEY = 'adaptive_etf_rotation/positioning-v28'


def main():
    loaded = Path(central_module.__file__).resolve()
    assert loaded == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY / 'lane-before.json')
    assert ledger.status() == before and before['state']['lease'] is None
    assert before['state']['used']['trials'] == 74
    handoff = ledger.handoff(compact=True)
    assert not handoff['pending_trials'] and handoff['next_round'] == 206
    assert not (HISTORY / 'artifact_bundle.json').exists()
    queries = []
    for i, expected in enumerate(['融资', '质押', '回购', 'repurchase', '新订单',
                                  '库存', 'pmi010', 'CFTC', 'COT', '套保']):
        saved = read_json(HISTORY / f'{i:02}-search.json')
        result = saved['result']
        assert saved['query'] == expected and result['source'] == 'shared_mysql'
        assert result['continuous']['ledger_sha256'] == before['sha256']
        legacy = result['legacy']
        scan = legacy['external_scan']
        assert legacy['registered_runs'] == 1022 and not legacy['results_truncated']
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209
        assert len(scan['skipped_documents']) == 10 and not scan['eligible_scope_complete']
        queries.append({'query': expected, 'runs': [r['run_id'] for r in legacy['matches']],
            'current_item_ids': [r['item_id'] for r in result['current']],
            'continuous_trial_ids': [r.get('trial_id') for r in result['continuous']['matches']],
            'external_documents_searched': 233, 'external_gaps': 10, 'results_truncated': False})
    originals = []
    paths = sorted(HISTORY.glob('2026*.json'))
    assert len(paths) == 6
    for path in paths:
        value = read_json(path)
        assert store.legacy_document(value['run_id'], value['logical_name']) == value
        originals.append({k: value[k] for k in ['run_id', 'logical_name', 'sha256', 'source']})
    old_bundle_path = ROOT / 'artifacts/aer-supplier-delivery-review-v1/artifact_bundle.json'
    old_manifest = read_json(store.resolve(file_hash(old_bundle_path)))
    old_report = old_manifest['files']['projection/reports/aer-supplier-delivery-review.md']
    assert file_hash(HISTORY / 'prior-a200-review.md') == old_report['sha256']
    assert (HISTORY / 'prior-a200-review.md').read_bytes() == store.resolve(old_report['sha256']).read_bytes()
    write_json(HISTORY / 'validation.json', {
        'actual_runtime_module': str(loaded), 'runtime_sha256': file_hash(loaded),
        'queries': queries, 'exact_documents': originals, 'prior_a200_nas_report': old_report,
        'connection_failure_preserved': read_json(HISTORY / 'cftc-query-failure.json'),
        'connection_recovered': read_json(HISTORY / 'cftc-query-recovery-complete.json'),
        'local_summary_error': 'An ad hoc *-search.json glob also selected cftc-fields-and-search.json; ten authoritative search files were already printed, and no mutation occurred. Validation uses exact numbered paths.',
        'candidate_designed': False, 'new_plans': 0, 'candidate_accounts': 0,
        'direct_market_data_requests': 0, 'web_documentation_lookup_performed': True,
        'raw_http_or_zip_data_archived': False, 'source_qualification_granted': False,
        'temporary_fixture_directories_created': False,
        'scope': 'Bounded history and documentation review, not global novelty or proof that CFTC history is unobtainable.'})
    project_files = ['tools/aer_positioning_history_review.py', 'reports/aer-positioning-history-review.md',
                     'docs/agent-handoff.md', 'docs/development-plan.md', 'AGENTS.md']
    for name in project_files:
        target = HISTORY / 'project' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    assert ledger.status() == before
    bundle = store.freeze_tree(HISTORY)
    manifest = read_json(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        local = HISTORY / name
        actual = store.resolve(obj['sha256'])
        assert file_hash(local) == file_hash(actual) == obj['sha256']
        assert actual.stat().st_size == obj['byte_size']
        assert actual.read_bytes() == local.read_bytes()
    summary = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_history_review',
        'finding': 'CFTC source belongs to I122-C04; full actual publication times and historical version evidence are not ready. Repurchase, pledge and PMI rediscovery does not create a new mechanism.',
        'history_bundle': bundle, 'bundle_members_verified': len(manifest['files']),
        'queries': queries, 'exact_documents': originals, 'original_trials': 74, 'new_trials': 0,
        'candidate_designed': False, 'candidate_replays': 0, 'candidate_returns': None,
        'direct_market_data_requests': 0, 'source_qualification_granted': False,
        'deployment_allowed': False, 'prior_ledger_sha256': before['sha256'],
        'resume_condition': 'Before any CFTC economic formula, identify concrete evidence covering required report vintages and actual public availability across the full Base, reconcile special releases and corrections, then register bounded source capture and validate real fields. Exact I122-C04 also retains dollar/real-rate requirements.'}
    revision = store.put('history_review', KEY, summary)
    ledger.decide({'mode': 'broad_search',
        'reason': 'v28 exact history rejects repurchase/pledge/PMI rediscovery. I122-C04 CFTC source remains unqualified: official schedules and position dates do not establish complete historical availability; FAQ and special-correction scope both retained. A205 and all earlier failures remain.',
        'next_action': 'Continue exact history and complete 8000-point data readiness before a distinct economic design. Reopen CFTC only with concrete publication/version evidence; do not assume report-date plus a fixed lag or treat annual files as immutable first vintages. Any new trial requires a bounded revision in this same ledger.',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision},
        'evidence_refs': [bundle]})
    after = ledger.status()
    a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None)
        b.pop(key, None)
    assert a == b, 'Administrative review changed research state'
    assert store.get('history_review', KEY) == (summary, revision)
    summary.update(history_review_revision=revision, ledger_sha256=after['sha256'],
        prior_trials_budgets_exposures_versions_confirmations_unchanged=True,
        handoff=ledger.handoff(compact=True))
    path = ROOT / 'reports/aer-positioning-history-review.json'
    write_json(path, summary)
    obj = store.stage_object(path)
    store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'history_bundle': bundle, 'verified_members': len(manifest['files']),
        'history_review_revision': revision, 'ledger_sha256': after['sha256'],
        'budget_remaining': summary['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
