"""Read the verified V1 stock books, lock the top three and trace frozen entry intentions."""
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pandas as pd

from audit_source import OUTPUT, REPORT, archive, now, save
from form_targets import IDS
from quant_research_blind_oracle.evaluator import verified_table
from quant_research.core.evaluation import metrics
from run_stock import evidence


def summarize(account, events, calendar, boundary):
    def table(name):
        return verified_table(account, name)
    ledger = table("accounting")
    daily = table("daily_equity")
    positions = table("positions")
    orders = table("orders")
    issues = table("corporate_action_issues")
    active_issues = issues.loc[issues.affects_positions.eq(True)]
    dates = pd.to_datetime(daily.trade_date).dt.strftime("%Y-%m-%d").tolist()
    assert dates == calendar and ledger.reported_nav.iloc[0] == 100000
    np.testing.assert_allclose(ledger.reported_nav, daily.nav_cny, rtol=0, atol=1e-7)
    np.testing.assert_allclose(daily.nav_cny / np.r_[100000,daily.nav_cny[:-1]] - 1, daily.daily_return, rtol=0, atol=1e-12)
    lookup = {d:i for i,d in enumerate(dates)}
    def indices(frame, column):
        return pd.to_datetime(frame[column]).dt.strftime("%Y-%m-%d").map(lookup)
    orders["i"] = indices(orders,"trade_date")
    orders["f"] = indices(orders,"formation")
    delay = 2 if account["scenario"]=="delay" else 1
    filled = orders[orders.fill_quantity != 0]
    assert (filled.i - filled.f == delay).all()
    positions["i"] = indices(positions,"trade_date")
    held = set(zip(positions.loc[positions.position_before > 0,"i"],positions.loc[positions.position_before > 0,"ts_code"]))
    bought = set(zip(orders.loc[orders.fill_quantity > 0,"i"],orders.loc[orders.fill_quantity > 0,"ts_code"]))
    role = account["role"]
    timing = Counter()
    if role != "base":
        for e in events:
            if e["definition"][1:] != role[1:]:
                continue
            s = e["control" if role.startswith("M") else "event"]
            i = lookup[e["day"]] + delay
            if i >= len(dates):
                timing["no_in_window_open"] += 1
                continue
            if (i,s) in held:
                timing["held_at_first_open"] += 1
                continue
            first = next((t for t in range(i,min(i+5,len(dates))) if (t,s) in bought),None)
            timing["first_open" if first==i else "later_open" if first is not None else
                   "no_buy_by_expiry" if i+4<len(dates) else "no_buy_by_window_end"] += 1
    cases = {}
    if account["scenario"] == "normal":
        for k,case in boundary["examples"].items():
            e = case["event"]
            if e["definition"] == role:
                i = lookup[e["day"]]
                sample = orders[orders.ts_code.eq(e["event"]) & orders.i.between(i+1,i+5)]
                fields = ["formation","trade_date","ts_code","old_quantity","requested_quantity","fill_quantity",
                          "execution_price","raw_open_price","fee_cny","status","reason"]
                cases[k] = json.loads(sample[fields].to_json(orient="records", date_format="iso"))
    buys = orders.requested_quantity > 0
    blocked = orders.loc[buys & (orders.fill_quantity == 0)]
    return dict(**metrics(daily.daily_return), final_nav=float(daily.nav_cny.iloc[-1]),
                mean_exposure=float(daily.exposure.mean()),mean_cash_fraction=float((daily.cash_cny/daily.nav_cny).mean()),
                fees=float(orders.fee_cny.sum()),slippage=float(orders.slippage_cny.sum()),dividend_tax=float(orders.dividend_tax_cny.sum()),
                turnover_annual=float((daily.traded_cny/daily.nav_cny.shift().fillna(100000)).sum()*252/len(dates)),
                fills=len(filled),buy_orders_unfilled=len(blocked),unfilled_buy_statuses=blocked.status.value_counts().to_dict(),
                entry_execution=timing, boundary_orders=cases,
                held_action_issues=json.loads(active_issues.to_json(orient="records",date_format="iso")))


def main():
    root = OUTPUT/"service-v1"
    receipt = evidence(root/"verified.json",json.loads((REPORT/"service-v1-ref.json").read_bytes())["receipt"])
    refs = json.loads((REPORT/"target-ref.json").read_bytes())
    target = evidence(OUTPUT/"v1-targets.json",refs["refs"]["v1-targets"])
    events = evidence(OUTPUT/"v1-events.json",refs["refs"]["v1-events"])
    boundary = evidence(OUTPUT/"opening-examples.json",json.loads((REPORT/"opening-ref.json").read_bytes()))
    accounts = {a["role"] + "_" + a["scenario"]:summarize(a,events,target["calendar"],boundary) for a in receipt["accounts"]}
    assert set(accounts) == {r+"_"+s for r in target["grids"] for s in ("normal","cost","delay")}
    rank = sorted(IDS, key=lambda k: (-accounts[k+"_normal"]["annual_return"], refs["definitions"][k]))
    summary = dict(at=now(), run=receipt["run_id"], artifact=receipt["artifact"], build=receipt["build_sha256"],
        account_count=len(accounts), tables=sum(len(a["tables"]) for a in receipt["accounts"]), accounts=accounts,
        ranking=rank, top3=rank[:3], definitions=refs["definitions"], source=archive(Path(__file__)))
    path = OUTPUT/"review-v1.json"
    save(path,summary)
    compact = dict(at=summary["at"],review=archive(path),ranking=rank,top3=rank[:3],run=receipt["run_id"],
                   cagr={k:accounts[k+"_normal"]["annual_return"] for k in rank})
    save(REPORT/"v1-ranking.json",compact)
    print(compact)


if __name__ == "__main__":
    main()
