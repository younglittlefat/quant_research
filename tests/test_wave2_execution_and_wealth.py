import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.core.live_selection import nomination_decision_v2
from quant_research.markets import book, cash_account
from quant_research_signal_runtime.dividend_market import load_market


@pytest.mark.parametrize("code", ["600000.SH", "510880.SH", "511010.SH", "513100.SH"])
@pytest.mark.parametrize("opening", [9.6, 10.4])
@pytest.mark.parametrize("volume", [100000., 0., np.nan])
def test_u5_pre_open_parallel_world(tmp_path, opening, volume, code):
    days = pd.bdate_range("2024-01-02", periods=22)
    day = days[-1]
    stocks = {code} if code == "600000.SH" else set()
    pd.DataFrame({"cal_date": days}).to_parquet(tmp_path / "calendar.parquet")
    pd.DataFrame([dict(trade_date=day, ts_code=code, suspend_type="S",
                       suspend_timing="13:00-15:00")]).to_parquet(tmp_path / "suspensions.parquet")
    for name in ("etf_master", "stock_master"):
        pd.DataFrame(columns=["ts_code", "delist_date"]).to_parquet(tmp_path / (name + ".parquet"))
    quotes = pd.DataFrame(dict(trade_date=days, open=10., close=10., pre_close=10., volume=100000.,
                               up_limit=11., down_limit=9., amount=100000.))
    quotes.loc[quotes.index[-1], ["open", "close", "volume"]] = [opening, np.nan, volume]
    folder = tmp_path / "quotes_verified"
    folder.mkdir()
    quotes.to_parquet(folder / (code + ".parquet"))
    market = load_market(tmp_path, [code], stocks, [], [], opening_clock="pre_open_v2")
    assert (day, code) not in market.suspensions
    assert set(book.PreOpenQuote.__dataclass_fields__) == {"pre_close"}
    for weight, requested in [(0.5, 5000), (1., 10000)]:
        targets = pd.DataFrame([dict(formation_date=days[-2], ts_code=code, target_weight=weight)])
        result = cash_account.replay(market, book.TargetPolicy(targets), initial_cash=100500.,
                                     start=days[-2], end=day, opening_clock="pre_open_v2")
        order = result["orders"].iloc[0]
        assert order.requested_quantity == requested
        assert order.fill_quantity == (9600 if weight == 1 and opening > 10 else requested)
        view = market.pre_open_quote(day, code)
        kwargs = dict(allocation=100500. * weight, held=0, day=day, code=code, stock=code in stocks)
        cash_account.audit_pre_open_quantity(order.requested_quantity, view, **kwargs)
        with pytest.raises(EvidenceError, match="pre_open_quantity"):
            cash_account.audit_pre_open_quantity(int(100500. * weight / opening / 100) * 100, view, **kwargs)


def test_u8_etf_distribution_conserves_wealth():
    from quant_research.core.wealth import check_wealth_identity
    row = dict(prior_wealth=10000., ending_wealth=10000., quantity=1000,
               prior_price=10., price=9., distribution_per_share=1., security_type="etf")
    result = check_wealth_identity([row])
    assert (result["price_pnl"], result["etf_distribution"], result["wealth_delta"]) == (-1000., 1000., 0.)
    assert result["underlying_dividend"] == "unknown"
    assert check_wealth_identity([dict(row, etf_distribution=1000.)]) == result
    stock = dict(row, security_type="stock", ending_wealth=9490., cash_interest=20., fees=5., taxes=25.,
                 withdrawals=600., external_cashflow=100.)
    split = check_wealth_identity([stock])
    assert (split["direct_stock_dividend"], split["etf_distribution"], split["wealth_delta"]) == (1000., 0., -510.)
    with pytest.raises(EvidenceError, match="wealth_identity"):
        check_wealth_identity([dict(row, ending_wealth=11000.)])


def test_u8_fire_withdrawals_require_payment_by_due_date():
    from quant_research.core.wealth import verify_fire_withdrawal_schedule
    due = {"2024-01-02": 500., "2024-02-01": 600.}
    verify_fire_withdrawal_schedule(due, due)
    verify_fire_withdrawal_schedule({"2024-01-01": 500., "2024-02-01": 600.}, due)
    for payments in ({"2024-01-02": 499., "2024-02-01": 601.},
                     {"2024-01-03": 500., "2024-02-01": 600.}, {"2024-01-02": 500.},
                     {"2024-01-02": 1100.}):
        with pytest.raises(EvidenceError, match="fire_withdrawal_violation"):
            verify_fire_withdrawal_schedule(payments, due)


def test_u14_manual_receipt_prevents_nomination(tmp_path, monkeypatch):
    from ops.backtest_service import submit_orders
    from ops.backtest_service.formed_research_orders import check_stock_targets
    from ops.backtest_service.verify import verification_summary
    import json
    from pathlib import Path

    frozen = pd.DataFrame([dict(formation_date="2024-01-02", ts_code="600000.SH", target_weight=.5)])
    account = dict(sessions=["2024-01-02"], targets=frozen.to_dict("records"))
    check_stock_targets(account, frozen, "candidate", dividend=False)
    account["targets"][0]["target_weight"] = np.nextafter(.5, 1.)
    with pytest.raises(AssertionError):
        check_stock_targets(account, frozen, "candidate", dividend=False)

    # The client may relay the server classification but cannot attach its own proof.
    path = tmp_path / "input.json"
    source = Path(__file__).resolve().parents[1] / "rust/backtest-service/examples/order-input.json"
    raw = json.loads(source.read_bytes())
    path.write_text(json.dumps(raw))
    order = dict(trade_date=raw["sessions"][1], ts_code=raw["codes"][0], side="buy",
                 quantity=200, price={"rule": "market_open"})
    submitted = {}
    status = dict(formation_authenticated=False, limitations={"formation_unauthenticated": {"status": "confirmed"}})
    def server(endpoint, token, route, value, *, timeout):
        submitted.update(value)
        return status
    monkeypatch.setattr(submit_orders, "post", server)
    spec = dict(trial_id="u14", task_id="test", lane="stock", opening_clock="pre_open_v2",
                accounts=[dict(role="candidate", cohort="continuous", scenario="normal",
                               input_file=path.name, orders=[order])])
    assert submit_orders.register("", "", spec, tmp_path / "spec.json") == status
    assert "formation_authenticated" not in submitted
    assert submitted["inputs"]["input0"]["opening_clock"] == "pre_open_v2"
    assert submitted["accounts"][0]["orders"] == [order]

    manifest = dict(schema="qr-backtest-result-v2", evaluation=dict(qualification=status),
                    run_id="run", trial_id="u14", environment="engineering", build_sha256="b"*64,
                    accounts=[], artifact_ref={})
    receipt = verification_summary(manifest)
    candidate = dict(total_return=.6, max_drawdown=-.1, sessions=300)
    incumbent = dict(candidate, total_return=.2)
    pair = dict(candidate=candidate, control=incumbent)
    evidence = dict(noise_margin=.01, diagnostics_2020=dict(full_window=True,
                    flags={f"C{i}": "observed" for i in range(1, 11)}),
                    stress_checks=dict(cost_2x=pair, delay_1d=pair))
    decision = nomination_decision_v2(candidate, incumbent, receipt=receipt,
                                      formation_authenticated=True, **evidence)
    assert decision["reasons"] == ["formation_unauthenticated"]
    assert nomination_decision_v2(candidate, incumbent, receipt={"formation_authenticated": True},
                                  **evidence)["qualified"]
