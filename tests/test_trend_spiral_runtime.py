import json

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime.trend_spiral import TrendRoundAccount
from quant_research_backtest_service.trend_opening_policy import opening_policy


def account():
    days = pd.bdate_range('2024-01-02', periods=23)
    row = dict(ts_code='510300.SH', open=1., observed_open=1., close=1., pre_close=1.,
               high=1.01, low=.99, volume_shares=10000, up_limit=1.1, down_limit=.9,
               opening_halt=False, full_session_halt=False, valuation_only=False)
    quotes = pd.DataFrame([dict(row, trade_date=day) for day in days])
    a = TrendRoundAccount(quotes, [], days, ['510300.SH'], {}, opening_policy=opening_policy)
    targets = pd.DataFrame(.1, index=days, columns=['510300.SH'])
    details = dict(decision_mode='declared_target_policy', decisions=days[:-1:20])
    return a, targets, details


def test_normal_is_audited_and_fault_is_independent_cash_account():
    a, targets, details = account()
    tables, audit = a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='normal')
    assert audit == a.audit(tables, targets)
    assert tables['fills'].fill_quantity.iloc[0] == 10000
    suppressed = []
    def fault(day, symbol, buy):
        suppressed.append(day)
        return buy
    missed, audit = a.replay(targets, details, cost=1., delay=1, withdrawal=False,
                              account_id='missed', fault=fault)
    assert audit['status'] == 'passed'
    assert missed['fills'].empty
    assert missed['daily_account'].reported_nav.eq(100000.).all()
    assert suppressed[0] == '2024-01-03'


def test_audit_reforms_strategy_not_only_balances():
    a, targets, details = account()
    tables, _ = a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='normal')
    row = json.loads(tables['decisions'].iloc[0].result_json)
    row['decision_model'] = 'different_policy'
    tables['decisions'].loc[0, 'result_json'] = json.dumps(row)
    with pytest.raises(EvidenceError, match='orders differ from the frozen strategy'):
        a.audit(tables, targets)


def test_replay_rejects_changed_formation_phase():
    a, targets, details = account()
    details['decisions'] = a.sessions[1::20]
    with pytest.raises(EvidenceError, match='formation calendar'):
        a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='bad')
