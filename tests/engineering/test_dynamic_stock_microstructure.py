import inspect
import json
import os
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import dynamic_stock_microstructure as signals
from quant_research_signal_runtime.dynamic_stock_round import prepare_cohort, verified_packet


FUNCTIONS = [signals.quiet_supply, signals.pullback, signals.cooling, signals.candle_recovery, signals.support_hold]


def panel(n=40):
    dates = pd.bdate_range("2014-01-01", periods=66)
    columns = [f"asset{i}" for i in range(n)]
    def frame(values):
        return pd.DataFrame(np.broadcast_to(values, (66, n)).astype(float).copy(), index=dates, columns=columns)
    i = np.arange(n)
    day = np.arange(66)[:, None]
    return dict(price=frame(100 + day * (1+i)/100), open=frame(10), close=frame(10),
                low=frame(9 - i/100), high=frame(11), amount=frame(100),
                turnover_rate=frame(i+1), circ_mv=frame(i+1),
                eligible=pd.Series(True, index=columns), buy_blocked_limit_up=pd.Series(False, index=columns))


def select(fn, data, control=False, prior=(), **opts):
    fields = {k: v for k, v in data.items() if k in inspect.signature(fn).parameters}
    return set(fn(**fields, prior=prior, control=control, **opts))


def test_quiet_nested_quantiles_and_complete_turnover():
    d = panel()
    assert select(FUNCTIONS[0], d, slots=40) == {f"asset{i}" for i in range(8)}
    d["turnover_rate"].iloc[-20, 0] = 0
    assert select(FUNCTIONS[0], d, True, slots=40) == {f"asset{i}" for i in range(1, 17)}


def test_pullback_priority_with_backfill_and_blocked_buffer():
    d = panel(5)
    d["price"].iloc[-1, 0] = 99
    d["amount"].iloc[-5:, 0] = 80
    assert select(FUNCTIONS[1], d, slots=2) == {"asset0", "asset4"}
    assert select(FUNCTIONS[1], d, True, slots=2) == {"asset4", "asset3"}
    d["buy_blocked_limit_up"].iloc[1] = True
    assert select(FUNCTIONS[1], d, prior={"asset1"}, slots=2) == {"asset1", "asset0"}


def test_cooling_and_common_ohlc_validity():
    d = panel()
    d["turnover_rate"].iloc[-5:] *= np.linspace(.5, 1, 40)
    assert select(FUNCTIONS[2], d, slots=40) == {f"asset{i}" for i in range(8)}
    d["open"].iloc[-1, 0] = 20
    assert "asset0" not in select(FUNCTIONS[2], d, True, slots=40)


def test_same_day_recovery_and_flat_candle():
    d = panel()
    fields = [d[k] for k in ("open", "high", "low", "close")]
    amplitude, recovery = signals._ohlc(*fields)
    assert recovery.iloc[-1, 2] == pytest.approx(.102)
    assert amplitude.iloc[-1, 2] == pytest.approx(.202)
    for field in fields:
        field.iloc[-1, 2] = 10
    assert signals._ohlc(*fields)[1].iloc[-1, 2] == 0
    before = select(FUNCTIONS[3], d)
    for field in fields:
        field.iloc[::2] *= 4
    assert select(FUNCTIONS[3], d) == before


def test_wide_support_hold_and_zero_denominator():
    d = panel()
    prior = {"asset23"}
    d["buy_blocked_limit_up"].loc["asset23"] = True
    assert "asset23" in select(FUNCTIONS[4], d, prior=prior)
    assert "asset23" not in select(FUNCTIONS[4], d, True, prior)
    d["price"].iloc[-32, 23] = np.nan
    assert "asset23" not in select(FUNCTIONS[4], d, prior=prior)
    d["high"].iloc[-41:-11] = d["low"].iloc[-41:-11] = 10
    assert not select(FUNCTIONS[4], d, True)


@pytest.mark.parametrize("fn", FUNCTIONS)
@pytest.mark.parametrize("control", [False, True])
def test_blind_labels_calendar_and_boundaries(fn, control):
    d = panel()
    expected = select(fn, d, control, slots=3)
    rename = {k: f"blind{63-i}" for i, k in enumerate(d["eligible"].index)}
    world = {}
    for k, v in d.items():
        if isinstance(v, pd.DataFrame):
            v = v.iloc[:, ::-1].rename(columns=rename)
            v.index += pd.Timedelta(days=863)
        else:
            v = v.iloc[::-1].rename(index=rename)
        world[k] = v
    assert select(fn, world, control, slots=3) == {rename[k] for k in expected}
    for v in d.values():
        if isinstance(v, pd.DataFrame):
            v.iloc[:, :] = np.broadcast_to(v.iloc[:, :1].to_numpy(), v.shape)
    assert not select(fn, d, control, slots=3)


def test_gate1_cold_entry_pool_on_verified_packet():
    audit = json.loads(Path("reports/trend-r95-proposal-draft-20261209/feature-audit.json").read_bytes())
    source = {k: audit["source"][k] for k in ("bytes", "sha256")}
    if "BT_ARCHIVE_ROOT" not in os.environ:
        pytest.skip("requires frozen source archive")
    objects = Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256"
    def obj(digest):
        return objects / digest[:2] / digest[2:4] / digest
    halt = obj("e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359").read_bytes()
    assert sha256(halt).hexdigest() == "e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359"
    module_sha = sha256(Path(signals.__file__).read_bytes()).hexdigest()
    roles = {f"{i:02d}": dict(function=f"{fn.__module__}.{fn.__name__}", source_sha256=module_sha,
                              step=20, lookback=65 if i == 2 else 40, slots=6000)
             for i, fn in enumerate(FUNCTIONS, 1)}
    day = "2015-01-05"
    with verified_packet(obj(source["sha256"]), source, halt_adjudications=json.loads(halt)) as packet:
        _, grids, _ = prepare_cohort(packet, source, None, start=day, end=day, terminal_formation=True,
                                     roles=roles, face_values={})
        # Production starts the carry-forward history in September 2014.
        assert [len(grids[r][day]) for r in roles] == [90, 915, 143, 471, 218]
        # The audit also sees the last close before halts spanning that boundary.
        full_prefix = dict(roles, warm=dict(signal="equal", slots=5482, lookback=245, step=20))
        _, audit_grids, _ = prepare_cohort(packet, source, None, start=day, end=day,
                                          terminal_formation=True, roles=full_prefix, face_values={})
    widths = [len(audit_grids[r][day]) for r in roles]
    assert widths == [audit["representative"]["20150105"]["roles"][r]["buyable"] for r in roles]
    assert widths == [94, 955, 143, 478, 218]

