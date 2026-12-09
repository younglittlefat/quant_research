"""R103 pre-registration census and independent selector oracle."""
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
from quant_research_signals import dynamic_stock_r103 as s
from test_dynamic_stock_r100 import object_path

PROPOSAL = Path("reports/trend-r103-proposal-draft-20261209/proposal.md")


def signed_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    assert sha256(raw).hexdigest() == "d709e420c13dcdc85dce01f309ae9b59cc949110325aa38ec87719e21690b237"
    assert sha256(PROPOSAL.read_bytes()).hexdigest() == "49c8aaa106bfc82a8e3bfa6d7204adca86dcb1b7a2b199a6acb9fa2f512df815"
    return json.loads(raw)


def rules(audit, endpoints=False):
    roles = {}
    digest = sha256(Path(s.__file__).read_bytes()).hexdigest()
    for role, definition in audit["function_registry"].items():
        if not role.startswith("TS103-"):
            continue
        pair = audit["pair_summaries"][role.rstrip("C")]
        axis = pair["W2"]
        levels = [("", "primary")]
        if endpoints and not role.endswith("C"):
            levels.extend([("-W2-lower", "lower"), ("-W2-upper", "upper")])
        for suffix, level in levels:
            params = {} if role.endswith("C") else {axis["axis"]: axis[level]}
            roles[role + suffix] = dict(function=definition, source_sha256=digest,
                parameters=params, slots=pair["slots"], step=20, lookback=60, listing_sessions=100,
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
    k = 6 if pair == "02" else 5
    pool = valid & v.le(v[valid].quantile(.4))
    if pair == "04" and not ctrl:
        if not pool.any() or valid.sum() < .9 * eligible.sum():
            return set()
        k = int(5 * min(1, small.sum()/pool.sum()/args.get("breadth_saturation", .35)))
    ratio = t.tail(5).median(skipna=False) / t20
    ret = np.log(p.iloc[-1] / p.iloc[-11])
    def below(x, q):
        return x.le(x[entry & np.isfinite(x)].quantile(q))
    pb = below(ret, args.get("tail_q", .25))
    cv = below(ratio, .5 if pair == "03" else args.get("tail_q", .25))
    moves = np.log(p.tail(21) / p.tail(21).shift()).iloc[1:]
    tiers = [buy]
    if pair == "01" and not ctrl:
        tiers = [buy & (cv | pb), buy & ~(cv | pb)]
    if pair == "03":
        smooth = moves.abs().max(skipna=False).div(moves.abs().sum(skipna=False)).le(args.get("path_cutoff", .20))
        tiers = [buy & cv, buy & ~cv] if ctrl else [buy & cv & smooth, buy & cv & ~smooth, buy & ~cv]
    if pair == "04" or pair == "02" and ctrl:
        tiers = [buy & pb, buy & ~pb]
    if pair == "05" and not ctrl:
        vc = moves.tail(5).std(ddof=0, skipna=False) / moves.std(ddof=0, skipna=False)
        first = below(vc, args.get("vol_q", .25))
        tiers = [buy & first, buy & ~first]
    seats = set()
    def take(mask, count):
        vals = v[mask & ~v.index.isin(seats)].sort_values()
        if 0 < count < len(vals) and vals.iloc[count-1] == vals.iloc[count]:
            seats.update(vals.index[vals.lt(vals.iloc[count])])
        else:
            seats.update(vals.index[:count])
        return max(0, count-len(vals))
    if pair == "02" and not ctrl:
        quota = args.get("pb_seats", 3)
        k = take(buy & pb, quota) + take(buy & cv, 6-quota)
        tiers = [buy & pb, buy & cv, buy]
    for tier in tiers:
        k = take(tier, k)
    return seats


def test_registration_and_boundaries():
    roles = rules(signed_audit())
    assert len({r["function"] for r in roles.values()}) == 10
    assert set(runtime.stock_functions(roles)) == set(roles)
    for role, rule in roles.items():
        if role.endswith("C"):
            assert not {"contraction_q", "pullback_q", "breadth_saturation"} & set(inspect.signature(
                getattr(s, rule["function"].split(".")[-1])).parameters)
    v = pd.Series([1, 2, 3, 3, 5, 6, 7, 8, 9], index=list("abcdefghi"))
    mask = lambda names: v.index.isin(list(names))
    buy = v.gt(0)
    assert set(s._split(v, buy, mask("abcd"), mask("efg"), 6, 3)) == set("abefg")
    assert set(s._split(v, buy, mask("a"), mask("be"), 6, 3)) == set("abcdef")


@pytest.mark.parametrize("role,rule", rules(signed_audit(), True).items())
def test_formula_and_invariance(role, rule):
    rng = np.random.default_rng(103)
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
                if role in ("TS103-01C", "TS103-05C"):
                    assert group == set(s.strict_breadth(**args, control=True))
                if role == "TS103-04C":
                    assert group == set(s.recent_pullback(**args, pullback_q=.25))
                key = cohort, str(args["price"].index[-1].date())
                ref = by_day[key[1]]
                assert not any(x.startswith(("300","301","688","689")) for x in group)
                encoded = json.dumps(sorted(group), separators=(",", ":")).encode()
                assert sha256(encoded).hexdigest() == ref["cold_seat_set_sha256"][role], (role,key)
                assert len(group) == ref["seat_counts"][role]
                assert key not in seats[role]
                seats[role][key] = group
                return []
            return observe
        return {r:wrap(r,fn) for r,fn in original(config).items()}
    with runtime.verified_packet(object_path(refs["packet"]), refs["packet"],
            action_adjudications=metadata("action"), halt_adjudications=metadata("halt")) as packet:
        faces = metadata("face")
        for cohort, period in audit["cohorts"].items():
            by_day = {r["day"]: r for r in period["formation_rows"]}
            with patch.object(runtime, "stock_functions", instrument):
                runtime.prepare_cohort(packet, refs["packet"], None, start=period["period"][0],
                    end=period["period"][1], roles=roles, boards=["main"], face_values=faces)
    assert seats["TS103-01C"] == seats["TS103-05C"]
    for role, rows in seats.items():
        assert len(rows) == 235

