"""Freeze the H11 history/source boundary without running a research trial."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'artifacts/aer-history-v21'
RUN = '20260909_adaptive_etf_rotation_iter194_broad_preparation_v1'


def main():
    loaded = Path(central_module.__file__).resolve()
    assert loaded == ROOT / 'src/quant_research/adapters/central.py', 'wrong worktree runtime'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY / 'lane-before.json')
    assert ledger.status() == before and before['state']['lease'] is None
    handoff = ledger.handoff(compact=True)
    assert handoff['new_trials'] == 54 and not handoff['pending_trials']
    assert not (HISTORY / 'artifact_bundle.json').exists()
    queries = []
    for i, expected in enumerate(['', 'USDA', 'WASDE', '大豆库存', '供需', 'crop production']):
        saved = read_json(HISTORY / f'{i:02}-corrected-search.json')
        assert saved['query'] == expected and saved['result']['source'] == 'shared_mysql'
        assert 'continuous' in saved['result']
        legacy = saved['result']['legacy']; scan = legacy['external_scan']
        assert legacy['registered_runs'] == 1022
        assert len(legacy['searched_logical_names']) == 15
        assert scan['searched_documents'] == (233 if expected else 0)
        if expected:
            assert scan['verified_objects'] == 209 and len(scan['skipped_documents']) == 10
            assert not scan['eligible_scope_complete']
        matches = [x['run_id'] for x in legacy['matches']]
        if expected in ['USDA', '供需']: assert RUN in matches
        queries.append({'query':expected, 'runs':matches,
            'external_documents_searched':scan['searched_documents'],
            'external_evidence_gaps':len(scan['skipped_documents']),
            'results_truncated':legacy['results_truncated']})
    originals = [('decision_index.json','i194-preparation-decision-index.json'),
        ('artifact_paths/reviewed_campaign_manifest','i194-reviewed_campaign_manifest.json'),
        ('artifact_paths/admission_review','i194-admission_review.json'),
        ('preparation_review.md','i194-preparation_review.md.json')]
    for name, local in originals:
        original = read_json(HISTORY / local)
        assert store.legacy_document(RUN, name) == original
        if 'path' in original:
            assert file_hash(HISTORY / (original['sha256']+'.json')) == original['sha256']
            assert file_hash(store.resolve(original['sha256'])) == original['sha256']
    retained = Path('D:/git/backtesting/scripts/research/adaptive_etf_rotation/manifests/broad194_candidate_designs.json')
    shutil.copyfile(retained, HISTORY / 'retained-broad194_candidate_designs.json')
    write_json(HISTORY / 'validation.json', {
        'actual_runtime_module':str(loaded), 'runtime_sha256':file_hash(loaded),
        'corrected_cli_queries':queries, 'exact_central_documents_read_back':len(originals),
        'retained_formula_copy':{'path':str(retained),'sha256':file_hash(retained),
            'scope':'Current retained code copy; not certified as original NAS contract bytes.'},
        'initial_probe_errors':['Initial six subprocess queries used the main editable install; preserved and superseded for current-runtime retrieval.',
            'Read-only document listing initially requested nonexistent content_sha256/artifact_uri columns; corrected to actual sha256/object_uri schema.'],
        'candidate_targets_created':False,'candidate_accounts_replayed':0,
        'direct_market_data_requests':0,'source_qualification_granted':False,
        'web_documentation_lookup_performed':True,'raw_web_or_pdf_data_archived':False,
        'temporary_fixture_directories_created':False,
        'scope':'History and source-definition review only; no global absence or novelty claim.'})
    files = ['tools/aer_usda_history_review.py','reports/aer-usda-history-review.md',
        'docs/unified-storage-usage.md','docs/agent-handoff.md','docs/development-plan.md','AGENTS.md']
    for name in files:
        target = HISTORY / 'project' / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    assert ledger.status() == before
    bundle = store.freeze_tree(HISTORY)
    manifest = read_json(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        assert file_hash(HISTORY / name) == obj['sha256']
        assert store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
    summary = {'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_history_review',
        'finding':'I194-H11 remains unqualified: official report vintages do not provide the required prerelease survey median series.',
        'history_bundle':bundle,'bundle_members_verified':len(manifest['files']),
        'queries':queries,'original_trials':54,'new_trials':0,'candidate_replays':0,
        'direct_market_data_requests':0,'source_qualification_granted':False,
        'deployment_allowed':False,'prior_ledger_sha256':before['sha256'],
        'resume_condition':'For exact H11, obtain a complete matched set of original reports and prerelease survey medians with consistent commodity, geography, crop year, units, denominator and timestamps; complete original history and execution-clock admission before planning.'}
    revision = store.put('history_review','adaptive_etf_rotation/usda-v21',summary)
    ledger.decide({'mode':'broad_search',
        'reason':'USDA history belongs to I194-H11. Official report vintages do not repair missing prerelease survey medians; no A204 or qualified replacement. All A203 and prior outcomes remain.',
        'next_action':'Seek a distinct source-ready mechanism only after exact history review; reopen H11 only with verified original prerelease expectations, not previous-report changes or another survey statistic. Use explicit worktree runtime for all CLI retrieval.',
        'history_review':{'kind':'history_review','key':'adaptive_etf_rotation/usda-v21','revision':revision},
        'evidence_refs':[bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']:
        a.pop(key,None); b.pop(key,None)
    assert a == b, 'Administrative review changed research state'
    assert store.get('history_review','adaptive_etf_rotation/usda-v21') == (summary,revision)
    summary.update(history_review_revision=revision,ledger_sha256=after['sha256'],
        prior_trials_budgets_exposures_versions_confirmations_unchanged=True,
        handoff=ledger.handoff(compact=True))
    path = ROOT / 'reports/aer-usda-history-review.json'; write_json(path,summary)
    obj = store.stage_object(path); store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'history_bundle':bundle,'verified_members':len(manifest['files']),
        'history_review_revision':revision,'ledger_sha256':after['sha256'],
        'budget_remaining':summary['handoff']['budget_remaining']},ensure_ascii=False))


if __name__ == '__main__':
    main()
