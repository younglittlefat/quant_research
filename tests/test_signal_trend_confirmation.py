"""Historical confirmation preparation keeps its original warm-up and publication clock."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import native, trend
from quant_research_signals.model import AdmittedInput, SignalError, SignalSpec


def inputs():
    calendar = pd.bdate_range('2019-01-02', periods=190)
    codes = ['A', 'B', 'C', 'D', 'E']
    families = ['cn_large300', 'broker', 'bank', 'gold', 'cn_growth']
    rng = np.random.default_rng(7)
    rows = []
    for code, family in zip(codes, families):
        wealth = np.exp(np.cumsum(rng.normal(.002, .006, len(calendar))))
        rows.extend({'trade_date': day, 'ts_code': code, 'family': family,
                     'total_return_index': value, 'eligible': True, 'adv20_cny': 2e7}
                    for day, value in zip(calendar, wealth))
    sessions = calendar[-16:]
    margin = pd.DataFrame({'available_at': calendar+pd.Timedelta(hours=20),
                           'rzmre': np.arange(len(calendar), dtype=float)+10,
                           'rzche': 5., 'rzye': 1000.})
    values = {'signal_quotes': pd.DataFrame(rows), 'margin': margin,
              'admission': {'status': 'passed', 'source_gate_before_candidate_design': True,
                            'initial_cash': 100000., 'ready_symbols': codes},
              'runtime': {'dates': sessions.strftime('%Y-%m-%d').tolist()}}
    parameters = {'symbols': codes, 'assets': codes, 'initial_cash': 100000.,
                  'window': {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())},
                  'features': ('credit_confirmation', 'hedge_break')}
    return values, parameters


def test_confirmation_features_keep_original_sample_and_publication_clock():
    values, parameters = inputs()
    original = values['signal_quotes'].copy(deep=True)
    prepared = trend.confirmation_inputs(values, **parameters)
    total = original.pivot(index='trade_date', columns='ts_code', values='total_return_index')
    total.index.name = None
    returns = total.pct_change(fill_method=None)
    broad = returns[['A']].mean(axis=1)
    pd.testing.assert_frame_equal(prepared['features']['hedge_break'],
                                  -returns.rolling(63, min_periods=40).corr(broad))
    expected_credit = (values['margin'].rzmre-values['margin'].rzche).rolling(20).sum()/1000.
    np.testing.assert_array_equal(prepared['features']['credit_confirmation']['B'], expected_credit)
    assert prepared['calendar'][0] < pd.Timestamp(parameters['window']['start'])
    pd.testing.assert_frame_equal(values['signal_quotes'], original)
    future = {**values, 'margin': pd.concat([values['margin'], pd.DataFrame([
        {'available_at': '2030-01-01', 'rzmre': 1e12, 'rzche': 0., 'rzye': 1.}])], ignore_index=True)}
    later = trend.confirmation_inputs(future, **parameters)
    pd.testing.assert_frame_equal(prepared['features']['credit_confirmation'],
                                  later['features']['credit_confirmation'])


@pytest.mark.parametrize('key', ['credit_confirmation', 'hedge_break'])
def test_confirmation_roles_preserve_original_receipts_and_last_formation(key):
    values, parameters = inputs()
    prepared = trend.confirmation_inputs(values, **parameters)
    window = parameters['window']
    original = native.trend_confirmation(prepared, key=key, **window)
    for direction, role in [(1, 'candidate'), (0, 'control'), (-1, 'reverse')]:
        actual = trend.confirmation_allocation(prepared, key=key, direction=direction, **window)
        pd.testing.assert_frame_equal(actual.targets[role], original.targets[role], check_exact=True)
        pd.testing.assert_frame_equal(actual.receipts[role], original.receipts[role], check_exact=True)
        assert actual.decisions.equals(original.decisions)
        assert actual.decisions[-1] == pd.Timestamp(window['end'])
        assert actual.details[role]['decision_mode'] == 'declared_target_policy'


def test_confirmation_rejects_duplicate_quotes_and_wrong_execution_scope():
    values, parameters = inputs()
    duplicate = {**values, 'signal_quotes': pd.concat([values['signal_quotes'], values['signal_quotes'].iloc[:1]])}
    with pytest.raises(SignalError, match='duplicate historical'):
        trend.confirmation_inputs(duplicate, **parameters)
    with pytest.raises(SignalError, match='capital or assets'):
        trend.confirmation_inputs(values, **{**parameters, 'initial_cash': 10000.})


def declared():
    from quant_research_signal_runtime import adapter
    values, parameters = inputs()
    references = {name: {'path': name, 'sha256': name+'-fixture'} for name in
                  ('admission', 'runtime', 'quotes', 'events', 'calendar', 'event_proofs', 'signal_quotes', 'margin')}
    values['admission']['runtime_ref'] = references['runtime']
    values['runtime']['sources'] = {name: references[name] for name in ('quotes', 'events', 'calendar', 'event_proofs')}
    values['quotes'] = pd.DataFrame({'trade_date': pd.to_datetime(values['runtime']['dates']),
                                   'ts_code': 'A', 'source_admitted': True, 'close': 10.})
    values.update(events=[], calendar={}, event_proofs={})
    view = AdmittedInput(values, references, ('synthetic historical confirmation',))
    definition = {'item_id': 'fixture', 'lane': 'trend_following', 'round_number': 42,
                  'mechanism': 'credit confirmation', 'hypothesis': 'fixture', 'falsifier': 'fixture',
                  'formula': 'credit confirmation', 'formula_key': 'trend_following:credit_confirmation:native-v1',
                  'sources': ['synthetic'], 'timing': '23:59 to next 09:30', 'universe': 'five synthetic families',
                  'comparison': 'control and reverse', 'historical_delta': 'none', 'holding_sessions': 5,
                  'minimum_effect': .01, 'max_volatility_increment': 0., 'max_drawdown_increment': 0.}
    spec = SignalSpec(definition, trend.confirmation_allocation,
                      {'key': 'credit_confirmation', 'direction': 1, **parameters['window']},
                      clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'},
                      roles=('candidate',), limitations=view.limitations,
                      preparation=trend.confirmation_inputs, preparation_parameters=parameters,
                      **adapter.specification_identity(view))
    return view, spec


def test_public_confirmation_validates_common_quotes_and_keeps_signal_sources_distinct():
    from quant_research.core.experiment import EvidenceError
    from quant_research_signal_runtime import trend_provider
    view, spec = declared()
    trend_provider._validated({'candidate': spec}, view)
    packet = {'scope': {'initial_cash': 100000., 'max_rows': 10000, 'max_sessions': 1000},
              'cohorts': {'fixture': {'references': view.references, 'roles': {'candidate': trend_provider._body(spec)},
                                     'base_accounts': {}}}}
    account = trend_provider.SignalTrend(packet, 'fixture', view, {'role': 'candidate'}, '.')
    assert account.sources['signal_quotes'] == view.references['signal_quotes']['sha256']
    assert account.sources['margin'] == view.references['margin']['sha256']
    assert 'signal_quotes' not in account.execution_sources and 'margin' not in account.execution_sources
    assert account.execution_sources['quotes'] == view.references['quotes']['sha256']
    view.values['runtime']['sources']['quotes'] = {'sha256': 'changed-common-quotes'}
    with pytest.raises(EvidenceError, match='execution lineage'):
        trend_provider._validated({'candidate': spec}, view)
