"""R101 pre-funding selector and frozen close-only census checks."""
import inspect
import json
import os
from collections import defaultdict
from functools import wraps
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import dynamic_stock_round as runtime
from quant_research_signals import dynamic_stock_r101 as s
from test_dynamic_stock_r100 import object_path

PROPOSAL = Path("reports/trend-r101-proposal-draft-20261209/proposal.md")
ARMS = (s.rebound_pullback, s.breadth_seats, s.long_pullback, s.turnover_contraction, s.downside_share)
CONTROLS = (s.rebound_control, s.breadth_control, s.long_control, s.contraction_control, s.downside_control)


def signed_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    assert sha256(raw).hexdigest() == "f7c3a7d04bea2392296f90ed3987be9a4ec4c41c2cabe732f4578475fb4a069f"
    assert sha256(PROPOSAL.read_bytes()).hexdigest() == "e3e38fe90b847fe265b0dc2d04c7a49be7793e8517fd08ddfb6d00f6fcb66004"
    return json.loads(raw)


def rules(audit, endpoints=False):
    roles = {}
    digest = sha256(Path(s.__file__).read_bytes()).hexdigest()
    for pair, arm, control in zip(sorted(audit["selector_designs"]), ARMS, CONTROLS):
        design = audit["selector_designs"][pair]
        for suffix, fn, params in [("", arm, {design["parameter"]: design["values"][1]}),
                                   ("C", control, {})] + ([
            ("W2L", arm, {design["parameter"]: design["values"][0]}),
            ("W2U", arm, {design["parameter"]: design["values"][2]})] if endpoints else []):
            roles["TS101-" + pair + suffix] = dict(function=fn.__module__ + "." + fn.__name__,
                source_sha256=digest, parameters=params, step=20, slots=5, lookback=80,
                listing_sessions=100, changes_only=True, prior_basis="previous_target")
    return roles


def expected(role, args):
    pair = role[6:8]
    ctrl = role.endswith("C")
    p = args["price"].where(lambda v: (v > 0) & np.isfinite(v))
    v = args["circ_mv"].iloc[-1]
    t = args["turnover_rate"].where(lambda v: (v > 0) & np.isfinite(v))
    t20 = t.tail(20).median(skipna=False)
    horizon = 80 if pair == "03" else 40
    if len(p) <= horizon:
        return set()
    drift = np.log(p.iloc[-1] / p.iloc[-1-horizon])
    elig = args["eligible"]
    valid = elig & np.isfinite(v) & (v > 0) & np.isfinite(t20) & np.isfinite(drift)
    small = valid & (v <= v[valid].quantile(.4)) & (drift > 0)
    entry = small & (t20 <= t20[small].quantile(.5))
    buy = entry & ~args["buy_blocked_limit_up"]
    k = 5
    if pair == "02" and not ctrl:
        n = elig.sum()
        if n == 0 or (elig & drift.notna()).sum() * 10 < n * 9:
            return set()
        k = min(5, int(5 * (((drift > 0) & elig).sum() / n / args["saturation_breadth"])))
    tiers = [buy]
    if pair in ("01", "02") or not ctrl:
        feature = np.log(p.iloc[-1] / p.iloc[-11])
        q = args.get("pullback_q", .25)
        if pair == "04":
            feature = t.tail(5).median(skipna=False) / t20
            q = args["contraction_q"]
        if pair == "05":
            r = np.log(p.tail(21).div(p.tail(21).shift())).iloc[1:]
            feature = -r.clip(upper=0).sum(skipna=False) / r.abs().sum(skipna=False).replace(0, np.nan)
            q = args["downside_q"]
        pref = feature <= feature[entry & np.isfinite(feature)].quantile(q)
        tiers = [buy & pref, buy & ~pref]
        if pair == "01" and not ctrl:
            rebound = np.log(p.iloc[-1] / p.iloc[-6]) >= args["rebound_floor"]
            tiers = [buy & pref & rebound, buy & pref & ~rebound, buy & ~pref]
    picks = set()
    for mask in tiers:
        if k <= 0:
            break
        vals = v[mask].sort_values()
        if len(vals) <= k:
            picks.update(vals.index)
        else:
            boundary = vals.iloc[k-1]
            picks.update(vals.index[vals < boundary] if vals.iloc[k] == boundary else vals.index[:k])
        k -= len(vals)
    return picks


def test_registration_and_peer_isolation():
    roles = rules(signed_audit())
    assert len({r["function"] for r in roles.values()}) == 10
    for pair, fn in zip(sorted(signed_audit()["selector_designs"]), CONTROLS):
        axis = signed_audit()["selector_designs"][pair]["parameter"]
        assert axis not in inspect.signature(fn).parameters
    assert set(runtime.stock_functions(roles)) == set(roles)


def test_coverage_and_floor():
    d = pd.Series([1.] * 4 + [-1.] * 5 + [np.nan])
    assert s._active_seats(d.index >= 0, d, 5, .65) == 3
    d.iloc[-2] = np.nan
    assert s._active_seats(d.index >= 0, d, 5, .65) == 0


@pytest.mark.parametrize("role,rule", rules(signed_audit(), endpoints=True).items())
def test_formula_invariance_and_missing(role, rule):
    rng = np.random.default_rng(101)
    idx = pd.bdate_range("2001-01-01", periods=82)
    cols = pd.Index([f"x{i}" for i in range(100)])
    p = pd.DataFrame(np.exp(np.cumsum(rng.normal(.003, .015, (82,100)), axis=0)), idx, cols)
    cap = pd.DataFrame(np.tile(np.arange(100)//2+1, (82,1)), idx, cols)
    turn = pd.DataFrame(rng.uniform(1, 2, (82,100)), idx, cols)
    p.iloc[70, :8] = np.nan
    p.iloc[75, 8:14] = np.nan
    turn.iloc[78, 22:24] = np.nan
    e = pd.Series(True, cols)
    blocked = ~e
    blocked.iloc[::11] = True
    fn = getattr(s, rule["function"].split(".")[-1])
    def args():
        return dict(price=p.iloc[:81], circ_mv=cap.iloc[:81], turnover_rate=turn.iloc[:81],
                    eligible=e, buy_blocked_limit_up=blocked, **rule["parameters"])
    a = args()
    picks = set(fn(**a))
    assert picks == expected(role,a)
    p.iloc[81] = np.nan
    assert picks == set(fn(**args()))
    mapping = {k:str(1437-i) for i,k in enumerate(cols)}
    b = {k:(v.iloc[:,::-1].rename(columns=mapping).set_axis(v.index + pd.Timedelta(days=863))
            if isinstance(v,pd.DataFrame) else v.iloc[::-1].rename(index=mapping)
            if isinstance(v,pd.Series) else v) for k,v in a.items()}
    assert set(fn(**b)) == {mapping[k] for k in picks}
    if role.startswith("TS101-03"):
        assert not fn(**dict(a,price=a["price"].iloc[1:]))
    if role in ("TS101-01C","TS101-02C"):
        assert picks == set(s.recent_pullback(**a,pullback_q=.25))
    if role in ("TS101-04C","TS101-05C"):
        assert picks == set(s.strict_breadth(**a,control=True))


@pytest.mark.skipif("BT_ARCHIVE_ROOT" not in os.environ, reason="requires frozen R96 source")
def test_signed_census():
    audit = signed_audit()
    refs = audit["frozen_inputs"]
    def metadata(key):
        raw = object_path(refs[key]).read_bytes()
        assert len(raw) == refs[key]["bytes"] and sha256(raw).hexdigest() == refs[key]["sha256"]
        return json.loads(raw)
    roles = rules(audit, endpoints=True)
    original = runtime.stock_functions
    seats = defaultdict(dict)
    def instrument(config):
        def wrap(role, fn):
            @wraps(fn)
            def observe(**args):
                selected = fn(**args)
                assert len(selected) == len(set(selected))
                assert set(selected) == expected(role, args)
                key = cohort, str(args["price"].index[-1].date())
                assert key not in seats[role]
                seats[role][key] = set(selected)
                return []
            return observe
        return {r:wrap(r,fn) for r,fn in original(config).items()}
    with runtime.verified_packet(object_path(refs["packet"]), refs["packet"],
            action_adjudications=metadata("action"), halt_adjudications=metadata("halt")) as packet:
        faces = metadata("face")
        for cohort, period in audit["cohorts"].items():
            with patch.object(runtime, "stock_functions", instrument):
                runtime.prepare_cohort(packet, refs["packet"], None, start=period["period"][0],end=period["period"][1],
                                       roles=roles,boards=["main"],face_values=faces)
    for pair, summary in audit["pair_summaries"].items():
        for level, role in summary["roles"].items():
            observed = seats[role]
            assert len(observed) == summary[level]["formation_count"]
            assert sum(map(len,observed.values())) == summary[level]["seats_total"]
            blind = audit["cash_start_2024_blind_span_activity"]
            assert [len(observed["cash_start_2024",day]) for day in blind["step20_formation_dates"]] == blind["arms"][pair][level]["seat_counts"]
            if level == "control":
                continue
            peer = "control" if level == "candidate" else "candidate"
            other = seats[summary["roles"][peer]]
            changes = [len(names ^ other[key]) for key,names in observed.items()]
            ref = summary["divergence"][level+"_vs_"+("control" if level=="candidate" else "primary")]
            assert sum(bool(n) for n in changes) == ref["different_formations"]
            assert sum(changes) == round(ref["mean_changed_seat_fraction"] * len(changes) * 10)
