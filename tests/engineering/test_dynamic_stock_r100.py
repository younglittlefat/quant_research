"""R100 selection, signed cold census and metamorphic formation checks."""
import inspect
import json
import os
from functools import wraps
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import dynamic_stock_round as runtime
from quant_research_signals.dynamic_stock_r97 import strict_breadth
from quant_research_signals.dynamic_stock_r98 import recent_pullback
from quant_research_signals.dynamic_stock_r99 import peak_pullback
from quant_research_signals.dynamic_stock_r100 import (r100_r10_path_fusion, r100_dd20_path_fusion,
    r100_d60_pullback, r100_d60_strict_control)
from test_dynamic_stock_regime import panel

PROPOSAL = Path("reports/trend-r100-proposal-draft-20261209/proposal.md")
PROPOSAL_SHA = "c1c274d84d00a494210471dd976ce9e495f43e966804e5bb902b2022eff7d321"
AUDIT_SHA = "4716b767e0bca6b4b0c795543e5006359a847d01c399f6aef3df83109ab1e034"
ARMS = (r100_r10_path_fusion, peak_pullback, r100_dd20_path_fusion, recent_pullback, r100_d60_pullback)
CONTROLS = (recent_pullback, strict_breadth, peak_pullback, strict_breadth, r100_d60_strict_control)


def signed_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    assert sha256(raw).hexdigest() == AUDIT_SHA and sha256(PROPOSAL.read_bytes()).hexdigest() == PROPOSAL_SHA
    audit = json.loads(raw)
    for name, ref in audit["file_references"].items():
        assert sha256(Path(name).read_bytes()).hexdigest() == ref["sha256"]
    return audit


def rules(audit, *, endpoints=False):
    roles = {}
    for (role, pair), fn, peer in zip(sorted(audit["pair_config"].items()), ARMS, CONTROLS):
        for level, value in zip(("lower", "primary", "upper", "control"), [*pair["values"], None]):
            if not endpoints and level in ("lower", "upper"):
                continue
            control = level == "control"
            selector = peer if control else fn
            params = ({k:v for k,v in pair["control_options"].items() if k != "control"} if control
                      else {**pair["fixed"], pair["parameter"]: value})
            key = role + ({"primary": "", "control": "C"}.get(level, "-" + level))
            roles[key] = dict(function=selector.__module__ + "." + selector.__name__,
                              source_sha256=sha256(Path(inspect.getfile(selector)).read_bytes()).hexdigest(),
                              parameters=params, control=selector is strict_breadth, step=pair["step"], slots=pair["K"],
                              lookback=60, changes_only=True, prior_basis="previous_target")
    return roles


def object_path(ref):
    digest = ref["sha256"]
    return Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256" / digest[:2] / digest[2:4] / digest


def check_tiers(args, key, level, pair, census, selected):
    """Read back the signed disjoint tiers independently of the seat functions."""
    p = args["price"].where(lambda x: np.isfinite(x) & x.gt(0))
    v = args["circ_mv"].iloc[-1]
    t = args["turnover_rate"].tail(20).where(lambda x: np.isfinite(x) & x.gt(0)).median(skipna=False)
    drift = np.log(p.iloc[-1] / p.iloc[-61 if key.endswith("05") else -41])
    valid = args["eligible"] & np.isfinite(v) & v.gt(0) & np.isfinite(t) & np.isfinite(drift)
    small = valid & v.le(v[valid].quantile(.4)) & drift.gt(0)
    entry = small & t.le(t[small].quantile(.5))
    buy = entry & ~args["buy_blocked_limit_up"]
    if level == "control" and key.endswith(("02", "04", "05")):
        tiers = [buy]
    else:
        if key.endswith(("02","03")):
            feat = p.iloc[-1] / p.tail(20).max(skipna=False)
        else:
            feat = np.log(p.iloc[-1] / p.iloc[-11])
        q = args.get("dd_q", args.get("pullback_q", .25))
        pref = feat.le(feat[entry & np.isfinite(feat)].quantile(q))
        tiers = [buy & pref, buy & ~pref]
        if key.endswith(("01", "03")) and level != "control":
            move = np.log(p.tail(21) / p.tail(21).shift()).iloc[1:].abs()
            smooth = (move.max(skipna=False) / move.sum(skipna=False)).le(args["path_cutoff"])
            tiers = [buy & pref & smooth, buy & pref & ~smooth, buy & ~pref]
    widths = [int(mask.sum()) for mask in tiers]
    counts = [len(set(v.index[mask]) & set(selected)) for mask in tiers]
    assert (widths, counts) == (census[1], census[2])
    assert min(sum(widths), pair["K"]) - len(selected) == census[7]
    remaining = pair["K"]
    expected = set()
    for mask in tiers:
        if remaining <= 0:
            break
        values = v[mask]
        if len(values) <= remaining:
            expected.update(values.index)
        else:
            boundary = values.nsmallest(remaining).iloc[-1]
            take = values.le(boundary)
            if take.sum() > remaining:
                take = values.lt(boundary)
            expected.update(values.index[take])
        remaining -= len(values)
    assert expected == set(selected)


def test_signed_inputs():
    assert len(signed_audit()["cohorts"]) == 9
    from quant_research.continuity.formed_service_delivery import _stock_pair_row
    for role in signed_audit()["pair_config"]:
        row, = (s for s in PROPOSAL.read_text(encoding="utf8").splitlines() if s.startswith("| `" + role + " /"))
        assert _stock_pair_row(row, role, [role + "C"])
        assert not _stock_pair_row(row, role, ["TS100-06C"])


@pytest.mark.parametrize("fn", [*ARMS, strict_breadth, r100_d60_strict_control])
def test_u1_u6_u7(fn):
    data = {k:v for k,v in panel(100).items() if k in inspect.signature(fn).parameters}
    for v in data.values():
        if isinstance(v, pd.DataFrame):
            v.loc[v.index[-1] + pd.Timedelta(days=1)] = v.iloc[-1]
    def choose(frames):
        args = {k:(v.iloc[:61] if isinstance(v,pd.DataFrame) else v) for k,v in frames.items()}
        if fn is strict_breadth:
            args["control"] = True
        return set(fn(**args))
    original = choose(data)
    assert original
    data["price"].iloc[61:] = np.nan
    assert choose(data) == original
    rename = {k:f"asset_{333-i}" for i,k in enumerate(data["eligible"].index)}
    reversed_data = {k:(v.iloc[:,::-1].rename(columns=rename) if isinstance(v,pd.DataFrame)
                        else v.iloc[::-1].rename(index=rename)) for k,v in data.items()}
    assert choose(reversed_data) == {rename[k] for k in original}
    for v in data.values():
        if isinstance(v,pd.DataFrame):
            v.index = v.index + pd.Timedelta(days=863)
    assert choose(data) == original
    data["price"].iloc[60] = data["price"].iloc[0] * .5
    assert not choose(data)


def test_signed_census():
    if "BT_ARCHIVE_ROOT" not in os.environ:
        pytest.skip("requires the R96 frozen inputs")
    audit = signed_audit()
    refs = audit["frozen_inputs"]
    def metadata(key):
        raw = object_path(refs[key]).read_bytes()
        assert sha256(raw).hexdigest() == refs[key]["sha256"]
        return json.loads(raw)
    roles = rules(audit, endpoints=True)
    registered = runtime.stock_functions
    def instrument(configs):
        def wrap(role, fn):
            @wraps(fn)
            def observe(**args):
                selected = fn(**args)
                day = str(args["price"].index[-1].date())
                key = role[:8]
                level = "control" if role.endswith("C") else role[9:] or "primary"
                census = rows[day]["arms"][key][level]
                check_tiers(args, key, level, audit["pair_config"][key], census, selected)
                value = args["circ_mv"].iloc[-1]
                assert len(set(selected)) == len(selected) == census[3], (role, day)
                if selected:
                    np.testing.assert_allclose(value[selected].mean(), census[8], rtol=1e-12,
                                               err_msg=f"{role} {day} float cap")
                seen[day, key, level] = set(selected)
                return selected
            return observe
        return {r:wrap(r, fn) for r,fn in registered(configs).items()}
    with runtime.verified_packet(object_path(refs["packet"]), refs["packet"],
                                 action_adjudications=metadata("action"), halt_adjudications=metadata("halt")) as packet:
        faces = metadata("face")
        for cohort in audit["cohorts"].values():
            rows = {r["day"]:r for r in cohort["formations"]}
            seen = {}
            with patch.object(runtime,"stock_functions",instrument):
                runtime.prepare_cohort(packet,refs["packet"],None,start=cohort["period"][0],end=cohort["period"][1],
                                       roles=roles,boards=["main"],face_values=faces)
            for day,row in rows.items():
                for key, pair in row["arms"].items():
                    for level in ("lower","primary","upper"):
                        picks = seen[day,key,level]
                        ctrl = seen[day,key,"control"]
                        assert [len(picks-ctrl),len(ctrl-picks)] == pair[level][10:12]
                        assert bool(picks != seen[day,key,"primary"]) == bool(pair[level][14])


def test_peer_identities():
    declarations = rules(signed_audit())
    for role in signed_audit()["pair_config"]:
        assert declarations[role]["function"] != declarations[role+"C"]["function"]
    assert declarations["TS100-02"] == declarations["TS100-03C"]


@pytest.mark.parametrize("fn", [r100_d60_pullback, r100_d60_strict_control])
def test_sixty_session_warmup(fn):
    args = {k:v for k,v in panel(100).items() if k in inspect.signature(fn).parameters}
    assert fn(**args)
    args["price"] = args["price"].iloc[1:]
    assert fn(**args) == []


def test_fusion_missing_features_and_boundary_ties():
    from quant_research_signals.dynamic_stock_r100 import _fusion
    p = panel(8)["price"]
    p.iloc[:] = np.exp(np.linspace(0, 1, len(p)))[:,None] * np.ones((1,8))
    p.iloc[-4,2:4] = np.nan
    v = pd.Series([10.,10.,3.,4.,1.,2.,5.,6.], index=p.columns)
    feature = pd.Series([0.,0.,0.,0.,1.,1.,1.,np.nan], index=p.columns)
    def pick(slots):
        return set(_fusion(p,v,v.notna(),v.isna(),feature,.25,.20,slots))
    assert pick(1) == set()
    assert pick(3) == {"x0","x1","x2"}
    assert pick(5) == {"x0","x1","x2","x3","x4"}
    assert pick(8) == set(p.columns)
