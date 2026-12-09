"""Gate-2 readback against independently keyed source rows and the signed close census."""
from collections import deque
from functools import wraps
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import dynamic_stock_round as runtime
from quant_research_signals import dynamic_stock_r98 as signals

PROPOSAL = Path("reports/trend-r98-proposal-draft-20261209/proposal.md")
PROPOSAL_SHA = "4b3bfabef0fe060a18bf3cdb5c6a31de6a695c3afd2b8a606d90d3fabd9dae5b"
AUDIT_SHA = "5f4ea698afc4cf9fc206cc59592291f8906f46414298a3bbd34be77beffcf253"
FEATURES = ("price", "circ_mv", "turnover_rate")


def check(condition, label):
    if not condition:
        raise ValueError(label)


def frozen_audit():
    raw = PROPOSAL.with_name("feature-audit.json").read_bytes()
    check(sha256(raw).hexdigest() == AUDIT_SHA and
          sha256(PROPOSAL.read_bytes()).hexdigest() == PROPOSAL_SHA, "Gate-1 bytes differ")
    return json.loads(raw)


def check_source_codes(rows, owners):
    for field, value in (("daily", "close"), ("adj_factor", "adj_factor"),
                         ("daily_basic", "circ_mv"), ("daily_basic", "turnover_rate"),
                         ("stk_limit", "up_limit")):
        used = rows[value].notna() & rows.listed
        mapped = rows.loc[used, field + "_source_code"].map(owners)
        mismatch = mapped.ne(rows.loc[used, "entity_id"])
        if mismatch.any():
            row = rows.loc[mismatch[mismatch].index[0]]
            raise ValueError(f"{row.trade_date} {row.entity_id} {field} source {row[field + '_source_code']}")


class KeyedSource:
    """Derive feature bytes and membership from dated raw rows keyed by entity_id."""

    def __init__(self, packet):
        records = pd.DataFrame(packet.intervals)
        main = records[records.board.eq("main")]
        check(not main.ticker.str.startswith(("688", "689", "300", "301")).any(), "foreign board")
        check(not records.groupby("ticker").entity_id.nunique().gt(1).any(), "ambiguous source alias")
        self.names = pd.Index(main.entity_id.unique())
        check(len(self.names) == 3407, "Main Board directory width differs")
        self.positions = {d: i for i, d in enumerate(packet.calendar)}
        self.days = pd.to_datetime(packet.calendar)
        n = len(self.names)
        shape = (len(self.days), n)
        self.values = {k: np.full(shape, np.nan) for k in FEATURES}
        self.halted = np.zeros(shape, dtype=bool)
        self.eligible = np.zeros(shape, dtype=bool)
        self.blocked = np.ones(shape, dtype=bool)
        owners = dict(zip(records.ticker, records.entity_id))
        full = packet.prior_calendar
        listings = main.groupby("entity_id").listing.min().reindex(self.names)
        positions = np.searchsorted(full, listings.map(runtime.iso))
        amounts = deque(maxlen=20)
        columns = ["entity_id","ticker","trade_date","listed","ordinary_share","close","vol","amount",
                   "st_state","suspend_state","action_terms_known","up_limit","limit_state","limit_evidence",
                   "circ_mv","turnover_rate","adj_factor","daily_source_code","adj_factor_source_code",
                   "daily_basic_source_code","stk_limit_source_code"]
        for month in sorted({d[:7].replace("-", "") for d in packet.calendar}):
            raw = pd.read_parquet(BytesIO(packet.read("market/" + month + ".parquet")), columns=columns)
            raw = raw[raw.entity_id.isin(self.names)]
            check_source_codes(raw, owners)
            # Resolve a source ticker (including a provider's historical back-identifier)
            # to one entity, then authenticate the economic ticker effective that day.
            spans = raw.loc[raw.listed, ["entity_id","ticker","trade_date"]].merge(
                main[["entity_id","ticker","valid_from","valid_to"]], on=["entity_id","ticker"],
                how="left", validate="many_to_one")
            valid = spans.trade_date.ge(spans.valid_from) & spans.trade_date.lt(spans.valid_to.fillna("99999999"))
            check(valid.all(), f"dated ticker differs in {month}")
            for dt, subset in raw.groupby("trade_date", sort=True):
                day = runtime.iso(dt)
                i = self.positions[day]
                row = subset.set_index("entity_id", verify_integrity=True).reindex(self.names)
                listed = row.listed.eq(True)
                halted = row.suspend_state.eq("full_day") | (row.index.isin(packet.halts.get(day, ())) &
                            listed & row.close.isna() & row.vol.fillna(0).eq(0))
                self.halted[i] = (listed & halted & row.close.isna()).to_numpy()
                self.values["price"][i] = (row.close * row.adj_factor).where(listed & row.close.gt(0) & row.adj_factor.gt(0))
                for k in FEATURES[1:]:
                    self.values[k][i] = row[k].where(listed)
                self.blocked[i] = runtime.close_buy_blocked(row)
                amounts.append(np.where(halted, 0., row.amount.where(listed) * 1000))
                if len(amounts) == 20:
                    hist = np.asarray(amounts)
                    median = np.median(hist, axis=0)
                    valid = (listed & row.ordinary_share.eq(True) & row.vol.gt(0) & row.close.gt(0)
                             & row.amount.gt(0) & row.action_terms_known.eq(True) & row.st_state.eq(0)
                             & row.suspend_state.isin(["no_event","resumption"]) & ~halted
                             & (np.searchsorted(full,day) - positions + 1 >= 100)
                             & np.isfinite(median) & ((hist > 0).sum(0) >= 18)).to_numpy()
                    floor = max(20e6, np.quantile(median[valid], .20)) if valid.any() else 20e6
                    self.eligible[i] = valid & (median >= floor)

    def warm_prices(self, start, end):
        i = self.positions[start]
        month = self.days[max(0, i - 60)].to_period("M")
        first = self.days.searchsorted(month.start_time)
        price = self.values["price"][first:self.positions[end]+1].copy()
        for j in range(1, len(price)):
            halted = self.halted[first+j]
            price[j,halted] = price[j-1,halted]
        return first, price


def check_panels(args, owners, oracle, first, price, offset, prior, role):
    panel = args["price"]
    dates = panel.index - offset
    i = oracle.positions[str(dates[-1].date())]
    ids = pd.Index([owners[k] for k in panel.columns])
    cols = oracle.names.get_indexer(ids)
    positions = np.arange(i-len(dates)+1, i+1)
    check(ids.is_unique and (cols >= 0).all() and dates.equals(oracle.days[positions]), "feature identity/calendar")
    expected = oracle.eligible[i]
    check(set(ids) == (set(oracle.names[expected]) | prior), f"{role} {dates[-1]} eligibility or prior-only identity")
    np.testing.assert_array_equal(args["eligible"].index, panel.columns)
    np.testing.assert_array_equal(args["eligible"], expected[cols])
    np.testing.assert_array_equal(args["buy_blocked_limit_up"].index, panel.columns)
    np.testing.assert_array_equal(args["buy_blocked_limit_up"], oracle.blocked[i, cols])
    for k in FEATURES:
        actual = args[k]
        check(actual.columns.equals(panel.columns) and actual.index.equals(panel.index), f"{k} labels")
        correct = price[positions-first] if k=="price" else oracle.values[k][positions]
        np.testing.assert_array_equal(actual.to_numpy(), correct[:,cols], err_msg=f"{k} {role} {dates[-1]}")
    return i, cols


def verify_world(packet, spec, cohort, oracle, world, row_by_day, first, price, normal=None, factors=None):
    start, end = spec["periods"][cohort]
    names = oracle.names
    owners = ({f"blind_{i}": k for i,k in enumerate(names[::-1])} if world=="u6" else dict(zip(names,names)))
    offset = pd.Timedelta(days=863 if world=="u7" else 0)
    original = runtime.stock_functions
    actual = {}
    last = {}
    stats = dict(calls=0, feature_columns=0, prior_only=0, target_keys=0)
    def registered(roles):
        def wrap(role, fn):
            @wraps(fn)
            def verify(**args):
                prev = last.get(role,set())
                i,cols = check_panels(args, owners, oracle, first, price, offset, prev, role)
                selected = list(fn(**args))
                chosen = [owners[s] for s in selected]
                day = str(oracle.days[i].date())
                check(len(chosen)==len(set(chosen)) and set(chosen)<=set(names[oracle.eligible[i]]), f"bad target {role}/{day}")
                if "prior" in args:
                    check({owners[k] for k in args["prior"]}==prev, "prior mismatch")
                arm=role[-3:] if role.endswith("C") else role[-2:]
                row=row_by_day[day]
                if arm=="05":
                    expected=row["shared_k5_control"]["selected"] if row["breadth"]["on_at_cutoff_pct"]["25"] else 0
                    census=None
                elif arm.endswith("C"):
                    census=row["02C"] if arm=="02C" else row["shared_k5_control"]
                else:
                    census=row[arm][{"01":"40/80","02":"25","03":"5","04":"50"}[arm]]
                if census is not None:
                    expected=census["selected"]
                    if chosen:
                        pick=names.get_indexer(chosen)
                        np.testing.assert_allclose(oracle.values["circ_mv"][i,pick].mean(),
                            census["mean_float_cap_cny_10k"],rtol=1e-11,atol=1e-8,err_msg=f"{role} {day} selected cap")
                check(len(chosen)==expected, f"{role} {day} signed seat count")
                if set(chosen)!=prev:
                    actual.setdefault(role,{})[day]=dict.fromkeys(chosen,1./roles[role]["slots"])
                last[role]=set(chosen)
                stats["calls"]+=1
                stats["feature_columns"]+=len(cols)*len(FEATURES)
                stats["prior_only"]+=int((~oracle.eligible[i,cols]).sum())
                return selected
            return verify
        return {r:wrap(r,fn) for r,fn in original(roles).items()}
    cutoff = {}
    with patch.object(runtime,"stock_functions",registered):
        _, grid, _ = runtime.prepare_cohort(packet,spec["packet"],None,start=start,end=end,roles=spec["roles"],
            face_values=spec["face_values"],boards=["main"],world=world,prefix_days="all",
            physical_targets=normal if world=="prefix" else None,expected_factors=factors if world=="prefix" else None,
            cutoff_factors=cutoff)
    check(stats["calls"]==10*len(row_by_day), f"{cohort}/{world} missing calls")
    for role, grid_by_day in grid.items():
        if role not in spec["base_roles"]:
            check(grid_by_day==actual.get(role,{}), f"{role} materialized alias")
        for day, weights in grid_by_day.items():
            check(set(weights)<=set(names[oracle.eligible[oracle.positions[day]]]), f"{role}/{day} materialization")
            stats["target_keys"]+=len(weights)
    return grid, cutoff, stats


def run_verifier(root):
    from ops.backtest_service.admit_research_orders import reference, immutable
    from ops.backtest_service.dynamic_etf_round import read
    audit=frozen_audit()
    spec=read(root/"protocol-freeze.json")
    objects=Path(os.environ["BT_ARCHIVE_ROOT"])/"quant_research/objects/sha256"
    def obj(k):
        ref=audit["frozen_inputs"][k]
        h=ref["sha256"]
        path=objects/h[:2]/h[2:4]/h
        field={"packet":"packet","action":"action_adjudications_ref","halt":"halt_adjudications_ref","face":"face_values_ref"}[k]
        check(reference(path)==ref==spec[field], f"source {k}")
        return path
    obj("face")
    receipts={}
    with runtime.verified_packet(obj("packet"), spec["packet"], action_adjudications=read(obj("action")),
                                 halt_adjudications=read(obj("halt"))) as packet:
        oracle=KeyedSource(packet)
        for cohort, census in audit["cohorts"].items():
            file=root/"studies"/(cohort+"-grid.json")
            expected=read(file)
            first,price=oracle.warm_prices(*spec["periods"][cohort])
            rows={r["day"]:r for r in census["formations"]}
            normal=factors=None
            worlds={}
            for world in ("normal","prefix","u6","u7"):
                grid,cutoffs,worlds[world]=verify_world(packet,spec,cohort,oracle,world,rows,first,price,normal,factors)
                check(grid==expected,f"{cohort}/{world} funded grid differs")
                if world=="normal":
                    normal,factors=grid,cutoffs
            receipts[cohort]=dict(worlds=worlds,grid=reference(file))
            print("Identity verified",cohort,flush=True)
    immutable(root/"identity-verifier.json",dict(proposal=PROPOSAL_SHA,audit=AUDIT_SHA,inputs=audit["frozen_inputs"],
        implementation=reference(Path(__file__)),protocol=reference(root/"protocol-freeze.json"),cohorts=receipts))


def test_composite_boundary_and_fallback():
    value=pd.Series([1.,2.,3.,4.,5.,6.,7.])
    share=pd.Series([1.,2.,3.,4.,6.,5.,np.nan])
    eligible=value.notna()
    assert signals.composite_seats(value,share,eligible,~eligible,5,.5)==[0,1,2,3]
    assert signals.composite_seats(value,share.where(value<4),eligible,~eligible,5,.5)==[0,1,2,3,4]


def test_alias_to_different_entity_rejected():
    frame=pd.DataFrame([dict(trade_date="20150105",entity_id="A",listed=True,close=5.,daily_source_code="B")])
    with pytest.raises(ValueError,match="A daily source B"):
        check_source_codes(frame,{"A":"A","B":"B"})


def test_one_ulp_must_not_split_equal_rank_sums():
    # 2017-10-19: (25+18)/380 and (17+26)/380 straddled the fifth seat.
    value = pd.Series(np.arange(1., 191.))
    share = value.copy()
    share.iloc[[17, 24]] = share.iloc[[24, 17]].to_numpy()
    share.iloc[[16, 25]] = share.iloc[[25, 16]].to_numpy()
    buyable = value.isin([1, 2, 3, 4, 17, 25])
    assert signals.composite_seats(value, share, value.notna(), ~buyable, 5, .5) == [0, 1, 2, 3]


def test_signed_inputs():
    audit=frozen_audit()
    assert len(audit["cohorts"])==9
    for module,ref in audit["runtime_program_identity"].items():
        path=Path("src",*module.split(".")).with_suffix(".py")
        assert sha256(path.read_bytes()).hexdigest()==ref["sha256"]


def test_materialized_identity():
    task=os.environ.get("QR_R98_IDENTITY_TASK")
    if not task:
        pytest.skip("requires the materialized R98 task")
    run_verifier(Path(task))


if __name__=="__main__":
    import sys
    run_verifier(Path(sys.argv[1]).resolve())

