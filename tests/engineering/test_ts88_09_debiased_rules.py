"""U6/U7 controls used by the TS88 engineering audit."""
from functools import partial

import numpy as np
import pandas as pd

from quant_research.lanes.conformance import u6_ticker_rename_blind_test, u7_calendar_shift_blind_test
from quant_research_signals.model import SignalError
from quant_research_signals.trend_industrial_risk_allocation import trend_commodity_jump_cash_industrial_95
from quant_research_signals.trend_listed_industries import SYMBOLS, INDUSTRY_GROUPS
from ts88_09_debiased_rules import ROLES, form


def rename(view, mapping):
    for key in ('prices','observed','amount'):
        view[key] = view[key].rename(columns=mapping)
    view['industry_groups'] = {k:[mapping.get(c,c) for c in members]
                               for k,members in view['industry_groups'].items()}
    return view


def shift(view, days):
    delta = pd.Timedelta(days=days)
    for key in ('prices','observed','amount'):
        view[key].index += delta
    for key in ('sessions','decision_dates'):
        view[key] += delta
    return view


def blind_checks(view):
    rules = {'candidate_09':trend_commodity_jump_cash_industrial_95,
             **{r:partial(form,role=r) for r in ROLES}}
    result = {}
    for r, fn in rules.items():
        try:
            ticker = u6_ticker_rename_blind_test(fn,view,rename)
        except SignalError as exc:
            if str(exc) != 'listed industry pool differs from frozen 29-slot order':
                raise
            ticker = dict(status='named_universe_rejected', hardcoded_identifier=True, reason=str(exc))
        result[r] = {'U6':ticker,'U7':u7_calendar_shift_blind_test(fn,view,shift)}
    return result


def test_ts88_09_debiased_rules_pass_u6_u7():
    days = pd.bdate_range('2019-01-02',periods=430)
    rng = np.random.default_rng(88)
    prices = pd.DataFrame(np.exp(np.cumsum(rng.normal(.0007,.015,(len(days),len(SYMBOLS))),axis=0)),
                          index=days,columns=SYMBOLS)
    view = dict(prices=prices,amount=prices*100,observed=prices.notna(),sessions=days[-82:],
                decision_dates=days[-82:-1:20],industry_groups=INDUSTRY_GROUPS)
    evidence = blind_checks(view)
    assert evidence['candidate_09']['U6']['status']=='named_universe_rejected'
    for role in ROLES[2:]:
        assert not evidence[role]['U6']['hardcoded_identifier']
        assert not evidence[role]['U7']['hardcoded_calendar']
    assert form(view, ROLES[2]).eq(.5).any().any()
    assert form(view, ROLES[3]).eq(1).any().any()

