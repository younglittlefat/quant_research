"""Form the engineering comparison using AER's 50k cash, lot, clock and commission rules."""
import json
from pathlib import Path
import subprocess

import pandas as pd

from ops.backtest_service.formed_research_orders import check_etf_targets
from quant_research_backtest_service.admission import archive_approved_bytes, publish_once
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signal_runtime.dynamic_etf_execution import projected_market
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research.core.experiment import canonical_hash
from ops.backtest_service.admit_research_orders import archive_order_inputs


def capacity(inputs, store, target, dates, symbols):
    """Freeze the source amounts, including the 20 sessions preceding the first decision."""
    amount = target.cache["source_amount"].loc[:, symbols]
    series = amount.rename_axis(index="trade_date",columns="ts_code").stack().rename("amount").reset_index()
    series.trade_date = pd.to_datetime(series.trade_date).astype("datetime64[ns]").astype("int64")
    path = inputs.root/"amounts.parquet"
    series.to_parquet(path,index=False)
    ref = inputs.pin(path)
    manifest = dict(entries=dict(capacity_amounts=dict(file=path.name,sha256=ref["sha256"])))
    digest = canonical_hash(manifest)
    root = store.archive_root/"blind-oracle-capacity"/digest
    root.mkdir(parents=True,exist_ok=True)
    publish_once(root/path.name,path.read_bytes())
    publish_once(root/"manifest.json",canonical_bytes(manifest))
    ref = archive_approved_bytes(store,canonical_bytes(dict(snapshot_identity=digest,snapshot_root=str(root))))
    return dict(ref,path=str(store.resolve(ref["sha256"])))


def account_market(inputs, market, days, codes):
    def load(key):
        return json.loads(inputs.resolve(market[key]).read_bytes())
    opening = {(s,d):v for s,d,v in load("opening")}
    splits = load("splits")["events"]
    cash = {(r["symbol"],r["ex_date"]):(r["record_date"],r["pay_date"],r["div_cash"]) for r in load("cash")}
    payments = {(r["symbol"],r["pay_date"]):r for r in load("payments")}
    basis = {(r["symbol"],r["ex_date"]):r["basis"] for r in market["post_split_cash"]}
    projected = projected_market(inputs.resolve(market["packet"]),market["packet"],days,codes,opening,splits,cash,payments,basis)
    quotes, marks = [], []
    for day in days:
        tick = [projected["quotes"][day].get(s,{}) for s in codes]
        quotes.append([{k: (q.get("open") if k == "pre_close" and q.get("pre_close") is None and q.get("observed_open") is None
                            else q.get(k)) for k in ("open","close","volume","pre_close","high","low")} for q in tick])
        marks.append([dict(eligible=q.get("observed_open") is not None, valuation_open=q.get("open"),
                           valuation_close=q.get("close")) for q in tick])
    actions = [e for e in projected["corporate_actions"] if e["kind"]=="cash_dividend"]
    dividends = [dict(ts_code=e["symbol"],event_id=e["symbol"]+"-"+e["ex_date"],action_type="cash_dividend",
                      status="confirmed", **{k:e[k] for k in ("record_date","pay_date","ex_date","cash_per_share")})
                 for e in actions if e["record_date"] >= days[0]]
    rules = {"ceil":"ceiling_integer","floor":"floor_integer","exact_integer":None}
    events = []
    for e in splits:
        if e["symbol"] not in codes or not days[0] <= e["record_date"] < e["first_observed_post_record_open"] <= days[-1]:
            continue
        rec_i, eff_i = days.index(e["record_date"]), days.index(e["first_observed_post_record_open"])
        if any(projected["quotes"][days[i]].get(e["symbol"],{}).get("observed_open") is not None for i in range(rec_i+1, eff_i)):
            raise ValueError("Tradable session between split record and post-split open")
        doc = next((d for d in e["document_refs"]
                    if d["published"] == e["first_notice_with_parsed_ratio"] and d["published"] <= days[eff_i-1]),
                   min(e["document_refs"], key=lambda d: d["published"]))
        ratio = int(e["ratio"]) if e["rounding"]=="exact_integer" else e["ratio"]
        events.append(dict(ts_code=e["symbol"], event_id=e["symbol"]+"-"+e["record_date"],status="confirmed",
                           record_date=days[eff_i-1],effective_date=days[eff_i],
                           known_date=doc["published"], source_uri=doc["url"],source_sha256=doc["sha256"],
                           ratio=ratio,rounding=rules[e["rounding"]]))
    share_basis = {e["symbol"]+"-"+e["ex_date"]:dict(ts_code=e["symbol"],record_date=e["record_date"],
                   ratio=e["entitlement_basis"]["ratio"],rounding=rules[e["entitlement_basis"]["rounding"]])
                   for e in actions if "entitlement_basis" in e}
    return dict(opening_clock="pre_open_v2",sessions=days,codes=codes,quotes=quotes,
                   session=dict(clock="first_tradable_print",marks=marks),initial_cash=50000.,
                   dividends=dividends,split_events=events,dividend_share_actions=share_basis)


def target_roles(target, vault):
    roles = {"candidate": target.grid}
    if vault == "V2":
        return roles
    roles["base"] = target.base
    if not (vault and vault.startswith("V3") and "correlation_limit" not in target.construction):
        roles["neighbor"] = target.neighbor
    return roles


def strategy_payload(target):
    grids = dict(candidate=target.grid, base=target.base, neighbor=target.neighbor)
    return dict(schema="blindbox-scored-construction", construction=target.construction,
                grids=grids, base="turnover_rank")


def form_aer(inputs, store, binary, task, market, target, vault=None):
    days, codes = market["sessions"], sorted(target.returns.columns)
    key = (canonical_hash(market), tuple(codes), str(store.archive_root))
    if target.cache.get("aer_market_key") != key:
        account = account_market(inputs, market, days, codes)
        capacity_ref = capacity(inputs, store, target, days, codes)
        target.cache["aer_market"] = account, capacity_ref
        target.cache["aer_market_key"] = key
    account, capacity_ref = target.cache["aer_market"]
    strategy = inputs.save("strategy", strategy_payload(target))
    grids = target_roles(target, vault)
    market_ref = inputs.save("market",dict(market,execution=dict(aer_inputs_ref=capacity_ref)))
    bindings, rows, roles, members = [], [], {}, {}
    for role, grid in grids.items():
        last = {}
        dense = []
        for day in days:
            last = grid.get(day,last)
            dense.append([last.get(s,0.) for s in codes])
        frame = pd.DataFrame(dense,index=pd.to_datetime(days),columns=codes).rename_axis("formation_date")
        roles[role] = {}
        for label, table in (("frozen_targets",frame),("formation_receipt",
                             pd.DataFrame(dict(risk_ready=[d in grid for d in days]),index=frame.index))):
            name = role+"-"+label+".parquet"
            path = inputs.root/name
            table.reset_index().to_parquet(path,index=False)
            members[name] = inputs.pin(path)
            roles[role][label] = dict(file=name,ref=members[name])
        stress = vault is None or vault == "V1" and role == "candidate"
        for scenario in (("normal","cost","delay") if stress else ("normal",)):
            axes = dict(role=role,cohort="blind_vault",scenario=scenario)
            formed = dict(account,item_id=role,targets=dense,target_event_dates=sorted(grid),
                          execution_lag=2 if scenario=="delay" else 1,cost_bps=10 if scenario=="cost" else 5)
            if scenario == "cost":
                formed["execution_policy"] = dict(commission_rate=.0006,min_fee=5.)
            check_etf_targets(formed,frame)
            ref = inputs.save(role+"-"+scenario, dict(schema="qr-etf-formed-orders-v1",account=formed))
            orders = json.loads(subprocess.check_output([binary,"form-target-orders",inputs.resolve(ref),ref["sha256"]]))
            oref = inputs.save(role+"-"+scenario+"-orders",orders)
            bindings.append(dict(**axes,account_rule="etf_formed_cash_v1",input_ref=ref,orders_ref=oref))
            rows.append(dict(**axes,input_sha256=ref["sha256"],orders_ref=oref))
    proof = inputs.save("formation",dict(schema="qr-order-aer-formation-v1",roles=roles,members=members,
                                         order_formation_build=file_reference(binary)["sha256"]))
    archive_order_inputs(store, {p:h for h,p in inputs.paths.items()}, io_workers=4)
    return dict(task_id=task,lane="adaptive_etf_rotation",formation_contract="aer_reconstruction",
                accounts=bindings,strategy_ref=strategy,market_ref=market_ref), proof, days[-1], rows
