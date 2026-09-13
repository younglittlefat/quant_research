import numpy as np
import pandas as pd
import pytest

from quant_research.core.audit import audit_cash_account, audit_etf_account
from quant_research.core.experiment import EvidenceError
from quant_research.markets.book import CashMarket, TargetPolicy
from quant_research.markets.cash_account import replay, tax_rate
from quant_research.markets.etf_account import replay_account, DIVIDEND_COLUMNS


@pytest.mark.parametrize('cost_bps,fee,cash', [(5,49.5,950.5),(8,79.2,920.8),(13,128.7,871.3),(20,198.,802.)])
def test_native_etf_100k_integer_cash_with_frozen_cost_paths(cost_bps,fee,cash):
    days=pd.bdate_range('2024-01-02',periods=3)
    quotes={name:pd.DataFrame({'ETF':[10.]*3},index=days) for name in ['open','close','pre_close']}
    quotes['volume']=pd.DataFrame({'ETF':[1e8]*3},index=days)
    targets=pd.DataFrame({'ETF':[1.]*3},index=days)
    result=replay_account(targets,quotes,dividends=pd.DataFrame(columns=DIVIDEND_COLUMNS),
                          item_id='fixture',cost_bps=cost_bps,initial_cash=100000.,target_event_dates=days[:1])
    fills=result['order_ledger'].query('filled_shares > 0')
    assert fills.filled_shares.tolist()==[9900]
    assert fills.commission_cny.sum()==pytest.approx(fee)
    assert result['daily_equity'].iloc[-1].cash_cny==pytest.approx(cash)
    assert audit_etf_account(result,targets,quotes,initial_cash=100000.)['status']=='passed'


def market():
    days = pd.bdate_range("2024-01-02", periods=8)
    p = np.array([10., 10., 10., 9., 9., 9., 9., 9.])[:, None]
    arrays = {"open": p.copy(), "close": p.copy(), "pre_close": p.copy(), "volume": np.full_like(p, 1e8),
              "adv20": np.full_like(p, 1e9), "up_limit": p*1.1, "down_limit": p*.9}
    actions = [{"event_id": "cash1", "ts_code": "000001.SZ", "record_date": days[2], "ex_date": days[3],
                "pay_date": days[6], "pay_session": days[6], "cash_per_share": 1., "share_ratio": 0.,
                "share_available_date": days[3], "taxable_bonus_per_share": 0.}]
    return CashMarket(days, ["000001.SZ"], {"000001.SZ"}, arrays, actions, [], set(), {}, {})


def test_dividend_entitlement_survives_sale_and_cash_waits_until_pay_date():
    m = market()
    t = pd.DataFrame({"formation_date": [m.calendar[0], m.calendar[3]], "ts_code": ["000001.SZ"]*2, "target_weight": [.5, 0.]})
    result = replay(m, TargetPolicy(t), initial_cash=50000, start=m.calendar[0], end=m.calendar[-1])
    assert audit_cash_account(result, initial_cash=50000)["status"] == "passed"
    d = result["daily_equity"].set_index("trade_date")
    quantity = result["orders"].query("fill_quantity > 0").fill_quantity.sum()
    assert d.loc[m.calendar[3], "receivable_cny"] == quantity
    assert d.loc[m.calendar[4], "receivable_cny"] == quantity
    assert d.loc[m.calendar[6], "receivable_cny"] == 0
    assert result["tax_ledger"].tax_cny.sum() == pytest.approx(quantity*.2)
    broken = {k: v.copy() for k, v in result.items()}
    broken["daily_equity"].loc[4, "nav_cny"] += 1
    with pytest.raises(EvidenceError, match="NAV differs"):
        audit_cash_account(broken, initial_cash=50000)


def test_calendar_month_tax_boundaries():
    assert tax_rate("2024-01-31", "2024-02-29") == .2
    assert tax_rate("2024-01-31", "2024-03-01") == .1
    assert tax_rate("2024-01-31", "2025-01-31") == .1
    assert tax_rate("2024-01-31", "2025-02-01") == 0


def test_future_information_and_missing_held_price_fail_with_context():
    m = market()
    t = pd.DataFrame({"formation_date": [m.calendar[0]], "ts_code": ["000001.SZ"], "target_weight": [.5], "available_at": [m.calendar[1]]})
    with pytest.raises(EvidenceError, match="timing"):
        TargetPolicy(t)
    t = t.drop(columns="available_at")
    m.arrays["close"][2, 0] = np.nan
    with pytest.raises(EvidenceError, match="000001.SZ"):
        replay(m, TargetPolicy(t), start=m.calendar[0], end=m.calendar[-1])


def test_etf_split_cash_and_exit_reconcile():
    days = pd.bdate_range("2024-01-02", periods=8)
    code = "510300.SH"
    price = [10., 10., 5., 5., 4.8, 4.8, 4.8, 4.8]
    q = {f: pd.DataFrame({code: price}, index=days) for f in ("open", "close", "pre_close")}
    q["volume"] = pd.DataFrame({code: [1e8]*len(days)}, index=days)
    t = pd.DataFrame({code: [.5]*5+[0.]*3}, index=days)
    div = pd.DataFrame([{"event_id": "d", "ts_code": code, "record_date": days[3], "ex_date": days[4], "pay_date": days[7],
                         "cash_per_share": .2, "status": "confirmed", "action_type": "cash_dividend"}], columns=DIVIDEND_COLUMNS)
    split = [{"event_id": "s", "ts_code": code, "record_date": days[1], "effective_date": days[2], "known_date": days[0],
              "ratio": 2, "status": "confirmed", "source_uri": "fixture:issuer", "source_sha256": "a"*64}]
    r = replay_account(t, q, dividends=div, split_events=split, item_id="fixture", cost_bps=5, target_event_dates=days[[0, 5]])
    assert audit_etf_account(r, t, q, initial_cash=50000)["status"] == "passed"
    assert r["daily_equity"].iloc[6].position_count == 0
    assert r["daily_equity"].iloc[6].receivable_cny > 0
    assert r["daily_equity"].iloc[7].receivable_cny == 0
