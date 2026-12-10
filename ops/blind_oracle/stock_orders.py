"""Bind a trusted blind target stream to the installed stock account's native order formation."""
from hashlib import sha256
from contextlib import ExitStack
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import immutable, publish_spec, reference, store_for
from ops.backtest_service.dynamic_stock_orders import form_stock_books
from quant_research_blind_oracle.adapters.market import verified
from quant_research_blind_oracle.adapters.trend_mainboard import STOCK
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signal_runtime import dynamic_stock_round as stock, dynamic_stock_execution as execution

# Stock packet, venue face values, action and suspension adjudications from the R103 frozen market.
MARKET = "efd9256ad7a07723dca82c9ccf4cd96dcd9d02af12b083bb602b911db1f07832"


def packed_market(output, dates, symbols, market, supplement, runtime):
    sources = {k: json.loads(verified(market[k+"_ref"]["sha256"]).read_bytes())
               for k in ("halt_adjudications","action_adjudications")}
    with ExitStack() as stack:
        packet = stack.enter_context(stock.verified_packet(verified(STOCK), market["packet"], **sources))
        packets = [packet]
        if supplement is not None:
            early = stack.enter_context(stock.verified_packet(supplement,market["supplement_ref"]))
            packets.insert(0,early)
        months_by_source = {d[:7].replace("-",""):p for p in packets for d in p.calendar
                            if p is packet or d < "2014-01-02"}
        calendar = sorted({d for p in packets for d in p.calendar if p is packet or d < "2014-01-02"})
        if [d for d in calendar if dates[0] <= d <= dates[-1]] != dates:
            raise ValueError("Funded calendar differs from stock packet")
        intervals = [r for p in packets for r in stock.projected_intervals(p.intervals, ["main"])]
        directory = {r["entity_id"]: r for r in intervals}
        instruments = []
        for s in symbols:
            row = directory[s]
            if row["lot_min"] != 100 or row["lot_step"] != 100:
                raise ValueError("Unsupported main-board lot")
            sh = row["ticker"].endswith(".SH")
            face = market["face_values"].get(s)
            if sh and dates[0] < "2015-08-01" and row["listing"] < "20150801" and not face:
                raise ValueError("Missing frozen nominal share value")
            instruments.append(dict(ledger_id=int.from_bytes(sha256(s.encode()).digest()[:8],"big"),
                                    exchange="SSE" if sh else "SZSE", face_value=face or 1., board_lot_rule="main"))
        exits = {s: stock.iso(directory[s]["delisting_exclusive"]) for s in symbols if directory[s]["delisting_exclusive"]}
        dividends = packet.dividends if len(packets)==1 else pd.concat(
            [p.dividends for p in packets], ignore_index=True).drop_duplicates()
        actions, issues = stock._actions(dividends, symbols, dates, exits,
                                         {r["ticker"]: r["valid_from"] for r in intervals}, packet.action_entries)
        begin = calendar.index(dates[0])
        months = sorted({d[:7].replace("-","") for d in calendar[max(0,begin-20):begin+len(dates)]})
        matrix = np.empty((len(dates),len(symbols)), dtype=execution.ROW)
        scope = ("blind-main", sha256(canonical_bytes(symbols)).hexdigest())
        def aligned_month(month, *args):
            source = months_by_source[month]
            frame, days = source.aligned_month(month, *args)
            if source is not packet:
                # The native service has no auction rule for a pre-2014 IPO.
                ipo = frame.limit_evidence.eq("historical_ipo_first_session") & frame.limit_state.eq("unrestricted")
                frame = frame.assign(limit_state=frame.limit_state.astype(object).mask(ipo, "missing"))
            return frame, days
        quotes = SimpleNamespace(aligned_month=aligned_month,
                                 opening_events=lambda day,ids: months_by_source[day[:7].replace("-","")].opening_events(day,ids))
        evidence = stock._pack_aligned_quotes(quotes, months, pd.Index(symbols), scope, symbols, dates, matrix)
        return execution.pack_market(output, sessions=dates, codes=symbols, instruments=instruments,
                                     read_shard=lambda i,j: matrix[:,i:j], source_ref=runtime if supplement else market["packet"],
                                     actions=actions, action_issues=issues, delisted=exits, unlimited_evidence=evidence)


def prepare_stock(client, folder, campaign, targets):
    store = store_for(client.settings)
    binary = client.release / "qr-backtest.exe"
    if execution.file_reference(binary)["sha256"] != client.settings["build_sha256"]:
        raise ValueError("Installed order binary differs")
    files = set()
    def freeze(name, data):
        path = folder / (name + ".json")
        immutable(path, data)
        files.add(path)
        return reference(path)

    dates = targets.returns.index.tolist()
    grids = dict(candidate=targets.grid, base=targets.base, neighbor=targets.neighbor)
    inventory = set(targets.returns.columns)
    symbols = sorted({s for grid in grids.values() for day,weights in grid.items() for s in weights})
    if not set(symbols) <= inventory or not inventory:
        raise ValueError("Target outside frozen universe")
    symbols = symbols or [min(inventory)]
    source = json.loads(verified(MARKET).read_bytes())
    if source["packet"]["sha256"] != STOCK or source["boards"] != ["main"]:
        raise ValueError("Frozen main-board execution source differs")
    market = dict(source, sessions=dates, start=dates[0], end=dates[-1])
    supplement = targets.adapter.supplement if dates[0] < "2014-01-02" else None
    if supplement is not None:
        market["supplement_ref"] = execution.file_reference(supplement)
        files.add(supplement)
    runtime = freeze("market", market)
    shared = packed_market(folder/"stock-market.zip", dates, symbols, market, supplement, runtime)
    roles = {role: dict(slots=targets.construction["top_k"] + int(role == "neighbor")) for role in grids}
    strategy = dict(schema="blindbox-scored-construction", roles=roles, construction=targets.construction,
                    program={p.name: reference(p) for p in (Path(__file__), Path(__file__).parents[2] /
                             "src/quant_research_blind_oracle/adapters/market.py")}, universe=sorted(inventory))
    grid = freeze("grid", grids)
    definition = freeze("strategy", strategy)
    cohort = "blind_vault"
    policy = "trend_stock_round_v1"
    source_execution = dict(schema=policy, runtime_ref=runtime, definition_ref=definition, initial_cash=100000,
                            opening_clock="pre_open_v2", cost_policy=policy, opening_policy=policy, cohort=cohort)
    matrix = [dict(role=r, cohort=cohort, scenario=s) for r in grids for s in ("normal","cost","delay")]
    task = "blind-eng-"+sha256(campaign.encode()).hexdigest()[:20]
    study = dict(schema="qr-formed-research-study-v1", task_id=task, lane="trend_following", formation_contract=policy,
                 source_execution=source_execution, accounts=matrix, candidate_roles=["candidate"], base_roles=["base"],
                 control_roles=["neighbor"], matrix_ref=freeze("matrix",matrix), formation_ref=freeze("targets",dict(targets=grid)),
                 strategy_ref=definition, market_ref=runtime)
    study_ref = freeze("study", study)
    with store.batch_connections():
        formed, proof, cutoff, rows = form_stock_books(
            study, strategy, market, dict(targets=grid), grids, shared, dates, matrix, matrix, folder/"study.json",
            files, {}, store, folder, binary, None, {})
    trial = "blind-stock-" + study_ref["sha256"][:40]
    admission = {k: formed[k] for k in ("formation_contract","task_id","lane","accounts","strategy_ref",
                                         "market_ref","source_execution")}
    admission.update(schema="qr-research-order-admission-v2", principal="research", trial_id=trial,
                     build_sha256=client.settings["build_sha256"], formation_ref=proof,
                     clock=dict(information_cutoff=cutoff, execution_phase="open", timezone="Asia/Shanghai"))
    return publish_spec(client.release, folder, admission, rows)
