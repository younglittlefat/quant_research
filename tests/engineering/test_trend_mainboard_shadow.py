import io
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.central import CentralStore
from quant_research_observatory import live
from quant_research_signal_runtime.dynamic_stock_round import (
    close_buy_blocked, listing_positions, projected_intervals, verified_packet,
)
from quant_research_signals.live import trend_mainboard_shadow as shadow


@pytest.mark.skipif(not os.environ.get("BT_ARCHIVE_ROOT"), reason="Requires frozen R99/R102 NAS objects")
def test_last_frozen_formation_matches_every_seat():
    store = CentralStore()
    reports = Path(__file__).resolve().parents[2] / "reports"
    expected = {}
    for task, roles in (("42f5b1855fb743cf92b3026089d89c32", ("TS99-01", "TS99-04")),
                        ("719aa7013ca248c19aeab476eb9ef2aa", ("TS102-01",))):
        manifest = json.loads((reports / f"research-{task}/identity-verifier.json").read_bytes())
        digest = manifest["cohorts"]["continuous_2020"]["grid"]["sha256"]
        raw = store.object_path(digest).read_bytes()
        assert sha256(raw).hexdigest() == digest
        grid = json.loads(raw)
        for role in roles:
            last = max(grid[role])
            assert last == "2026-11-11"
            expected[role.lower().replace("-", "_")] = grid[role][last]
    ref = manifest["inputs"]["packet"]
    halt = json.loads(store.object_path(manifest["inputs"]["halt_adjudications_ref"]["sha256"]).read_bytes())
    with verified_packet(store.object_path(ref["sha256"]), ref, halt_adjudications=halt) as packet:
        directory = {r["entity_id"]: r for r in projected_intervals(packet.intervals, ["main"])}
        names = pd.Index(directory)
        listings, positions = listing_positions(packet, directory, names)
        dates = [d for d in packet.calendar if d <= last][-61:]
        months = sorted({d[:7].replace("-", "") for d in dates})
        scope = (("main",), None)
        frames = dict(packet.aligned_days(months, dates[0], last, names, scope))
        pooled, offsets = packet.rebuilt_month(months[-1], names, 100, listings, positions, (*scope, 100))
        eligible = pd.Series(pooled[offsets[last]]["eligible"].copy(), index=names)
        def field(key):
            return pd.DataFrame({d: f[key].astype(float) for d, f in frames.items()}).T
        price = field("close") * field("adj_factor")
        halts = pd.DataFrame({d: f.suspend_state.eq("full_day") for d, f in frames.items()}).T
        panel = dict(price=price.mask(halts & price.isna(), price.ffill()), circ_mv=field("circ_mv"),
                     turnover_rate=field("turnover_rate"), eligible=eligible,
                     buy_blocked_limit_up=close_buy_blocked(frames[last]))
        for selector, seats in expected.items():
            actual, _ = shadow.decision(last, dates, panel, selector, anchor_date=last)
            assert actual == seats and len(actual) == 5
            assert frames[last].loc[list(actual), "st_state"].eq(0).all()
            assert not panel["buy_blocked_limit_up"].loc[list(actual)].any()
            assert all(directory[s]["board"] == "main" for s in actual)
        del frames, pooled


def snapshot(cash=1000.):
    return dict(as_of_date="2026-12-09", cash=cash, holdings={"A": {"cost_basis": 10., "shares": 1000}},
                metadata={"ledger_trade_count": 0, "source": "research_shadow_ledger"})


def test_sell_first_and_anonymous_lot_scaling():
    quotes = dict.fromkeys("ABC", dict(open=10., up_limit=11., down_limit=9., halted=False))
    orders = [dict(symbol=s, action="buy", shares=1000) for s in "BC"]
    orders.append(dict(symbol="A", action="sell", shares=1000))
    day = shadow.settle_shadow_day(snapshot(), orders, quotes, {"B": 11., "C": 9.}, {}, "2026-12-10")
    assert {s: h["shares"] for s, h in day["holdings"].items()} == {"B": 500, "C": 500}
    sale, buy = 9975., 5012.5
    cash = 1000. + sale * (1 - .00151) - 2 * buy * (1 + .00101)
    assert day["cash"] == pytest.approx(cash)
    assert day["total_value"] == pytest.approx(cash + 10000.)
    assert shadow.settle_shadow_day(day, orders, {}, {}, {}, "2026-12-10") == day


def test_dividend_limit_halt_and_hold_marks():
    quotes = {s: dict(open=p, up_limit=11., down_limit=9., halted=s == "C") for s, p in zip("ABC", (9., 11., 10.))}
    orders = [dict(symbol=s, action=a, shares=100) for s, a in zip("ABC", ("sell", "buy", "buy"))]
    day = shadow.settle_shadow_day(snapshot(), orders, quotes, {"A": 9.}, {"A": dict(cash_div=.1, stk_div=.1)}, "2026-12-10")
    assert (day["cash"], day["holdings"]["A"]["shares"], day["total_value"]) == (1100., 1100, 11000.)
    assert day["metadata"]["fills"] == []
    halted_day = shadow.settle_shadow_day(day, [], {"A": {"halted": True}}, {}, {}, "2026-12-11")
    assert halted_day["holdings"]["A"]["value"] == 9900. and halted_day["total_value"] == 11000.
    with pytest.raises(ValueError, match="shadow_close_missing"):
        shadow.settle_shadow_day(day, [], {"A": {"halted": False}}, {}, {}, "2026-12-11")


def test_formation_calendar():
    dates = pd.bdate_range("2026-12-09", periods=22)
    assert [i for i, d in enumerate(dates) if shadow.formation(d, dates)["rebalance_due"]] == [1, 21]


def test_observatory_queries_each_source(tmp_path, monkeypatch):
    config = {"strategies": [{"strategy_id": sid, "signal_level": level} for sid, level in
                             (("live", "production_signal"), ("paper", "research_shadow_signal"),
                              ("legacy", "research_shadow_signal"))]}
    monkeypatch.setattr(live.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(config).encode()))
    with closing(sqlite3.connect(tmp_path / "snapshot.db")) as db:
        db.execute("CREATE TABLE daily_signal_portfolio_snapshot(strategy_id,source,as_of_date,cash,total_value,"
                   "initial_capital,ledger_trade_count,metadata_json,updated_at,id)")
        db.execute("INSERT INTO daily_signal_portfolio_snapshot VALUES ('legacy','ths_portfolio_sync','2026-12-09',0,"
                   "1050,1000,0,'{}',0,0)")
        for sid in ("live", "paper"):
            for source, value in (("ths_portfolio_sync", 1100), ("research_shadow_ledger", 1200)):
                db.execute("INSERT INTO daily_signal_portfolio_snapshot VALUES (?,?, '2026-12-09',0,?,1000,0,'{}',0,0)",
                           (sid, source, value))
        class Store:
            @contextmanager
            def connection(self):
                yield self

            @contextmanager
            def cursor(self):
                yield self

            def execute(self, sql, params):
                self.rows = db.execute(sql.replace("%s", "?"), params)
                self.description = self.rows.description

            def fetchall(self):
                return self.rows.fetchall()

        view = live.fetch_live_daily(Store(), workspace=tmp_path)
        assert view["strategies"][0]["live"]["total_value"] == 1100
        assert [s["live"]["total_value"] for s in view["shadow_strategies"]] == [1200, 1050]
