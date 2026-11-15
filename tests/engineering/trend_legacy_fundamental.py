"""Read-only I24-A03 source, frozen-state and target-mechanism audit.

No legacy module is imported and no account or central mutation is performed.
All outputs are written to an explicit engineering evidence destination.
"""
import argparse
import hashlib
import io
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
import time
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research_signal_runtime.trend_fundamental import (reference, retain_sources, retain_parent_sources,
    extend_parent_benchmarks, materialize_reconstruction, apply_stock_tail)
from quant_research_signal_runtime.trend_fundamental import extend_parent_weights
from quant_research_signal_runtime.trend_fundamental import provider_cohort_declarations
from quant_research_signal_runtime import adapter, trend_provider
from quant_research_signal_runtime.declarations import signal_cohorts
from quant_research.core.experiment import Experiment
from quant_research_signal_runtime.trend_deployed import prepare_market
from quant_research_signals.trend_comparable import component_scores, comparable_targets
from quant_research_signals.trend_fundamental import acceleration_state, carrier_targets, premium_absorption_parent


RUN = "20260729_trend_iter24_constituent_fundamental_denominator_repricing_full_capital_replacement"
ARCHIVE = Path("//FNOS/backtesting_archive/quant_research/objects/sha256")
INDEX = Path("//FNOS/backtesting_archive/quant_research/audits/legacy-top10-screen-20261115/candidate-document-index.json")


def original(logical):
    records = json.loads(INDEX.read_bytes())
    matches = [row for row in records if row[0] == RUN and row[1] == logical]
    assert len(matches) == 1, logical
    _, _, size, sha = matches[0]
    path = ARCHIVE/sha[:2]/sha[2:4]/sha
    assert path.stat().st_size == size and hashlib.sha256(path.read_bytes()).hexdigest() == sha
    return path


def query(sql, parameters=()):
    with CentralStore().connection() as con, con.cursor() as cursor:
        cursor.execute(sql, parameters)
        return pd.DataFrame(cursor.fetchall(), columns=[entry[0] for entry in cursor.description])


def oracle(root):
    panel_path = original("artifact_paths/constituent_denominator_state_panel")
    scores_path = original("artifact_paths/candidate_score_panel")
    allocation_path = original("artifact_paths/candidate_allocation_audit")
    targets_path = original("artifact_paths/target_positions")
    panel = pd.read_csv(panel_path, float_precision="round_trip", parse_dates=["trade_date"])
    panel = panel.rename(columns={"I24-A03": "acceleration"})
    state = acceleration_state(panel[["trade_date", "index_code", "acceleration"]])
    scores = pd.read_csv(scores_path, float_precision="round_trip", parse_dates=["formation_date"])
    expected = scores.groupby("formation_date")["I24-A03"].first()
    actual = state.reindex(expected.index)
    # The supporting score CSV was itself reloaded with pandas' default float
    # parser before the final result pack. Reproduce that recorded boundary.
    parsed = pd.read_csv(io.StringIO(actual.to_frame("state").to_csv(index=False)))["state"]
    parsed.index = actual.index
    pd.testing.assert_series_equal(parsed, expected, check_exact=True, check_names=False)
    parent_sha = "8da4bd8d7b65e51a7d85862745e73709978705fc2a8d0f9df7a11845a4072457"
    parent_path = ARCHIVE/parent_sha[:2]/parent_sha[2:4]/parent_sha
    assert hashlib.sha256(parent_path.read_bytes()).hexdigest() == parent_sha
    parent_source = pd.read_csv(parent_path, float_precision="round_trip", parse_dates=["formation_date"])
    parent_source = parent_source.loc[parent_source.item_id.eq("I09-A01")]
    fingerprint = json.loads(original("input_fingerprint.json").read_bytes())
    symbols = fingerprint["symbols"]
    parent = parent_source.pivot(index="formation_date", columns="ts_code", values="target_weight")
    parent = parent.reindex(index=expected.index, columns=symbols).fillna(0.)
    allocation = pd.read_csv(allocation_path, float_precision="round_trip", parse_dates=["formation_date"])
    allocation = allocation.loc[allocation.item_id.eq("I24-A03")].set_index("formation_date")
    eligible = pd.DataFrame(True, index=parent.index, columns=parent.columns)
    weights, audit = carrier_targets(parent, state, eligible)
    # The original allocation audit binds every target row, independent of CSV
    # rounding. Any difference can expose the historical next-open probe.
    signatures = weights.apply(lambda row: hashlib.sha256("|".join(
        f"{code}:{float(row[code]):.12f}" for code in symbols).encode()).hexdigest(), axis=1)
    exact_signature = signatures.eq(allocation.target_weight_signature.reindex(weights.index))
    frozen = pd.read_csv(targets_path, float_precision="round_trip", parse_dates=["formation_date"])
    frozen = frozen.loc[frozen.item_id.eq("I24-A03")]
    frozen_weights = frozen.pivot(index="formation_date", columns="ts_code", values="target_weight")
    frozen_weights = frozen_weights.reindex_like(weights).fillna(0.)
    delta = (weights-frozen_weights).abs()
    receipt = {"schema": "legacy_i24_a03_oracle_audit_v1", "source_refs": {
        "panel": reference(panel_path), "scores": reference(scores_path),
        "allocation": reference(allocation_path), "targets": reference(targets_path),
        "parent_targets": reference(parent_path)}, "runner_ref": reference(__file__),
        "strict_percentile_saved_parser_exact": True, "compared_state_formations": len(expected),
        "parent_target_start": str(parent.index.min().date()), "parent_target_end": str(parent.index.max().date()),
        "target_signature_equal_rows": int(exact_signature.sum()), "target_signature_rows": len(exact_signature),
        "all_positive_parent_eligibility_matches_original": bool(exact_signature.all()),
        "target_maximum_serialized_absolute_difference": float(delta.max().max()),
        "next_open_reconstruction_different_formations": weights.index[~exact_signature].strftime("%Y-%m-%d").tolist(),
        "boundary": "all-positive-parent reconstruction tests the effect of the original next-open eligibility probe; source clocks of the frozen parent require a separate audit"}
    audit.to_parquet(root/"target-mechanism-audit.parquet", index=False)
    write_json(root/"oracle.json", receipt)
    print(json.dumps({key: receipt[key] for key in ("strict_percentile_saved_parser_exact", "compared_state_formations",
          "parent_target_start", "parent_target_end", "target_signature_equal_rows", "target_signature_rows")}), flush=True)


def parent_oracle(root):
    source_path = Path("D:/bt_shared_data/research_artifacts/trend_following/20260724_trend_iter09_constituent_event_absorption_state_transition/constituent_event_feature_panel.csv")
    retained = root/"constituent_event_feature_panel.original.csv"
    shutil.copyfile(source_path, retained)
    assert reference(source_path)["sha256"] == reference(retained)["sha256"]
    features = pd.read_csv(retained, parse_dates=["formation_date"])
    base_sha = "334fd24b547bf72cc54219c9d19fce4e765cb085405aa7e6305559a6ba1b867e"
    parent_sha = "8da4bd8d7b65e51a7d85862745e73709978705fc2a8d0f9df7a11845a4072457"
    frames = []
    refs = {}
    for name, sha, item in (("base", base_sha, "CleanRoomBaseV1-comparable-score-replay"),
                             ("parent", parent_sha, "I09-A01")):
        path = ARCHIVE/sha[:2]/sha[2:4]/sha
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
        source = pd.read_csv(path, parse_dates=["formation_date"])
        source = source.loc[source.item_id.eq(item)]
        frames.append(source.pivot(index="formation_date", columns="ts_code", values="target_weight"))
        refs[name] = reference(path)
    base, parent = frames
    symbols = json.loads(original("input_fingerprint.json").read_bytes())["symbols"]
    parent = parent.reindex(columns=symbols)
    base = base.reindex_like(parent).fillna(0.)
    eligible = pd.DataFrame(True, index=base.index, columns=base.columns)
    actual = premium_absorption_parent(base, features, eligible)
    # Frozen target files were written, parsed, then republished. Apply the
    # same parser to the fresh calculation before an exact serialized check.
    actual_parsed = pd.read_csv(io.StringIO(actual.reset_index().to_csv(index=False)), parse_dates=["formation_date"])
    actual_parsed = actual_parsed.set_index("formation_date").reindex_like(parent).fillna(0.)
    unequal = actual_parsed.ne(parent).any(axis=1)
    quote_sql = "SELECT ts_code,trade_date,open_price,close_price FROM instrument_daily WHERE data_type='etf' AND ts_code IN ("+",".join(["%s"]*len(base.columns))+") AND trade_date BETWEEN %s AND %s"
    quote_params = (*base.columns, "20200814", "20251201")
    quotes = query(quote_sql, quote_params)
    quotes.to_parquet(root/"parent-quote-availability.parquet", index=False)
    quotes["trade_date"] = pd.to_datetime(quotes.trade_date.astype(str), format="%Y%m%d")
    current_close = quotes.pivot(index="trade_date", columns="ts_code", values="close_price")
    causal_eligible = current_close.notna().reindex(index=base.index, columns=base.columns).fillna(False)
    causal = premium_absorption_parent(base, features, causal_eligible)
    causal_parsed = pd.read_csv(io.StringIO(causal.reset_index().to_csv(index=False)), parse_dates=["formation_date"])
    causal_parsed = causal_parsed.set_index("formation_date").reindex_like(parent).fillna(0.)
    causal_unequal = causal_parsed.ne(parent).any(axis=1)
    result = {"schema": "legacy_i09_a01_parent_oracle_v1", "runner_ref": reference(__file__),
              "source_refs": {**refs, "features": reference(retained)},
              "source_feature_original_ref": reference(source_path),
              "feature_start": str(features.formation_date.min().date()),
              "feature_end": str(features.formation_date.max().date()),
              "formations": len(parent), "exact_formations_without_future_probe": int((~unequal).sum()),
              "different_formations": parent.index[unequal].strftime("%Y-%m-%d").tolist(),
              "maximum_absolute_difference": float((actual_parsed-parent).abs().max().max()),
              "exact_formations_current_close_eligibility": int((~causal_unequal).sum()),
              "current_close_different_formations": parent.index[causal_unequal].strftime("%Y-%m-%d").tolist(),
              "current_close_maximum_absolute_difference": float((causal_parsed-parent).abs().max().max()),
              "availability_source": {"sql": quote_sql, "parameters": list(quote_params),
                                      "ref": reference(root/"parent-quote-availability.parquet")},
              "boundary": "The original comparable Base targets still contain their original next-open availability filter; this test isolates the additional I09 admission and final-mask probes"}
    write_json(root/"parent-oracle.json", result)
    actual_parsed.to_parquet(root/"parent-reconstruction.parquet")
    causal_parsed.to_parquet(root/"parent-current-close-reconstruction.parquet")
    print(json.dumps({key: result[key] for key in ("feature_start", "feature_end", "formations",
                     "exact_formations_without_future_probe", "maximum_absolute_difference",
                     "exact_formations_current_close_eligibility", "current_close_maximum_absolute_difference")}), flush=True)


def comparable_oracle(root):
    archive = Path("artifacts/trend-continuous-v1/base-recovery/frozen_inputs.zip")
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == "aa333abbfb91b21867fb5b5d227c929be058a19f112122b02a8fe623df40a48e"
    fingerprint = json.loads(original("input_fingerprint.json").read_bytes())
    symbols = fingerprint["symbols"]
    with zipfile.ZipFile(archive) as frozen:
        member = next(name for name in frozen.namelist() if name.startswith("inputs/quotes/") and name.endswith(".parquet"))
        quotes = pd.read_parquet(io.BytesIO(frozen.read(member)))
    quotes = quotes.loc[quotes.quote_kind.eq("observed")].copy()
    quotes["trade_date"] = pd.to_datetime(quotes.trade_date)
    quotes = quotes.loc[quotes.trade_date.le("2025-12-01")]
    frames = prepare_market(quotes, symbols).frames
    calendar = pd.DatetimeIndex(sorted(quotes.loc[quotes.trade_date.ge("2020-08-14"), "trade_date"].unique()))
    config_path = Path("D:/bt_shared_data/research_artifacts/trend_following/20260723_trend_iter03_cleanroom_base_candidate_replay/cleanroom_base_registration.json")
    retained = root/"cleanroom_base_registration.original.json"
    shutil.copyfile(config_path, retained)
    components = json.loads(retained.read_bytes())["input_snapshot"]["family_mix_config"]["components"]
    started = time.perf_counter()
    scores, states = component_scores(frames, components, calendar, symbols)
    digest = lambda frame: hashlib.sha256(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes()).hexdigest()
    state_hashes = {name: digest(frame) for name, frame in states.items()}
    expected_hashes = fingerprint["component_state_hashes"]
    formations = calendar[::5][:-1]
    opens = quotes.pivot(index="trade_date", columns="ts_code", values="open").reindex(index=calendar, columns=symbols)
    closes = quotes.pivot(index="trade_date", columns="ts_code", values="close").reindex(index=calendar, columns=symbols)
    targets = comparable_targets(scores, formations, opens.shift(-1).notna().reindex(formations))
    causal = comparable_targets(scores, formations, closes.notna().reindex(formations))
    targets.index.name = causal.index.name = "formation_date"
    base_sha = "334fd24b547bf72cc54219c9d19fce4e765cb085405aa7e6305559a6ba1b867e"
    base_path = ARCHIVE/base_sha[:2]/base_sha[2:4]/base_sha
    source = pd.read_csv(base_path, parse_dates=["formation_date"])
    source = source.loc[source.item_id.eq("CleanRoomBaseV1-comparable-score-replay")]
    expected = source.pivot(index="formation_date", columns="ts_code", values="target_weight").reindex_like(targets).fillna(0.)
    parsed = pd.read_csv(io.StringIO(targets.reset_index().to_csv(index=False)), parse_dates=["formation_date"]).set_index("formation_date").reindex_like(expected)
    result = {"schema": "legacy_comparable_component_oracle_v1", "source_refs": {"quotes_archive": reference(archive),
              "configuration": reference(retained), "base_targets": reference(base_path)}, "runner_ref": reference(__file__),
              "calendar_length": len(calendar), "calendar_sha256": digest(pd.DataFrame(index=calendar)),
              "actual_component_hashes": state_hashes, "expected_component_hashes": expected_hashes,
              "all_component_hashes_exact": state_hashes == expected_hashes,
              "actual_score_hash": digest(scores), "expected_score_hash": fingerprint["base_score_hash"],
              "old_target_equal_formations": int(parsed.eq(expected).all(axis=1).sum()), "formations": len(formations),
              "old_target_max_absolute_difference": float((parsed-expected).abs().max().max()),
              "future_probe_changed_formations": targets.index[targets.ne(causal).any(axis=1)].strftime("%Y-%m-%d").tolist(),
              "future_probe_max_absolute_difference": float((targets-causal).abs().max().max()),
              "seconds": time.perf_counter()-started}
    scores.to_parquet(root/"component-scores.parquet")
    targets.to_parquet(root/"comparable-original-eligibility.parquet")
    causal.to_parquet(root/"comparable-causal-eligibility.parquet")
    write_json(root/"comparable-oracle.json", result)
    print(json.dumps({key: result[key] for key in ("all_component_hashes_exact", "old_target_equal_formations",
                     "formations", "old_target_max_absolute_difference", "future_probe_changed_formations", "seconds")}), flush=True)


def coverage(root):
    sqls = {
        "calendar": "SELECT LEFT(trade_date,4) AS year,MIN(trade_date) AS start,MAX(trade_date) AS end,COUNT(*) AS rows_n FROM instrument_daily WHERE ts_code='510300.SH' AND trade_date BETWEEN '20170101' AND '20261113' GROUP BY LEFT(trade_date,4)",
        "denominators": "SELECT LEFT(trade_date,4) AS year,MIN(trade_date) AS start,MAX(trade_date) AS end,COUNT(*) AS rows_n FROM stock_daily_basic WHERE trade_date BETWEEN '20170101' AND '20261113' GROUP BY LEFT(trade_date,4)",
        "blocks": "SELECT LEFT(trade_date,4) AS year,MIN(trade_date) AS start,MAX(trade_date) AS end,MAX(visible_date_t1) AS latest_visible,COUNT(*) AS rows_n FROM research_adaptive_etf_iter138_block_trade_event GROUP BY LEFT(trade_date,4)",
        "weights": "SELECT index_code,MIN(trade_date) AS start,MAX(trade_date) AS end,COUNT(*) AS rows_n FROM index_weight WHERE index_code IN ('000300.SH','000905.SH','000852.SH','399006.SZ') GROUP BY index_code"}
    result = {"schema": "legacy_i24_a03_source_coverage_v1", "source_end_required": "2026-11-13",
              "runner_ref": reference(__file__), "tables": {}, "returns_computed": False}
    for name, sql in sqls.items():
        started = time.perf_counter()
        frame = query(sql)
        result["tables"][name] = {"sql": sql, "records": frame.to_dict("records"),
                                   "seconds": time.perf_counter()-started}
        write_json(root/"source-coverage.partial.json", result)
    result["cohorts"] = [{"name": f"cash_start_{year}", "required_start": f"{year}-01-01",
                           "required_end": "2026-11-13" if year == 2026 else f"{year}-12-31",
                           "parent_source_missing_tail": year >= 2025}
                          for year in range(2020, 2027)]
    result["cohorts"].append({"name": "continuous", "required_start": "2020-01-01",
                              "required_end": "2026-11-13", "parent_source_missing_tail": True})
    result["limitation"] = "DB last-event dates do not establish an acquisition gap or a true no-event interval; the API probe is separate"
    write_json(root/"source-coverage.json", result)
    print(json.dumps({key: value["records"] for key, value in result["tables"].items()}, default=str), flush=True)


def api_probe(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    calls = [("trade_cal", {"exchange": "SSE", "start_date": "20200101", "end_date": "20261115"}),
             ("block_trade", {"trade_date": "20260414"}),
             ("block_trade", {"trade_date": "20261112"}),
             ("block_trade", {"trade_date": "20261113"})]
    results = []
    for number, (api, params) in enumerate(calls):
        started = datetime.now(timezone.utc).isoformat()
        timer = time.perf_counter()
        response = requests.post("http://api.tushare.pro", json={"api_name": api, "token": token,
                                  "params": params, "fields": ""}, timeout=60)
        response.raise_for_status()
        body = response.json()
        path = root/f"{number:02d}-{api}-{params.get('trade_date', '20200101-20261115')}.json"
        write_json(path, body)
        data = body.get("data") or {}
        results.append({"api": api, "parameters": params, "retrieved_at": started,
                        "seconds": time.perf_counter()-timer, "ref": reference(path),
                        "code": body.get("code"), "rows": len(data.get("items", [])),
                        "fields": data.get("fields"), "potential_page_limit": api == "block_trade" and len(data.get("items", [])) >= 1000})
        write_json(root/"api-probe.partial.json", {"calls": results})
    write_json(root/"api-probe.json", {"calls": results, "runner_ref": reference(__file__),
               "visibility": "retained_service_version_not_first_publication"})
    print(json.dumps(results), flush=True)


def block_tail(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    source_pool = Path("D:/bt_shared_data/research_artifacts/adaptive_etf_rotation/20260716_adaptive_etf_rotation_iter138_block_trade_source_gate/stock_daily_panel.csv")
    codes = sorted(pd.read_csv(source_pool, usecols=["ts_code"]).ts_code.unique())
    write_json(root/"original-event-universe.json", {"codes": codes, "source_ref": reference(source_pool),
                "meaning": "original I138 complete HS300 snapshots union, retained unchanged for the inherited I09 proxy"})
    calendar_path = root.parent/"api-probe-v1/00-trade_cal-20200101-20261115.json"
    body = json.loads(calendar_path.read_bytes())
    calendar = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
    dates = sorted(calendar.loc[calendar.is_open.eq(1) & calendar.cal_date.between("20260414", "20261113"), "cal_date"])
    calls = []
    for day in dates:
        started, timer = datetime.now(timezone.utc).isoformat(), time.perf_counter()
        response = requests.post("http://api.tushare.pro", json={"api_name": "block_trade", "token": token,
                                  "params": {"trade_date": day}, "fields": ""}, timeout=60)
        response.raise_for_status()
        body = response.json()
        path = root/f"block_trade-{day}.json"
        write_json(path, body)
        rows = len((body.get("data") or {}).get("items", []))
        call = {"date": day, "retrieved_at": started, "seconds": time.perf_counter()-timer,
                "ref": reference(path), "code": body.get("code"), "rows": rows}
        calls.append(call)
        write_json(root/"manifest.partial.json", {"calls": calls, "expected_dates": dates})
        assert body.get("code") == 0 and rows < 1000, "failed or possibly truncated block_trade response"
    write_json(root/"manifest.json", {"schema": "legacy_hs300_event_tail_v1", "calls": calls,
               "expected_dates": dates, "calendar_ref": reference(calendar_path),
               "universe_ref": reference(root/"original-event-universe.json"), "runner_ref": reference(__file__),
               "visibility": "retained_service_version_not_first_publication"})
    print(json.dumps({"calls": len(calls), "rows": sum(c["rows"] for c in calls),
                      "empty_responses": sum(c["rows"] == 0 for c in calls), "manifest": str(root/"manifest.json")}), flush=True)


def benchmark_tail(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    source = root.parent/"parent-sources-v1/manifest.json"
    manifest = json.loads(source.read_bytes())
    prices = pd.read_parquet(Path(manifest["tables"]["benchmarks"]["ref"]["path"]))
    mapped = set(manifest["index_by_etf"].values())
    latest = prices.loc[prices.ts_code.isin(mapped)].groupby("ts_code").trade_date.max()
    additions, refs, calls = [], [], []
    for code, date in latest.items():
        start = (pd.Timestamp(date)+pd.Timedelta(days=1)).strftime("%Y%m%d")
        if start > "20261113":
            continue
        params = {"ts_code": code, "start_date": start, "end_date": "20261113"}
        response = requests.post("http://api.tushare.pro", json={"api_name": "index_daily", "token": token,
                                 "params": params, "fields": "ts_code,trade_date,close"}, timeout=60)
        response.raise_for_status()
        body = response.json()
        path = root/(code+".json")
        write_json(path, body)
        assert body["code"] == 0, "parent index_daily failed"
        frame = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
        assert not frame.empty and frame.trade_date.max() == "20261113", "parent benchmark latest source missing"
        additions.append(frame.rename(columns={"close": "close_price"}))
        refs.append(reference(path))
        calls.append({"api": "index_daily", "parameters": params, "rows": len(frame), "ref": refs[-1]})
    write_json(root/"capture.json", {"calls": calls, "runner_ref": reference(__file__)})
    ref = extend_parent_benchmarks(reference(source), pd.concat(additions, ignore_index=True),
                                  source_refs=refs, destination=root/"extended")
    print(json.dumps(ref), flush=True)


def replay_benchmark_tail(root):
    capture = root.parent/"benchmark-tail-v1/capture.json"
    calls = json.loads(capture.read_bytes())["calls"]
    additions = []
    for call in calls:
        path = Path(call["ref"]["path"])
        assert hashlib.sha256(path.read_bytes()).hexdigest() == call["ref"]["sha256"]
        body = json.loads(path.read_bytes())
        additions.append(pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"]).rename(columns={"close": "close_price"}))
    ref = extend_parent_benchmarks(reference(root.parent/"parent-sources-v1/manifest.json"),
        pd.concat(additions, ignore_index=True), source_refs=[call["ref"] for call in calls], destination=root)
    print(json.dumps(ref), flush=True)


def stock_tail(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    calendar_path = root.parent/"api-probe-v1/00-trade_cal-20200101-20261115.json"
    body = json.loads(calendar_path.read_bytes())
    calendar = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
    dates = sorted(calendar.loc[calendar.is_open.eq(1) & calendar.cal_date.between("20260908", "20261113"), "cal_date"])
    fields = {"daily": "ts_code,trade_date,close,pre_close", "daily_basic": "ts_code,trade_date,total_mv,total_share,pe_ttm,ps_ttm",
              "adj_factor": "ts_code,trade_date,adj_factor"}
    calls = []
    for day in dates:
        for api, columns in fields.items():
            started, timer = datetime.now(timezone.utc).isoformat(), time.perf_counter()
            response = requests.post("http://api.tushare.pro", json={"api_name": api, "token": token,
                "params": {"trade_date": day}, "fields": columns}, timeout=60)
            response.raise_for_status()
            body = response.json()
            path = root/f"{api}-{day}.json"
            write_json(path, body)
            rows = len((body.get("data") or {}).get("items", []))
            calls.append({"api": api, "date": day, "retrieved_at": started,
                          "seconds": time.perf_counter()-timer, "ref": reference(path), "rows": rows, "code": body.get("code")})
            write_json(root/"manifest.partial.json", {"calls": calls, "expected_dates": dates})
            assert body.get("code") == 0 and 0 < rows < 6000, "failed/empty/potentially truncated stock source response"
    write_json(root/"manifest.json", {"schema": "legacy_trend_stock_tail_v1", "calls": calls,
        "expected_dates": dates, "overlap_date": "20260908", "calendar_ref": reference(calendar_path),
        "fields": fields, "units": {"daily_close": "CNY/share raw", "pre_close": "official previous close",
        "daily_basic_total_mv": "CNY 10000", "daily_basic_total_share": "10000 shares", "adj_factor": "absolute vendor factor"},
        "runner_ref": reference(__file__), "visibility": "retained_service_version_not_first_publication"})
    print(json.dumps({"calls": len(calls), "rows": sum(c["rows"] for c in calls), "seconds": sum(c["seconds"] for c in calls)}), flush=True)


def benchmark_overlap(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    source = root.parent/"parent-sources-v1/manifest.json"
    manifest = json.loads(source.read_bytes())
    prices = pd.read_parquet(Path(manifest["tables"]["benchmarks"]["ref"]["path"]))
    mapped = set(manifest["index_by_etf"].values())
    last = prices.loc[prices.ts_code.isin(mapped)].sort_values("trade_date").groupby("ts_code").last()
    rows = []
    for code, row in last.iterrows():
        params = {"ts_code": code, "trade_date": row.trade_date}
        timer = time.perf_counter()
        response = requests.post("http://api.tushare.pro", json={"api_name": "index_daily", "token": token,
                                  "params": params, "fields": "ts_code,trade_date,close"}, timeout=60)
        response.raise_for_status()
        body = response.json()
        path = root/(code+".json")
        write_json(path, body)
        assert body["code"] == 0, "benchmark overlap response failed"
        frame = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
        assert len(frame) == 1 and frame.iloc[0].trade_date == row.trade_date
        rows.append({"code": code, "date": row.trade_date, "old_close": float(row.close_price),
                     "fresh_close": float(frame.iloc[0].close), "exact": float(row.close_price) == float(frame.iloc[0].close),
                     "seconds": time.perf_counter()-timer, "ref": reference(path)})
    result = {"source_ref": reference(source), "checks": rows, "all_overlap_exact": all(row["exact"] for row in rows),
              "history_policy": "old frozen values retained", "runner_ref": reference(__file__)}
    write_json(root/"overlap.json", result)
    print(json.dumps(result), flush=True)


def weight_probe(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    codes = ("931380.CSI", "399330.SZ", "399437.SZ", "931079.CSI", "930697.CSI", "930651.CSI")
    calls = []
    for code in codes:
        for start, end in (("20180101", "20180131"), ("20191201", "20191231")):
            params = {"index_code": code, "start_date": start, "end_date": end}
            timer = time.perf_counter()
            response = requests.post("http://api.tushare.pro", json={"api_name": "index_weight", "token": token,
                                      "params": params, "fields": "index_code,con_code,trade_date,weight"}, timeout=60)
            response.raise_for_status()
            body = response.json()
            path = root/f"{code}-{start[:6]}.json"
            write_json(path, body)
            data = body.get("data") or {}
            frame = pd.DataFrame(data.get("items", []), columns=data.get("fields", []))
            calls.append({"api": "index_weight", "parameters": params, "code": body.get("code"),
                "rows": len(frame), "weight_sums": frame.groupby("trade_date").weight.sum().to_dict() if len(frame) else {},
                "seconds": time.perf_counter()-timer, "ref": reference(path)})
    write_json(root/"probe.json", {"calls": calls, "runner_ref": reference(__file__),
        "boundary": "two explicit historical months only; responses do not prove intervening-month coverage"})
    print(json.dumps(calls), flush=True)


def weight_history(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    codes = ("931380.CSI", "399330.SZ", "399437.SZ", "931079.CSI", "930697.CSI", "930651.CSI")
    calls = []
    for code in codes:
        for month in range(1, 13):
            start = f"2019{month:02}01"
            end = (pd.Timestamp(start)+pd.offsets.MonthEnd()).strftime("%Y%m%d")
            timer = time.perf_counter()
            response = requests.post("http://api.tushare.pro", json={"api_name": "index_weight", "token": token,
                "params": {"index_code": code, "start_date": start, "end_date": end},
                "fields": "index_code,con_code,trade_date,weight"}, timeout=60)
            response.raise_for_status()
            body = response.json()
            path = root/f"{code}-{start[:6]}.json"
            write_json(path, body)
            rows = len((body.get("data") or {}).get("items", []))
            calls.append({"index_code": code, "start": start, "end": end, "code": body.get("code"),
                          "rows": rows, "seconds": time.perf_counter()-timer, "ref": reference(path)})
            write_json(root/"manifest.partial.json", {"calls": calls})
            assert body.get("code") == 0 and rows < 1000, "index-weight request failed/potentially truncated"
    write_json(root/"manifest.json", {"schema": "legacy_parent_weight_history_v1", "calls": calls,
        "runner_ref": reference(__file__), "scope": "six actual parent indices, twelve explicit 2019 monthly requests each"})
    print(json.dumps({"calls": len(calls), "rows": sum(c["rows"] for c in calls),
                     "empty": sum(c["rows"] == 0 for c in calls), "seconds": sum(c["seconds"] for c in calls)}), flush=True)


def index_inception(root, token_path):
    import os
    import requests
    token = os.environ.get("TUSHARE_TOKEN") or Path(token_path).read_text(encoding="utf-8").strip()
    rows = []
    for code in ("931079.CSI", "931380.CSI"):
        response = requests.post("http://api.tushare.pro", json={"api_name": "index_basic", "token": token,
            "params": {"ts_code": code}, "fields": "ts_code,name,base_date,list_date"}, timeout=60)
        response.raise_for_status()
        body = response.json()
        path = root/(code+".json")
        write_json(path, body)
        assert body["code"] == 0
        frame = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
        frame = frame.loc[frame.ts_code.eq(code)]
        assert len(frame) == 1, "index inception metadata missing/ambiguous"
        rows.append({"record": frame.iloc[0].to_dict(), "ref": reference(path)})
    write_json(root/"inception.json", {"indices": rows, "runner_ref": reference(__file__)})
    print(json.dumps(rows, ensure_ascii=False), flush=True)


def validate_preparation(root, inputs_root):
    from quant_research_signals import trend_fundamental
    definition = Experiment(item_id="ENGINEERING-I24-A03-PREPARE", lane="trend_following", round_number=24,
        mechanism="engineering preparation fixture", hypothesis="frozen source translation is deterministic",
        falsifier="public source validation or calculation disagrees", formula="I24-A03 causal executable reconstruction",
        formula_key="engineering_i24_a03_prepare", sources=("retained sources",), timing="formation close to next raw open",
        universe="frozen original twenty ETF pool", comparison="engineering source and formula checks only",
        historical_delta="causal next-open and PIT winsor correction, source version splice", holding_sessions=5,
        minimum_effect=0., max_volatility_increment=0., max_drawdown_increment=0.).to_dict()
    declarations = provider_cohort_declarations(reference(inputs_root/"cohort-inputs.json"), definition)
    config = {"cohorts": declarations}
    write_json(root/"provider-engineering-declaration.json", {"purpose": "engineering_prepare_only",
        "definition_fixture_requires_root_replacement": True, **config})
    decoded = signal_cohorts(config, Path.cwd())
    rows, first_prepared = [], None
    for name, cohort in decoded.items():
        timer = time.perf_counter()
        trend_provider._validated(cohort["specs"], cohort["view"])
        bundles = adapter.build_signals(tuple(cohort["specs"].values()), cohort["view"])
        packet = {"scope": {"initial_cash": 100000., "max_rows": 100000, "max_sessions": 2000},
            "cohorts": {name: {"references": cohort["view"].references,
                "roles": {role: trend_provider._body(spec) for role, spec in cohort["specs"].items()},
                "base_accounts": {}}}}
        preflights = []
        for (role, spec), bundle in zip(cohort["specs"].items(), bundles):
            account = trend_provider.SignalTrend(packet, name, cohort["view"], {"role": role}, Path.cwd())
            targets, details = adapter.legacy_output(bundle, spec.roles[0])
            preflights.append(account.preflight(targets, details))
        spec = next(iter(cohort["specs"].values()))
        prepared = trend_fundamental.inputs(cohort["view"].values, **spec.preparation_parameters)
        first_prepared = first_prepared or prepared
        rows.append({"cohort": name, "roles": len(bundles), "formations": len(bundles[0].decisions),
                     "seconds": time.perf_counter()-timer, "public_specification_validation": "passed",
                     "public_native_adapter_preflight": preflights})
    source = json.loads((inputs_root/"reconstruction.json").read_bytes())
    for name, cohort in json.loads((inputs_root/"cohort-inputs.json").read_bytes())["cohorts"].items():
        if cohort["source_status"] != "calculation_ready":
            rows.append({"cohort": name, "roles": 0, "status": "source_gap", "gaps": cohort["source_gaps"]})
    values = next(iter(decoded.values()))["view"].values
    features = values["parent_features"]
    q = values["component_quotes"].copy()
    q["trade_date"] = pd.to_datetime(q.trade_date)
    frames = {symbol: q.loc[q.ts_code.eq(symbol)].set_index("trade_date").sort_index() for symbol in source["symbols"]}
    calendar = pd.DatetimeIndex(sorted(q.trade_date.unique()))
    scores, states = component_scores(frames, values["comparable_config"]["components"], calendar, source["symbols"])
    old_calendar = calendar[(calendar >= "2020-08-14") & (calendar <= "2025-12-01")]
    fingerprint = json.loads(original("input_fingerprint.json").read_bytes())
    digest = lambda frame: hashlib.sha256(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes()).hexdigest()
    component_matches = {name: digest(frame.reindex(old_calendar)) == fingerprint["component_state_hashes"][name]
                         for name, frame in states.items()}
    formations = pd.DatetimeIndex(source["formations"])
    eligible = q.pivot(index="trade_date", columns="ts_code", values="raw_close").notna().reindex(index=formations, columns=source["symbols"])
    base = comparable_targets(scores, formations, eligible)
    parent = first_prepared["targets"]["direct_parent"]
    warm_dates = pd.to_datetime(["2020-04-02", "2020-04-10", "2020-04-17", "2020-04-24", "2020-05-06",
                                  "2020-05-13", "2020-05-20", "2020-05-27", "2020-06-03"])
    own = features.loc[features.ts_code.eq("159807.SZ")].copy()
    own["formation_date"] = pd.to_datetime(own.formation_date)
    own = own.set_index("formation_date").sort_index()
    own["prior_observations"] = own.premium_absorption20.rolling(52, min_periods=1).count().shift(1)
    own["q75"] = own.premium_absorption20.rolling(52, min_periods=26).quantile(.75).shift(1)
    samples = pd.DataFrame({"formation_date": warm_dates, "base_weight": base.loc[warm_dates, "159807.SZ"].to_numpy(),
                            "parent_weight": parent.loc[warm_dates, "159807.SZ"].to_numpy(),
                            "prior_observations": own.prior_observations.reindex(warm_dates).to_numpy(),
                            "threshold_missing": own.q75.reindex(warm_dates).isna().to_numpy()})
    samples.to_parquet(root/"parent-original-warmup-samples.parquet", index=False)
    old_state = pd.read_parquet(inputs_root.parent/"reconstruction-inputs-v3/acceleration-states.parquet").set_index("trade_date").original
    new_state = values["acceleration_states"].set_index("trade_date").original
    old_target, _ = carrier_targets(parent, old_state, eligible)
    new_target, _ = carrier_targets(parent, new_state, eligible)
    absolute = old_target.sub(new_target).abs()
    result = {"schema": "legacy_trend_public_preparation_v1", "fixture_definition": True,
        "returns_or_accounts_computed": False, "cohorts": rows, "runner_ref": reference(__file__),
        "source_ref": reference(inputs_root/"reconstruction.json"), "current_source_component_hashes_match_old": component_matches,
        "warmup_source_rule": "old I09 threshold NaN produces False admission and preserves comparable Base",
        "warmup_samples_ref": reference(root/"parent-original-warmup-samples.parquet"),
        "pit_winsor_target_difference_same_parent": {"formations": len(parent),
            "different_formations": int(absolute.ne(0.).any(axis=1).sum()), "l1_above_005": int(absolute.sum(axis=1).gt(.05).sum()),
            "maximum_l1": float(absolute.sum(axis=1).max()), "maximum_absolute_weight": float(absolute.max().max())}}
    write_json(root/"validation.json", result)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("oracle", "parent-oracle", "comparable-oracle", "coverage", "api-probe", "block-tail", "retain-denominators", "retain-parent", "benchmark-tail", "benchmark-replay", "benchmark-overlap", "stock-tail", "apply-stock-tail", "weight-probe", "weight-history", "apply-weight-history", "index-inception", "materialize", "validate"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--token-file", type=Path, default=Path("D:/git/backtesting/doc/tushare_token.txt"))
    args = parser.parse_args()
    if args.action == "retain-denominators":
        print(json.dumps(retain_sources(query, args.output, end="2026-11-13")), flush=True)
        raise SystemExit(0)
    if args.action == "retain-parent":
        symbols = json.loads(original("input_fingerprint.json").read_bytes())["symbols"]
        pool = args.output.parent/"block-tail-v1/original-event-universe.json"
        print(json.dumps(retain_parent_sources(query, args.output, end="2026-11-13", symbols=symbols,
                                               event_universe_ref=reference(pool))), flush=True)
        raise SystemExit(0)
    if args.action == "materialize":
        root = args.output.parent
        declaration = {"denominator_source_ref": reference(root/"stock-tail-application-v2/denominator-manifest.json"),
            "parent_source_ref": reference(root/"parent-weight-extension-v1/manifest.json"),
            "block_tail_ref": reference(root/"block-tail-v1/manifest.json"),
            "benchmark_overlap_ref": reference(root/"benchmark-overlap-v1/overlap.json"),
            "execution_preparation_ref": reference(Path("//FNOS/backtesting_archive/quant_research/tests/three-lane-native-base-20261113/trend/latest-market/preparation.json")),
            "original_configuration_ref": reference(root/"comparable-oracle-v2/cleanroom_base_registration.original.json")}
        result = materialize_reconstruction(declaration, args.output)
        print(json.dumps({"source_ref": result["source_ref"], "source_gaps": result["source_gaps"],
                          "cohorts": list(result["cohorts"])}), flush=True)
        raise SystemExit(0)
    if args.action == "benchmark-replay":
        replay_benchmark_tail(args.output)
        raise SystemExit(0)
    if args.action == "apply-stock-tail":
        root = args.output.parent
        result = apply_stock_tail(reference(root/"benchmark-tail-replay-v2/manifest.json"),
            reference(root/"denominator-sources-v1/manifest.json"), reference(root/"stock-tail-v1/manifest.json"), args.output,
            adjustment_scale={"code": "688041.SH", "anchor_date": "20260908",
                              "declaration_ref": reference(root/"factor-scale-before-returns-v1.json")})
        print(json.dumps(result), flush=True)
        raise SystemExit(0)
    if args.action == "apply-weight-history":
        root = args.output.parent
        result = extend_parent_weights(reference(root/"stock-tail-application-v2/parent-manifest.json"),
            reference(root/"weight-history-v1/manifest.json"), args.output)
        print(json.dumps(result), flush=True)
        raise SystemExit(0)
    args.output.mkdir(parents=True, exist_ok=False)
    if args.action == "oracle":
        oracle(args.output)
    elif args.action == "parent-oracle":
        parent_oracle(args.output)
    elif args.action == "comparable-oracle":
        comparable_oracle(args.output)
    elif args.action == "coverage":
        coverage(args.output)
    elif args.action == "block-tail":
        block_tail(args.output, args.token_file)
    elif args.action == "benchmark-tail":
        benchmark_tail(args.output, args.token_file)
    elif args.action == "stock-tail":
        stock_tail(args.output, args.token_file)
    elif args.action == "benchmark-overlap":
        benchmark_overlap(args.output, args.token_file)
    elif args.action == "weight-probe":
        weight_probe(args.output, args.token_file)
    elif args.action == "weight-history":
        weight_history(args.output, args.token_file)
    elif args.action == "index-inception":
        index_inception(args.output, args.token_file)
    elif args.action == "validate":
        validate_preparation(args.output, args.output.parent/"reconstruction-inputs-v5")
    else:
        api_probe(args.output, args.token_file)
