"""Preserve v37 petroleum semantics and exact carrier history without a new trial."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import re
import shutil
import subprocess

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-history-v37'
KEY = 'adaptive_etf_rotation/petroleum-carrier-v37'
QUERIES = ['SPR', 'Strategic Petroleum Reserve', '石油储备', '储备释放', '战略储备',
           '159981', '能源化工', '原油', '石油', '162411', '160416']
PROJECT = ['tools/aer_petroleum_history_review.py', 'reports/aer-petroleum-history-review.md',
           'docs/agent-handoff.md', 'docs/development-plan.md', 'AGENTS.md']
EXACT = ['reopened-exact-documents.json', 'carrier-exact-review.json',
         'r07-evidence-review.json', 'oil-hits-review.json']


def prepare():
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT / 'lane-before.json')
    assert ledger.status() == before
    assert not (OUT / 'recovered-old-sources').exists()
    manifest = read_json(OUT / 'r07-evidence-01-metadata.json')['body']
    selected = [r for r in manifest['files'] if 'esunny' in r['relative'] or
                re.fullmatch(r'public_r07_v[1-6]/receipt\.json', r['relative'])]
    reused = []
    for entry in selected:
        original = Path(entry['path'])
        assert original.resolve().is_relative_to(Path('D:/bt_shared_data/agent_reviews/aer193-study-root/20260907').resolve())
        assert file_hash(original) == entry['sha256'] and original.stat().st_size == entry['bytes']
        try:
            source = store.resolve(entry['sha256'])
            previously_registered = True
        except EvidenceError as exc:
            assert 'object is not registered' in str(exc)
            source = original
            previously_registered = False
        target = OUT / 'recovered-old-sources' / entry['relative']
        assert target.resolve().is_relative_to((OUT / 'recovered-old-sources').resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert file_hash(target) == entry['sha256'] and target.read_bytes() == original.read_bytes()
        reused.append({**entry, 'recovered_path': target.relative_to(OUT).as_posix(),
                       'previously_registered_in_central_objects': previously_registered,
                       'original_local_and_historical_manifest_equal': True})
    write_json(OUT / 'recovered-old-sources.json', {'files': reused, 'count': len(reused),
        'bytes': sum(r['bytes'] for r in reused), 'new_network_requests': 0,
        'source': 'Exact local bytes checked against the freshly read central historical manifest; new copy becomes authoritative only after NAS freeze/readback.',
        'outer_legacy_document_raw_gaps_not_repaired': True})
    source99_path = ROOT / 'artifacts/aer-petroleum-current-input-v1/artifact_bundle.json'
    source99 = read_json(store.resolve(file_hash(source99_path)))
    for name in ['review.json', 'field-review.json', 'daily-validation.json', 'market-input-check.json',
                 'source96/raw/2021-01-01-table1_pdf.bin', 'source96/raw/2026-06-19-table1_pdf.bin']:
        obj = source99['files'][name]
        path = OUT / 'source99-boundary' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(store.resolve(obj['sha256']), path)
        assert file_hash(path) == obj['sha256']
    contract = deepcopy(ledger.mandate(before['state']))
    write_json(OUT / 'current-universe-contract.json', {
        'active_version': before['state']['active_version'], 'constraints': contract['constraints'],
        'base_evidence_scope': contract['base_evidence_scope'], 'candidate_formula_designed': False,
        'LOF_carriers_not_current_ETF_scope': ['160416.SZ', '162411.SZ']})
    assert ledger.status() == before
    print(json.dumps({'recovered_old_files': len(reused), 'recovered_old_bytes': sum(r['bytes'] for r in reused),
        'previously_registered': sum(r['previously_registered_in_central_objects'] for r in reused)}, ensure_ascii=False))


def review():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT / 'lane-before.json')
    assert ledger.status() == before and before['state']['lease'] is None
    handoff = ledger.handoff(compact=True)
    assert not handoff['pending_trials'] and handoff['next_round'] == 209
    assert before['state']['used']['trials'] == 99 and before['state']['used']['attempts'] == 98
    assert not (OUT / 'artifact_bundle.json').exists()
    queries = []
    for i, expected in enumerate(QUERIES):
        saved = read_json(OUT / f'{i:02}-search.json')
        result = saved['result']
        assert saved['query'] == expected and result['source'] == 'shared_mysql'
        assert result['continuous']['ledger_sha256'] == before['sha256']
        legacy = result['legacy']
        scan = legacy['external_scan']
        assert legacy['registered_runs'] == 1022
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209
        assert len(scan['skipped_documents']) == 10 and not scan['eligible_scope_complete']
        assert legacy['results_truncated'] == (i == 0)
        queries.append({'query': expected, 'results_truncated': legacy['results_truncated'],
            'legacy_runs': [r['run_id'] for r in legacy['matches']],
            'continuous_trial_ids': [r['trial_id'] for r in result['continuous']['matches']],
            'external_documents_searched': 233, 'external_missing_documents': 10})
    originals = []
    for name in EXACT:
        for row in read_json(OUT / name)['documents']:
            value = read_json(OUT / row['metadata_path'])
            assert store.legacy_document(value['run_id'], value['logical_name']) == value
            assert value['sha256'] == row['sha256']
            if row['raw_bytes_verified']:
                assert file_hash(OUT / row['raw_path']) == row['sha256']
            originals.append({k: row[k] for k in ['run_id', 'logical_name', 'sha256', 'raw_bytes_verified']})
    assert len(originals) == 23 and sum(r['raw_bytes_verified'] for r in originals) == 1
    footnotes = read_json(OUT / 'spr-footnote-boundary.json')
    assert footnotes['report_count'] == footnotes['same_non_us_storage_footnote_count'] == 289
    assert footnotes['all_spr_rows_present']
    assert not footnotes['certifies_government_discretionary_net_sales']
    field = read_json(OUT / 'source99-boundary/field-review.json')
    daily = read_json(OUT / 'source99-boundary/daily-validation.json')
    source_review = read_json(OUT / 'source99-boundary/review.json')
    assert field['all_current_fields_valid'] and daily['full_daily_and_market_validation_passed']
    assert daily['fields'] == 19 and daily['daily_rows'] == 1222
    assert source_review['source_ready_for_development'] and not source_review['candidate_designed']
    assert not source_review['economic_mechanism_and_carrier_mapping_certified']
    assert source_review['original_13_comparison_failures_preserved']
    assert field['retained_original_arithmetic_failures'] == 13
    assert not source_review['all_original_133_fields_qualified']
    assert read_json(OUT / 'visual-review.json')['both_original_pages_visually_checked']
    source_recovery = read_json(OUT / 'recovered-old-sources.json')
    assert source_recovery['count'] == 16 and source_recovery['new_network_requests'] == 0
    for row in source_recovery['files']:
        assert file_hash(OUT / row['recovered_path']) == row['sha256']
    observed = read_json(OUT / 'observed-carriers.json')
    mandate = ledger.mandate(before['state'])
    assert observed['market_codes'] == mandate['constraints']['assets']
    assert len(observed['market_codes']) == 43
    assert not {'160416.SZ', '162411.SZ'} & set(observed['market_codes'])
    r07 = read_json(OUT / 'r07-evidence-00-metadata.json')['body']
    assert r07['status'] == 'source_gate_not_passed'
    assert r07['esunny_official_index']['bars'] == 4014
    assert not r07['esunny_official_index']['constituent_contract_fields_present']
    write_json(OUT / 'validation.json', {
        'source99_current_fields_qualification_preserved': True,
        'source99_original_133_field_gate_and_failures_preserved': True,
        'reports_with_same_spr_ownership_footnote': 289, 'original_pdf_pages_visually_checked': 2,
        'queries': queries, 'exact_documents': originals, 'recovered_old_sources': source_recovery,
        'current_carrier_count': 43, 'universe_changed': False,
        'government_policy_signal_qualified': False, 'first_vintage_certified': False,
        'new_plans': 0, 'new_attempts': 0, 'direct_data_requests': 0,
        'web_documentation_discovery': read_json(OUT / 'web-documentation-discovery.json'),
        'new_economic_formula': False, 'candidate_accounts': 0,
        'scope': 'Exact evidence limits on treating reported SPR stocks as autonomous government supply or a direct oil exposure; not a global novelty proof or proof that the missing evidence cannot be obtained.'})
    for name in PROJECT:
        target = OUT / 'project' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    manifest = read_json(store.resolve(bundle['sha256']))
    for name, obj in manifest['files'].items():
        local = OUT / name
        actual = store.resolve(obj['sha256'])
        assert file_hash(local) == file_hash(actual) == obj['sha256']
        assert actual.stat().st_size == obj['byte_size'] and actual.read_bytes() == local.read_bytes()
    summary = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_history_review',
        'finding': 'All289 retained SPR footnotes include non-US storage. Source99 qualifies19 reported current fields only. Government-policy decomposition and carrier mapping are unqualified; I193-R07 exact index-state gap and all old failures remain.',
        'history_bundle': bundle, 'bundle_members_verified': len(manifest['files']),
        'queries': queries, 'exact_documents': originals,
        'original_trials': 99, 'original_attempts': 98, 'new_trials': 0,
        'direct_data_requests': 0, 'candidate_designed': False, 'candidate_returns': None,
        'source99_current_field_qualification_preserved': True,
        'government_policy_signal_qualified': False, 'economic_mapping_qualified': False,
        'first_vintage_certified': False, 'deployment_allowed': False,
        'recovered_old_source_files': source_recovery['count'],
        'outer_legacy_raw_gaps_retained': sum(not r['raw_bytes_verified'] for r in originals),
        'prior_ledger_sha256': before['sha256'],
        'resume_condition': 'A new petroleum economic definition needs its actual ownership/policy semantics and dated tradable ETF exposure. Index-state work must provide method versions, effective weights and independently checkable selected/roll contracts; aggregate index prices or sparse quarter-end reports do not fill R07. Next source capture must target a concrete missing input through a same-ledger bounded revision.'}
    revision = store.put('history_review', KEY, summary)
    ledger.decide({'mode': 'broad_search',
        'reason': 'v37 exact petroleum/carrier review keeps source99 current-field qualification but rejects equating SPR totals with autonomous US-government supply or159981with direct oil. R07 already recovered4014indexbars; missing historical state remains.',
        'next_action': summary['resume_condition'],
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
    path = ROOT / 'reports/aer-petroleum-history-review.json'
    write_json(path, summary)
    obj = store.stage_object(path)
    store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'history_bundle': bundle, 'verified_members': len(manifest['files']),
        'history_review_revision': revision, 'ledger_sha256': after['sha256'],
        'budget_remaining': summary['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    report = read_json(ROOT / 'reports/aer-petroleum-history-review.json')
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert ledger.status()['sha256'] == report['ledger_sha256']
    manifest = read_json(store.resolve(report['history_bundle']['sha256']))
    for name in PROJECT:
        obj = manifest['files']['project/' + name]
        assert file_hash(ROOT / name) == obj['sha256']
    checked = []
    for name in PROJECT + ['reports/aer-petroleum-history-review.json']:
        path = ROOT / name
        text = path.read_bytes().decode('utf-8')
        assert '\ufffd' not in text and not any(0xD800 <= ord(c) <= 0xDFFF for c in text)
        if path.suffix == '.py': ast.parse(text)
        if path.suffix == '.json': json.loads(text)
        checked.append({'path': name, 'sha256': file_hash(path)})
    diff = subprocess.run(['git', 'diff', '--check'], cwd=ROOT, capture_output=True, text=True)
    assert diff.returncode == 0, diff.stderr or diff.stdout
    out = ROOT / 'artifacts/aer-petroleum-history-final-check-v1'
    assert not out.exists()
    out.mkdir()
    write_json(out / 'validation.json', {'checked': checked, 'utf8_ast_json_and_diff_check': True,
        'ledger_sha256': report['ledger_sha256'], 'history_bundle': report['history_bundle'],
        'candidate_accounts_or_science_changes': False, 'temporary_fixture_directories_created': False})
    obj = store.freeze_tree(out)
    assert read_json(store.resolve(obj['sha256'])) == read_json(out / 'artifact_bundle.json')
    print(json.dumps({'files_checked': len(checked), 'final_check_bundle': obj}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'review', 'final-checks'])
    action = parser.parse_args().action
    {'prepare': prepare, 'review': review, 'final-checks': final_checks}[action]()
