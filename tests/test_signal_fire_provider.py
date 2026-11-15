"""The public FIRE boundary preserves the native household job contract."""
import copy

import pytest
import pandas as pd

from quant_research.core.experiment import EvidenceError
from quant_research.core.fire_evaluation import REQUIRED_ROLES, assess_native, fire_household_v1
from quant_research_signal_runtime.fire_provider import SignalFire, _scope
from quant_research_signal_runtime import fire_provider
from quant_research_signals.fire import goodwill_balance
from quant_research_signals.fire import coherent_stream
from quant_research_signals.model import SignalError


def test_native_base_keeps_daily_carry_and_cohort_entry_margin(monkeypatch):
    days = pd.bdate_range('2020-12-28', '2021-01-08')
    targets = pd.DataFrame({'formation_date': days, 'ts_code': '511010.SH', 'target_weight': .85})
    receipt = pd.DataFrame({'formation_date': days, 'target_gross': .85})
    monkeypatch.setattr(fire_provider, 'verify_ref', lambda ref, workspace: ref['path'])
    monkeypatch.setattr(pd, 'read_parquet', lambda path: (targets if path == 'targets' else receipt).copy())
    account = object.__new__(SignalFire)
    account.deployed_base = {'targets_ref': {'path': 'targets'}, 'receipt_ref': {'path': 'receipt'}}
    account.deployed_base_workspace = '.'
    account.market = type('Market', (), {'calendar': days})()
    account.start, account.end = '2021-01-04', '2021-01-08'
    actual, details = account.base_targets()
    assert actual.formation_date.tolist() == days[3:-1].tolist()
    assert details['mode'] == 'deployed_daily_carry'
    assert details['receipt'].economic_policy.eq('deployed_daily_carry').all()
    assert details['decisions'].equals(pd.DatetimeIndex(actual.formation_date))


def test_household_jobs_preserve_five_cases_and_one_reverse():
    roles = ['candidate', 'deployed', 'control:control', 'control:parent', 'control:extra', 'control:reverse']
    jobs = SignalFire.required_account_jobs(roles)
    assert len(jobs) == 26
    assert len({name for name, *_ in jobs}) == 26
    assert [job for job in jobs if job[1] == 'control:reverse'] == [
        ('control:reverse:normal', 'control:reverse', 1., 1, False)]
    for role in roles[:-1]:
        assert [(cost, delay, withdrawal) for _, actual, cost, delay, withdrawal in jobs if actual == role] == [
            (1., 1, False), (2., 1, False), (1., 2, False), (1., 1, True), (2., 1, True)]


@pytest.mark.parametrize('roles', [['candidate', 'deployed'], ['candidate', 'control:reverse'],
                                  ['deployed', 'control:reverse']])
def test_household_jobs_reject_missing_required_roles(roles):
    with pytest.raises(EvidenceError, match='requires candidate'):
        SignalFire.required_account_jobs(roles)


def test_household_evaluator_refuses_missing_withdrawal_before_reading_books():
    roles = ['candidate', 'deployed', 'control:control', 'control:reverse']
    item = {'context': {'roles': roles, 'initial_cash': 1e6, 'mandate': {'target': 'deployed'}},
            'accounts': {name: {} for name, *_ in SignalFire.required_account_jobs(roles)}}
    del item['accounts']['deployed:withdrawal_cost']
    with pytest.raises(EvidenceError, match='scenarios differ'):
        fire_household_v1(item)


def test_household_jobs_reject_changed_request_execution():
    with pytest.raises(EvidenceError, match='execution variants differ'):
        SignalFire.required_account_jobs(['candidate', 'deployed', 'control:reverse'],
            {'normal': (1., 1), 'cost': (3., 1), 'delay': (1., 2)})


def test_fire_scope_uses_lane_capital_and_household_model():
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': 'bank_fire_cashflow', 'capability': 'weights',
        'account_model': 'fire_raw_cash', 'initial_cash': 1_000_000, 'concurrency': 2,
        'budget_basis': 'fixture', 'stop_rule': 'mismatch', 'limitations': ['historical'],
        'prepare_seconds': 10, 'task_seconds': 60, 'process_tree_rss_bytes': 1024, 'max_rows': 10, 'max_sessions': 10,
        'max_definitions': 5}
    assert _scope(scope) == scope
    bad = copy.deepcopy(scope)
    bad['initial_cash'] = 100_000
    with pytest.raises(EvidenceError, match='capital differs'):
        _scope(bad)


def test_goodwill_missing_cohort_sources_fail_before_targets():
    with pytest.raises(SignalError, match='no formation in the declared window'):
        goodwill_balance({'features': pd.DataFrame({'formation_date': pd.to_datetime(['2022-01-04'])}),
                          'actions': pd.DataFrame()}, start='2020-01-02', end='2020-12-31')


def coherent_fixture():
    days = pd.bdate_range('2020-12-29', '2021-01-08')
    formations = pd.to_datetime(['2020-12-30', '2020-12-31', '2021-01-05', '2021-01-08'])
    target = pd.DataFrame({'formation_date': formations, 'ts_code': ['511010.SH']*4,
                           'target_weight': [.35]*4})
    receipt = pd.DataFrame({'formation_date': formations, 'source_qualified': [40]*4})
    source = {'coherent_stream': True, 'status': 'coherent_source_targets_prepared_pending_native_admission',
        'source_gaps': [], 'implementation': {'signal_start': '2020-12-30',
            'required_instruments': ['511010.SH']}, 'targets_ref': {}, 'receipt_ref': {}, 'original_target_ref': {}}
    row = {'candidate_id': 'frozen-candidate', 'target_directions': {'candidate': 1}, 'directions': {'1': source}}
    return {'calendar': days, 'catalog': {'coherent_streams': True,
        'global_formations': [str(day.date()) for day in formations], 'items': {'FIRE65-01': row}},
        'targets_candidate': target, 'receipt_candidate': receipt}


def test_coherent_stream_preserves_two_session_margin_end_cut_and_prior_session_start():
    values = coherent_fixture()
    original = copy.deepcopy(values)
    result = coherent_stream(values, item='FIRE65-01', candidate_id='frozen-candidate',
                             start='2021-01-01', end='2021-01-08')
    pd.testing.assert_frame_equal(result.targets['candidate'], values['targets_candidate'].iloc[:3])
    assert result.role_implementation['candidate'] == {'version': 2, 'signal_start': '2020-12-31',
        'required_instruments': ['511010.SH'], 'participation': {'511010.SH': 'new_trade'}}
    pd.testing.assert_frame_equal(values['targets_candidate'], original['targets_candidate'])
    assert values['catalog'] == original['catalog']


@pytest.mark.parametrize('change,message', [('gap', 'missing original FIRE'), ('receipt', 'schedule is incomplete'),
                                          ('identity', 'catalog identity differs')])
def test_coherent_stream_rejects_changed_source_contract(change, message):
    values = coherent_fixture()
    source = values['catalog']['items']['FIRE65-01']['directions']['1']
    if change == 'gap':
        source['source_gaps'] = [{'date': '2021-01-05'}]
    elif change == 'receipt':
        values['receipt_candidate'] = values['receipt_candidate'].iloc[:2]
    else:
        values['catalog']['items']['FIRE65-01']['candidate_id'] = 'changed'
    with pytest.raises(SignalError, match=message):
        coherent_stream(values, item='FIRE65-01', candidate_id='frozen-candidate',
                        start='2021-01-01', end='2021-01-08')


def test_native_coherent_account_binds_exchange_source_and_window(monkeypatch):
    from types import SimpleNamespace
    from quant_research.markets.share_exchange import ShareExchange601989
    event = ShareExchange601989()
    descriptor = {'event': {'event_id': event.event_id, 'old_code': event.old_code, 'new_code': event.new_code,
        'record_date': str(event.record_date.date()), 'effective_date': str(event.effective_date.date()),
        'release_date': str(event.release_date.date()), 'ratio_numerator': 1339, 'ratio_denominator': 10000,
        'endpoint': event.endpoint, 'protocol_sha': event.protocol_sha, 'source_sha': event.source_sha,
        'locked_rights_valuation': 'same_day_successor_raw_close',
        'quantity_status': 'research_integer_endpoint_not_broker_allocation'},
        'protocol_ref': {'sha256': event.protocol_sha}, 'source_ref': {'sha256': event.source_sha},
        'market_admission_ref': {}}
    def initialize(account, context, **window):
        account.sources = {'fire': 'fire-source'}
        account.session = dict(window)
        account.market = SimpleNamespace(codes=[event.new_code], stocks={event.new_code})
    monkeypatch.setattr(fire_provider.FIREReference, '__init__', initialize)
    monkeypatch.setattr(fire_provider, '_read', lambda *args: descriptor)
    monkeypatch.setattr(fire_provider, 'verify_ref', lambda *args: None)
    context = SimpleNamespace(snapshot=lambda name: SimpleNamespace(identity='stock-source'))
    window = {'start': '2023-01-03', 'end': '2023-12-29'}
    account = SignalFire.from_coherent_source(context, window,
        {'mode': 'native_coherent_stream', 'share_exchange_ref': {'sha256': 'exchange-source'}}, '.')
    assert account.sources == {'fire': 'fire-source', 'stocks': 'stock-source', 'share_exchange': 'exchange-source'}
    assert account.account_window == window
    assert account.session['share_exchange'] == descriptor['event']
    assert account.account_tables[-1] == 'share_exchange_ledger'


def test_native_household_qualification_keeps_original_boundaries_and_exposure():
    evidence = {'roles': list(REQUIRED_ROLES), 'audits': {role: {'status': 'passed'} for role in REQUIRED_ROLES},
        'source': {'point_in_time_certified': True},
        'risk': {'max_adv_participation': .01, 'return_gap': .01, 'volatility_increment': 0.,
                 'drawdown_increment': 0., 'reverse_beaten': True, 'cost_positive': True, 'delay_positive': True},
        'household': {'unmet_withdrawal_cny': 0., 'reserve_breaches': 0,
                      'withdrawal_gap_positive': True, 'reconciled': True}}
    result = assess_native(evidence)
    assert all(value for name, value in result['checks'].items() if name != 'independent_sample')
    assert result['checks']['independent_sample'] is False
    assert result['eligible'] is False and result['deployment_allowed'] is False
    evidence['risk']['return_gap'] = .009999999
    evidence['household']['reserve_breaches'] = 1
    failed = assess_native(evidence)
    assert failed['checks']['risk_exposure'] is False
    assert failed['checks']['spending_and_reserve_coverage'] is False


@pytest.mark.parametrize('role', ['candidate', 'base', 'control:control'])
def test_every_role_rejects_a_mislabelled_request_before_market_loading(monkeypatch, role):
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.lanes.fire_complements import designs
    definition = designs()[0].to_dict()
    window = {'start': '2022-01-04', 'end': '2025-12-31'}
    packet = {'schema': fire_provider.SCHEMA, 'scope': {}, 'runtime': runtime_identity(),
        'environment': environment_identity(), 'cohorts': {'original': {'window': window,
            'roles': {'candidate': {'definition': definition}, 'control:control': {'definition': definition}}}}}
    monkeypatch.setattr(fire_provider, '_read', lambda *args: packet)
    monkeypatch.setattr(fire_provider, '_scope', lambda scope: {'initial_cash': 1e6})
    monkeypatch.setattr(fire_provider, 'Context', lambda *args, **kwargs: pytest.fail('wrong definition reached account inputs'))
    request = {'config': {'packet_ref': {}, 'cohort': 'original', 'role': role}, 'workspace': '.',
        'lane': fire_provider.LANE, 'execution': {'initial_cash': 1e6}, 'window': window,
        'experiment': {**definition, 'hypothesis': 'Different registered economic hypothesis'}}
    with pytest.raises(EvidenceError, match='experiment differs from the frozen candidate definition'):
        fire_provider.prepare(request)
