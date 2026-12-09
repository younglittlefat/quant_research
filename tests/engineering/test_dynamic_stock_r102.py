"""R102 pre-registration census and independent selector oracle."""
from collections import Counter, defaultdict
from functools import wraps
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import inspect
import json
import os

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import dynamic_stock_round as runtime
from quant_research_signals import dynamic_stock_r102 as s
from quant_research_signals.dynamic_stock_r101 import _active_seats
from test_dynamic_stock_r100 import object_path

PROPOSAL = Path("reports/trend-r102-proposal-draft-20261209/proposal.md")


def signed_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    assert sha256(raw).hexdigest() == "d302f11c5e160418cc5cf3879f4134da5c82f52a1a55df5e5eff7f08e241ca0f"
    assert sha256(PROPOSAL.read_bytes()).hexdigest() == "df24560fd99fa5291d961642ae8a10019a08ad65d72fa0ae2211e41c43657e9d"
    return json.loads(raw)


def rules(audit, endpoints=False):
    roles = {}
    digest = sha256(Path(s.__file__).read_bytes()).hexdigest()
    for role, definition in audit["function_registry"].items():
        axis = audit["pair_summaries"][role[6:8]]["single_axis_W2"]
        levels = [("", "primary")]
        if endpoints and not role.endswith("C"):
            levels.extend([("W2L", "lower"), ("W2U", "upper")])
        for suffix, level in levels:
            params = {} if role.endswith("C") else {axis["parameter"]: axis[level]}
            roles[role + suffix] = dict(function=definition["function"], source_sha256=digest,
                parameters=params, slots=5, step=20, lookback=60, listing_sessions=100,
                changes_only=True, prior_basis="previous_target")
    return roles


def expected(role, args):
    pair = role[6:8]
    ctrl = role.endswith("C")
    p = args["price"].where(lambda x: x.gt(0) & np.isfinite(x))
    v = args["circ_mv"].iloc[-1]
    t = args["turnover_rate"].where(lambda x: x.gt(0) & np.isfinite(x))
    t20 = t.tail(20).median(skipna=False)
    drift = np.log(p.iloc[-1] / p.iloc[-41])
    eligible = args["eligible"]
    valid = eligible & np.isfinite(v) & v.gt(0) & np.isfinite(t20) & np.isfinite(drift)
    small = valid & v.le(v[valid].quantile(.4)) & drift.gt(0)
    entry = small & t20.le(t20[small].quantile(.5))
    buy = entry & ~args["buy_blocked_limit_up"]
    k = 5
    if pair == "04" and not ctrl:
        count = eligible.sum()
        if not count or (eligible & np.isfinite(drift)).sum() * 10 < count * 9:
            return set()
        k = int(5 * min(1, (eligible & drift.gt(0)).sum() / count / args.get("breadth_saturation", .35)))
    ratio = t.tail(5).median(skipna=False) / t20
    cq = args.get("contraction_q", .25)
    cv = ratio.le(ratio[entry & np.isfinite(ratio) & ratio.gt(0)].quantile(cq)) & ratio.gt(0)
    ret = np.log(p.iloc[-1] / p.iloc[-6 if pair == "05" else -11])
    pb = ret.le(ret[entry & np.isfinite(ret)].quantile(args.get("pullback_q", .25)))
    tiers = [buy]
    if pair == "01" and not ctrl or pair == "03" and ctrl:
        tiers = [buy & cv, buy & ~cv]
    elif pair == "02" and not ctrl:
        tiers = [buy & pb & cv, buy & pb & ~cv, buy & ~pb]
    elif pair == "03":
        tiers = [buy & cv & pb, buy & cv & ~pb, buy & ~cv]
    elif pair in ("02", "04") or pair == "05" and not ctrl:
        tiers = [buy & pb, buy & ~pb]
    seats = set()
    for tier in tiers:
        if k <= 0:
            break
        vals = v[tier].sort_values()
        if len(vals) > k and vals.iloc[k] == vals.iloc[k-1]:
            seats.update(vals.index[vals < vals.iloc[k]])
        else:
            seats.update(vals.index[:k])
        k -= len(vals)
    return seats


def test_registration_and_boundaries():
    roles = rules(signed_audit())
    assert len({r["function"] for r in roles.values()}) == 10
    assert set(runtime.stock_functions(roles)) == set(roles)
    for role, rule in roles.items():
        if role.endswith("C"):
            assert not {"contraction_q", "pullback_q", "breadth_saturation"} & set(inspect.signature(
                getattr(s, rule["function"].split(".")[-1])).parameters)
    d = pd.Series([1.] * 2 + [-1.] * 7 + [np.nan])
    assert _active_seats(d.index >= 0, d, 5, .35) == 2
    d.iloc[-2] = np.nan
    assert _active_seats(d.index >= 0, d, 5, .35) == 0
    value = pd.Series([1, 2, 2, 4])
    assert s._nested(value, value > 0, value <= 2, value == 1, 2) == [0]


@pytest.mark.parametrize("role,rule", rules(signed_audit(), True).items())
def test_formula_and_invariance(role, rule):
    rng = np.random.default_rng(102)
    dates = pd.bdate_range("2002-01-01", periods=62)
    cols = list("x"+str(i) for i in range(100))
    p = pd.DataFrame(np.exp(rng.normal(.003,.01,(62,100)).cumsum(0)), dates, cols)
    v = pd.DataFrame(np.tile(np.arange(100)//2+1,(62,1)), dates, cols)
    t = pd.DataFrame(rng.uniform(1,2,(62,100)), dates, cols)
    p.iloc[50,:8] = np.nan
    p.iloc[55,8:14] = np.nan
    t.iloc[59,22:24] = np.nan
    fn = getattr(s, rule["function"].split(".")[-1])
    e = pd.Series(True, cols)
    block = ~e
    block.iloc[::11] = True
    def args():
        return dict(price=p.iloc[:61], circ_mv=v.iloc[:61], turnover_rate=t.iloc[:61],
                    eligible=e, buy_blocked_limit_up=block, **rule["parameters"])
    a = args()
    picks = set(fn(**a))
    assert picks == expected(role, a)
    p.iloc[61] = np.nan
    assert picks == set(fn(**args()))
    names = {k: str(1934-i) for i,k in enumerate(cols)}
    shifted = {k:(x.iloc[:,::-1].rename(columns=names).set_axis(x.index+pd.Timedelta(days=863))
                  if isinstance(x,pd.DataFrame) else x.iloc[::-1].rename(index=names)
                  if isinstance(x,pd.Series) else x) for k,x in a.items()}
    assert set(fn(**shifted)) == {names[k] for k in picks}


@pytest.mark.skipif("BT_ARCHIVE_ROOT" not in os.environ, reason="requires frozen R96 source")
def test_signed_census():
    audit = signed_audit()
    refs = {name: {k: row[k] for k in ("bytes", "sha256")}
            for name, row in audit["frozen_inputs"].items()}
    def metadata(key):
        raw = object_path(refs[key]).read_bytes()
        assert len(raw) == refs[key]["bytes"] and sha256(raw).hexdigest() == refs[key]["sha256"]
        return json.loads(raw)
    roles = rules(audit, True)
    original = runtime.stock_functions
    seats = defaultdict(dict)
    def instrument(config):
        def wrap(role, fn):
            @wraps(fn)
            def observe(**args):
                chosen = fn(**args)
                group = set(chosen)
                assert len(group) == len(chosen) and group == expected(role, args)
                if role in ("TS102-01C", "TS102-05C"):
                    assert group == set(s.strict_breadth(**args, control=True))
                if role in ("TS102-02C", "TS102-04C"):
                    assert group == set(s.recent_pullback(**args, pullback_q=.25))
                key = cohort, str(args["price"].index[-1].date())
                assert key not in seats[role]
                seats[role][key] = group
                return []
            return observe
        return {r:wrap(r,fn) for r,fn in original(config).items()}
    with runtime.verified_packet(object_path(refs["packet"]), refs["packet"],
            action_adjudications=metadata("action"), halt_adjudications=metadata("halt")) as packet:
        faces = metadata("face")
        for cohort, period in audit["cohorts"].items():
            with patch.object(runtime, "stock_functions", instrument):
                runtime.prepare_cohort(packet, refs["packet"], None, start=period["period"][0],
                    end=period["period"][1], roles=roles, boards=["main"], face_values=faces)
    assert seats["TS102-01"] == seats["TS102-03C"]
    for pair, summary in audit["pair_summaries"].items():
        role = "TS102-" + pair
        primary = seats[role]
        for level,suffix in [("candidate",""), ("control","C"), ("W2_lower","W2L"), ("W2_upper","W2U")]:
            observed = seats[role + suffix]
            assert len(observed) == summary[level]["formation_count"]
            assert sum(map(len, observed.values())) == summary[level]["selected_seats_total"]
            sizes = Counter(map(len, observed.values()))
            assert all(sizes[int(k)] == n for k,n in summary[level]["active_seat_distribution"].items())
            if suffix:
                changes = [len(primary[k] ^ observed[k]) for k in primary]
                ref = summary["cold_seat_divergence"]["candidate_vs_" + level]
                assert sum(bool(n) for n in changes) == ref["different_formations"]
                assert sum(changes) == round(ref["mean_changed_seat_fraction"] * len(changes) * 10)
    for role, rows in audit["cash_start_2024_blind_span_activity"]["TS102-04_roles"].items():
        assert all(len(seats[role]["cash_start_2024", r["day"]]) == r["seats"] for r in rows)
