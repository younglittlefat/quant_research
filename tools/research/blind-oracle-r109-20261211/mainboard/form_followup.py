"""Build only the locked E4/E1/E2, matched controls and broad reference for O1."""
from contextlib import ExitStack
import json
from pathlib import Path
from shutil import copyfile
from types import SimpleNamespace
from zipfile import ZipFile
from io import BytesIO

import numpy as np
import pandas as pd

from audit_source import OUTPUT, REPORT, archive, artifact_file_identity, now, save
from form_targets import checked, digest, generate, observations
from ops.backtest_service.admit_research_orders import immutable
from ops.blind_oracle.stock_orders import ACTION_ADJUDICATIONS_EARLY, FACE_VALUES_EARLY, MARKET, packed_market
from quant_research_blind_oracle.adapters.market import cas_path, verified
from quant_research_blind_oracle.adapters.trend_mainboard import HALTS, HALTS_EARLY, STOCK, SUPPLEMENT, main_directory


WINDOWS = {"early":("2010-01-04","2017-12-29"), "recent":("2025-01-02","2026-12-07"),
           "continuous":("2020-01-02","2026-12-07")}
LOCKED = ("E4","E1","E2")


def stock_packet(h):
    path = OUTPUT / h
    if not path.exists():
        copyfile(cas_path(h), path)
    return checked(path, h)


def time_axis(p):
    return pd.to_datetime(pd.read_parquet(BytesIO(p.read("pool_width.parquet"))).trade_date).dt.strftime("%Y-%m-%d").tolist()


def form_window(name, endpoints, packets, members, calendars, halts, v1):
    start, end = endpoints
    source_ids = [SUPPLEMENT,STOCK] if name=="early" else [STOCK]
    calendar = sorted(d for h in source_ids for d in calendars[h])
    assert len(calendar)==len(set(calendar))
    begin, last = calendar.index(start), calendar.index(end)
    full = calendar[begin:last+1]
    warm = calendar[begin-64:begin]
    assert len(warm)==64
    sessions = warm+full[:-1]
    funded = set(full[:-1])
    codes = v1["universe"] if name=="v1-check" else sorted(set.union(*(members[h] for h in source_ids)))
    # The reference ranks traded amount on every twentieth formation and sizes by
    # trailing adjusted-price volatility. No portfolio valuation enters formation.
    prices, amounts, eligible = [], {}, {}
    base_days = set(full[:-1:20])
    def bars():
        for h in source_ids:
            scope = set(calendars[h])
            days = [d for d in sessions if d in scope]
            for d, frame in observations(packets[h],days,codes,halts[h],members=members[h] & set(codes),
                                         extra_columns=("adj_factor",)):
                listed = frame.listed.eq(True)
                prices.append((frame.close * frame.adj_factor).where(listed & frame.close.gt(0)).to_numpy(float))
                if d in base_days:
                    amounts[d] = frame.amount.where(listed).to_numpy(float)
                    known = frame.limit_state.eq("native") & frame.up_limit.notna() & frame.down_limit.notna()
                    exempt = frame.limit_state.eq("unrestricted") & frame.limit_evidence.isin(["ipo_first_five","winddown_first"])
                    eligible[d] = (listed & (known | exempt) & frame.close.gt(0) & frame.vol.gt(0) &
                        frame.suspend_state.isin(["no_event","resumption"]) & ~(known & frame.close.ge(frame.up_limit))).to_numpy(bool)
                yield d,frame
    grids,entries,audit = generate(bars(),codes,funded,roles=LOCKED)
    close = pd.DataFrame(np.stack(prices), index=sessions,columns=codes)
    vol = close.pct_change(fill_method=None).rolling(20,min_periods=3).std().loc[list(amounts)]
    liquid = pd.DataFrame.from_dict(amounts,orient="index",columns=codes).rank(axis=1,pct=True)
    valid = pd.DataFrame.from_dict(eligible,orient="index",columns=codes) & vol.gt(0)
    ranks = liquid.where(valid).rank(axis=1,ascending=False,method="max")
    weights = ((.95/(vol*np.sqrt(252))).clip(upper=1.) / 15).clip(upper=.10).where(ranks<=15,0.)
    base = {day:{s:float(x) for s,x in row[row>0].items()} for day,row in weights.iterrows()}
    grids["base"] = base
    if name=="v1-check":
        assert all(grid == v1["grids"][k] for k,grid in grids.items())
        return {k:digest(v) for k,v in grids.items()}
    target = dict(calendar=full, universe=codes, grids=grids)
    return target,entries,dict(**audit,warmup=warm,sessions=len(full),universe=len(codes),
        source_days={h:sum(d in set(calendars[h]) for d in sessions) for h in source_ids},
        counts_by_role={r:sum(e["definition"]==r for e in entries) for r in LOCKED},
        target_hashes={k:digest(v) for k,v in grids.items()})


def make_runtime(name,dates):
    market = json.loads(verified(MARKET).read_bytes())
    market.update(sessions=dates,start=dates[0],end=dates[-1])
    if name=="early":
        faces = json.loads(verified(FACE_VALUES_EARLY).read_bytes())
        assert faces["source_sha256"] == SUPPLEMENT and faces["market_sha256"] == MARKET
        assert not market["face_values"].keys() & faces["face_values"].keys()
        market["face_values"] |= faces["face_values"]
        for field,h in (("supplement_ref",SUPPLEMENT),("early_halts_ref",HALTS_EARLY),
                        ("early_face_values_ref",FACE_VALUES_EARLY),("early_action_adjudications_ref",ACTION_ADJUDICATIONS_EARLY)):
            market[field] = artifact_file_identity(OUTPUT/h if field=="supplement_ref" else verified(h))
    return market


def main():
    started = now()
    lock = json.loads((REPORT/"v1-ranking.json").read_bytes())
    assert tuple(lock["top3"])==LOCKED
    target_ref = json.loads((REPORT/"target-ref.json").read_bytes())
    v1 = json.loads(checked(OUTPUT/"v1-targets.json",target_ref["refs"]["v1-targets"]["sha256"]).read_bytes())
    result = dict(started=started,locked=list(LOCKED),v1_run=lock["run"],original_v1_code=target_ref["source_script"],
                  scripts={p.name:archive(p) for p in [Path(__file__),Path(__file__).with_name("form_targets.py")]},windows={})
    with ExitStack() as stack:
        packets = {h:stack.enter_context(ZipFile(stock_packet(h))) for h in (STOCK,SUPPLEMENT)}
        members = {h:set(main_directory(z)) for h,z in packets.items()}
        calendars = {h:time_axis(z) for h,z in packets.items()}
        assert calendars[SUPPLEMENT][-1]=="2013-12-31" and calendars[STOCK][0]=="2014-01-02"
        halts = {}
        for h,r in ((STOCK,HALTS),(SUPPLEMENT,HALTS_EARLY)):
            bundle=json.loads(verified(r).read_bytes())
            assert bundle["source_sha256"]==h
            halts[h]=[x for x in bundle["halt_intervals"] if x["adjudication_status"]=="resolved" and x["proven_full_session_halt"]]
            assert all(x["known_at"]<=x["start_date"]<=x["end_date"] for x in halts[h])
        result["v1_exact"] = form_window("v1-check",("2018-01-02","2024-12-31"),packets,members,calendars,halts,v1)
        for name,endpoints in WINDOWS.items():
            folder = OUTPUT / ("followup-"+name)
            folder.mkdir(exist_ok=True)
            prod,events,audit = form_window(name,endpoints,packets,members,calendars,halts,v1)
            refs = {}
            for label,value in (("targets",prod),("entries",events),("audit",audit)):
                path=folder/(label+".json")
                immutable(path,value)
                refs[label]=archive(path)
            runtime=make_runtime(name,prod["calendar"])
            path=folder/"market.json"
            immutable(path,runtime)
            refs["runtime"]=archive(path)
            result["windows"][name]=dict(refs=refs,start=endpoints[0],end=endpoints[1],sessions=audit["sessions"],
                universe=audit["universe"],warmup_start=audit["warmup"][0],warmup_end=audit["warmup"][-1],
                entries=audit["counts_by_role"],completed=now())
            save(REPORT/"followup-targets-ref.json",result)
            print(name,result["windows"][name],flush=True)
    result["finished"]=now()
    save(REPORT/"followup-targets-ref.json",result)
    print("manifest",archive(REPORT/"followup-targets-ref.json"),flush=True)


if __name__=="__main__":
    main()
