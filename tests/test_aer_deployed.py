"""Pure daily AER decision invariants on deterministic source-shaped inputs."""
import json
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import aer_deployed
from quant_research_signal_runtime import aer_deployed as runtime


def _inputs():
    dates = pd.bdate_range("2016-01-01", periods=1800)
    rng = np.random.default_rng(20261020)
    daily = {}
    for index, code in enumerate(aer_deployed.REQUIRED_CODES):
        returns = rng.normal(0.0001 + index * 0.00001, 0.008, len(dates))
        close = 10 * np.exp(np.cumsum(returns))
        daily[code] = pd.DataFrame({"trade_date": dates, "open_price": close,
                                    "close_price": close, "adj_factor": 1.0,
                                    "exec_open": close, "signal_close": close})
    macro = {
        "shibor": pd.DataFrame({"trade_date": dates, "rate_1w": 2.0 + np.sin(np.arange(len(dates)) / 17)}),
        "hsgt": pd.DataFrame({"trade_date": dates, "north_money": np.cos(np.arange(len(dates)) / 13)}),
        "yields": pd.DataFrame({"trade_date": dates, "yield_spread_10y_1y": 1.0 + np.sin(np.arange(len(dates)) / 22)}),
        "lpr": pd.DataFrame({"trade_date": dates[::20], "rate_1y": 4.0 - np.arange(len(dates[::20])) * 0.001}),
    }
    return daily, macro


def test_daily_prefix_is_independent_of_supplied_future_rows():
    daily, macro = _inputs()
    cutoff = "2022-07-01"
    current = aer_deployed.compute_decision(cutoff, daily=daily, **macro)
    truncated_daily = {code: frame.loc[frame.trade_date <= cutoff].copy()
                       for code, frame in daily.items()}
    truncated_macro = {name: frame.loc[frame.trade_date <= cutoff].copy()
                       for name, frame in macro.items()}
    prefix = aer_deployed.compute_decision(cutoff, daily=truncated_daily, **truncated_macro)
    assert current == prefix
    assert current["metadata"]["source_model"] == aer_deployed.MODEL_NAME
    assert current["metadata"]["model_score_threshold"] == -0.0025
    assert len(current["metadata"]["synthetic_execution_dates"]) == 2


def test_c889_stream_reuse_preserves_refits_and_synthetic_boundary(monkeypatch):
    daily, macro = _inputs()
    lagged = "2022-01-04"
    frame = daily["159915.SZ"]
    daily["159915.SZ"] = frame.loc[frame.trade_date != pd.Timestamp(lagged)]
    calculations = aer_deployed._StreamCalculations()
    synthetic = aer_deployed._synthetic

    def observe_synthetic(frame, basis, execution):
        assert frame.trade_date.le(day).all()
        result = synthetic(frame, basis, execution)
        assert result.trade_date.iloc[-2:].tolist() == [execution, execution + pd.Timedelta(days=1)]
        return result

    monkeypatch.setattr(aer_deployed, "_synthetic", observe_synthetic)
    for day in ("2022-01-03", lagged, "2022-01-05", "2022-02-04"):
        isolated = aer_deployed._compute_c889_base_decision(day, daily=daily, **macro)
        reused = aer_deployed._compute_c889_base_decision(
            day, daily=daily, **macro, calculations=calculations)
        assert reused == isolated
        if day == lagged:
            assert reused["metadata"]["decision_trade_date"] == day


def test_c889_feature_builders_receive_physical_prefixes_with_or_without_reuse(monkeypatch):
    daily, macro = _inputs()
    listing = daily["588000.SH"]
    daily["588000.SH"] = listing.loc[listing.trade_date >= pd.Timestamp("2020-11-16")].copy()
    final = pd.Timestamp("2022-07-04")
    expected = aer_deployed._compute_c889_base_decision(str(final.date()), daily=daily, **macro)
    for frame in [*daily.values(), *macro.values()]:
        frame.loc[frame.trade_date > final, frame.columns != "trade_date"] = -999.0

    build_index = aer_deployed.c.build_features
    build_targets = aer_deployed._build_signal_targets
    observed = []
    cutoff = pd.Timestamp("2018-01-03")

    def observe_index(frame):
        assert frame.trade_date.max() <= cutoff
        observed.append("index")
        return build_index(frame)

    def observe_targets(prices, shibor, hsgt, yields, lpr, features):
        sources = [*prices.values(), shibor, hsgt, yields, lpr]
        assert len(sources) == 25
        assert all(frame.trade_date.le(cutoff).all() for frame in sources)
        assert features.trade_date.le(cutoff).all()
        observed.append("targets")
        return build_targets(prices, shibor, hsgt, yields, lpr, features)

    monkeypatch.setattr(aer_deployed.c, "build_features", observe_index)
    monkeypatch.setattr(aer_deployed, "_build_signal_targets", observe_targets)
    memo = aer_deployed._StreamCalculations()
    with pytest.raises(RuntimeError, match="adaptive ETF true top1 model produced no live predictions"):
        aer_deployed._compute_c889_base_decision(str(cutoff.date()), daily=daily, **macro, calculations=memo)
    for day in (pd.Timestamp("2022-07-01"), final):
        cutoff = day
        actual = aer_deployed._compute_c889_base_decision(str(day.date()), daily=daily, **macro, calculations=memo)
    assert actual == expected
    assert observed == ["index", "targets"] * 3


def test_c889_requires_selected_quotes_in_original_error_order():
    days = pd.DatetimeIndex(["2022-01-04", "2022-01-05", "2022-01-06"])
    reference = pd.Series(["reference"] * len(days), index=days)
    broad = pd.Series(["broad"] * len(days), index=days)
    prices = {"reference": pd.Series([1.0, 2.0], index=days[[0, 2]]),
              "broad": pd.Series([2.0, 3.0], index=days[1:])}
    with pytest.raises(RuntimeError, match="selected quote missing or invalid: reference 2022-01-05"):
        aer_deployed.c.prepare_guard_timeline(days, reference, broad, prices, require_selected_quotes=True)


def test_c889_prepared_targets_preserve_physically_truncated_decisions():
    daily, macro = _inputs()
    cutoff, through = "2022-07-01", "2022-07-05"
    prefix_daily = {code: frame.loc[frame.trade_date <= cutoff] for code, frame in daily.items()}
    prefix_macro = {name: frame.loc[frame.trade_date <= cutoff] for name, frame in macro.items()}
    expected = aer_deployed._compute_c889_base_decision(cutoff, daily=prefix_daily, **prefix_macro)

    for frame in [*daily.values(), *macro.values()]:
        frame.loc[frame.trade_date > cutoff, frame.columns != "trade_date"] = -999.0
    prepared = aer_deployed._prepare_c889_stream_calculations(through_date=through, daily=daily, **macro)
    assert aer_deployed._compute_c889_base_decision(cutoff, daily=daily, **macro, calculations=prepared) == expected

    with pytest.raises(ValueError, match="different source frames"):
        aer_deployed._compute_c889_base_decision(cutoff, daily=prefix_daily, **macro, calculations=prepared)
    with pytest.raises(ValueError, match="exceeds C889 stream preparation"):
        aer_deployed._compute_c889_base_decision("2022-07-06", daily=daily, **macro, calculations=prepared)


def test_c889_prepared_resume_preserves_synthetic_overlap(monkeypatch):
    daily, macro = _inputs()
    before, lagged, through = "2022-01-03", "2022-01-04", "2022-01-05"
    frame = daily["159915.SZ"]
    daily["159915.SZ"] = frame.loc[frame.trade_date != lagged]
    expected = {
        day: aer_deployed._compute_c889_base_decision(day, daily=daily, **macro)
        for day in (before, lagged, through)
    }
    stream = aer_deployed._prepare_c889_stream_calculations(through_date=through, daily=daily, **macro)
    for day in (before, lagged, through):
        assert aer_deployed._compute_c889_base_decision(day, daily=daily, **macro, calculations=stream) == expected[day]

    resumed_daily = {code: frame.copy() for code, frame in daily.items()}
    resumed_macro = {key: frame.copy() for key, frame in macro.items()}
    resumed = aer_deployed._prepare_c889_stream_calculations(
        through_date=through, daily=resumed_daily, **resumed_macro)
    calls = []
    build_targets = aer_deployed._build_signal_targets

    def observe_targets(prices, *args):
        dates = prices["159915.SZ"].trade_date.iloc[-2:]
        calls.append(dates.dt.strftime("%Y-%m-%d").tolist())
        return build_targets(prices, *args)

    monkeypatch.setattr(aer_deployed, "_build_signal_targets", observe_targets)
    for day in (lagged, through):
        assert aer_deployed._compute_c889_base_decision(
            day, daily=resumed_daily, **resumed_macro, calculations=resumed) == expected[day]
    assert calls == [[lagged, through]]


def test_partial_stream_binds_pure_code_and_recovers_rename(tmp_path, monkeypatch):
    days = ["2026-11-11", "2026-11-12"]
    frame = pd.DataFrame({"trade_date": pd.to_datetime(days[:1])})
    prices = {code: frame.copy() for code in aer_deployed.REQUIRED_CODES}
    macros = {name: frame.copy() for name in ("shibor", "hsgt", "yields", "lpr")}
    manifest = {"source_end": "20261113", "visibility": "fixture",
                "tables": {name: {"last_date": days[0]} for name in
                           [*("daily_" + code for code in prices), *macros]}}
    monkeypatch.setattr(runtime, "load_sources", lambda *_args, **_kwargs: (prices, macros, manifest))
    fail_second = True

    def decision(day, **_inputs):
        if day == days[1] and fail_second:
            raise RuntimeError("fixture interruption")
        return {"target_weights": {"510300.SH": 1.0}, "metadata": {
            "contract_id": aer_deployed.CONTRACT_ID,
            "source_model": aer_deployed.MODEL_NAME,
            "model_score_date": days[0], "latest_decision_basis_date": days[0]}}

    monkeypatch.setattr(aer_deployed, "compute_decision", decision)
    source_data = tmp_path / "source.bin"
    source_data.write_bytes(b"fixture")
    source_manifest = tmp_path / "source.json"
    runtime.write_json(source_manifest, {"schema": runtime.SCHEMA, "price_basis": "raw_price",
        "tables": {name: {"ref": runtime._ref(source_data)} for name in manifest["tables"]}})
    ref = runtime._ref(source_manifest)
    with pytest.raises(RuntimeError, match="fixture interruption"):
        runtime.generate_stream(ref, days, tmp_path / "stream")
    root = tmp_path / "stream"
    partial = root / "decisions.partial.jsonl"
    partial_bytes = partial.read_bytes()
    partial.write_bytes(partial_bytes + b"\n")
    with pytest.raises(Exception, match="identity or bytes changed"):
        runtime.generate_stream(ref, days, root)
    partial.write_bytes(partial_bytes)
    original_hash = runtime.file_hash

    def changed_code(path):
        if str(path).replace("\\", "/").endswith("quant_research_signals/aer_deployed.py"):
            return "0" * 64
        return original_hash(path)

    monkeypatch.setattr(runtime, "file_hash", changed_code)
    with pytest.raises(Exception, match="identity or bytes changed"):
        runtime.generate_stream(ref, days, root)
    monkeypatch.setattr(runtime, "file_hash", original_hash)
    fail_second = False
    refs = runtime.generate_stream(ref, days, root)
    assert refs["decisions_ref"]["sha256"] == original_hash(root / "decisions.jsonl")
    result = __import__("json").loads((root / "batch-result.json").read_bytes())
    (root / "batch-result.json").unlink()
    runtime.write_json(root / "stream.partial.json", {
        "identity": result["identity"], "completed_dates": 2,
        "partial_sha256": original_hash(root / "decisions.jsonl")})
    recovered = runtime.generate_stream(ref, days, root)
    assert recovered["decisions_ref"] == refs["decisions_ref"]
    assert not (root / "stream.partial.json").exists()
    calendar_path = tmp_path / "calendar.json"
    calendar_path.write_text(json.dumps({"endpoint": "trade_cal",
        "fields": ["exchange", "cal_date", "is_open", "pretrade_date"],
        "rows": [{"exchange": "SSE", "cal_date": day.replace("-", ""),
                  "is_open": 1, "pretrade_date": ""} for day in days]}), encoding="utf-8")
    validation_path = tmp_path / "validation.json"
    validation_path.write_text(json.dumps({"source_ref": ref,
        "native_source_sha256": runtime._native_code_hashes(),
        "cases": [{"exact": True}] * 7}), encoding="utf-8")
    manifest_ref = runtime.freeze_base(ref, days, tmp_path / "base",
        calendar_ref=runtime._ref(calendar_path),
        validation_ref=runtime._ref(validation_path))
    base = json.loads((tmp_path / "base" / "base-manifest.json").read_bytes())
    assert base["schema"] == "aer_deployed_base_v1" and base["complete"] is True
    assert base["decisions_ref"]["sha256"] == runtime.file_hash(
        tmp_path / "base" / "stream" / "decisions.jsonl")
    assert manifest_ref["sha256"] == runtime.file_hash(tmp_path / "base" / "base-manifest.json")
    assert runtime.load_base(manifest_ref)["code_files"] == runtime._native_code_hashes()
    changed = dict(base)
    changed["code_files"] = {**base["code_files"],
        "quant_research_signals/aer_deployed.py": "0" * 64}
    altered_path = tmp_path / "altered-base.json"
    altered_path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(Exception, match="manifest schema, completion or code differs"):
        runtime.load_base(runtime._ref(altered_path))


def test_c889_only_represents_the_nine_original_no_instruction_days(tmp_path, monkeypatch):
    days = list(runtime.C889_NO_INSTRUCTION)
    all_days = [*days, "2020-01-15"]
    policy = {"schema": "c889_parent_finite_historical_representation_policy_v1",
              "cohorts": ["cash_start_2020", "continuous"],
              "items": ["AER234-05", "AER235-01", "AER235-02", "AER235-04", "AER235-05"],
              "initial_cash": 50000, "initial_positions": {},
              "typed_empty_prefix": {"all_other_original_temporal_guards_preserved": True,
                                     "max_date": None, "method": "fetch_daily", "rows": 0,
                                     "strictly_before": "2020-11-16", "ts_code": "588000.SH"},
              "no_new_instruction_dates": days,
              "no_new_instruction": {"only_actual_no_live_predictions_below_504": True,
                                     "model_or_cash_forecast": False}}
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    policy_ref = runtime._ref(policy_path)
    monkeypatch.setattr(runtime, "C889_POLICY_SHA", policy_ref["sha256"])
    calendar_path = tmp_path / "calendar.json"
    calendar_path.write_text(json.dumps({"endpoint": "trade_cal",
        "fields": ["exchange", "cal_date", "is_open", "pretrade_date"],
        "rows": [{"exchange": "SSE", "cal_date": day.replace("-", ""),
                  "is_open": 1, "pretrade_date": ""} for day in all_days]}), encoding="utf-8")
    calendar_ref = runtime._ref(calendar_path)
    frame = pd.DataFrame({"trade_date": pd.to_datetime(days[:1])})
    prices = {code: frame.copy() for code in aer_deployed.REQUIRED_CODES}
    prices["588000.SH"] = pd.DataFrame({"trade_date": pd.to_datetime([])})
    macros = {name: frame.copy() for name in ("shibor", "hsgt", "yields", "lpr")}
    manifest = {"source_end": "20200115", "visibility": "fixture",
                "tables": {name: {"last_date": days[0]} for name in
                           [*("daily_" + code for code in prices), *macros]}}
    monkeypatch.setattr(runtime, "load_sources", lambda *_args, **_kwargs: (prices, macros, manifest))

    def missing_prediction(day, **_inputs):
        if day in days:
            raise RuntimeError("adaptive ETF true top1 model produced no live predictions")
        return {"target_weights": {"510300.SH": 1.0}, "metadata": {
            "contract_id": aer_deployed.CONTRACT_ID,
            "source_model": aer_deployed.MODEL_NAME,
            "model_score_date": days[0], "latest_decision_basis_date": days[0],
            "decision_trade_date": day, "model_score": 0.1}}

    monkeypatch.setattr(aer_deployed, "_compute_c889_base_decision", missing_prediction)
    monkeypatch.setattr(aer_deployed, "_prepare_c889_stream_calculations", lambda **_inputs: None)
    source_ref = {"path": "fixture", "sha256": "f" * 64}
    partial = runtime.generate_c889_base_stream(source_ref, all_days, tmp_path / "stream",
        policy_ref=policy_ref, calendar_ref=calendar_ref, cohort="continuous", max_new_dates=9)
    assert partial["complete"] is False and partial["completed_dates"] == 9
    rows = [json.loads(line) for line in
            (tmp_path / "stream" / "decisions.partial.jsonl").read_text().splitlines()]
    assert len(rows) == 9
    assert all(row["decision"] is None and row["instruction_status"] == "NO_NEW_INSTRUCTION"
               and row["actual_target_event"] is False for row in rows)
    assert all(next(call for call in row["input_max_dates"]
                    if call["source"] == "daily_588000.SH") ==
               {"source": "daily_588000.SH", "rows": 0, "max_date": None} for row in rows)
    stream = tmp_path / "stream" / "decisions.partial.jsonl"
    committed = stream.read_bytes()
    stream.write_bytes(b"!" + committed[1:] + b'{"as_of')
    with pytest.raises(ValueError, match="identity or bytes changed"):
        runtime.generate_c889_base_stream(source_ref, all_days, stream.parent,
            policy_ref=policy_ref, calendar_ref=calendar_ref, cohort="continuous")
    # A killed writer can leave bytes beyond the last published checkpoint.
    stream.write_bytes(committed + b'{"as_of')
    refs = runtime.generate_c889_base_stream(source_ref, all_days, tmp_path / "stream",
        policy_ref=policy_ref, calendar_ref=calendar_ref, cohort="continuous", max_new_dates=1)
    assert refs["batch_result_ref"]["sha256"] == runtime.file_hash(
        tmp_path / "stream" / "batch-result.json")
    targets, receipts = runtime.load_c889_base_prefixes(
        refs["decisions_ref"], refs["batch_result_ref"], policy_ref=policy_ref,
        calendar_ref=calendar_ref, cohort="cash_start_2020")
    assert len(targets) == len(receipts) == 10
    assert list(receipts.instruction_status) == ["NO_NEW_INSTRUCTION"] * 9 + ["RETURNED_ORIGINAL_TARGET"]
    assert receipts.model_score.iloc[:9].isna().all() and targets.iloc[:9].sum().sum() == 0
    with pytest.raises(Exception, match="one reusable continuous stream"):
        runtime.generate_c889_base_stream(source_ref, all_days,
            tmp_path / "other", policy_ref=policy_ref, calendar_ref=calendar_ref,
            cohort="cash_start_2020")
