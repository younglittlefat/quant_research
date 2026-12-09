"""R99 selection, signed cold census and metamorphic formation checks."""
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
from quant_research_signals.dynamic_stock_r99 import path_pullback, peak_pullback, short_pullback
from test_dynamic_stock_regime import panel

PROPOSAL = Path("reports/trend-r99-proposal-draft-20261209/proposal.md")
PROPOSAL_SHA = "9531278e6544ed1246be197769dc9a6ab1bda576ff1634623beb6d20b5d0a95c"
AUDIT_SHA = "776f73cd5a758e96135d7a5b1073e9dd4bc8ecb2c25c28c34fa11d7aa08262e5"
ARMS = (recent_pullback, short_pullback, peak_pullback, path_pullback, recent_pullback)


def signed_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    assert sha256(raw).hexdigest() == AUDIT_SHA and sha256(PROPOSAL.read_bytes()).hexdigest() == PROPOSAL_SHA
    audit = json.loads(raw)
    for name, ref in audit["file_references"].items():
        assert sha256(Path(name).read_bytes()).hexdigest() == ref["sha256"]
    return audit


def rules(audit, *, endpoints=False):
    roles = {}
    for (role, pair), fn in zip(sorted(audit["pair_config"].items()), ARMS):
        for level, value in zip(("lower", "primary", "upper", "control"), [*pair["values"], None]):
            if not endpoints and level in ("lower", "upper"):
                continue
            control = level == "control"
            selector = (recent_pullback if role == "TS99-04" else strict_breadth) if control else fn
            params = ({"pullback_q": .50} if role == "TS99-04" else {}) if control else {pair["parameter"]: value}
            key = role + ({"primary": "", "control": "C"}.get(level, "-" + level))
            roles[key] = dict(function=selector.__module__ + "." + selector.__name__,
                              source_sha256=sha256(Path(inspect.getfile(selector)).read_bytes()).hexdigest(),
                              parameters=params, control=control, step=pair["step"], slots=pair["K"],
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
    drift = np.log(p.iloc[-1] / p.iloc[-41])
    valid = args["eligible"] & np.isfinite(v) & v.gt(0) & np.isfinite(t) & np.isfinite(drift)
    small = valid & v.le(v[valid].quantile(.4)) & drift.gt(0)
    entry = small & t.le(t[small].quantile(.5))
    buy = entry & ~args["buy_blocked_limit_up"]
    if level == "control" and key != "TS99-04":
        tiers = [buy]
    else:
        if key == "TS99-03":
            feat = p.iloc[-1] / p.tail(20).max(skipna=False)
        else:
            feat = np.log(p.iloc[-1] / p.iloc[-6 if key == "TS99-02" else -11])
        q = .5 if key == "TS99-04" else args[pair["parameter"]]
        pref = feat.le(feat[entry & np.isfinite(feat)].quantile(q))
        tiers = [buy & pref, buy & ~pref]
        if key == "TS99-04" and level != "control":
            move = np.log(p.tail(21)).diff().iloc[1:].abs()
            smooth = (move.max(skipna=False) / move.sum(skipna=False)).le(args["path_cutoff"])
            tiers = [buy & pref & smooth, buy & pref & ~smooth, buy & ~pref]
    widths = [int(mask.sum()) for mask in tiers]
    counts = [len(set(v.index[mask]) & set(selected)) for mask in tiers]
    assert (widths, counts) == (census[3], census[4])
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
        assert not _stock_pair_row(row, role, ["TS99-06C"])


@pytest.mark.parametrize("fn", [*ARMS[:4], strict_breadth])
def test_u1_u6_u7(fn):
    data = {k:v for k,v in panel(100).items() if k in inspect.signature(fn).parameters}
    def choose(frames):
        args = {k:(v.iloc[:50] if isinstance(v,pd.DataFrame) else v) for k,v in frames.items()}
        if fn is strict_breadth:
            args["control"] = True
        return set(fn(**args))
    original = choose(data)
    assert original
    data["price"].iloc[50:] = np.nan
    assert choose(data) == original
    rename = {k:f"asset_{333-i}" for i,k in enumerate(data["eligible"].index)}
    reversed_data = {k:(v.iloc[:,::-1].rename(columns=rename) if isinstance(v,pd.DataFrame)
                        else v.iloc[::-1].rename(index=rename)) for k,v in data.items()}
    assert choose(reversed_data) == {rename[k] for k in original}
    for v in data.values():
        if isinstance(v,pd.DataFrame):
            v.index = v.index + pd.Timedelta(days=863)
    assert choose(data) == original
    data["price"].iloc[49] = data["price"].iloc[9] * .5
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
                key = role[:7]
                level = "control" if role.endswith("C") else role[8:] or "primary"
                census = rows[day]["pairs"][key][level]
                check_tiers(args, key, level, audit["pair_config"][key], census, selected)
                value = args["circ_mv"].iloc[-1]
                assert len(set(selected)) == len(selected) == census[5], (role, day)
                if selected:
                    np.testing.assert_allclose(value[selected].mean(), census[10], rtol=1e-12,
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
                for key, pair in row["pairs"].items():
                    for level in ("lower","primary","upper"):
                        picks = seen[day,key,level]
                        ctrl = seen[day,key,"control"]
                        assert [len(picks-ctrl),len(ctrl-picks)] == pair[level][12:14]
                        assert bool(picks != seen[day,key,"primary"]) == bool(pair[level][16])


def median_amounts(packet, oracle, wanted):
    from collections import deque
    from io import BytesIO
    trailing = deque(maxlen=20)
    result = {}
    for month in sorted({d[:7].replace("-", "") for d in packet.calendar}):
        fields = ["trade_date", "entity_id", "listed", "amount", "suspend_state", "close", "vol"]
        raw = pd.read_parquet(BytesIO(packet.read(f"market/{month}.parquet")), columns=fields)
        raw = raw[raw.entity_id.isin(oracle.names)]
        for date, group in raw.groupby("trade_date", sort=True):
            day = runtime.iso(date)
            row = group.set_index("entity_id", verify_integrity=True).reindex(oracle.names)
            halted = row.suspend_state.eq("full_day") | (row.index.isin(packet.halts.get(day, ())) &
                        row.close.isna() & row.vol.fillna(0).eq(0) & row.listed.eq(True))
            trailing.append(np.where(halted, 0., row.amount.where(row.listed.eq(True)) * 1000))
            if day in wanted:
                assert len(trailing) == 20
                result[day] = pd.Series(np.median(np.asarray(trailing),axis=0), index=oracle.names)
    return result


def verify_passive(grid, rule, oracle, medians, dates):
    assert set(grid) == set(dates[:-1:rule["step"]])
    previous = set()
    for day, weights in sorted(grid.items()):
        i = oracle.positions[day]
        eligible = oracle.eligible[i]
        allowed = eligible & (~oracle.blocked[i] | oracle.names.isin(previous))
        if rule["signal"] == "equal":
            expected = dict.fromkeys(oracle.names[allowed], 1./max(1,int(eligible.sum())))
        else:
            rank = medians[day].where(allowed).rank(ascending=False,method="max")
            expected = dict.fromkeys(rank.index[rank.le(rule["slots"])], 1./rule["slots"])
        assert weights == expected, day
        previous = set(weights)


def check_perturbation(packet,spec,dates,normal):
    through, end = dates[20], dates[41]
    aligned = packet.aligned_days
    def altered(*args):
        for day,frame in aligned(*args):
            if day > through:
                frame = frame.copy(deep=False)
                frame["circ_mv"] = -1.
            yield day, frame
    with patch.object(packet,"aligned_days",altered):
        _,shocked,_ = runtime.prepare_cohort(packet,spec["packet"],None,start=dates[0],end=end,
            roles=spec["roles"],boards=["main"],face_values=spec["face_values"])
    for role in normal:
        assert {d:w for d,w in shocked[role].items() if d<=through} == {d:w for d,w in normal[role].items() if d<=through}
    for role in spec["candidate_roles"]:
        assert any(d>through and w=={} for d,w in shocked[role].items())
        assert not any(d>through and d<end and w=={} for d,w in normal[role].items())
    return dict(through=through,end=end,field="circ_mv",changed_candidates=len(spec["candidate_roles"]))


def run_verifier(root):
    from test_dynamic_stock_r98 import KeyedSource, check_panels
    from ops.backtest_service.admit_research_orders import immutable, reference
    from ops.backtest_service.dynamic_etf_round import read
    from quant_research_signal_runtime.resource_governor import governed_batch
    audit=signed_audit()
    spec=read(root/"protocol-freeze.json")
    refs=audit["frozen_inputs"]
    for key, field in (("packet","packet"),("face","face_values_ref"),("halt","halt_adjudications_ref"),("action","action_adjudications_ref")):
        assert reference(object_path(refs[key])) == spec[field] == refs[key]
    records={}
    (root/"identity").mkdir(exist_ok=True)
    with governed_batch(root,"keyed_formation_identity",1,2<<30), runtime.verified_packet(
            object_path(refs["packet"]),refs["packet"],action_adjudications=read(object_path(refs["action"])),
            halt_adjudications=read(object_path(refs["halt"]))) as packet:
        oracle=KeyedSource(packet)
        wanted={r["day"] for c in audit["cohorts"].values() for r in c["formations"]}
        medians=median_amounts(packet,oracle,wanted)
        for cohort,census in audit["cohorts"].items():
            audit_rows={v["day"]:v["pairs"] for v in census["formations"]}
            start,end=spec["periods"][cohort]
            dates=[d for d in packet.calendar if start<=d<=end]
            source=root/"studies"/(cohort+"-grid.json")
            expected=read(source)
            first,price=oracle.warm_prices(start,end)
            records[cohort]=dict(grid=reference(source),worlds={})
            registered=runtime.stock_functions
            normal=factors=None
            for world in ("normal","prefix","u6","u7"):
                ids=oracle.names
                owners=({f"blind_{j}":k for j,k in enumerate(ids[::-1])} if world=="u6" else dict(zip(ids,ids)))
                offset=pd.Timedelta(days=863 if world=="u7" else 0)
                last={}
                actual={r:{} for r in spec["roles"] if r not in spec["base_roles"]}
                stats=dict(calls=0,prior_only=0,panel_columns=0,target_keys=0)
                def instrument(configs):
                    def wrap(role,fn):
                        @wraps(fn)
                        def observe(**args):
                            prev=last.get(role,set())
                            i,cols=check_panels(args,owners,oracle,first,price,offset,prev,role)
                            selected=fn(**args)
                            if world=="normal":
                                day=str(oracle.days[i].date())
                                key=role[:7]
                                level="control" if role.endswith("C") else "primary"
                                check_tiers(args,key,level,audit["pair_config"][key],audit_rows[day][key][level],selected)
                            keys=[owners[k] for k in selected]
                            assert len(keys)==len(set(keys)) and set(keys)<=set(ids[oracle.eligible[i] & ~oracle.blocked[i]])
                            if set(keys)!=prev:
                                actual[role][str(oracle.days[i].date())]=dict.fromkeys(keys,1./configs[role]["slots"])
                            last[role]=set(keys)
                            stats["calls"]+=1
                            stats["panel_columns"]+=len(cols)*3
                            stats["prior_only"]+=int((~oracle.eligible[i,cols]).sum())
                            return selected
                        return observe
                    return {r:wrap(r,fn) for r,fn in registered(configs).items()}
                cutoffs={}
                with patch.object(runtime,"stock_functions",instrument):
                    _,grid,_=runtime.prepare_cohort(packet,spec["packet"],None,start=start,end=end,roles=spec["roles"],
                        face_values=spec["face_values"],boards=["main"],world=world,prefix_days="all",cutoff_factors=cutoffs,
                        physical_targets=normal if world=="prefix" else None,expected_factors=factors if world=="prefix" else None)
                assert grid==expected and set(cutoffs)==set(dates[:-1:10])
                assert stats["calls"]==sum(2*len(r["pairs"]) for r in census["formations"])
                for role,formed in grid.items():
                    if role in spec["base_roles"]:
                        verify_passive(formed,spec["roles"][role],oracle,medians,dates)
                    else:
                        assert formed==actual[role]
                    stats["target_keys"]+=sum(map(len,formed.values()))
                records[cohort]["worlds"][world]=stats
                if world=="normal":
                    normal,factors=grid,cutoffs
            records[cohort]["U1"]=check_perturbation(packet,spec,dates,normal)
            immutable(root/"identity"/(cohort+".json"),dict(protocol=reference(root/"protocol-freeze.json"),
                implementation=reference(Path(__file__)),cohort=cohort,**records[cohort]))
            print("Identity verified",cohort,flush=True)
    immutable(root/"identity-verifier.json",dict(proposal=PROPOSAL_SHA,audit=AUDIT_SHA,inputs=refs,program=spec["program"],
        build_sha256=spec["build_sha256"],period=reference(root/"period-plan.json"),roles=spec["roles"],
        implementation=reference(Path(__file__)),keyed_source=reference(Path(inspect.getfile(KeyedSource))),
        protocol=reference(root/"protocol-freeze.json"),cohorts=records))


def test_path_tiers_boundary_tie_and_missing_history():
    from quant_research_signals import dynamic_stock_r99 as r
    p = panel(8)
    price = p["price"]
    price.iloc[:] = np.exp(np.linspace(0, 1, len(price)))[:, None] * np.ones((1,8))
    price.iloc[-1, :4] = price.iloc[-1, :4] * .98
    # Missing interior close keeps the endpoint preference but forces the second tier.
    price.iloc[-4, 2:4] = np.nan
    value = pd.Series([10.,10.,3.,4.,1.,2.,5.,6.],index=price.columns)
    entry = value.notna()
    def select(k, blocked):
        return r.path_pullback(price, p["circ_mv"], p["turnover_rate"], entry, blocked, slots=k)
    with patch.object(r,"_core",return_value=(value,None,None,None,entry)):
        assert select(1,~entry) == []
        assert set(select(3,~entry)) == {"x0","x1","x2"}
        assert set(select(5,~entry)) == {"x0","x1","x2","x3","x4"}
        assert set(select(4,value.index.isin(["x0"]))) == {"x1","x2","x3","x4"}
