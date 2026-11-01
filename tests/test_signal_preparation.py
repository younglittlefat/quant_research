"""Shared preparation and the observed zero-decision cash-policy boundary."""
from dataclasses import replace
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.continuity.contracts import environment_identity
from quant_research_signals import adapter, preparation, trend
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
