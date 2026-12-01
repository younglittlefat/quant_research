import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_paid_history import PaidStockHistory
from quant_research_signal_runtime import dividend_sector_features as runtime
from quant_research_signals.dividend_broader import POOL_ROLES


def test_paid_quarters_use_pay_date_current_share_units_and_visible_terms():
    calendar = pd.bdate_range("2018-01-01", "2023-03-31").strftime("%Y%m%d")
    close = pd.Series(10., index=calendar)
    fields = ["end_date", "record_date", "ex_date", "pay_date", "publication", "cash_per_share", "share_ratio", "conflict"]
    events = pd.DataFrame([
        ("20191231", "20200327", "20200330", "20200402", "20200301", 1., 0., False),
        ("20191231", "20200327", "20200330", "20200402", "20230301", 1.5, 0., False),
        ("20201231", "20210616", "20210617", "20210621", "20210601", 2., 0., False),
        ("20211231", "20220912", "20220913", "20221010", "20220901", 2., 0., False),
        ("20221231", "20230202", "20230203", "20230209", "20230201", 0., 1., False),
        ("20221231", "20221226", "20221227", None, "20230310", 1., 0., False),
    ], columns=fields)
    history = PaidStockHistory(close, close.shift(), None, events)
    def matrix(day):
        history.advance(day)
        return history.quarterly_payments(day, 2022)
    assert matrix("20230131") == ((0., 0., 0., 2.), (0., 2., 0., 0.), (0., 1., 0., 0.))
    assert matrix("20230301") == ((0., 0., 0., 1.), (0., 1., 0., 0.), (0., .5, 0., 0.))
    actual = matrix("20230302")
    assert actual[-1] == (0., .75, 0., 0.)
    assert tuple(map(sum, actual)) == history.annual_payments("20230302", 2022)
    assert matrix("20230313") is None


def test_named_bank_and_etf_use_same_63_sessions_with_asset_specific_event_terms(tmp_path, monkeypatch):
    calendar = pd.bdate_range("2019-11-01", periods=155).strftime("%Y%m%d")
    day, bank, base = calendar[-1], "601398.SH", runtime.BASE
    pd.DataFrame({"cal_date": calendar}).to_parquet(tmp_path / "calendar.parquet")
    quotes = tmp_path / "quotes_verified"
    quotes.mkdir()
    for code, price, cash in ((bank, 10., 1.), (base, 2., .2)):
        frame = pd.DataFrame({"ts_code": code, "trade_date": calendar, "close": price, "pre_close": price,
                              "volume": 100., "amount": 5500.})
        frame.loc[149, "pre_close"] -= cash
        if code == bank:
            frame.loc[138, "volume"] = 0.
            frame.loc[144, "pre_close"] -= .2
        frame.to_parquet(quotes / (code + ".parquet"))
    stock = pd.DataFrame([dict(ts_code=bank, imp_ann_date=calendar[146], end_date="20191231",
                               record_date=calendar[148], ex_date=calendar[149], pay_date=calendar[152],
                               cash_div_tax=1., stk_div=0., conflict=False)])
    fund = pd.DataFrame([dict(ts_code=base, publication=calendar[145], record_date=calendar[148],
                              ex_date=calendar[149], cash_per_share=.2, share_ratio=0., conflict=False)])
    panel = pd.DataFrame([dict(code=bank, sector="银行", price=10., yield_ttm=.025,
                               stable_yield=.021)]).set_index("code")
    seen = {}
    def collect(day, rows, *, daily_returns):
        seen.update(day=day, rows=rows, returns=daily_returns)
        return {"test": {bank: .1, base: .5}}
    monkeypatch.setattr(runtime, "sector_weights", collect)
    observer = runtime.SectorFormations(tmp_path, stock, fund)
    observer.observe(day, panel, pd.DataFrame(), dict.fromkeys(POOL_ROLES, {}))
    assert seen["rows"][0]["code"] == bank
    assert seen["rows"][0]["adv20"] == 5_500_000
    assert seen["rows"][0]["quarterly_dps"] == ((0.,) * 4,) * 3
    assert len(seen["returns"][bank]) == len(seen["returns"][base]) == 63
    for code in (bank, base):
        assert seen["returns"][code][149 - 92] == pytest.approx(.1)
    assert np.flatnonzero(np.isnan(seen["returns"][bank])).tolist() == [138-92, 139-92, 144-92]
    assert np.isfinite(seen["returns"][base]).all()
    assert observer.targets().target_weight.tolist() == [.1, .5]
