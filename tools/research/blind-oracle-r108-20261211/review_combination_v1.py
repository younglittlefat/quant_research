"""Read verified V1 books, reconcile five matched roles, then lock the three finalists."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd

from combination_v1 import (ACCEPTED, BASE, BUILD, FREEZE, REPORT, ROOT, SCENARIOS, V1, ServiceClient,
                            check_input, file_reference, frame_for, immutable, load, put, reader_for,
                            record, stage1, store_for, validate_tables, verified)


def prior_module():
    path = ROOT/"tools/research/blind-oracle-r107-20261211/review_a_accounts.py"
    spec = spec_from_file_location("r107_review",path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R107 = prior_module()


def review_cell(store, reader, cell, v, frozen, grid, template):
    ex = v["verified_plan"]["execution"]
    role, sc = cell["role"],cell["scenario"]
    assert v["verified_plan"]["definition_sha256"] == cell["definition_sha256"]
    assert ex["admission_ref"] == cell["admission_ref"] and ex["formation_contract"] == "aer_reconstruction"
    a, = [r for r in v["accounts"] if (r["role"],r["scenario"],r["cohort"]) == (role,sc,"blind_vault")]
    binding, = [r for r in ex["accounts"] if (r["role"],r["scenario"],r["cohort"]) == (role,sc,"blind_vault")]
    assert binding["input_ref"] == cell["input_ref"] and binding["orders_ref"] == cell["orders_ref"]
    decl = reader.json(ex["admission_ref"])
    assert decl["formation_ref"] == cell["formation_ref"] and decl["market_ref"] == frozen["source_market_ref"]
    assert decl["strategy_ref"] == cell["strategy_ref"] and decl["accounts"] == ex["accounts"]
    assert reader.json(decl["strategy_ref"])["grids"][role] == grid
    proof = reader.json(decl["formation_ref"])
    assert proof["order_formation_build"] == BUILD
    src = reader.json(binding["input_ref"])
    days = template["account"]["sessions"]
    frame = frame_for(grid,days,frozen["universe"])
    check_input(src,template,grid,frame,role,sc)
    assert validate_tables(reader,grid,frame,proof["roles"][role]) == cell["formation_tables"]
    tables = {t["name"]:t for t in a["tables"]}
    book = {name:reader.local_table(tables[name+".parquet"]).to_pandas(use_threads=False) for name in R107.LEDGERS}
    daily, holdings, orders, pnl, stats = R107.read_book(book,days[0])
    assert daily.index.strftime("%Y-%m-%d").tolist() == days
    cagr = (float(daily.nav_cny.iloc[-1])/50000.)**(252/len(days))-1
    assert abs(stats["annual_return"] - cagr) < 1e-10
    peak = daily.nav_cny.cummax().clip(lower=50000)
    trough = (daily.nav_cny/peak-1).idxmin()
    failed = orders[orders.filled_shares.eq(0)].reason.value_counts().to_dict()
    stats.update(normalized_net_cagr=cagr,drawdown_trough=str(trough.date()),
                 target_gross=float(frame.sum(axis=1).mean()),cash_target_sessions=int(frame.sum(axis=1).eq(0).sum()),
                 zero_fill_reasons={s:int(n) for s,n in failed.items()},computation_id=a["computation_id"],
                 artifact=v["artifact"],run_id=v["run_id"],input=cell["input_ref"],grid_sha256=cell["grid_sha256"],
                 table_refs={k:{"sha256":t["sha256"],"bytes":t["bytes"]} for k,t in tables.items()})
    return daily,stats


def pct(x):
    return f"{x*100:.2f}%"


def pp(x):
    return f"{x*100:+.2f}"


def compare(stats, a, b):
    c, p, single_a, single_b = (stats[name]["normalized_net_cagr"] for name in ("AB","P",a,b))
    return dict(selection=single_a-p,gate=single_b-p,gate_given_A=c-single_a,
                selection_given_B=c-single_b,interaction=(c-single_a)-(single_b-p),vs_parent=c-p,
                vs_base=c-stats["Base"]["normalized_net_cagr"])


def review(client,store,cid):
    reader = reader_for(store)
    frozen,grids,refs = stage1(reader)
    regimes = reader.json(refs["members"]["regimes.json"])
    matrix = reader.json(load(REPORT/"v1-admission-ref.json")["plans_ref"])
    c = frozen["candidates"][cid]
    labels = {"AB":cid,"P":"P00","A":c["A"],"B":"P00+"+c["B"],"Base":BASE}
    cells = {(r["stream"],r["scenario"]):r for r in matrix["cells"]}
    receipts, original_runs = {},{}
    daily, allstats, factorial, windows = {},{},{},{}
    for sc in SCENARIOS:
        template = reader.json(cells["P00",sc]["input_ref"])
        dayset, stats = {},{}
        for role,label in labels.items():
            cell = cells[label,sc]
            key = cell.get("job_candidate",label)
            if key not in receipts:
                if cell["origin"] == "R107":
                    run, expected = cell["run_id"],cell["artifact"]["sha256"]
                else:
                    job = load(V1/key/"job.json")
                    run = job["run_id"]
                    expected = load(V1/key/"receipt.json")["artifact"]["sha256"]
                receipts[key] = verified(client,run,cell["trial_id"],cell["definition_sha256"],expected)
                original_runs[key] = dict(run_id=run,trial_id=cell["trial_id"],definition_sha256=cell["definition_sha256"],
                                          artifact=receipts[key]["artifact"])
            dayset[role],stats[role] = review_cell(store,reader,cell,receipts[key],frozen,grids[label],template)
        allstats[sc] = stats
        factorial[sc] = compare(stats,"A","B")
        daily[sc] = dayset
        gate = pd.Series(regimes["market_open"][c["B"]],index=pd.to_datetime(regimes["dates"]),dtype="boolean")
        formation = pd.to_datetime(sorted(grids[cid]))
        # Open executes one (delay: two) sessions later. Daily marked P&L includes the overnight leg.
        state = gate.reindex(formation).reindex(gate.index).ffill().shift(2 if sc=="delay" else 1)
        window = {}
        for name,flag in [("open",True),("closed",False)]:
            take = state.eq(flag).fillna(False)
            gap = (dayset["AB"].nav_cny.diff()-dayset["A"].nav_cny.diff()).fillna(0)
            window[name] = dict(sessions=int(take.sum()),ab_minus_a_pnl_cny=float(gap[take].sum()),
                                mean_AB_cash=float((dayset["AB"].cash_cny/dayset["AB"].nav_cny)[take].mean()),
                                mean_A_cash=float((dayset["A"].cash_cny/dayset["A"].nav_cny)[take].mean()))
        windows[sc] = window
    normal = allstats["normal"]
    asset_gap = pd.Series(normal["AB"]["asset_pnl_cny"]).subtract(pd.Series(normal["A"]["asset_pnl_cny"]),fill_value=0)
    year_gap = pd.Series(normal["AB"]["year_pnl_cny"]).subtract(pd.Series(normal["A"]["year_pnl_cny"]),fill_value=0)
    result = dict(candidate=cid,definition_sha256=c["definition_sha256"],roles=labels,stats=allstats,
                  factorial=factorial,gate_periods=windows,normal_security_gap_vs_A=asset_gap.to_dict(),
                  normal_year_gap_vs_A={str(k):v for k,v in year_gap.items()},receipts=original_runs,
                  complete_cells=15,cohort="V1 contaminated_retest",target_met=normal["AB"]["normalized_net_cagr"]>.25)
    immutable(V1/cid/"review.json",result)
    text = [f"## {cid} · {c['A']} × {c['B']}","",
            "|角色|普通净 CAGR|2×成本|延迟一日|普通最大回撤|平均目标仓位|平均实持仓位|平均现金|费用合计（元）|成交笔数|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for role,label in labels.items():
        n = normal[role]
        text.append(f"|{role} · {label}|"+ "|".join(pct(allstats[sc][role]["normalized_net_cagr"]) for sc in SCENARIOS)+
                    f"|{pct(n['max_drawdown'])}|{pct(n['target_gross'])}|{pct(n['mean_gross'])}|{pct(n['cash_fraction'])}|{n['fees_cny']:,.0f}|{n['filled_orders']}|")
    n, f, off = normal["AB"],factorial["normal"],windows["normal"]["closed"]
    text += ["",f"普通 V1 的选强单改 A−P 为 {pp(f['selection'])} 个百分点，门控单改 B−P 为 {pp(f['gate'])}。在既有选强上加门控得到 {pp(f['gate_given_A'])}，在既有门控上换选强得到 {pp(f['selection_given_B'])}。相对真实 Base 为 {pp(f['vs_base'])}。普通、双成本、延迟的交互量依次为 "+ "、".join(pp(factorial[s]["interaction"]) for s in SCENARIOS)+" 个百分点。",
             "",f"按原决定实际应执行的时段，普通账户有 {off['sessions']} 个关门交易日。期间 AB 平均现金 {pct(off['mean_AB_cash'])}，A-only 为 {pct(off['mean_A_cash'])}，AB−A 的净值变动合计 {off['ab_minus_a_pnl_cny']:+,.0f} 元。开门期该差额为 {windows['normal']['open']['ab_minus_a_pnl_cny']:+,.0f} 元。每日变动含隔夜持仓，金额含此前形成的资本差异。",
             "",f"相对 A-only 的证券净损益差以 {asset_gap.idxmax()}（{asset_gap.max():+,.0f} 元）最高，{asset_gap.idxmin()}（{asset_gap.min():+,.0f} 元）最低。年度差最弱为 {year_gap.idxmin()} 年（{year_gap.min():+,.0f} 元），最强为 {year_gap.idxmax()} 年（{year_gap.max():+,.0f} 元）。普通账户最大回撤谷底在 {n['drawdown_trough']}。零成交订单按原账理由共 {sum(n['zero_fill_reasons'].values())} 笔，逐项见机器复盘。",
             "",f"门控提高该选强 CAGR 的命题{'获得描述性支持' if f['gate_given_A']>0 else '被本窗反驳'}，正交互命题{'获得描述性支持' if f['interaction']>0 else '被本窗反驳'}。普通净 CAGR {pct(n['normalized_net_cagr'])}，{'达到' if result['target_met'] else '未达到'}严格超过 25% 的研究目标。",""]
    (V1/cid/"review.md").write_text("\n".join(text),encoding="utf-8")
    record("economic_review",candidate=cid,verified_cells=15,source_runs=original_runs)
    print(cid,pct(n["normalized_net_cagr"]),flush=True)


def lock(store):
    f = load(REPORT/"freeze.json")
    rows = []
    for cid,c in f["candidates"].items():
        v = load(V1/cid/"review.json")
        assert v["complete_cells"] == 15 and v["definition_sha256"] == c["definition_sha256"] and (V1/cid/"review.md").is_file()
        normal = v["stats"]["normal"]["AB"]
        rows.append(dict(id=cid,definition=c["definition_sha256"],normal_net_CAGR=normal["normalized_net_cagr"],
                         max_drawdown=normal["max_drawdown"],goal_met=v["target_met"],receipt=v["receipts"][cid],
                         formation_inputs=c,review=put(store,V1/cid/"review.json")))
    rows.sort(key=lambda r:(-r["normal_net_CAGR"],r["definition"],r["id"]))
    result = dict(schema="r108-c-v1-locked-top-three",accepted_main=ACCEPTED,stage1_freeze=FREEZE,
                  plans=load(REPORT/"v1-admission-ref.json")["plans_ref"],ranking=rows,
                  locked=[r["id"] for r in rows[:3]],source_exposure="contaminated_retest",followup_result_reads=0)
    immutable(V1/"lock.json",result)
    ref = put(store,V1/"lock.json")
    immutable(REPORT/"v1-lock-ref.json",dict(lock_ref=ref,locked=result["locked"],ranked=[r["id"] for r in rows]))
    record("V1_rank_locked",locked=result["locked"],ref=ref)
    print(result["locked"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action",choices=["review","lock"])
    ap.add_argument("--candidate",choices=["C01","C02","C03","C04","C05"])
    args = ap.parse_args()
    with ServiceClient() as client:
        assert client.settings["build_sha256"] == BUILD and client.settings["port"] not in (8000,8788)
        store = store_for(client.settings)
        if args.action == "review" and args.candidate:
            review(client,store,args.candidate)
        elif args.action == "lock":
            lock(store)
        else:
            ap.error("review requires --candidate")
