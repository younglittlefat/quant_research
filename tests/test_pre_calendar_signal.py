"""A real signal just before funded NAV starts must survive T+1/T+2 checks."""
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.continuity.account_summary import summarize_account
from quant_research.continuity.implementation import prepare_check, inspect_participation
from quant_research.core.experiment import EvidenceError


def case():
    market = pd.bdate_range('2024-03-21', periods=8)
    days = market[2:]  # Monday account start, Friday signal is the preceding session.
    signal = market[1]
    targets = pd.DataFrame({'formation_date': [signal, days[2]], 'ts_code': 'A',
                            'target_weight': [0.5, 0.]})
    details = {'decisions': pd.DatetimeIndex([signal, days[2]]),
               'receipt': targets[['formation_date']].copy(),
               'implementation': {'version': 2, 'signal_start': str(signal.date()),
                                  'required_instruments': ['A'], 'participation': {'A': 'new_trade'}}}
    adapter = SimpleNamespace(lane='equity_market_neutral', market=SimpleNamespace(calendar=market))
    return adapter, targets, details, days, {'assets': ['A'], 'max_gross': 1., 'holding_sessions': [3, 3]}


def books(days, signal, delay):
    return {'daily_equity': pd.DataFrame({'trade_date': days, 'nav_cny': 100., 'cash_cny': 50.}),
            'positions': pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'position_after': 1.,
                                      'market_value': 50., 'pnl_contribution_cny': 0.}),
            'orders': pd.DataFrame({'trade_date': [days[delay-1]], 'formation': [signal],
                                   'ts_code': ['A'], 'fill_quantity': [1.]})}


@pytest.mark.parametrize('delay', [1, 2])
def test_prior_session_signal_keeps_first_trade_and_later_exit(delay):
    adapter, targets, details, days, scope = case()
    check = prepare_check(adapter, targets, details, days, scope)
    signal = pd.Timestamp(details['implementation']['signal_start'])
    assert check['decision_dates'][0] == str(signal.date())
    assert check['required_target_schedule']['A'][0] == [str(signal.date()), .5]
    assert check['pre_calendar_signal']['date'] == str(signal.date())
    tables = books(days, signal, delay)
    actual = inspect_participation(tables, check, delay)
    assert actual['status'] == 'passed' and actual['first_execution'] == str(days[delay-1].date())
    assert actual['required_instruments']['A']['holding_days'] == 3
    assert actual['required_instruments']['A']['new_signal_buys'] == 1
    # Residual inventory after the zero-target execution cannot prove participation.
    tables['positions'] = tables['positions'].iloc[2+delay:]
    assert inspect_participation(tables, check, delay)['status'] == 'failed'


@pytest.mark.parametrize('invalid', ['older', 'non_session', 'missing_market', 'missing_target',
                                     'missing_decision', 'calendar_gap', 'cadence', 'legacy'])
def test_pre_calendar_exception_requires_actual_adjacent_signal_evidence(invalid):
    adapter, targets, details, days, scope = case()
    if invalid in ('older', 'non_session'):
        day = pd.Timestamp('2024-03-21' if invalid == 'older' else '2024-03-24')
        details['implementation']['signal_start'] = str(day.date())
        details['decisions'] = pd.DatetimeIndex([day, days[2]])
        targets.loc[0, 'formation_date'] = day
    elif invalid == 'missing_market':
        del adapter.market
    elif invalid == 'missing_target':
        targets = targets.iloc[1:]
    elif invalid == 'missing_decision':
        details['decisions'] = details['decisions'][1:]
    elif invalid == 'calendar_gap':
        days = days.delete(1)
    elif invalid == 'cadence':
        scope['holding_sessions'] = [4, 4]
    elif invalid == 'legacy':
        details['implementation'].pop('version')
        details['implementation'].pop('participation')
    with pytest.raises(EvidenceError):
        prepare_check(adapter, targets, details, days, scope)


def test_prior_signal_summary_starts_with_first_execution_without_restarting_cash():
    adapter, targets, details, days, scope = case()
    check = prepare_check(adapter, targets, details, days, scope)
    tables = books(days, pd.Timestamp(details['implementation']['signal_start']), 2)
    summary = summarize_account(tables, {'initial_cash': 100., 'delay': 2, 'implementation_check': check})
    assert summary['periods']['full_cohort']['sessions'] == len(days)
    assert summary['periods']['new_rule']['start'] == str(days[1].date())
    assert summary['periods']['new_rule']['sessions'] == len(days)-1