"""Shared preparation and the observed zero-decision cash-policy boundary."""
from dataclasses import replace
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.continuity.contracts import environment_identity
from quant_research_signal_runtime import adapter
from quant_research_signals import preparation, trend
from quant_research_signals.model import AdmittedInput, SignalSpec, Calculation
from tests.test_signal_contracts import ref


def fixture(tmp_path):
    dates = pd.bdate_range('2020-01-01', periods=300)
    quotes = pd.DataFrame({'trade_date': dates, 'ts_code': 'A', 'source_admitted': True,
        'adjusted_close': 10+np.arange(len(dates))*.02+np.sin(np.arange(len(dates)))*.01,
        'amount_cny': 1e6})
    values = {'quotes': quotes, 'request': {'constraints': {'assets': ['A']}, 'execution': {'initial_cash': 1000},
        'window': {'start': str(dates[0].date()), 'end': str(dates[-1].date())}},
        'admission': {'status': 'passed', 'source_gate_before_candidate_design': True, 'initial_cash': 1000, 'ready_symbols': ['A']},
        'runtime': {'dates': dates.strftime('%Y-%m-%d').tolist()}}
    source = tmp_path/'fixture.json'
    source.write_text('{"engineering_fixture": true}', encoding='utf8')
    references = {'fixture': ref(source)}
    view = AdmittedInput(values, references, ('synthetic engineering fixture',))
    definition = dict(item_id='fixture', lane='trend_following', hypothesis='cash', formula='cash', formula_key='cash', comparison='cash')
    spec = SignalSpec(definition, trend.allocation,
        {'arm': 'cash', 'model': 'turnover_band', 'policy_config_sha256': 'test', 'source_gate_sha256': 'test', 'trace': True},
        {'fixture': references['fixture']['sha256'], 'prepared_values': adapter.fingerprint(values)}, adapter.source_identity(),
        {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'}, ('cash',), view.limitations,
        environment=environment_identity(), preparation=preparation.trend_prices, preparation_parameters={'symbols': ['A']},
        allow_empty_decisions=True)
    return spec, view


def test_batch_prepares_once_and_retains_observed_cash_schedule(tmp_path):
    spec, view = fixture(tmp_path)
    calls = []
    def profile(frame, event, arg):
        if event == 'call' and frame.f_code is preparation.trend_prices.__code__:
            calls.append(1)
    before = adapter.fingerprint(view.values)
    sys.setprofile(profile)
    try:
        bundles = adapter.build_signals((spec, spec), view)
    finally:
        sys.setprofile(None)
    assert len(calls) == 1 and adapter.fingerprint(view.values) == before
    for bundle in bundles:
        assert bundle.decisions.empty and not bundle.targets['cash'].empty
        assert bundle.targets['cash'].to_numpy().sum() == 0
        assert len(bundle.details['cash']['formation_trace']) == 15


def test_empty_policy_requires_explicit_declaration_and_all_cash(tmp_path):
    spec, view = fixture(tmp_path)
    with pytest.raises(ValueError, match='undeclared empty'):
        adapter.build_signal(replace(spec, allow_empty_decisions=False), view)
    bad = Calculation({'cash': pd.DataFrame({'A': [1.]}, index=pd.to_datetime(['2020-01-01']))},
                      pd.DatetimeIndex([]), {'cash': pd.DataFrame({'formation_date': pd.to_datetime(['2020-01-01'])})}, {}, {})
    with pytest.raises(ValueError, match='all-cash'):
        adapter._calculate(replace(spec, mechanism=lambda values, **kwargs: bad), view)


def test_preparation_identity_and_capital_are_mandatory(tmp_path):
    spec, view = fixture(tmp_path)
    with pytest.raises(ValueError, match='missing preparation identity'):
        adapter.build_signal(replace(spec, code_files={k: v for k, v in spec.code_files.items() if not k.endswith('.preparation')}), view)
    changed = {**view.values, 'admission': {**view.values['admission'], 'initial_cash': 1001}}
    with pytest.raises(ValueError, match='capital differs'):
        preparation.trend_prices(changed, symbols=['A'])


@pytest.mark.parametrize('mode', ['annual_pairs', 'annual_levels', 'working_capital'])
def test_quote_projection_preserves_visibility_prices_and_overlap_rejection(mode):
    calendar = pd.bdate_range('2024-01-01', periods=150)
    quotes = pd.DataFrame({'trade_date': calendar, 'ts_code': 'A', 'close': 10.,
                           'pre_close': 9., 'open': 9.5, 'unused_source_payload': 'retained'})
    reports = pd.DataFrame({'ts_code': ['A', 'A'], 'end_date': ['2022-12-31', '2023-12-31'],
                            'ann_date': ['2023-03-01', '2024-03-01']})
    fields = ['total_assets', 'intan_assets', 'accounts_receiv', 'inventories', 'contract_liab',
              'adv_receipts', 'acct_payable', 'accounts_pay', 'fix_assets', 'cip', 'revenue',
              'total_revenue', 'oper_cost', 'operate_profit', 'n_income_attr_p', 'rd_exp',
              'n_income', 'n_cashflow_act', 'c_pay_acq_const_fiolta', 'debt_to_assets']
    reports = reports.assign(**{field: [100., 200.] for field in fields})
    day = calendar[-1]
    values = {name: reports.copy() for name in ('balance_detail', 'income_detail', 'income', 'cashflow', 'indicator')}
    values.update(quotes=quotes.iloc[:-5].copy(), quote_supplement=quotes.iloc[-5:].copy(),
                  formation_features=pd.DataFrame({'formation_date': [day], 'ts_code': ['A'],
                      'industry': ['test'], 'circ_mv': [100.], 'adv20': [2e7], 'beta120': [.5], 'vol120': [.1]}))
    before = adapter.input_fingerprint(values)
    result = adapter.prepare_stock_inputs(values, mode=mode, decisions=[day])
    assert adapter.input_fingerprint(values) == before
    row = result['features'].iloc[0]
    assert row.available_at == pd.Timestamp('2024-03-04') and row.end_date == pd.Timestamp('2023-12-31')
    if mode == 'annual_levels':
        for field in ('close', 'pre_close', 'open'):
            expected = quotes.pivot(index='trade_date', columns='ts_code', values=field).rename_axis(index=None)
            pd.testing.assert_frame_equal(result[field], expected, check_exact=True)
    else:
        assert row.annual_pair_contiguous and row.previous_total_assets == 100.
    without_primary = {key: value for key, value in values.items() if key != 'quotes'}
    with pytest.raises(KeyError, match='quotes'):
        adapter.prepare_stock_inputs(without_primary, mode=mode, decisions=[day])
    values['quote_supplement'] = pd.concat([values['quote_supplement'], values['quotes'].iloc[:1]], ignore_index=True)
    with pytest.raises(ValueError, match='overlapping quote snapshots'):
        adapter.prepare_stock_inputs(values, mode=mode, decisions=[day])
