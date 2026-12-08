"""Retain the actual AER daily model's 21 price and four macro sources.

Queries are injected and read only. Generation uses the verified retained files;
the pure decision module cannot read a database or the old backtesting project.
"""
from __future__ import annotations

from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd
import numpy as np

from quant_research.adapters.storage import file_hash, json_value, write_json
from quant_research.continuity.contracts import environment_identity, require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research_signals import aer_deployed as signal

SCHEMA = "aer_true_top1_sources_v1"
C889_POLICY_SHA = "7bf4b1d65c7c821ae7d558d9981ab18902954ce0e98a81e0b78e9a6102d078bc"
C889_NO_INSTRUCTION = (
    "2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08",
    "2020-01-09", "2020-01-10", "2020-01-13", "2020-01-14",
)


def _ref(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": file_hash(path), "bytes": path.stat().st_size}


def retain_sources(query, destination, *, end):
    """Freeze the deployed call's source closure with its original raw-price basis."""
    root = Path(destination)
    require(not root.exists(), "AER source destination already exists")
    end_date = pd.Timestamp(end).strftime("%Y%m%d")
    root.mkdir(parents=True)
    manifest = {"schema": SCHEMA, "source_end": end_date,
                "visibility": "retained_database_version_not_first_publication",
                "price_basis": "raw_price", "tables": {}}
    definitions = source_queries(end_date)
    for name, (sql, params) in definitions.items():
        _retain(query, root, manifest, name, sql, params)
    manifest["retained_at"] = datetime.now(timezone.utc).isoformat()
    write_json(root / "manifest.json", manifest)
    return _ref(root / "manifest.json")


def source_queries(end_date):
    tables = {}
    for code in signal.REQUIRED_CODES:
        data_type = "index" if code == "000300.SH" else "etf"
        sql = ("SELECT trade_date,open_price,close_price,adj_factor FROM instrument_daily "
               "WHERE ts_code=%s AND data_type=%s AND trade_date<=%s ORDER BY trade_date")
        tables["daily_" + code] = (sql, (code, data_type, end_date))
    definitions = {
        "shibor": ("SELECT trade_date,rate_1w FROM market_shibor WHERE trade_date<=%s ORDER BY trade_date", (end_date,)),
        "hsgt": ("SELECT trade_date,north_money FROM market_moneyflow_hsgt WHERE trade_date<=%s ORDER BY trade_date", (end_date,)),
        "yields": ("SELECT trade_date,curve_term,yield_rate FROM market_yield_curve_cb WHERE curve_code='1001.CB' AND curve_type='0' AND curve_term IN (1.0000,10.0000) AND trade_date<=%s ORDER BY trade_date,curve_term", (end_date,)),
        "lpr": ("SELECT trade_date,rate_1y,rate_5y FROM market_lpr WHERE trade_date<=%s ORDER BY trade_date", (end_date,)),
    }
    return {**tables, **definitions}


def _retain(query, root, manifest, name, sql, params):
    raw = query(sql, params)
    require(isinstance(raw, pd.DataFrame) and not raw.empty,
            "AER source query missing rows", table=name)
    frame = raw.copy()
    dates = pd.to_datetime(frame.trade_date.astype(str), errors="coerce")
    require(dates.notna().all(), "AER source has invalid date", table=name)
    path = root / (name + ".parquet")
    frame.to_parquet(path, index=False)
    manifest["tables"][name] = {
        "ref": _ref(path), "rows": len(frame), "sql": sql,
        "parameters": list(params), "first_date": dates.min().strftime("%Y-%m-%d"),
        "last_date": dates.max().strftime("%Y-%m-%d"),
    }
    write_json(root / "manifest.partial.json", manifest)


def _price(frame, code):
    frame = frame.copy()
    frame["trade_date"] = pd.to_datetime(frame.trade_date.astype(str))
    for column in ("open_price", "close_price", "adj_factor"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["open_price", "close_price"]).drop_duplicates("trade_date")
    frame.sort_values("trade_date", inplace=True)
    require(len(frame) >= 2 and frame.open_price.gt(0).all() and frame.close_price.gt(0).all(),
            "AER price data invalid", code=code)
    frame["adj_factor_available"] = frame.adj_factor.notna() & (frame.adj_factor > 0)
    frame["exec_open"] = frame.open_price
    frame["signal_close"] = frame.close_price
    frame.attrs["price_basis"] = "raw_price"
    return frame


def _macro(frame, name):
    frame = frame.copy()
    frame["trade_date"] = pd.to_datetime(frame.trade_date.astype(str))
    if name == "yields":
        frame["curve_term"] = pd.to_numeric(frame.curve_term, errors="coerce")
        frame["yield_rate"] = pd.to_numeric(frame.yield_rate, errors="coerce")
        frame = frame.pivot_table(index="trade_date", columns="curve_term",
                                  values="yield_rate", aggfunc="last").reset_index()
        frame.rename(columns={1.0: "yield_1y", 10.0: "yield_10y"}, inplace=True)
        frame["yield_spread_10y_1y"] = frame.yield_10y - frame.yield_1y
        return frame.dropna(subset=["yield_spread_10y_1y"])
    columns = {"shibor": ("rate_1w",), "hsgt": ("north_money",),
               "lpr": ("rate_1y", "rate_5y")}[name]
    for column in columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    required = "rate_1y" if name == "lpr" else columns[0]
    return frame.dropna(subset=[required]).drop_duplicates("trade_date")


def _provider_rows(ref, workspace):
    raw = json.loads(verify_ref(ref, workspace).read_bytes())
    require(raw.get("code") == 0 and isinstance(raw.get("data"), dict),
            "AER provider response failed")
    fields = raw["data"].get("fields") or []
    rows = pd.DataFrame(raw["data"].get("items") or [], columns=fields)
    require({"ts_code", "trade_date", "open", "close"} <= set(rows.columns),
            "AER provider quote fields differ")
    return rows


def retain_price_extension(source_ref, *, index_ref, fund_overlap_ref, fund_new_ref,
                           destination, workspace=None):
    """Append verified 11/13 raw ETF/index prices after exact 11/12 overlap checks."""
    workspace = Path(workspace or Path.cwd())
    root = Path(destination)
    require(not root.exists(), "AER price extension destination already exists")
    daily, _, parent = load_sources(source_ref, workspace=workspace)
    require(parent["source_end"] == "20261113" and
            all(parent["tables"]["daily_" + code]["last_date"] == "2026-11-12"
                for code in signal.REQUIRED_CODES),
            "AER extension expected the retained 11/12 price tail")
    index_rows = _provider_rows(index_ref, workspace)
    fund_overlap = _provider_rows(fund_overlap_ref, workspace)
    fund_new = _provider_rows(fund_new_ref, workspace)
    require(set(index_rows.ts_code) == {"000300.SH"}, "AER index identity differs")
    codes = set(signal.REQUIRED_CODES) - {"000300.SH"}
    appended = {}
    comparisons = []
    for code in signal.REQUIRED_CODES:
        old = daily[code]
        source = index_rows if code == "000300.SH" else fund_new
        overlap = index_rows if code == "000300.SH" else fund_overlap
        prior = overlap.loc[(overlap.ts_code == code) & (overlap.trade_date == "20261112")]
        addition = source.loc[(source.ts_code == code) & (source.trade_date == "20261113")]
        require(len(prior) == len(addition) == 1, "AER provider price coverage differs", code=code)
        db = old.loc[old.trade_date == pd.Timestamp("2026-11-12")].iloc[0]
        prior = prior.iloc[0]
        require(float(db.open_price) == float(prior.open) and
                float(db.close_price) == float(prior.close),
                "AER DB/provider overlap price differs", code=code)
        row = addition.iloc[0]
        require(float(row.open) > 0 and float(row.close) > 0,
                "AER provider extension price invalid", code=code)
        appended[code] = {"trade_date": "20261113", "open_price": row.open,
                          "close_price": row.close, "adj_factor": None}
        comparisons.append({"code": code, "overlap_date": "2026-11-12",
                            "open_exact": True, "close_exact": True})
    root.mkdir(parents=True)
    extended = dict(parent)
    extended["tables"] = dict(parent["tables"])
    extended["price_extension_refs"] = [index_ref, fund_overlap_ref, fund_new_ref]
    extended["parent_ref"] = source_ref
    extended["visibility"] = "mixed_database_provider_current_vintage_not_first_publication"
    for code, row in appended.items():
        name = "daily_" + code
        prior = pd.read_parquet(verify_ref(parent["tables"][name]["ref"], workspace))
        prior["trade_date"] = prior.trade_date.astype(str)
        for column in ("open_price", "close_price", "adj_factor"):
            prior[column] = pd.to_numeric(prior[column], errors="coerce")
        update = prior.reindex(range(len(prior) + 1))
        for column, value in row.items():
            update.loc[len(prior), column] = value
        path = root / (name + ".parquet")
        update.to_parquet(path, index=False)
        extended["tables"][name] = {**parent["tables"][name], "ref": _ref(path),
                                    "rows": len(update), "last_date": "2026-11-13",
                                    "extension_date": "2026-11-13"}
    extended["extension_overlap"] = comparisons
    extended["retained_at"] = datetime.now(timezone.utc).isoformat()
    write_json(root / "manifest.json", extended)
    return _ref(root / "manifest.json")


def load_sources(source_ref, *, workspace=None):
    """Return verified source frames and manifest; no live-query fallback."""
    workspace = Path(workspace or Path.cwd())
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(manifest.get("schema") == SCHEMA and manifest.get("price_basis") == "raw_price",
            "AER source schema or price basis differs")
    for ref in manifest.get("price_extension_refs", []):
        verify_ref(ref, workspace)
    if manifest.get("parent_ref"):
        verify_ref(manifest["parent_ref"], workspace)
    expected = {"daily_" + code for code in signal.REQUIRED_CODES} | {"shibor", "hsgt", "yields", "lpr"}
    require(set(manifest["tables"]) == expected, "AER source closure differs")
    raw = {name: pd.read_parquet(verify_ref(entry["ref"], workspace))
           for name, entry in manifest["tables"].items()}
    daily = {code: _price(raw["daily_" + code], code) for code in signal.REQUIRED_CODES}
    macros = {name: _macro(raw[name], name) for name in ("shibor", "hsgt", "yields", "lpr")}
    return daily, macros, manifest


def generate(source_ref, *, as_of_date, workspace=None):
    daily, macros, manifest = load_sources(source_ref, workspace=workspace)
    require(pd.Timestamp(as_of_date) <= pd.Timestamp(manifest["source_end"]),
            "AER requested cutoff exceeds retained source")
    decision = signal.compute_decision(as_of_date, daily=daily, **macros)
    return decision, {"source_ref": source_ref, "visibility": manifest["visibility"],
                      "price_basis": manifest["price_basis"],
                      "source_last_dates": {name: entry["last_date"]
                                            for name, entry in manifest["tables"].items()},
                      "requested_date": str(pd.Timestamp(as_of_date).date())}


def generate_stream(source_ref, dates, destination, *, workspace=None):
    """Generate one causal prefix per declared session from one verified source load.

    A failed run leaves a checked partial JSONL and receipt. Reentry may resume it
    only with the same source, dates and native code bytes. No downstream Base
    consumer should accept the stream until the complete batch receipt is present.
    """
    return _generate_stream(source_ref, dates, destination, workspace=workspace,
                            c889_policy_ref=None, cohort=None)


def generate_c889_base_stream(source_ref, dates, destination, *, policy_ref,
                              calendar_ref, cohort, workspace=None, max_new_dates=None):
    """Only the approved C889 2020/continuous deployed Base representation."""
    require(cohort == "continuous", "AER C889 generation uses one reusable continuous stream")
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research.continuity.owner_lock import exclusive_owner
    root = Path(destination)
    owner = (exclusive_owner(root / "writer.lock", metadata={"purpose": "c889_base_stream"})
             if resolved_nas_unc(root) is not None else nullcontext())
    with owner:
        return _generate_stream(source_ref, dates, root, workspace=workspace,
                                c889_policy_ref=policy_ref, calendar_ref=calendar_ref,
                                cohort=cohort, max_new_dates=max_new_dates)


def _c889_policy(ref, cohort, workspace):
    require(cohort in ("cash_start_2020", "continuous"), "AER C889 cohort differs")
    require(ref.get("sha256") == C889_POLICY_SHA, "AER C889 policy identity differs")
    policy = json.loads(verify_ref(ref, workspace).read_bytes())
    require(policy.get("schema") == "c889_parent_finite_historical_representation_policy_v1" and
            policy.get("cohorts") == ["cash_start_2020", "continuous"] and
            cohort in policy["cohorts"] and
            policy.get("items") == ["AER234-05", "AER235-01", "AER235-02",
                                    "AER235-04", "AER235-05"] and
            policy.get("initial_cash") == 50000 and policy.get("initial_positions") == {} and
            policy.get("typed_empty_prefix") == {
                "all_other_original_temporal_guards_preserved": True,
                "max_date": None, "method": "fetch_daily", "rows": 0,
                "strictly_before": "2020-11-16", "ts_code": "588000.SH"} and
            policy.get("no_new_instruction_dates") == list(C889_NO_INSTRUCTION) and
            policy.get("no_new_instruction", {}).get("only_actual_no_live_predictions_below_504") is True and
            policy.get("no_new_instruction", {}).get("model_or_cash_forecast") is False,
            "AER C889 policy scope or semantics differs")
    return policy


def _c889_sessions(calendar_ref, last_date, workspace):
    calendar = json.loads(verify_ref(calendar_ref, workspace).read_bytes())
    if calendar.get("endpoint") == "trade_cal":
        require(calendar.get("fields") == ["exchange", "cal_date", "is_open", "pretrade_date"],
                "AER C889 calendar format differs")
        dates_frame = pd.DataFrame(calendar["rows"])
        require(set(dates_frame.exchange) == {"SSE"}, "AER C889 calendar exchange differs")
        return sorted(pd.to_datetime(dates_frame.loc[
            dates_frame.is_open.eq(1) &
            dates_frame.cal_date.ge("20200102") &
            dates_frame.cal_date.le(last_date.replace("-", "")), "cal_date"
        ]).dt.strftime("%Y-%m-%d").tolist())
    require(set(calendar) == {"sessions", "parent_ref", "extension_ref"},
            "AER C889 assembled calendar format differs")
    parent = json.loads(verify_ref(calendar["parent_ref"], workspace).read_bytes())
    extension = json.loads(verify_ref(calendar["extension_ref"], workspace).read_bytes())
    require(parent.get("api_name") == "trade_cal" and
            parent.get("params", {}).get("exchange") == "SSE" and
            extension.get("code") == 0 and
            extension.get("data", {}).get("fields") ==
            ["exchange", "cal_date", "is_open", "pretrade_date"],
            "AER C889 assembled calendar sources differ")
    verify_ref(parent["source_ref"], workspace)
    from_parent = {row["date"] for row in parent["rows"] if row["is_open"]}
    from_extension = {pd.Timestamp(row[1]).strftime("%Y-%m-%d")
                      for row in extension["data"]["items"] if row[0] == "SSE" and row[2] == 1}
    require(calendar["sessions"] == sorted(from_parent | from_extension),
            "AER C889 assembled sessions differ from verified raw calendar")
    return [date for date in calendar["sessions"] if "2020-01-02" <= date <= last_date]


def _native_code_hashes():
    return {package + "/" + name: file_hash(Path(__file__).resolve().parent.parent / package / name)
            for package, name in (("quant_research_signals", "aer_deployed.py"),
                                  ("quant_research_signals", "aer_deployed_components.py"),
                                  ("quant_research_signal_runtime", "aer_deployed.py"))}


def _generate_stream(source_ref, dates, destination, *, workspace, c889_policy_ref,
                     cohort, calendar_ref=None, max_new_dates=None):
    root = Path(destination)
    sessions = [pd.Timestamp(day).strftime("%Y-%m-%d") for day in dates]
    require(sessions and sessions == sorted(set(sessions)),
            "AER stream sessions must be nonempty, sorted and unique")
    c889 = c889_policy_ref is not None
    require(max_new_dates is None or
            (c889 and isinstance(max_new_dates, int) and max_new_dates > 0),
            "AER bounded partial generation is C889-only with positive count")
    if c889:
        _c889_policy(c889_policy_ref, cohort, Path(workspace or Path.cwd()))
        official = _c889_sessions(calendar_ref, sessions[-1], Path(workspace or Path.cwd()))
        require(sessions == official and set(C889_NO_INSTRUCTION) <= set(sessions),
                "AER C889 Base stream differs from full official scope")
    else:
        require(cohort is None, "AER ordinary stream has no C889 cohort")
    native_code = _native_code_hashes()
    identity = {"source_ref": source_ref, "environment": environment_identity(),
        "purpose": "c889_deployed_base_only" if c889 else "ordinary_deployed_base",
        "c889_policy_ref": c889_policy_ref, "calendar_ref": calendar_ref,
        "cohort": cohort,
        "dates_count": len(sessions), "first_date": sessions[0], "last_date": sessions[-1],
        "dates_sha256": hashlib.sha256(
        json.dumps(sessions, separators=(",", ":")).encode()).hexdigest(),
        "native_code_sha256": native_code}
    partial, receipt_path = root / "decisions.partial.jsonl", root / "stream.partial.json"
    final = root / "decisions.jsonl"
    root.mkdir(parents=True, exist_ok=True)
    if final.exists():
        batch = root / "batch-result.json"
        if batch.exists():
            result = json.loads(batch.read_bytes())
            require(result.get("complete") is True and result.get("identity") == identity and
                    result.get("worker", {}).get("completed_dates") == len(sessions) and
                    result.get("decisions_ref", {}).get("sha256") == file_hash(final),
                    "AER completed stream identity or bytes changed")
            _verify_rows(final, sessions, c889=c889)
            return {"decisions_ref": _ref(final), "batch_result_ref": _ref(batch)}
        require(not partial.exists() and receipt_path.exists(),
                "AER renamed stream lacks recoverable partial receipt")
        prior = json.loads(receipt_path.read_bytes())
        require(prior.get("identity") == identity and prior.get("completed_dates") == len(sessions) and
                prior.get("partial_sha256") == file_hash(final),
                "AER renamed stream cannot be recovered")
        _verify_rows(final, sessions, c889=c889)
        _, _, manifest = load_sources(source_ref, workspace=workspace)
        require(_native_code_hashes() == native_code, "AER native source changed during recovery")
        result = _completed_result(identity, sessions, _ref(final), manifest)
        write_json(batch, result)
        receipt_path.unlink()
        return {"decisions_ref": _ref(final), "batch_result_ref": _ref(batch)}
    completed = 0
    digest = hashlib.sha256()
    if c889 and partial.is_file() and partial.stat().st_size == 0 and not receipt_path.exists():
        write_json(receipt_path, {"identity": identity, "status": "partial", "committed_bytes": 0,
                                  "completed_dates": 0, "partial_sha256": digest.hexdigest()})
    if partial.exists() or receipt_path.exists():
        require(partial.exists() and receipt_path.exists(), "AER partial stream pair incomplete")
        prior = json.loads(receipt_path.read_bytes())
        require(prior["identity"] == identity, "AER partial stream identity or bytes changed")
        with partial.open("r+b") as existing:
            size = partial.stat().st_size
            committed_bytes = prior.get("committed_bytes", size)
            require(type(committed_bytes) is int and 0 <= committed_bytes <= size,
                    "AER partial stream lost committed bytes")
            require(c889 or committed_bytes == size, "AER partial stream identity or bytes changed")
            prefix = existing.read(committed_bytes)
            digest.update(prefix)
            require(digest.hexdigest() == prior["partial_sha256"] and
                    prefix.count(b"\n") == prior["completed_dates"],
                    "AER partial stream identity or bytes changed")
            if c889 and size > committed_bytes:
                existing.truncate(committed_bytes)
        completed = _verify_rows(partial, sessions, c889=c889)
        require(completed == prior["completed_dates"] and completed <= len(sessions),
                "AER partial stream count differs")
    else:
        partial.write_bytes(b"")
        write_json(receipt_path, {"identity": identity, "status": "partial", "committed_bytes": 0,
                                  "completed_dates": 0, "partial_sha256": digest.hexdigest()})
    daily, macros, manifest = load_sources(source_ref, workspace=workspace)
    require(pd.Timestamp(sessions[-1]) <= pd.Timestamp(manifest["source_end"]),
            "AER stream cutoff exceeds retained sources")
    sources = {**{"daily_" + code: frame for code, frame in daily.items()}, **macros}
    compute = (signal._compute_c889_base_decision if c889 else signal.compute_decision)
    extra = {"calculations": signal._prepare_c889_stream_calculations(
        through_date=sessions[-1], daily=daily, **macros)} if c889 else {}
    selected_days = sessions[completed:(completed + max_new_dates if max_new_dates else None)]
    cutoffs = pd.DatetimeIndex(selected_days)
    visible = {}
    for name, frame in sources.items():
        source_dates = pd.DatetimeIndex(frame.trade_date.dropna()).sort_values()
        visible[name] = (source_dates.searchsorted(cutoffs, side="right"), source_dates.strftime("%Y-%m-%d"))
    with ExitStack() as resources:
        output = None
        for offset, day in enumerate(selected_days):
            try:
                no_instruction = False
                try:
                    decision = compute(day, daily=daily, **macros, **extra)
                except RuntimeError as exc:
                    if not (c889 and day in C889_NO_INSTRUCTION and
                            str(exc) == "adaptive ETF true top1 model produced no live predictions"):
                        raise
                    decision = None
                    no_instruction = True
                require(not no_instruction or day in C889_NO_INSTRUCTION,
                        "AER no-instruction outside original nine dates")
                require(no_instruction or day not in C889_NO_INSTRUCTION,
                        "AER original failed date unexpectedly produced a target")
                input_max_dates = []
                for name, (counts, max_dates) in visible.items():
                    count = int(counts[offset])
                    optional_empty = c889 and name == "daily_588000.SH" and day < "2020-11-16"
                    require(count > 0 or optional_empty,
                            "AER stream input missing on date", source=name, date=day)
                    input_max_dates.append({"source": name, "rows": count,
                                            "max_date": max_dates[count - 1] if count else None})
                row = {"as_of_date": day, "decision": decision,
                       "input_max_dates": input_max_dates,
                       "evidence_class": manifest["visibility"],
                       "instruction_status": "NO_NEW_INSTRUCTION" if no_instruction else "RETURNED_TARGET",
                       "actual_target_event": not no_instruction}
                if no_instruction:
                    row["original_error"] = "RuntimeError: adaptive ETF true top1 model produced no live predictions"
                line = (json.dumps(json_value(row), ensure_ascii=False, sort_keys=True,
                                   separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
                if output is None:
                    output = resources.enter_context(partial.open("ab"))
                output.write(line)
                digest.update(line)
                completed += 1
                if not c889 or completed % 10 == 0 or offset == len(selected_days) - 1:
                    output.flush()
                    write_json(receipt_path, {"identity": identity, "status": "partial",
                                              "completed_dates": completed, "committed_bytes": output.tell(),
                                              "partial_sha256": digest.hexdigest()})
            except Exception as exc:
                # The last published checkpoint alone owns the committed prefix.
                prior = json.loads(receipt_path.read_bytes())
                write_json(receipt_path, {**prior, "status": "failed", "failed_date": day,
                                          "error_type": type(exc).__name__, "error": str(exc)})
                raise
    require(file_hash(partial) == digest.hexdigest(), "AER partial stream bytes changed during generation")
    if completed < len(sessions):
        require(_native_code_hashes() == native_code,
                "AER native source changed during partial generation")
        require(_verify_rows(partial, sessions, c889=c889) == completed,
                "AER partial generation count differs")
        return {"partial_ref": _ref(partial), "partial_receipt_ref": _ref(receipt_path),
                "completed_dates": completed, "complete": False}
    require(_native_code_hashes() == native_code, "AER native source changed during generation")
    partial.replace(final)
    result = _completed_result(identity, sessions, _ref(final), manifest)
    write_json(root / "batch-result.json", result)
    receipt_path.unlink()
    return {"decisions_ref": _ref(final),
            "batch_result_ref": _ref(root / "batch-result.json")}


def _verify_rows(path, sessions, *, c889=False):
    lines = path.read_text(encoding="utf-8").splitlines()
    require(len(lines) <= len(sessions), "AER stream has extra dates")
    sources = {"daily_" + code for code in signal.REQUIRED_CODES} | {"shibor", "hsgt", "yields", "lpr"}
    for index, line in enumerate(lines):
        row = json.loads(line)
        calls = row.get("input_max_dates") or []
        raw_decision = row.get("decision")
        decision = raw_decision or {}
        metadata = decision.get("metadata") or {}
        weights = decision.get("target_weights") or {}
        day = sessions[index]
        quote_ok = all(
            (call.get("rows", 0) == 0 and call.get("max_date") is None
             if c889 and call.get("source") == "daily_588000.SH" and day < "2020-11-16"
             else call.get("rows", 0) > 0 and call.get("max_date", "9999") <= day)
            for call in calls)
        no_instruction = c889 and day in C889_NO_INSTRUCTION
        decision_ok = (raw_decision is None and not weights and
                       row.get("instruction_status") == "NO_NEW_INSTRUCTION" and
                       row.get("original_error") ==
                       "RuntimeError: adaptive ETF true top1 model produced no live predictions" and
                       row.get("actual_target_event") is False) if no_instruction else (
            metadata.get("contract_id") == signal.CONTRACT_ID and
            metadata.get("source_model") == signal.MODEL_NAME and
            metadata.get("model_score_date", "9999") <= day and
            metadata.get("latest_decision_basis_date", "9999") <= day and
            weights and all(float(value) >= 0 for value in weights.values()) and
            sum(weights.values()) <= 1.0 + 1e-9)
        require(row.get("as_of_date") == day and "error" not in row and
                len(calls) == 25 and {call.get("source") for call in calls} == sources and
                quote_ok and decision_ok,
                "AER partial stream date or decision differs")
    return len(lines)


def load_c889_base_prefixes(decisions_ref, batch_result_ref, *, policy_ref,
                            calendar_ref, cohort, workspace=None):
    """Read the approved historical Base stream for native account construction."""
    workspace = Path(workspace or Path.cwd())
    _c889_policy(policy_ref, cohort, workspace)
    path = verify_ref(decisions_ref, workspace)
    batch = json.loads(verify_ref(batch_result_ref, workspace).read_bytes())
    identity = batch.get("identity") or {}
    require(batch.get("complete") is True and
            batch.get("decisions_ref", {}).get("sha256") == decisions_ref.get("sha256") and
            identity.get("purpose") == "c889_deployed_base_only" and
            identity.get("c889_policy_ref") == policy_ref and
            identity.get("calendar_ref") == calendar_ref and
            identity.get("cohort") == "continuous" and
            identity.get("native_code_sha256") == _native_code_hashes(),
            "AER C889 completed Base identity differs")
    sessions = _c889_sessions(calendar_ref, identity["last_date"], workspace)
    require(identity.get("first_date") == "2020-01-02" and
            identity.get("dates_count") == len(sessions) and
            identity.get("dates_sha256") == hashlib.sha256(
                json.dumps(sessions, separators=(",", ":")).encode()).hexdigest() and
            batch.get("worker", {}).get("completed_dates") == len(sessions),
            "AER C889 Base calendar or count differs")
    _verify_rows(path, sessions, c889=True)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if cohort == "cash_start_2020":
        rows = [row for row in rows if row["as_of_date"] <= "2020-12-31"]
    dates, targets, receipts = [], [], []
    for row in rows:
        day = pd.Timestamp(row["as_of_date"])
        decision = row["decision"]
        if decision is None:
            weights = {}
            receipt = {"formation_date": day, "basis_date": pd.NaT,
                       "model_score": np.nan, "synthetic_decision_date": None,
                       "original_decision_sha256": None,
                       "input_rows": sum(call["rows"] for call in row["input_max_dates"]),
                       "evidence_class": "original_failed_no_prediction_policy_empty_initial_execution_placeholder",
                       "gross": 0.0, "instruction_status": "NO_NEW_INSTRUCTION",
                       "actual_target_event": False}
        else:
            weights = decision["target_weights"]
            metadata = decision["metadata"]
            receipt = {"formation_date": day,
                       "basis_date": pd.Timestamp(metadata["latest_decision_basis_date"]),
                       "model_score": metadata["model_score"],
                       "synthetic_decision_date": metadata["decision_trade_date"],
                       "original_decision_sha256": canonical_hash(decision),
                       "input_rows": sum(call["rows"] for call in row["input_max_dates"]),
                       "evidence_class": row["evidence_class"], "gross": sum(weights.values()),
                       "instruction_status": "RETURNED_ORIGINAL_TARGET",
                       "actual_target_event": True}
        dates.append(day)
        targets.append(weights)
        receipts.append(receipt)
    require(len(rows) == len(_c889_sessions(calendar_ref, rows[-1]["as_of_date"], workspace)),
            "AER C889 selected cohort calendar differs")
    return (pd.DataFrame(targets, index=pd.DatetimeIndex(dates)).fillna(0.0),
            pd.DataFrame(receipts))


def _verified_ref(ref, workspace):
    path = verify_ref(ref, workspace)
    require("bytes" not in ref or path.stat().st_size == ref["bytes"],
            "AER Base referenced byte count differs")
    return path


def _validate_base_evidence(validation_ref, source_ref, code_files,
                            c889_policy_ref, calendar_ref, workspace):
    validation = json.loads(_verified_ref(validation_ref, workspace).read_bytes())
    cases = validation.get("cases") or []
    require(validation.get("source_ref") == source_ref and
            validation.get("native_source_sha256") == code_files and
            cases and all(case.get("exact") is True for case in cases),
            "AER Base validation source, code or cases differ")
    if c889_policy_ref is None:
        require(len(cases) >= 7, "AER ordinary Base validation coverage differs")
    else:
        require(validation.get("status") == "passed" and len(cases) == 209 and
                [case.get("date") for case in cases] ==
                _c889_sessions(calendar_ref, "2020-11-13", workspace) and
                [case.get("kind") for case in cases[:9]] == ["original_no_instruction"] * 9 and
                [case.get("kind") for case in cases[9:]] == ["original_target"] * 200 and
                validation.get("policy_ref") == c889_policy_ref,
                "AER C889 Base validation coverage differs")
    return validation


def freeze_base(source_ref, dates, destination, *, calendar_ref, validation_ref,
                c889_policy_ref=None, workspace=None):
    """Generate one reusable stream and freeze its complete Base source manifest."""
    workspace = Path(workspace or Path.cwd())
    root = Path(destination)
    code_files = _native_code_hashes()
    _validate_base_evidence(validation_ref, source_ref, code_files,
                            c889_policy_ref, calendar_ref, workspace)
    sessions = [pd.Timestamp(day).strftime("%Y-%m-%d") for day in dates]
    require(sessions and sessions == [day for day in
            _c889_sessions(calendar_ref, sessions[-1], workspace) if day >= sessions[0]],
            "AER Base dates differ from verified official calendar")
    manifest_path = root / "base-manifest.json"
    require(not manifest_path.exists(), "AER Base manifest already exists")
    if c889_policy_ref is None:
        result = generate_stream(source_ref, sessions, root / "stream", workspace=workspace)
    else:
        result = generate_c889_base_stream(
            source_ref, sessions, root / "stream", policy_ref=c889_policy_ref,
            calendar_ref=calendar_ref, cohort="continuous", workspace=workspace)
    batch = json.loads(verify_ref(result["batch_result_ref"], workspace).read_bytes())
    require(batch.get("complete") is True and
            batch.get("identity", {}).get("native_code_sha256") == code_files and
            batch.get("identity", {}).get("source_ref") == source_ref,
            "AER Base generated stream identity differs")
    manifest = {"schema": "aer_deployed_base_v1", "complete": True,
                "mode": "c889_deployed_base_only" if c889_policy_ref else "ordinary_deployed_base",
                "source_ref": source_ref, "calendar_ref": calendar_ref,
                "validation_ref": validation_ref, "c889_policy_ref": c889_policy_ref,
                "code_files": code_files, **result}
    write_json(manifest_path, manifest)
    manifest_ref = _ref(manifest_path)
    load_base(manifest_ref, workspace=workspace)
    return manifest_ref


def load_base(manifest_ref, *, workspace=None):
    """Verify a completed, reusable native Base before any account reads it."""
    workspace = Path(workspace or Path.cwd())
    manifest = json.loads(_verified_ref(manifest_ref, workspace).read_bytes())
    require(manifest.get("schema") == "aer_deployed_base_v1" and
            manifest.get("complete") is True and
            manifest.get("mode") in {"ordinary_deployed_base", "c889_deployed_base_only"} and
            manifest.get("code_files") == _native_code_hashes(),
            "AER Base manifest schema, completion or code differs")
    c889 = manifest["mode"] == "c889_deployed_base_only"
    policy_ref = manifest.get("c889_policy_ref")
    require(c889 == (policy_ref is not None), "AER Base C889 mode differs")
    if c889:
        _c889_policy(policy_ref, "continuous", workspace)
    source_ref = manifest["source_ref"]
    source = json.loads(_verified_ref(source_ref, workspace).read_bytes())
    require(source.get("schema") == SCHEMA and source.get("price_basis") == "raw_price" and
            set(source.get("tables", {})) ==
            {"daily_" + code for code in signal.REQUIRED_CODES} | {"shibor", "hsgt", "yields", "lpr"},
            "AER Base source closure differs")
    for entry in source["tables"].values():
        _verified_ref(entry["ref"], workspace)
    for ref in source.get("price_extension_refs", []):
        _verified_ref(ref, workspace)
    if source.get("parent_ref"):
        parent = json.loads(_verified_ref(source["parent_ref"], workspace).read_bytes())
        for entry in parent["tables"].values():
            _verified_ref(entry["ref"], workspace)
    _validate_base_evidence(manifest["validation_ref"], source_ref,
                            manifest["code_files"], policy_ref,
                            manifest["calendar_ref"], workspace)
    decisions_path = _verified_ref(manifest["decisions_ref"], workspace)
    batch = json.loads(_verified_ref(manifest["batch_result_ref"], workspace).read_bytes())
    identity = batch.get("identity") or {}
    require(batch.get("complete") is True and
            batch.get("decisions_ref") == manifest["decisions_ref"] and
            identity.get("source_ref") == source_ref and
            identity.get("native_code_sha256") == manifest["code_files"] and
            identity.get("calendar_ref") == (manifest["calendar_ref"] if c889 else None) and
            identity.get("c889_policy_ref") == policy_ref and
            identity.get("cohort") == ("continuous" if c889 else None) and
            identity.get("purpose") == manifest["mode"],
            "AER Base stream identity or references differ")
    sessions = _c889_sessions(manifest["calendar_ref"], identity["last_date"], workspace)
    if not c889:
        sessions = [day for day in sessions if day >= identity["first_date"]]
    require(sessions and sessions[0] == identity["first_date"] and
            len(sessions) == identity["dates_count"] == batch.get("worker", {}).get("completed_dates") and
            identity["dates_sha256"] == hashlib.sha256(
                json.dumps(sessions, separators=(",", ":")).encode()).hexdigest() and
            _verify_rows(decisions_path, sessions, c889=c889) == len(sessions),
            "AER Base complete stream or calendar differs")
    return manifest


def _completed_result(identity, sessions, decisions_ref, manifest):
    return {"complete": True, "worker": {"completed_dates": len(sessions)},
            "identity": identity, "decisions_ref": decisions_ref,
            "first_date": sessions[0], "last_date": sessions[-1],
            "visibility": manifest["visibility"],
            "source_last_dates": {name: entry["last_date"]
                                  for name, entry in manifest["tables"].items()}}
