"""Reconcile the original Rust books and attribute the gross and net wealth difference."""
import numpy as np
import pandas as pd

from freeze import BASE, REPORT, SCENARIOS, load, now, reader_for, write
from v1 import V1, put, stage
from review_combination_v1 import R107, review_cell


def account(reader,store,cell,receipt,grid,template,contract,audit):
    daily,stats = review_cell(store,reader,cell,receipt,contract,grid,template)
    a, = [r for r in receipt["accounts"] if (r["role"],r["scenario"],r["cohort"]) ==
          (cell["role"],cell["scenario"],"blind_vault")]
    tables = {t["name"]:t for t in a["tables"]}
    orders = reader.local_table(tables["order_ledger.parquet"]).to_pandas()
    holdings = reader.local_table(tables["holding_ledger.parquet"]).to_pandas()
    filled = orders[orders.filled_shares.ne(0)]
    notional = (filled.filled_shares * filled.execution_price).abs()
    double = cell["scenario"]=="cost"
    brokerage = (notional * (.0006 if double else .0003)).clip(lower=5)
    slippage = notional * (.0004 if double else .0002)
    np.testing.assert_allclose(brokerage+slippage,filled.commission_cny,atol=1e-8,rtol=0)
    volume = notional.groupby(filled.trade_date).sum().reindex(daily.index,fill_value=0.)
    np.testing.assert_allclose(volume / daily.open_nav_cny, daily.turnover, atol=1e-9,rtol=0)
    held = holdings[holdings.shares.gt(0)].set_index(["trade_date","ts_code"]).index
    lag = template["account"]["execution_lag"]
    dates = daily.index
    retains = [(pd.Timestamp(r["date"]),r["incumbent"]) for r in audit if r["pair"]]
    actual = [{"formation_date":str(day.date()),"retained":s,"held_at_close":(day,s) in held,
               "held_after_execution":(dates[dates.get_loc(day)+lag],s) in held}
              for day,s in retains if dates.get_loc(day)+lag < len(dates)]
    stats.update(brokerage_cny=float(brokerage.sum()),slippage_cny=float(slippage.sum()),
                 buy_notional_cny=float(notional[filled.filled_shares.gt(0)].sum()),
                 sell_notional_cny=float(notional[filled.filled_shares.lt(0)].sum()),
                 cumulative_one_way_turnover=float(daily.turnover.sum()/2),
                 mean_daily_one_way_turnover=float(daily.turnover.mean()/2),
                 mean_cash_cny=float(daily.cash_cny.mean()),end_cash_cny=float(daily.cash_cny.iloc[-1]),
                 actual_retention_positions=actual)
    return daily,stats


def review(client,store,cid,matrix):
    reader = reader_for(store)
    frozen,grids,verify = stage(reader)
    refs = load(REPORT/"evidence-ref.json")["members"]
    audit=reader.json(refs[cid+"-audit.json"])
    cells={(c["stream"],c["scenario"]):c for c in matrix["cells"]}
    receipts = {label:load(V1/(label+"-receipt.json")) for label in ("C03",BASE)}
    receipts[cid]=load(V1/cid/"receipt.json")
    all_stats, attribution={},{}
    for sc in SCENARIOS:
        template=reader.json(cells["C03",sc]["input_ref"])
        contract=dict(universe=template["account"]["codes"],source_market_ref=frozen["market_ref"])
        frames,stats={},{}
        for label,receipt in receipts.items():
            frames[label],stats[label]=account(reader,store,cells[label,sc],receipt,grids[label],
                                              template,contract,audit if label==cid else [])
        left,right=stats[cid],stats["C03"]
        avoided_fee=right["brokerage_cny"]-left["brokerage_cny"]
        avoided_slip=right["slippage_cny"]-left["slippage_cny"]
        net=left["final_nav_cny"]-right["final_nav_cny"]
        opportunity=right["final_nav_cny"]+right["fees_cny"]-left["final_nav_cny"]-left["fees_cny"]
        assert abs(net-(avoided_fee+avoided_slip-opportunity))<1e-6
        filled = {r["date"]:bool(r["pair"]) for r in audit}
        active=pd.Series(filled,dtype="boolean")
        active.index=pd.to_datetime(active.index)
        active=active.reindex(frames[cid].index).ffill().shift(template["account"]["execution_lag"]).fillna(False)
        daily_gap=(frames[cid].nav_cny-frames["C03"].nav_cny).diff().fillna(0.)
        attribution[sc]=dict(parent_gross_opportunity_cost_cny=opportunity,
                             avoided_brokerage_cny=avoided_fee,avoided_slippage_cny=avoided_slip,
                             candidate_net_wealth_advantage_cny=net,retention_sessions=int(active.sum()),
                             net_wealth_change_during_retention_cny=float(daily_gap[active].sum()),
                             net_wealth_change_other_sessions_cny=float(daily_gap[~active].sum()))
        all_stats[sc]=stats
    normal=all_stats["normal"][cid]
    output=dict(candidate=cid,definition_sha256=frozen["candidates"][cid]["definition_sha256"],
                stats=all_stats,attribution=attribution,formation=verify["variants"][cid],
                target_met=normal["normalized_net_cagr"]>.25,
                review_receipts={k:dict(run_id=v["run_id"],artifact=v["artifact"],trial_id=v["trial_id"],
                                   plan_revision=v["verified_plan"]["plan_revision"],
                                   definition_sha256=v["verified_plan"]["definition_sha256"]) for k,v in receipts.items()})
    write(V1/cid/"review.json",output)
    ref=put(store,V1/cid/"review.json")
    result=dict(review=ref,receipt=put(store,V1/cid/"receipt.json"),
                timing=R107.summarize_events(R107.event_history(store,client.settings["environment"],
                    [receipts[cid]["run_id"]])[receipts[cid]["run_id"]]))
    write(V1/cid/"verified-review-ref.json",result)
    print("verified review",cid,ref,flush=True)
