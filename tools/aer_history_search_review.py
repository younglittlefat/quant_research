"""Archive the calendar discovery correction without creating a research trial."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'artifacts/aer-history-v18'


def main():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY / 'lane-before-search-fix.json')
    assert ledger.status() == before
    handoff = ledger.handoff(compact=True)
    assert handoff['new_trials'] == 51 and not handoff['pending_trials'] and before['state']['lease'] is None
    assert not (HISTORY / 'artifact_bundle.json').exists()
    original = read_json(HISTORY / '03-search.json')
    assert original['query'] == '月末' and not original['result']['legacy']['matches']
    accepted = read_json(HISTORY / 'cli-acceptance.json')
    assert accepted['before_sha256'] == accepted['after_sha256'] == before['sha256']
    query = read_json(HISTORY / 'cli-readback-0.json')['result']['legacy']
    assert query['matches'][0]['run_id'] == '20260909_iter194_broad_fifteen_v1'
    scan = query['external_scan']
    assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209
    assert len(scan['skipped_documents']) == 10 and not scan['eligible_scope_complete']
    for item in read_json(HISTORY / 'exact-document-refs.json'):
        if 'local_copy' in item:
            nas = store.resolve(item['sha256'])
            assert file_hash(Path(item['local_copy'])) == file_hash(nas) == item['sha256']
    for item in read_json(HISTORY / 'mysql-inline-source-refs.json'):
        live = store.legacy_document(item['run_id'], item['logical_name'])
        saved = read_json(HISTORY / ('mysql-source-'+item['run_id']+'-'+item['logical_name']))
        assert live == saved
    files = ['src/quant_research/adapters/central.py', 'tests/test_legacy_search.py',
        'tools/aer_history_search_review.py', 'docs/unified-storage-usage.md',
        'docs/agent-handoff.md', 'docs/development-plan.md', 'AGENTS.md',
        'reports/aer-history-search-review.md']
    for name in files:
        target = HISTORY / 'project' / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    write_json(HISTORY / 'validation.json', {
        'command': 'python -B -m pytest tests/test_legacy_search.py tests/test_central_storage.py::test_offline_memory_is_explicit_and_mysql_failure_is_not_fallback -q -p no:cacheprovider',
        'passed': 7, 'file_temporary_directories_created': False,
        'code_sha256': file_hash(ROOT / files[0]), 'test_sha256': file_hash(ROOT / files[1]),
        'initial_live_probe_failure': 'Direct resolve stopped on an unregistered legacy object; final search exposes per-document evidence gaps and still propagates database/network failures.',
        'candidate_replays': 0, 'new_research_plans': 0})
    bundle = store.freeze_tree(HISTORY)
    manifest = read_json(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        assert file_hash(HISTORY / name) == obj['sha256']
        assert store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
    summary = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_history_review',
        'finding': 'I87 calendar lifecycle and I194-R12 turn-of-month cashflow already exist; the absent lexical hit did not establish novelty.',
        'history_bundle': bundle, 'bundle_members_verified': len(manifest['files']),
        'external_scan': scan, 'original_trials': 51, 'new_trials': 0, 'candidate_replays': 0,
        'tests_passed': 7, 'cli_queries_verified': 2, 'deployment_allowed': False,
        'prior_ledger_sha256': before['sha256']}
    record = store.put('history_review', 'adaptive_etf_rotation/calendar-v18', summary)
    ledger.decide({'mode': 'broad_search',
        'reason': 'I87/I194-R12 calendar mechanisms reopened from exact contracts and NAS cards; absent old lexical hits were not novelty. A202 required-sleeve failure and all earlier failures remain; no qualified replacement.',
        'next_action': 'Use expanded storage search with explicit gaps, reopen exact histories, and verify real source plus required-instrument one-lot feasibility before a distinct A203 design. Do not rerun calendar variants or resize A202 after its result.',
        'history_review': {'kind': 'history_review', 'key': 'adaptive_etf_rotation/calendar-v18', 'revision': record},
        'evidence_refs': [bundle]})
    after = ledger.status()
    a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None); b.pop(key, None)
    assert a == b, 'Administrative review changed research state'
    assert store.get('history_review', 'adaptive_etf_rotation/calendar-v18') == (summary, record)
    summary.update(history_review_revision=record, ledger_sha256=after['sha256'],
        prior_trials_budgets_exposures_versions_confirmations_unchanged=True,
        handoff=ledger.handoff(compact=True))
    report = ROOT / 'reports/aer-history-search-review.json'; write_json(report, summary)
    obj = store.stage_object(report); store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'history_bundle': bundle, 'bundle_members_verified':len(manifest['files']),
        'history_review_revision':record,'ledger_sha256':after['sha256'],
        'budget_remaining':summary['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
