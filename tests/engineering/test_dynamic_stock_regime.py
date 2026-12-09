import inspect
import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import dynamic_stock_regime as signals
from quant_research_signal_runtime import dynamic_stock_round as runtime


ARMS = [signals.quiet_expansion, signals.factor_switch, signals.breakout_support,
        signals.distributed_advance, signals.breadth_switch]


def test_proposal_pair_must_identify_its_frozen_control():
    from quant_research.continuity.formed_service_delivery import _stock_pair_row
    role = "TS96-01"
    row = "| TS96-01 / TS96-01C | 20 / 8 |"
    assert _stock_pair_row(row, role, [role + "C"])
    assert not _stock_pair_row(row, role, ["TS96-02C"])
    assert not _stock_pair_row(row.replace("01C", "02C"), role, [role + "C"])
    old = "| **TS95-01 / TS95-01C** quiet supply | 20 / 8 |"
    assert _stock_pair_row(old, "TS95-01", ["TS95-01-control"])


def panel(n=40):
    dates = pd.bdate_range("2001-01-01", periods=61)
    names = [f"x{i}" for i in range(n)]
    def frame(values):
        return pd.DataFrame(np.broadcast_to(values, (61, n)).astype(float).copy(), index=dates, columns=names)
    i = np.arange(n)
    return dict(price=frame(100 + np.arange(61)[:, None] * (1+i)/100), open=frame(10), close=frame(10),
                low=frame(9), high=frame(11), circ_mv=frame(i+1), turnover_rate=frame(1),
                eligible=pd.Series(True, index=names), buy_blocked_limit_up=pd.Series(False, index=names),
                market_factor=pd.Series(0., index=dates[1:]))


def choose(fn, data, control=False, prior=(), **opts):
    args = {k: v for k, v in data.items() if k in inspect.signature(fn).parameters}
    return set(fn(**args, prior=prior, control=control, **opts))


def test_expansion_and_breakout_support():
    d = panel()
    prior = {"x21"}
    for fn in (ARMS[0], ARMS[2]):
        assert "x21" in choose(fn, d, prior=prior)
    assert "x21" not in choose(ARMS[0], d, True, prior)
    assert "x21" in choose(ARMS[2], d, True, prior)
    d["price"].iloc[-55, 21] = 200
    assert "x21" not in choose(ARMS[0], d, prior=prior)
    assert "x21" not in choose(ARMS[2], d, prior=prior)
    assert "x21" in choose(ARMS[2], d, True, prior)
    d["price"].iloc[-55, 21] = 105
    d["price"].iloc[-41, 21] = 117
    assert "x21" not in choose(ARMS[2], d, prior=prior)


def test_factor_and_breadth_exit_and_boundaries():
    d = panel(100)
    d["market_factor"].iloc[:12] = np.nan
    assert choose(ARMS[1], d, prior={"x55"}) == {"x55", "x0", "x1", "x2", "x3"}
    d["market_factor"].iloc[12] = -.02
    assert not choose(ARMS[1], d, prior={"x55"})
    d["market_factor"].iloc[12] = np.nan
    assert not choose(ARMS[1], d, prior={"x55"})
    assert choose(ARMS[1], d, True, {"x55"})
    d["price"].iloc[-1, 43:90] = 1
    d["price"].iloc[-1, 90:] = np.nan
    assert choose(ARMS[4], d)
    d["price"].iloc[-1, 43] = np.nan
    assert not choose(ARMS[4], d, prior={"x0"})
    d["price"].iloc[-1, 43] = d["price"].iloc[-1, 42] = 1
    assert not choose(ARMS[4], d, prior={"x0"})
    assert choose(ARMS[4], d, True)


def test_distributed_path_priority():
    d = panel()
    d["price"].iloc[-1, 0] *= 1.5
    assert choose(ARMS[3], d, slots=1) == {"x7"}
    assert choose(ARMS[3], d, True, slots=1) == {"x0"}


@pytest.mark.parametrize("fn", ARMS)
@pytest.mark.parametrize("control", [False, True])
def test_identity_time_and_boundary_ties(fn, control):
    d = panel()
    prior = {"x21"}
    selected = choose(fn, d, control, prior, slots=2)
    assert selected
    rename = {name: f"anon{104-i}" for i, name in enumerate(d["eligible"].index)}
    world = {}
    for key, val in d.items():
        if isinstance(val, pd.DataFrame):
            world[key] = val.iloc[:, ::-1].rename(columns=rename)
        elif key == "market_factor":
            world[key] = val.copy()
        else:
            world[key] = val.iloc[::-1].rename(index=rename)
    assert choose(fn, world, control, [rename["x21"]], slots=2) == {rename[k] for k in selected}
    for key, val in d.items():
        if isinstance(val, pd.DataFrame) or key == "market_factor":
            val.index += pd.Timedelta(days=863)
    assert choose(fn, d, control, prior, slots=2) == selected
    for val in d.values():
        if isinstance(val, pd.DataFrame):
            val.iloc[:, :] = np.broadcast_to(val.iloc[:, :1].to_numpy(), val.shape).copy()
    assert not choose(fn, d, control, slots=2)


def test_packet_matches_frozen_widths_and_nonoverlapping_gate_counts(monkeypatch):
    if "BT_ARCHIVE_ROOT" not in os.environ:
        pytest.skip("requires frozen archive")
    audit = json.loads(Path("reports/trend-r96-proposal-draft-20261209/feature-audit.json").read_bytes())
    objects = Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256"
    def obj(key):
        digest = audit["inputs"][key]
        return objects / digest[:2] / digest[2:4] / digest
    def pack(key):
        data = obj(key).read_bytes()
        assert sha256(data).hexdigest() == audit["inputs"][key]
        return json.loads(data)
    ref = dict(sha256=audit["inputs"]["packet"], bytes=1469941968)
    module_hash = sha256(Path(signals.__file__).read_bytes()).hexdigest()
    rules = {str(i): dict(function=f"{fn.__module__}.{fn.__name__}", source_sha256=module_hash,
                          slots=6000, step=10 if i == 5 else 20, lookback=60, changes_only=True,
                          prior_basis="previous_target") for i, fn in enumerate(ARMS, 1)}
    rules["2"]["market_factor"] = "anonymous_equal_weight"
    counts = {role: [] for role in rules}
    original = runtime.SignalWindow.choose
    def observe(self, role, rule, fn, prior, **opts):
        counts[role].append(len(original(self, role, rule, fn, (), **opts)))
        return {}
    monkeypatch.setattr(runtime.SignalWindow, "choose", observe)
    with runtime.verified_packet(obj("packet"), ref, action_adjudications=pack("action"),
                                 halt_adjudications=pack("halt")) as packet:
        for cohort in ("early_2015_2019", "continuous_2020"):
            start, end = audit["cohorts"][cohort]["period"]
            runtime.prepare_cohort(packet, ref, None, start=start, end=end, roles=rules,
                                   boards=["main"], face_values={})
    assert [v[0] for v in counts.values()] == [93, 93, 189, 25, 93]
    for role, expected in [("2", (80, 145)), ("5", (162, 290))]:
        assert (sum(n > 0 for n in counts[role]), len(counts[role])) == expected


def test_native_empty_exit_locked_sale_and_reentry(tmp_path):
    from ops.backtest_service.dynamic_stock_orders import target_rows
    from quant_research_backtest_service.daily import daily_release
    from quant_research_signal_runtime.dynamic_stock_execution import account_binding, file_reference
    from test_dynamic_stock_engine import fixture, prices

    binary = daily_release() / "qr-backtest.exe"
    if not binary.exists():
        pytest.skip("installed native stock engine required")
    days = pd.bdate_range("2024-01-02", periods=6).strftime("%Y-%m-%d").tolist()
    quotes = prices(6, 2)
    quotes["open"][2, 0] = quotes["down_limit"][2, 0]
    market = fixture(tmp_path, days, ["A", "B"], lambda first, last: quotes[:, first:last], [])
    # The second consecutive OFF produces no event. The old stock remains locked
    # through the explicit exit and can be sold at the next target change.
    rows = target_rows({days[0]: {"A": .5}, days[1]: {}, days[3]: {"B": .5}})
    binding = account_binding(market, "normal", rows, days[0], days[-1], 2)
    path = tmp_path / "bindings.json"
    path.write_text(json.dumps([binding]), encoding="utf8")
    batch = json.loads(subprocess.check_output([binary, "inspect-stock-trend-batch",
        tmp_path / "market.zip", path, file_reference(path)["sha256"]]))
    orders = pd.DataFrame(batch["books"][0]["orders"])
    failed = orders.loc[(orders.trade_date == days[2]) & (orders.ts_code == "A")].iloc[0]
    assert failed.status == "stock_price_limit" and failed.fill_quantity == 0
    assert not orders.trade_date.eq(days[3]).any()
    reentry = orders.loc[orders.trade_date == days[4]].set_index("ts_code")
    assert reentry.loc["B", "fill_quantity"] > 0 and reentry.loc["A", "fill_quantity"] < 0
