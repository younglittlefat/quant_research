"""Offline engineering fixtures for one evidence-bound signature projection.

No engine, financial replay, CentralStore or authoritative state is involved.
"""
from copy import deepcopy

import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import period_coverage as coverage
from quant_research.continuity.session import reference
from quant_research.core.experiment import EvidenceError, canonical_hash


WINDOW = {'start': '2024-01-02', 'end': '2024-12-31'}
DAYS = ['2024-01-02', '2024-12-31']


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    code_refs = {}
    for name in coverage._TREND_GAP_CODE_SHAS:
        path = tmp_path/(name+'.py')
        path.write_text('# Never imported engineering fixture: '+name+'\n', encoding='utf-8')
        code_refs[name] = reference(path)
    pins = {k: v['sha256'] for k, v in code_refs.items()}
    monkeypatch.setattr(coverage, '_TREND_GAP_CODE_SHAS', pins)
    source = {
        'status': 'passed_source_only', 'task': 'C315',
        'manual_formula_vendor_review': True,
        'scope': {'item': 'TREND61-GAP-RISK', 'cohort': 'cash_start_2024', 'window': WINDOW},
        'execution_quote_ref': {'sha256': 'execution-fixture'},
        'prediction_quote_ref': {'sha256': 'prediction-fixture'},
    }
    accounts = {}
    pairs = {}
    for name in ('candidate', 'control', 'reverse', 'original_parent7',
                 'original_parent_corr', 'original_reverse', 'base:candidate'):
        for suffix, cost, delay in (('', 1., 1), ('_cost', 2., 1), ('_delay', 1., 2)):
            role = name+suffix
            ni = {'engine': 'Gap2024', 'initial_cash': 100000., 'cost': cost,
                  'delay': delay, 'withdrawal': False, 'account_window': deepcopy(WINDOW),
                  'sources': {**pins, 'quotes': 'execution-fixture',
                              'prediction_quotes': 'prediction-fixture'},
                  'targets': 'saved-target-'+role, 'formation_receipt': 'saved-receipt-'+role}
            accounts[role] = {'account_id': canonical_hash(ni), 'identity': ni}
            if name != 'candidate':
                pairs[role] = ['candidate'+suffix, role]
    spec = {
        'comparison_id': coverage._TREND_GAP_COMPARISON,
        'candidate_id': coverage._TREND_GAP_CID, 'accounts': accounts,
        'pairs': pairs, 'initial_cash': 100000., 'window': deepcopy(WINDOW),
        'sessions': list(DAYS),
    }
    documents = {'comparison': spec, 'source_adoption': source}
    for name, value in documents.items():
        write_json(tmp_path/(name+'.json'), value)
    summary = {
        'comparison_id': spec['comparison_id'], 'native_replay_roles': 9,
        'technical_association_roles': 12, 'pairs': 18, 'table_slots': 168,
        'complete': True, 'errors': [],
        'spec_ref': reference(tmp_path/'comparison.json'),
    }
    write_json(tmp_path/'campaign_summary.json', summary)
    write_json(tmp_path/'campaign_archive.json',
               {'status': 'passed', 'summary_ref': reference(tmp_path/'campaign_summary.json')})
    write_json(tmp_path/'economic_review.json',
               {'comparison_id': spec['comparison_id'], 'candidate_id': spec['candidate_id'],
                'comparison_sha256': canonical_hash(spec), 'complete': True})
    evidence = {name: reference(tmp_path/(name+'.json'))
                for name in coverage._TREND_GAP_EVIDENCE_SHAS}
    monkeypatch.setattr(coverage, '_TREND_GAP_EVIDENCE_SHAS',
                        {k: v['sha256'] for k, v in evidence.items()})
    write_json(tmp_path/'plan.json', {'engineering_fixture': True})
    body = {'lane': 'trend_following', 'scope': 'historical_supplement',
            'run_id': 'research-period-trend-20261006',
            'started_at': '2026-10-06T08:46:12.677661+00:00',
            'period_plan_ref': reference(tmp_path/'plan.json'), 'deliveries': []}
    proof = {
        'schema': 'period_execution_continuity_v1',
        'status': 'passed_actual_root_execution_continuity_adoption',
        'author': '/root', 'actual_parent_source_and_method_review': True,
        'actual_full_NI_and_original_books_review': True,
        'same_execution_contract_only': True, 'scientific_promotion': False,
        'candidate_id': spec['candidate_id'], 'comparison_id': spec['comparison_id'],
        'window': deepcopy(WINDOW), 'cohort': 'cash_start_2024',
        'period_plan_ref': body['period_plan_ref'],
        'comparison_sha256': canonical_hash(spec), 'calendar_sha256': canonical_hash(DAYS),
        'from_engine': 'Gap2024', 'to_engine': 'PeriodTrend',
        'source_code_refs': code_refs, 'original_evidence_refs': evidence,
    }
    def publish():
        write_json(tmp_path/'root-proof.json', proof)
        body['deliveries'] = [{
            'item_id': coverage._EXECUTION_CONTINUITY_PREFIX+spec['comparison_id'],
            'classification': 'inherited', 'status': 'completed',
            'result_ref': reference(tmp_path/'root-proof.json'),
        }]
    publish()
    return body, spec, proof, publish


def normal_comparison(spec, days=DAYS):
    normal = deepcopy(spec)
    normal['comparison_id'] = 'ordinary-period-fixture'
    normal['sessions'] = list(days)
    normal['window'] = {'start': days[0], 'end': days[-1]}
    for account in normal['accounts'].values():
        account['identity']['engine'] = 'PeriodTrend'
        account['identity']['account_window'] = normal['window']
        account['account_id'] = canonical_hash(account['identity'])
    return normal


def test_actual_adopted_projection_preserves_full_saved_NI(case, tmp_path):
    body, spec, _, _ = case
    original = deepcopy(spec)
    projected, refs = coverage._period_execution_signature(body, spec, DAYS, tmp_path)
    strict, _ = coverage._period_execution_signature({}, normal_comparison(spec), DAYS, tmp_path)
    assert projected == strict and spec == original
    assert len(refs) == 1+len(coverage._TREND_GAP_CODE_SHAS)+len(coverage._TREND_GAP_EVIDENCE_SHAS)
    assert all(v['identity']['engine'] == 'Gap2024' for v in spec['accounts'].values())


def test_missing_or_blocked_proof_keeps_strict_engine(case, tmp_path):
    body, spec, _, _ = case
    normal = normal_comparison(spec)
    strict, _ = coverage._period_execution_signature({}, normal, DAYS, tmp_path)
    for deliveries in ([], [{**body['deliveries'][0], 'status': 'blocked'}]):
        actual, refs = coverage._period_execution_signature(
            {**body, 'deliveries': deliveries}, spec, DAYS, tmp_path)
        assert actual != strict and refs == []
    unknown = deepcopy(normal)
    unknown['accounts']['candidate']['identity']['engine'] = 'UnknownWrapper'
    assert coverage._period_execution_signature({}, unknown, DAYS, tmp_path)[0] != strict


@pytest.mark.parametrize('field,value', [
    ('initial_cash', 50000.), ('cost', 3.), ('delay', 3), ('withdrawal', True),
    ('execution_units', 'other-unit'), ('slot_limit', 1), ('engine', 'UnknownWrapper'),
    ('targets', 'other-target'), ('formation_receipt', 'other-receipt'),
    ('account_window', {'start': '2024-01-03', 'end': '2024-12-31'}),
])
def test_changed_economics_or_saved_NI_is_never_normalized(case, tmp_path, field, value):
    body, spec, proof, publish = case
    spec['accounts']['candidate']['identity'][field] = value
    spec['accounts']['candidate']['account_id'] = canonical_hash(spec['accounts']['candidate']['identity'])
    # A forged new Root statement cannot change the pinned old full NI.
    proof['comparison_sha256'] = canonical_hash(spec)
    publish()
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, DAYS, tmp_path)


@pytest.mark.parametrize('change', ['CID', 'role', 'pair', 'cash', 'account_id', 'calendar', 'code', 'source'])
def test_exact_scope_pair_address_calendar_and_source(case, tmp_path, change):
    body, spec, proof, publish = case
    days = list(DAYS)
    if change == 'CID': spec['candidate_id'] = 'other-original-CID'
    elif change == 'role': spec['accounts']['alias'] = spec['accounts'].pop('control')
    elif change == 'pair': spec['pairs']['control'] = ['candidate_cost', 'control']
    elif change == 'cash': spec['initial_cash'] = 50000.
    elif change == 'account_id': spec['accounts']['candidate']['account_id'] = '0'*64
    elif change == 'calendar': days.insert(1, '2024-01-03')
    elif change == 'code':
        proof['source_code_refs']['c315_carrier'] = {**proof['source_code_refs']['c315_carrier'], 'sha256': '0'*64}
    elif change == 'source':
        spec['accounts']['candidate']['identity']['sources']['quotes'] = 'changed-quotes'
    proof['comparison_sha256'] = canonical_hash(spec)
    proof['calendar_sha256'] = canonical_hash(days)
    publish()
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, days, tmp_path)


@pytest.mark.parametrize('field,value', [
    ('author', '/root/other'), ('actual_parent_source_and_method_review', False),
    ('actual_full_NI_and_original_books_review', False), ('same_execution_contract_only', False),
    ('scientific_promotion', True), ('cohort', 'cash_start_2020'),
    ('from_engine', 'UnknownWrapper'), ('to_engine', 'OtherEngine'),
    ('comparison_sha256', '0'*64), ('calendar_sha256', '0'*64),
])
def test_false_adoption_and_changed_contract_still_stop(case, tmp_path, field, value):
    body, spec, proof, publish = case
    proof[field] = value
    publish()
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, DAYS, tmp_path)


def test_missing_tampered_and_duplicate_original_evidence(case, tmp_path):
    body, spec, proof, publish = case
    original = deepcopy(proof)
    proof['source_code_refs'].pop('original_account')
    publish()
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, DAYS, tmp_path)
    proof.clear(); proof.update(original)
    code = tmp_path/'original_account.py'
    code.write_text('Changed original execution bytes', encoding='utf-8')
    publish()
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, DAYS, tmp_path)
    body['deliveries'].append(deepcopy(body['deliveries'][0]))
    with pytest.raises(EvidenceError):
        coverage._period_execution_signature(body, spec, DAYS, tmp_path)


def progress_row(spec, *, fresh=True):
    return {
        'comparison_id': spec['comparison_id'], 'candidate_id': spec['candidate_id'],
        'comparable': True, 'economic_review': True,
        'cohorts': {k: {**spec['window'], 'sessions': len(spec['sessions'])} for k in spec['pairs']},
        'period_accounts': {k: {'opening_cash_start': fresh,
                               'calendar_sha256': canonical_hash(spec['sessions'])}
                            for k in spec['accounts']},
    }


def test_two_early_missing_cohorts_and_funding_gate_remain_independent(case, tmp_path):
    body, spec, _, _ = case
    normal = normal_comparison(spec, ['2023-01-03', '2023-12-29'])
    days = ['2020-01-02', '2020-12-31', *normal['sessions'], *DAYS]
    plan = {'sessions': days, 'strategy_ids': [spec['candidate_id']],
            'historical_inventory_ref': {'path': 'unused.fixture', 'sha256': 'fixture'},
            'plan_sha256': 'fixture-plan', 'cutoff': days[-1]}
    body['period_coverage_policy'] = coverage.POLICY
    specs = [normal, spec]; rows = [progress_row(s) for s in specs]
    result, _ = coverage.progress(body, specs, rows, tmp_path, loaded_plan=(plan, []))
    assert result['completed'] == 2 and not result['errors'] and not result['ready']
    assert {r['cohort'] for r in result['missing_cohorts']} == {'continuous', 'cash_start_2020'}
    # No proof: old cross-cohort engine mismatch still rejects this one year.
    missing, _ = coverage.progress({**body, 'deliveries': []}, specs, rows, tmp_path,
                                   loaded_plan=(plan, []))
    assert missing['completed'] == 1 and any('execution differ' in r['reason'] for r in missing['errors'])
    rows[-1]['period_accounts']['candidate']['opening_cash_start'] = False
    funded, _ = coverage.progress(body, specs, rows, tmp_path, loaded_plan=(plan, []))
    assert funded['completed'] == 1 and any('funded account window' in r['reason'] for r in funded['errors'])