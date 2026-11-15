"""Synthetic financial counterexamples for the separately identified EMN rebuild."""
import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import report_revision as signal
from quant_research_signals.model import SignalError
from quant_research_signal_runtime import emn_inputs, emn_provider


DAY = pd.Timestamp('2024-03-25')


def test_held_terminal_event_cannot_be_reported_as_zero_recovery():
    from quant_research.core.experiment import EvidenceError
    account = emn_provider.SignalEMN.__new__(emn_provider.SignalEMN)
    account.terminal_dates = {'300114.SZ': pd.Timestamp('2025-02-17')}
    positions = pd.DataFrame({'trade_date': [pd.Timestamp('2025-02-17')],
        'ts_code': ['300114.SZ'], 'position_before': [100], 'position_after': [100]})
    with pytest.raises(EvidenceError, match='terminal corporate event'):
        account.audit({'positions': positions}, pd.DataFrame())


def test_raw_price_panel_matches_original_observed_row_arithmetic_exactly():
    days = pd.bdate_range('2026-01-02', periods=100)
    daily = pd.DataFrame([{'ts_code': code, 'trade_date': day, 'close_price': 10.+i*.031,
                          'adj_factor': 1.123456, 'amount': 20000.+i*.17}
                         for code in ['000001.SZ', '000002.SZ'] for i, day in enumerate(days)])
    actual = signal.price_panel(daily, {'000001.SZ': 252, '000002.SZ': 401})
    oracle = daily.sort_values(['ts_code', 'trade_date']).reset_index(drop=True)
    oracle['adjusted_close'] = oracle.close_price * oracle.adj_factor
    grouped = oracle.groupby('ts_code', sort=False)
    oracle['obs_count_to_date'] = grouped.cumcount()+1+oracle.ts_code.map({'000001.SZ': 252, '000002.SZ': 401})
    oracle['ret_60'] = grouped.adjusted_close.pct_change(60)
    oracle['amount_ma20'] = grouped.amount.transform(lambda item: item.rolling(20, min_periods=15).mean())
    pd.testing.assert_frame_equal(actual, oracle, check_exact=True)


def panel(count=100):
    return pd.DataFrame({'trade_date': DAY, 'ts_code': [f'{n:06d}.SZ' for n in range(1, count+1)],
        'adjusted_close': 10., 'obs_count_to_date': 300, 'amount_ma20': 20000.,
        'circ_mv': np.arange(count, 0, -1, dtype=float), 'db_circ_mv': np.nan,
        'ret_60': np.linspace(-.4, .8, count), 'is_suspended': 0})


def metadata(frame):
    names = pd.DataFrame({'ts_code': frame.ts_code, 'name': 'Ordinary',
                         'start_date': pd.Timestamp('2010-01-01'), 'available_at': pd.Timestamp('2010-01-01')})
    instruments = pd.DataFrame({'ts_code': frame.ts_code, 'list_date': pd.Timestamp('2010-01-01'),
                                'delist_date': pd.NaT, 'status': 'D'})
    return names, instruments


def prepared(count=100):
    frame = panel(count).assign(circ_mv_ref=lambda f: f.circ_mv,
        score=np.arange(count, dtype=float), z_ret_60=np.arange(count, dtype=float)/10.)
    return {'features': frame, 'decisions': pd.DatetimeIndex([DAY]),
            'calendar': pd.bdate_range(DAY, periods=3),
            'window': {'start': str(DAY.date()), 'end': str((DAY+pd.Timedelta(days=2)).date())}}


def test_original_twenty_session_phase_keeps_calendar_anchor():
    days = pd.bdate_range('2020-01-01', '2026-11-13')
    anchor = pd.Timestamp('2021-01-04')
    dates = signal.formations(days, anchor=anchor)
    assert anchor in dates
    assert ((days.get_indexer(dates)-days.get_loc(anchor)) % 20 == 0).all()
    extended = days.append(pd.bdate_range('2026-11-16', periods=40))
    assert dates.equals(signal.formations(extended, anchor=anchor).intersection(days))


def test_lifecycle_and_historical_names_ignore_current_state_and_future_exit():
    frame = panel(3)
    frame['status'], frame['inst_status'], frame['inst_name'] = 'D', 'D', 'ST_CURRENT'
    frame['exit_adjusted_close'], frame['fwd_ret_20'] = np.nan, np.nan
    names, instruments = metadata(frame)
    instruments.loc[0, 'delist_date'] = DAY + pd.Timedelta(days=1)
    names.loc[1, 'name'] = '*ST_RISK'
    names = pd.concat([names, pd.DataFrame([{'ts_code': frame.ts_code.iloc[0], 'name': '*ST_FUTURE',
        'start_date': DAY+pd.Timedelta(days=1), 'available_at': DAY-pd.Timedelta(days=1)}])], ignore_index=True)
    result = signal.midcap(frame, names, instruments, rank_min=1, rank_max=3)
    assert result.ts_code.tolist() == ['000001.SZ', '000003.SZ']


def test_size_ties_are_code_sorted_and_missing_lifecycle_is_visible():
    frame = panel(3).assign(circ_mv=20.).iloc[::-1]
    names, instruments = metadata(frame)
    result = signal.midcap(frame, names, instruments, rank_min=1, rank_max=3)
    assert result.ts_code.tolist() == ['000001.SZ', '000002.SZ', '000003.SZ']
    instruments.loc[instruments.ts_code.eq('000002.SZ'), 'list_date'] = pd.NaT
    with pytest.raises(SignalError, match='listing-date'):
        signal.midcap(frame, names, instruments, rank_min=1, rank_max=3)


def test_report_windows_boundary_row_means_and_original_groupby_oracle():
    frame = panel(4)
    rows = []
    for i, code in enumerate(frame.ts_code):
        for offset, eps in [(120, i+1.), (61, i+2.), (60, i+3.), (1, (i+2.)**3), (0, 99999.), (121, -99999.)]:
            rows.append({'report_key': f'{code}-{offset}', 'ts_code': code, 'eps': eps,
                         'report_date': DAY-pd.Timedelta(days=offset),
                         'available_at': DAY-pd.Timedelta(days=offset-1)})
    reports = pd.DataFrame(rows)
    result = signal.features(frame, reports)
    visible = reports[reports.report_date.lt(DAY) & reports.report_date.ge(DAY-pd.Timedelta(days=120))]
    r = visible[visible.report_date.ge(DAY-pd.Timedelta(days=60))].groupby('ts_code').agg(eps=('eps', 'mean'))
    p = visible[visible.report_date.lt(DAY-pd.Timedelta(days=60))].groupby('ts_code').agg(eps=('eps', 'mean'))
    oracle = frame.assign(eps_rev_60=frame.ts_code.map(r.eps)-frame.ts_code.map(p.eps))
    def z(column):
        values = pd.to_numeric(oracle[column], errors='coerce')
        grouped = values.groupby(oracle.trade_date)
        return (values-grouped.transform('mean'))/grouped.transform('std').replace(0, np.nan)
    expected = z('eps_rev_60')-.2*z('ret_60')
    pd.testing.assert_series_equal(result.score, expected.rename('score'), check_exact=True)
    future = reports.iloc[[0]].assign(report_key='late-revision', eps=1.e9,
                                      available_at=DAY+pd.Timedelta(days=1))
    pd.testing.assert_frame_equal(result, signal.features(frame, pd.concat([reports, future], ignore_index=True)),
                                  check_exact=True)


def test_ret60_cross_section_includes_names_without_eps():
    frame = panel(3)
    reports = pd.DataFrame([{'report_key': str(i)+str(age), 'ts_code': code,
        'report_date': DAY-pd.Timedelta(days=age), 'available_at': DAY-pd.Timedelta(days=age-1),
        'eps': i*(3 if age == 1 else 1)} for i, code in enumerate(frame.ts_code.iloc[:2], 1) for age in [1, 90]])
    result = signal.features(frame, reports)
    expected = (frame.ret_60-frame.ret_60.mean())/frame.ret_60.std(ddof=1)
    pd.testing.assert_series_equal(result.z_ret_60, expected.rename('z_ret_60'), check_exact=True)
    assert pd.isna(result.score.iloc[2])


def test_fifty_size_strata_are_independent_of_eps_and_momentum():
    values = prepared(1500)
    expected_positions = np.floor((np.arange(50)+.5)*1500/50).astype(int)
    expected_codes = values['features'].ts_code.iloc[expected_positions].tolist()
    first = signal.build(values, selection='size_stratified', role='base').targets['base']
    values['features'][['score', 'z_ret_60']] = np.nan
    second = signal.build(values, selection='size_stratified', role='base').targets['base']
    assert first.ts_code.tolist() == expected_codes == second.ts_code.tolist()
    assert first.target_weight.eq(.02).all()
    with pytest.raises(SignalError, match='fewer stocks'):
        signal.build(prepared(49), selection='size_stratified')


def test_eps_removed_and_reverse_preserve_candidate_finite_pool():
    values = prepared(100)
    values['features'].loc[99, 'score'] = np.nan
    control = signal.build(values, selection='eps_removed').targets['candidate']
    reverse = signal.build(values, selection='reverse_eps_revision').targets['candidate']
    assert control.ts_code.tolist() == reverse.ts_code.tolist() == values['features'].ts_code.iloc[:50].tolist()
    assert '000100.SZ' not in control.ts_code.tolist()


def test_no_finite_score_keeps_observed_no_instruction_and_tail_receipt():
    values = prepared(100)
    values['features']['score'] = np.nan
    values['window']['end'] = str(DAY.date())
    result = signal.build(values)
    assert result.targets['candidate'].empty
    assert result.decisions.equals(pd.DatetimeIndex([DAY]))
    assert result.receipts['candidate'].status.tolist() == ['no_instruction']
    assert not result.receipts['candidate'].normal_execution_in_window.any()
    assert not result.receipts['candidate'].delay_execution_in_window.any()


def test_duplicate_report_identity_is_rejected():
    frame = panel(2)
    reports = pd.DataFrame({'report_key': ['duplicate', 'duplicate']})
    with pytest.raises(SignalError, match='duplicate report'):
        signal.features(frame, reports)


def test_evidenced_symbol_metadata_restoration_preserves_economic_delisting(tmp_path):
    document = tmp_path/'one-for-one-code-change.txt'
    document.write_text('Synthetic dated issuer code-continuity document', encoding='utf8')
    raw = {'instruments': pd.DataFrame({'ts_code': ['302132.SZ'], 'list_date': ['20100827'],
                                       'delist_date': ['']}),
           'names': pd.DataFrame({'ts_code': ['302132.SZ', '302132.SZ'], 'name': ['Old name', 'New name'],
               'start_date': ['20100827', '20250217'], 'ann_date': ['20100827', '20250107']})}
    change = {'old_code': '300114.SZ', 'new_code': '302132.SZ', 'effective_date': '2025-02-17',
              'announcement_date': '2025-02-14', 'quantity_ratio': [1, 1],
              'document_ref': emn_provider.reference(document)}
    result = emn_inputs.restore_symbol_metadata(raw, [change], workspace=tmp_path)
    old = result['instruments'].set_index('ts_code').loc['300114.SZ']
    assert old.delist_date == ''
    assert old.symbol_end_date == pd.Timestamp('2025-02-17')
    assert result['names'].loc[result['names'].ts_code.eq('300114.SZ'), 'name'].tolist() == ['Old name']
    assert raw['instruments'].ts_code.tolist() == ['302132.SZ']


def test_board_units_and_fifty_slots_reach_existing_engine(monkeypatch):
    account = emn_provider.SignalEMN.__new__(emn_provider.SignalEMN)
    account.market, account.initial_cash = object(), 1_000_000.
    account.start, account.end = '2024-03-25', '2024-03-27'
    account.clock = emn_provider.DecisionClock('23:59', '09:30', 'Asia/Shanghai')
    targets = signal.build(prepared()).targets['candidate']
    captured = {}
    def replay(market, policy, **kwargs):
        captured.update(kwargs)
        assert policy.slot_limit == 50
        return {}
    monkeypatch.setattr(emn_provider.cash_account, 'replay', replay)
    monkeypatch.setattr(account, 'audit', lambda *args: {'status': 'passed'})
    result, audit = account.replay(targets, {'receipt': pd.DataFrame()}, cost=2., delay=2,
                                   withdrawal=False, account_id='engineering-fixture')
    assert captured['execution_units'] == 'a_share_board_v1'
    assert captured['initial_cash'] == 1_000_000.
    assert captured['delay'] == 2 and captured['cost_multiple'] == 2.
    assert captured['withdrawal'] is False


def test_pure_signal_import_boundary():
    source = Path(signal.__file__).read_text(encoding='utf8')
    imported = [node.module for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)]
    assert imported == ['quant_research_signals.model']
    assert not any(word in source for word in ['importlib', 'read_sql', 'read_parquet', 'open(', 'to_csv', 'tools.'])


def test_public_frozen_provider_prepares_all_roles_without_account_replay(tmp_path):
    from quant_research.adapters.storage import file_hash
    from quant_research.continuity.execution import prepare as prepare_provider
    from quant_research.continuity.provider_campaign import ProviderCampaign
    from quant_research.core.evaluation import CAMPAIGN_SPEC_SCHEMA, TARGET_DIFFERENCE_GATE
    from quant_research.core.experiment import Experiment
    from quant_research_signal_runtime import adapter
    from quant_research_signals.model import SignalSpec

    calendar = pd.bdate_range('2021-01-04', '2024-03-27')
    formation = signal.formations(calendar, anchor='2021-01-04')[-1]
    sessions = calendar[calendar >= formation]
    window = {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())}
    frame = panel(400).assign(trade_date=formation)
    names, instruments = metadata(frame)
    reports = pd.DataFrame([{'report_key': str(i)+'-'+str(age), 'ts_code': code,
        'report_date': formation-pd.Timedelta(days=age),
        'available_at': formation-pd.Timedelta(days=age-1),
        'eps': float(i*i if age == 1 else i)}
        for i, code in enumerate(frame.ts_code, 1) for age in [1, 90]])
    references, formats = {}, {}
    for key, value in {'panel': frame, 'names': names, 'instruments': instruments, 'reports': reports}.items():
        path = tmp_path/(key+'.parquet')
        value.to_parquet(path, index=False)
        references[key], formats[key] = emn_provider.reference(path), {'format': 'parquet'}
    calendar_path = tmp_path/'calendar.json'
    calendar_path.write_text(json.dumps(calendar.strftime('%Y-%m-%d').tolist()), encoding='utf8')
    references['calendar'], formats['calendar'] = emn_provider.reference(calendar_path), {'format': 'json'}
    view = adapter.read_inputs(references, formats, ['synthetic engineering fixture'])
    identity = adapter.specification_identity(view, shared_preparation=True)
    experiment = Experiment('EMN-FIXTURE', emn_provider.LANE, 1, 'EPS revision fixture',
        'Synthetic source reaches declared target boundary', 'Different target weights refute fixture',
        'z(EPS revision)-.2*z(ret60)', 'synthetic-emn', ('synthetic',),
        'prior reports at close', 'historical midcap', 'fifty size strata', 'engineering only',
        20, .01, 0., 0.).to_dict()
    specs = {role: SignalSpec(definition=experiment, mechanism=signal.build,
        parameters={'selection': selection, 'role': role, 'top_n': 50},
        preparation=signal.prepare, preparation_parameters={'window': window, 'anchor': '2021-01-04',
            'step': 20, 'rank_min': 301, 'rank_max': 1800},
        clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
        roles=(role,), limitations=('synthetic engineering fixture',), **identity)
        for role, selection in emn_provider.SELECTIONS.items()}
    stocks = tmp_path/'snapshot'/'stocks'
    stocks.mkdir(parents=True)
    quotes = pd.DataFrame([{'trade_date': day, 'ts_code': code, 'open': 10., 'close': 10.,
        'pre_close': 10., 'volume': 100000., 'adv20': 1.e8, 'up_limit': 11., 'down_limit': 9.,
        'is_suspended': False} for day in sessions for code in frame.ts_code])
    dividend = pd.DataFrame(columns=['ts_code', 'div_proc', 'record_date', 'ex_date', 'pay_date',
        'div_listdate', 'ann_date', 'imp_ann_date', 'end_date', 'cash_div_tax', 'stk_div',
        'stk_bo_rate', 'stk_co_rate'])
    entries = {}
    for key, value in {'quotes': quotes, 'dividend': dividend}.items():
        path = stocks/(key+'.parquet')
        value.to_parquet(path, index=False)
        entries[key] = {'file': path.name, 'sha256': file_hash(path)}
    (stocks/'manifest.json').write_text(json.dumps({'entries': entries}), encoding='utf8')
    authorization = tmp_path/'authorization.json'
    authorization.write_text(json.dumps({'scope': 'synthetic engineering fixture only'}), encoding='utf8')
    auth_ref = emn_provider.reference(authorization)
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': emn_provider.LANE, 'capability': 'weights',
        'account_model': 'stock_raw_cash', 'initial_cash': 1_000_000., 'slot_limit': 50,
        'execution_units': 'a_share_board_v1', 'concurrency': 1, 'limitations': ['synthetic'],
        'budget_basis': 'bounded synthetic fixture', 'stop_rule': 'source or target mismatch',
        'prepare_seconds': 60., 'task_seconds': 120., 'process_tree_rss_bytes': 1 << 30,
        'max_rows': 1000000, 'max_sessions': 20, 'max_definitions': 4}
    specifications = {role: {key: value for key, value in emn_provider._body(spec).items()
                             if key not in identity} for role, spec in specs.items()}
    declaration = {'cohorts': {'fixture': {'window': window,
        'view': {'references': references, 'formats': formats, 'limitations': ['synthetic engineering fixture']},
        'specifications': specifications, 'snapshot_root': str(tmp_path/'snapshot')}},
        'scope': scope, 'source_refs': [auth_ref], 'authorization_ref': auth_ref,
        'base_identity': {'strategy_id': 'EMN_CAUSAL_SIZE_STRATIFIED_50', 'reference_refs': [auth_ref]}}
    declaration = json.loads(json.dumps(declaration))
    providers = emn_provider.freeze_declaration(declaration, destination=tmp_path/'frozen',
                                              workspace=Path.cwd())['providers']
    request = {'workspace': str(Path.cwd()), 'lane': emn_provider.LANE, 'window': window,
        'execution': {'initial_cash': 1_000_000., 'slot_limit': 50, 'execution_units': 'a_share_board_v1',
            'cost_multiple': 1., 'stress_cost_multiple': 2., 'delay_sessions': 1, 'stress_delay_sessions': 2},
        'constraints': {'max_gross': 1.},
        'experiment': experiment, 'mandate': {'purpose': 'engineering_fixture',
            'benchmarks': {'research_base': providers['fixture']['base']}, 'target': 'research_base'},
        'require_dependency_modules': True}
    for role, provider in providers['fixture'].items():
        result = prepare_provider(provider, {**request, 'config': provider['config']}, Path.cwd(), role=role)
        assert len(result['targets']) == 50
        assert result['targets'].target_weight.eq(.02).all()
        assert result['adapter'].slot_limit == 50
        assert result['adapter'].execution_units == 'a_share_board_v1'
        assert result['adapter'].market.delisted == {}
        assert result['sessions'].equals(sessions)
    roles = {'candidate': providers['fixture']['candidate'], 'research_base': providers['fixture']['base'],
             **{role: provider for role, provider in providers['fixture'].items() if role.startswith('control:')}}
    evaluation = {'schema': CAMPAIGN_SPEC_SCHEMA, 'evaluator': 'benchmark_trial_v1',
        'gate': {'rule': TARGET_DIFFERENCE_GATE, 'pair': ['candidate', 'control:eps_removed'],
                 'minimum': 0, 'above': 1e-8, 'level': 'per_cohort', 'on_shortfall': 'stop'}}
    campaign = ProviderCampaign(roles, request, Path.cwd(), evaluation_spec=evaluation, trial_kind='replay')
    assert len(campaign.account_jobs) == 12
    assert [job[0] for job in campaign.account_jobs if job[1] == 'control:reverse'] == [
        'control:reverse:normal', 'control:reverse:cost', 'control:reverse:delay']
