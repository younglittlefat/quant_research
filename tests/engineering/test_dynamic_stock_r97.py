"""Gate-1 signal regressions, including the signed nine-grid cold census."""
import json
import os
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import dynamic_stock_r97 as r
from quant_research_signals.dynamic_stock_regime import quiet_expansion
from quant_research_signal_runtime import dynamic_stock_round as runtime
from test_dynamic_stock_regime import panel

ARMS = (r.cap_retention, r.strict_breadth, r.path_priority, r.candle_priority, r.activity_priority)
SLOTS = (8, 5, 6, 6, 5)


def test_priority_boundary_and_blocked_fallback():
    v = pd.Series([1., 1., 3., 4.])
    pref = pd.Series([True, True, False, False])
    assert r._priority(v, v.notna(), pref, 1) == []
    assert r._priority(v, v.index != 0, pref, 2) == [1, 2]


@pytest.mark.parametrize("fn,slots", zip(ARMS, SLOTS))
@pytest.mark.parametrize("control", [False, True])
def test_renamed_reversed_and_shifted(fn, slots, control):
    from inspect import signature
    data = panel(100)
    data["amount"] = data["open"].copy()
    def choose(world, prior):
        args = dict(world, slots=slots, prior=prior, control=control)
        return set(fn(**{k: args[k] for k in signature(fn).parameters if k in args}))
    ordinary = choose(data, ["x12"])
    assert len(ordinary) == slots
    rename = {x: str(313 - n) for n, x in enumerate(data["eligible"].index)}
    world = {k: (v.iloc[:, ::-1].rename(columns=rename) if isinstance(v, pd.DataFrame)
                 else v.iloc[::-1].rename(index=rename)) for k,v in data.items()}
    assert choose(world, [rename["x12"]]) == {rename[x] for x in ordinary}
    for v in data.values():
        if isinstance(v.index, pd.DatetimeIndex):
            v.index += pd.Timedelta(days=863)
    assert choose(data, ["x12"]) == ordinary


@pytest.mark.parametrize("field", ["open", "close", "amount"])
def test_missing_raw_candle_stays_nonpreferred(field):
    d = panel(40)
    d["amount"] = d["open"].copy()
    d[field].iloc[-5, 0] = np.nan
    from inspect import signature
    args = {k:v for k,v in d.items() if k in signature(r.candle_priority).parameters}
    assert r.candle_priority(**args, slots=1, control=False) == ["x1"]
    assert r.candle_priority(**args, slots=1, control=True) == ["x0"]


def test_frozen_cohort_cold_census(monkeypatch):
    if "BT_ARCHIVE_ROOT" not in os.environ:
        pytest.skip("requires frozen stock archive")
    audit = json.loads(Path("reports/trend-r97-proposal-draft-20261209/feature-audit.json").read_bytes())
    refs = audit["source_inputs"]
    objects = Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256"
    def obj(key):
        digest = refs[key]["sha256"]
        return objects / digest[:2] / digest[2:4] / digest
    def pack(key):
        data = obj(key).read_bytes()
        assert sha256(data).hexdigest() == refs[key]["sha256"]
        return json.loads(data)
    from inspect import getfile
    rules = {}
    for i, (fn, slots) in enumerate(zip(ARMS, SLOTS), 1):
        for control in (False, True):
            selector = quiet_expansion if i == 1 and control else fn
            role = f"{i:02d}" + ("C" if control else "")
            rules[role] = dict(function=selector.__module__ + "." + selector.__name__, control=control,
                               source_sha256=sha256(Path(getfile(selector)).read_bytes()).hexdigest(),
                               step=10 if i == 5 else 20, slots=slots, lookback=60, changes_only=True)
    original = runtime.SignalWindow.choose
    def observe(self, role, rule, fn, prior, **opts):
        seats = set(original(self, role, rule, fn, (), **opts))
        day = str(self.days[(self.count-1) % self.size])
        row = expected[day]
        assert len(seats) == row["arms"][role][2], (day, role)
        if role in ("02", "05", "05C"):
            assert bool(seats) == row["breadth"][2]
        actual[day, role] = seats
        return {}
    monkeypatch.setattr(runtime.SignalWindow, "choose", observe)
    with runtime.verified_packet(obj("packet"), refs["packet"], action_adjudications=pack("action"),
                                 halt_adjudications=pack("halt")) as packet:
        for cohort in audit["cohorts"].values():
            expected = {row["day"]: row for row in cohort["formation"]}
            actual = {}
            start, end = cohort["period"]
            runtime.prepare_cohort(packet, refs["packet"], None, start=start, end=end,
                                   roles=rules, boards=["main"], face_values={})
            for day, row in expected.items():
                for role in row["arms"]:
                    assert (day, role) in actual
                for role, tier in row["tiers"].items():
                    assert len(actual[day,role] ^ actual[day,role+"C"]) == tier[6]


def test_moderate_days_and_breadth_gate_apply_at_different_levels():
    from inspect import signature
    data = panel(100)
    data["amount"] = data["open"].copy()
    kwargs = {k:v for k,v in data.items() if k in signature(r.activity_priority).parameters}
    values = [32.] * 5
    for factor in [.5] * 5 + [1.5] * 5:
        values.append(np.mean(values[-5:]) * factor)
    amount = kwargs["amount"]
    amount.iloc[-15:, 0] = values
    assert r.activity_priority(**kwargs, slots=1, control=False) == ["x0"]
    amount.iloc[-1, 0] = 0.
    assert r.activity_priority(**kwargs, slots=1, control=False) == ["x1"]
    assert r.activity_priority(**kwargs, slots=1, control=False, min_moderate_days=4) == ["x0"]
    assert r.activity_priority(**kwargs, slots=1, control=True) == ["x0"]
    kwargs["price"].iloc[-1, 42:] = 1
    for control in (False, True):
        assert not r.activity_priority(**kwargs, slots=1, control=control)


def test_buffer_boundary_includes_blocked_prior_only_within_max_rank():
    d = panel(100)
    keys = ("price", "circ_mv", "turnover_rate", "eligible", "buy_blocked_limit_up")
    args = {k:d[k] for k in keys}
    args["buy_blocked_limit_up"].iloc[15:17] = True
    selected = r.cap_retention(**args, prior=["x15","x16"], control=False)
    assert "x15" in selected and "x16" not in selected
    args["circ_mv"].iloc[-1, 16] = args["circ_mv"].iloc[-1, 15]
    assert "x15" not in r.cap_retention(**args, prior=["x15"], control=False)


def test_required_passive_origin_fails_before_funding(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from ops.backtest_service import dynamic_etf_round, dynamic_stock_orders

    monkeypatch.setattr(dynamic_etf_round, "verified_passives", lambda *args, **kwargs: None)
    spec = dict(candidate_roles=["c"], base_roles=["b"], control_roles=["p"], roles={},
                require_passive_reuse=True, passive_references={"annual": {"run_id": "origin"}})
    with pytest.raises(ValueError, match="Required stock passive origin failed admission for annual"):
        dynamic_stock_orders.freeze_study(SimpleNamespace(root=tmp_path), None, spec, "annual", {}, {}, {})
    assert not list(tmp_path.iterdir())
