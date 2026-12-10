"""Bind a trusted blind target stream to the installed stock account's native order formation."""
from hashlib import sha256
from contextlib import ExitStack
import json
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import immutable, publish_spec, reference, store_for
from ops.backtest_service.dynamic_stock_orders import form_stock_books
from quant_research_blind_oracle.adapters.market import source_identity, verified
from quant_research_blind_oracle import panel_cache
from quant_research_blind_oracle.adapters.trend_mainboard import HALTS_EARLY, STOCK
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signal_runtime import dynamic_stock_round as stock, dynamic_stock_execution as execution

# Stock packet, venue face values, action and suspension adjudications from the R103 frozen market.
MARKET = "efd9256ad7a07723dca82c9ccf4cd96dcd9d02af12b083bb602b911db1f07832"


FACE_VALUES_EARLY = "4f37ca4ee354960f32cdefdb4e17692be77fe761dfaaec97b58618027b071ac4"
ACTION_ADJUDICATIONS_EARLY = "c908dea85f78390c7f3fe661143d5f2e66a8ec47261eaf90c81158dce783fa22"


def market_panel(dates, symbols, market, supplement, packet_path):
    sources = {k: json.loads(verified(market[k+"_ref"]["sha256"]).read_bytes())
               for k in ("halt_adjudications","action_adjudications")}
    with ExitStack() as stack:
        packet = stack.enter_context(stock.verified_packet(packet_path, market["packet"], **sources))
        packets = [packet]
        action_entries = list(packet.action_entries)
        if supplement is not None:
            early_halts = json.loads(verified(market["early_halts_ref"]["sha256"]).read_bytes())
            early_actions = json.loads(verified(market["early_action_adjudications_ref"]["sha256"]).read_bytes())
            early = stack.enter_context(stock.verified_packet(supplement, market["supplement_ref"],
                                                            halt_adjudications=early_halts,
                                                            action_adjudications=early_actions))
            packets.insert(0,early)
            late_ids = {item[1]["event_id"] for item in action_entries if item is not None}
            action_entries = [item for item in early.action_entries
                              if item is None or item[1]["event_id"] not in late_ids] + action_entries
        months_by_source = {d[:7].replace("-",""):p for p in packets for d in p.calendar
                            if p is packet or d < "2014-01-02"}
        calendar = sorted({d for p in packets for d in p.calendar if p is packet or d < "2014-01-02"})
        if [d for d in calendar if dates[0] <= d <= dates[-1]] != dates:
            raise ValueError("Funded calendar differs from stock packet")
        intervals = [r for p in packets for r in stock.projected_intervals(p.intervals, ["main"])]
        directory = {r["entity_id"]: r for r in intervals}
        exits = {s: stock.iso(directory[s]["delisting_exclusive"]) for s in symbols if directory[s]["delisting_exclusive"]}
        dividends = packet.dividends
        if supplement is not None:
            dividends = pd.concat([early.dividends, dividends], ignore_index=True).drop_duplicates()
        actions, issues = stock._actions(dividends, symbols, dates, exits,
                                         {r["ticker"]: r["valid_from"] for r in intervals}, action_entries)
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
        matrix.flags.writeable = False
        return directory, matrix, actions, issues, exits, evidence


def packed_market(output, dates, symbols, market, supplement, runtime, inventory, targets):
    # Keep the original execution union in the archive. Extra codes change the
    # corporate_action_issues book even when no account held those codes.
    # A one-column NumPy mean can use a different reduction order for ADV20.
    universe = tuple(symbols if len(symbols) == 1 or supplement is not None else sorted(inventory))
    key = (runtime["sha256"], tuple(dates), universe)
    cache = targets.cache
    if cache.get("stock_narrow_required") == key:
        universe = tuple(symbols)
        key = (runtime["sha256"], tuple(dates), universe)
    zip_key = (key, tuple(symbols))
    if cache.get("stock_zip_key") == zip_key:
        path, ref = cache["stock_zip"]
        try:
            os.link(path, output)
        except OSError:
            copyfile(path, output)
        return ref.copy()
    if cache.get("stock_key") != key:
        def load_panel(universe):
            inputs = [source_identity(market[k]["sha256"]) for k in
                      ("packet", "halt_adjudications_ref", "action_adjudications_ref")]
            if supplement is not None:
                inputs.extend([source_identity(market["supplement_ref"]["sha256"], supplement),
                               source_identity(market["early_halts_ref"]["sha256"]),
                               source_identity(market["early_action_adjudications_ref"]["sha256"])])
            path = panel_cache.entry("stock-market", runtime["sha256"], inputs, panel_cache.digest(dates),
                                     panel_cache.digest(universe))
            stored = panel_cache.load(path)
            if stored is not None:
                directory, actions, issues, exits, evidence = json.loads(stored["metadata"].tobytes())
                return directory, stored["matrix"], actions, issues, exits, evidence
            panel = market_panel(dates, universe, market, supplement, targets.adapter.stock_path())
            directory, matrix, actions, issues, exits, evidence = panel
            metadata = canonical_bytes([directory, actions, issues, exits, evidence])
            panel_cache.publish(path, dict(matrix=matrix, metadata=np.frombuffer(metadata, dtype="u1")))
            return panel
        try:
            panel = load_panel(universe)
        except ValueError as error:
            if universe == tuple(symbols) or str(error) not in {
                "Unsupported source limit state", "Unsubstantiated unlimited stock session"
            }:
                raise
            # An unrelated instrument may lack evidence. Validate every quote
            # in the actual execution union using the same frozen decoder.
            cache["stock_narrow_required"] = key
            universe = tuple(symbols)
            key = (runtime["sha256"], tuple(dates), universe)
            panel = load_panel(universe)
        cache["stock_panel"] = panel
        cache["stock_key"] = key
    directory, matrix, actions, issues, exits, evidence = cache["stock_panel"]
    columns = pd.Index(universe).get_indexer(symbols)
    selected = set(symbols)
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
    ref = execution.pack_market(output, sessions=dates, codes=symbols, instruments=instruments,
                                read_shard=lambda i,j: matrix.take(columns[i:j], axis=1), source_ref=runtime if supplement else market["packet"],
                                actions=[r for r in actions if r["ts_code"] in selected],
                                action_issues=[r for r in issues if r["ts_code"] in selected],
                                delisted={s:exits[s] for s in symbols if s in exits},
                                unlimited_evidence={s:evidence[s] for s in symbols if s in evidence})
    # Keep one immutable pack across the per-query TemporaryDirectories. The
    # native binder and archive still verify the declared digest on consumption.
    directory = TemporaryDirectory(dir=output.parent.parent)
    path = Path(directory.name) / "stock-market.zip"
    try:
        os.link(output, path)
    except OSError:
        copyfile(output, path)
    cache["stock_zip_dir"] = directory
    cache["stock_zip"] = path, ref.copy()
    cache["stock_zip_key"] = key, tuple(symbols)
    return ref


def prepare_stock(client, folder, campaign, targets, *, vault=None):
    store = store_for(client.settings)
    binary = client.release / "qr-backtest.exe"
    if execution.file_reference(binary)["sha256"] != client.settings["build_sha256"]:
        raise ValueError("Installed order binary differs")
    files = set()
    hashes = {}
    def freeze(name, data):
        path = folder / (name + ".json")
        immutable(path, data)
        files.add(path)
        ref = reference(path)
        hashes[path] = ref["sha256"]
        return ref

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
        halts, faces, early_actions = verified(HALTS_EARLY), verified(FACE_VALUES_EARLY), verified(ACTION_ADJUDICATIONS_EARLY)
        face_pack = json.loads(faces.read_bytes())
        if (face_pack["source_sha256"] != market["supplement_ref"]["sha256"]
                or face_pack["market_sha256"] != MARKET
                or market["face_values"].keys() & face_pack["face_values"].keys()):
            raise ValueError("Early nominal share values conflict with frozen market")
        market["face_values"] = market["face_values"] | face_pack["face_values"]
        market["early_halts_ref"] = reference(halts)
        market["early_face_values_ref"] = reference(faces)
        market["early_action_adjudications_ref"] = reference(early_actions)
        files.update((supplement, halts, faces, early_actions))
    runtime = freeze("market", market)
    shared = packed_market(folder/"stock-market.zip", dates, symbols, market, supplement, runtime, inventory, targets)
    base_slots = max((len(w) for w in grids["base"].values()), default=0) or targets.construction["top_k"]
    roles = {role: dict(slots=base_slots if role == "base" else targets.construction["top_k"] + int(role == "neighbor"))
             for role in grids}
    strategy = dict(schema="blindbox-scored-construction", roles=roles, construction=targets.construction,
                    program={p.name: reference(p) for p in (Path(__file__), Path(__file__).parents[2] /
                             "src/quant_research_blind_oracle/adapters/market.py")}, universe=sorted(inventory))
    grid = freeze("grid", grids)
    definition = freeze("strategy", strategy)
    cohort = "blind_vault"
    policy = "trend_stock_round_v1"
    source_execution = dict(schema=policy, runtime_ref=runtime, definition_ref=definition, initial_cash=100000,
                            opening_clock="pre_open_v2", cost_policy=policy, opening_policy=policy, cohort=cohort)
    funded = list(grids)
    if vault == "V2":
        funded = ["candidate"]
    elif vault and vault.startswith("V3"):
        funded = ["candidate", "base"]
    matrix = [dict(role=r, cohort=cohort, scenario=s) for r in funded for s in ("normal","cost","delay")]
    task = "blind-eng-"+sha256(campaign.encode()).hexdigest()[:20]
    study = dict(schema="qr-formed-research-study-v1", task_id=task, lane="trend_following", formation_contract=policy,
                 source_execution=source_execution, accounts=matrix, candidate_roles=["candidate"], base_roles=[r for r in funded if r=="base"],
                 control_roles=[r for r in funded if r=="neighbor"], matrix_ref=freeze("matrix",matrix), formation_ref=freeze("targets",dict(targets=grid)),
                 strategy_ref=definition, market_ref=runtime)
    study_ref = freeze("study", study)
    with store.batch_connections(), store.verified_cas_scope():
        formed, proof, cutoff, rows = form_stock_books(
            study, strategy, market, dict(targets=grid), grids, shared, dates, matrix, matrix, folder/"study.json",
            files, hashes, store, folder, binary, None, {}, io_workers=4)
    trial = "blind-stock-" + study_ref["sha256"][:40]
    admission = {k: formed[k] for k in ("formation_contract","task_id","lane","accounts","strategy_ref",
                                         "market_ref","source_execution")}
    admission.update(schema="qr-research-order-admission-v2", principal="research", trial_id=trial,
                     build_sha256=client.settings["build_sha256"], formation_ref=proof,
                     clock=dict(information_cutoff=cutoff, execution_phase="open", timezone="Asia/Shanghai"))
    return publish_spec(client.release, folder, admission, rows)
