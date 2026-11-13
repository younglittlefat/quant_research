"""Actual daily AER true-top1 decision, with all market inputs supplied by caller.

The contract follows the deployed live call, including annual ridge refits on each
physically truncated prefix and two synthetic execution dates. No source is read here.
"""
from __future__ import annotations

import math
from typing import Any

import pandas as pd

from . import aer_deployed_components as c

CONTRACT_ID = "score_gt_neg0p0025_cap25"
MODEL_NAME = "wf_external_plus_endogenous_excess20_cap25"
THRESHOLD = -0.0025
REQUIRED_CODES = tuple(sorted(set(c.UNIVERSE_CODES) | {c.SIGNAL_INDEX, c.SENSITIVITY_RISK_OFF_ETF} | set(c.PROXY_CODES.values())))


def _dates(values: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(values):
        return pd.to_datetime(values, errors="coerce")
    text = values.astype("string").str.strip()
    compact = text.str.fullmatch(r"\d{8}").fillna(False)
    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    parsed.loc[compact] = pd.to_datetime(text.loc[compact], format="%Y%m%d", errors="coerce")
    parsed.loc[~compact] = pd.to_datetime(text.loc[~compact], errors="coerce")
    return parsed


def _prefix(frame: pd.DataFrame, date: pd.Timestamp, name: str,
            *, c889_prelisting: bool = False) -> pd.DataFrame:
    if "trade_date" not in frame:
        raise ValueError(f"{name} lacks trade_date")
    result = frame.loc[_dates(frame["trade_date"]) <= date].copy()
    result.attrs.update(frame.attrs)
    if c889_prelisting and name == "588000.SH" and date < pd.Timestamp("2020-11-16"):
        if not result.empty:
            raise RuntimeError("588000 prelisting rows conflict with C889 official boundary")
        result["trade_date"] = _dates(result["trade_date"])
        return result
    if result.empty:
        raise ValueError(f"{name} has no rows through {date:%Y-%m-%d}")
    result["trade_date"] = _dates(result["trade_date"])
    return result


def _synthetic(frame: pd.DataFrame, basis: pd.Timestamp, execution: pd.Timestamp) -> pd.DataFrame:
    ordered = frame.sort_values("trade_date").copy()
    basis_row = ordered.loc[ordered.trade_date <= basis].tail(1)
    if basis_row.empty:
        raise ValueError("no synthetic price basis")
    rows = []
    for date in (execution, execution + pd.Timedelta(days=1)):
        row = basis_row.copy()
        row.loc[:, "trade_date"] = date
        rows.append(row)
    return (pd.concat([ordered, *rows], ignore_index=True)
            .drop_duplicates("trade_date", keep="last")
            .sort_values("trade_date").reset_index(drop=True))


def _model_spec() -> c.WalkForwardModelSpec:
    return c.WalkForwardModelSpec(
        name=MODEL_NAME, feature_set="external_plus_endogenous",
        feature_columns=(
            "hsgt_20d_positive", "shibor_not_tight", "yield_curve_steep",
            "lpr_1y_not_rising_6m", "nasdaq_60d_positive", "sp500_60d_positive",
            "gold_60d_positive", "usd_bond_60d_positive", "relative_strength_20d",
            "relative_strength_60d", "broad_shadow_drawdown", "broad_return_20d",
            "reference_return_20d", "broad_vol_20d", "current_guarded_broad_weight",
        ), target_column="future_excess_20d", min_train_rows=504,
        ridge_lambda=1.0, weak_max_broad_weight=0.25,
    )


def _guard_spec() -> c.RelativeStrengthGuardSpec:
    name = "vol14_max75_deadband5_rs20_thr0_cap50"
    return c.RelativeStrengthGuardSpec(
        name=name,
        base_spec=c.make_vol_spec(name=name, target_volatility=0.14,
                                  max_broad_weight=0.75, min_rebalance_turnover=0.05),
        lookback_days=20, threshold=0.0, weak_max_broad_weight=0.50,
    )


def _predict(frame: pd.DataFrame, spec: c.WalkForwardModelSpec):
    rows, windows = [], []
    for year in sorted(frame["year"].dropna().unique()):
        test = frame.loc[frame.year == year].copy()
        train = frame.loc[frame.trade_date < pd.Timestamp(year=int(year), month=1, day=1)].copy()
        train = train.dropna(subset=[*spec.feature_columns, spec.target_column])
        if len(train) < spec.min_train_rows or test.empty:
            continue
        predictions, model_meta = c.fit_ridge_predict(
            train=train, test=test, feature_columns=spec.feature_columns,
            target_column=spec.target_column, ridge_lambda=spec.ridge_lambda)
        test["model_score"] = predictions
        test["model_positive"] = test.model_score > 0.0
        rows.append(test[["trade_date", "model_score", "model_positive"]])
        windows.append({"model_name": spec.name, "test_year": int(year),
                        "test_rows": len(test), "train_rows": len(train), **model_meta})
    if not rows:
        return pd.DataFrame(columns=["trade_date", "model_score", "model_positive"]), windows
    return pd.concat(rows, ignore_index=True).sort_values("trade_date"), windows


def _normalize(weights: dict[str, Any]) -> dict[str, float]:
    clean: dict[str, float] = {}
    for symbol, raw in dict(weights or {}).items():
        symbol = str(symbol or "").strip()
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = 0.0
        if symbol and value > 1e-10:
            clean[symbol] = clean.get(symbol, 0.0) + value
    total = sum(clean.values())
    return {key: round(value / total, 10) for key, value in sorted(clean.items())} if total > 0 else {}


def compute_decision(
    as_of_date: str,
    *,
    daily: dict[str, pd.DataFrame],
    shibor: pd.DataFrame,
    hsgt: pd.DataFrame,
    yields: pd.DataFrame,
    lpr: pd.DataFrame,
) -> dict[str, Any]:
    """Generate one deployed decision from the caller's raw-basis source frames."""
    return _compute_decision(as_of_date, daily=daily, shibor=shibor, hsgt=hsgt,
                             yields=yields, lpr=lpr, c889_prelisting=False)


def _compute_c889_base_decision(as_of_date: str, *, daily: dict[str, pd.DataFrame],
                                shibor: pd.DataFrame, hsgt: pd.DataFrame,
                                yields: pd.DataFrame, lpr: pd.DataFrame) -> dict[str, Any]:
    """Limited historical Base calculation; runtime must verify the C889 policy."""
    return _compute_decision(as_of_date, daily=daily, shibor=shibor, hsgt=hsgt,
                             yields=yields, lpr=lpr, c889_prelisting=True)


def _compute_decision(as_of_date: str, *, daily: dict[str, pd.DataFrame],
                      shibor: pd.DataFrame, hsgt: pd.DataFrame,
                      yields: pd.DataFrame, lpr: pd.DataFrame,
                      c889_prelisting: bool) -> dict[str, Any]:
    requested = pd.Timestamp(as_of_date)
    missing = set(REQUIRED_CODES) - set(daily)
    if missing:
        raise ValueError(f"AER required daily frames missing: {sorted(missing)}")
    prices = {code: _prefix(daily[code], requested, code,
                            c889_prelisting=c889_prelisting) for code in REQUIRED_CODES}
    shibor = _prefix(shibor, requested, "market_shibor")
    hsgt = _prefix(hsgt, requested, "market_moneyflow_hsgt")
    yields = _prefix(yields, requested, "market_yield_curve_cb")
    lpr = _prefix(lpr, requested, "market_lpr")

    signal_features = c.build_features(prices[c.SIGNAL_INDEX])
    latest_index = pd.Timestamp(signal_features.trade_date.max())
    price_frames = {code: frame for code, frame in prices.items() if code != c.SIGNAL_INDEX}
    latest_price = min(pd.Timestamp(frame.trade_date.max()) for frame in price_frames.values()
                       if not frame.empty)
    basis = min(latest_index, latest_price)
    execution = requested if requested > basis else basis + pd.Timedelta(days=1)
    for code, frame in price_frames.items():
        if not frame.empty:
            prices[code] = _synthetic(frame, latest_price, execution)

    signal_features = c.build_features(prices[c.SIGNAL_INDEX])
    baseline = c.build_signal_targets(signal_features)
    macro = c.align_macro_features(baseline.index, shibor, hsgt, yields)
    external = c.align_external_features(signal_dates=baseline.index,
                                         macro_features=macro, lpr=lpr, daily=prices)
    reference_signal = c.build_macro_gated_targets(baseline, macro)
    selector = c.build_broad_selector_spec()
    universe = {code: prices[code] for code in c.UNIVERSE_CODES}
    score_panel = c.build_score_panel(universe, baseline.index, selector)
    tail_panel = c.build_tail_metric_panel(universe, baseline.index, selector)
    broad_signal = c.build_tail_signal_targets(
        baseline_signal_targets=baseline, macro_features=macro,
        score_panel=score_panel, tail_panel=tail_panel, spec=selector)
    base_dates = sorted(set(signal_features.trade_date) & set(prices[c.SENSITIVITY_RISK_OFF_ETF].trade_date))
    trade_dates = sorted({*base_dates, execution, execution + pd.Timedelta(days=1)})
    reference_trade = c.map_signal_targets_to_trade_dates(reference_signal, trade_dates)
    broad_trade = c.map_signal_targets_to_trade_dates(broad_signal, trade_dates)
    price_maps = {code: frame.set_index("trade_date")["exec_open"].sort_index()
                  for code, frame in prices.items() if code != c.SIGNAL_INDEX and not frame.empty}
    if c889_prelisting:
        active = [day for day in trade_dates
                  if pd.notna(reference_trade.get(day)) and pd.notna(broad_trade.get(day))]
        for current, following in zip(active[:-1], active[1:]):
            for targets in (reference_trade, broad_trade):
                code = str(targets.loc[current])
                quotes = price_maps.get(code)
                for day in (current, following):
                    if quotes is None or day not in quotes.index or not math.isfinite(float(quotes.loc[day])) or float(quotes.loc[day]) <= 0:
                        raise RuntimeError(f"selected quote missing or invalid: {code} {day:%Y-%m-%d}")
    guard = _guard_spec()
    reference_result = c.simulate_guarded_budget(
        spec=guard, trade_dates=trade_dates, reference_trade_targets=reference_trade,
        broad_trade_targets=broad_trade, price_maps=price_maps, cost_bps_per_side=5.0)
    feature_frame = c.build_trade_feature_frame(
        external_features=external, reference_result=reference_result, trade_dates=trade_dates)
    model = _model_spec()
    predictions, windows = _predict(feature_frame, model)
    if predictions.empty:
        raise RuntimeError("adaptive ETF true top1 model produced no live predictions")
    signal = predictions.set_index("trade_date")["model_score"] > THRESHOLD
    external_trade = c.map_external_signal_to_trade_dates(signal.astype("boolean"), trade_dates)
    candidate = c.simulate_external_signal_guard(
        spec=c.ExternalSignalGuardSpec(CONTRACT_ID, "model_score_threshold",
                                       model.weak_max_broad_weight),
        base_guard_spec=guard, trade_dates=trade_dates,
        reference_trade_targets=reference_trade, broad_trade_targets=broad_trade,
        external_trade_signal=external_trade, price_maps=price_maps,
        cost_bps_per_side=5.0)
    decision_date = execution.strftime("%Y-%m-%d")
    trace = [dict(row) for row in candidate["trace_rows"]
             if row["trade_date"] <= decision_date][-1]
    eligible_events = [dict(row) for row in candidate["rebalance_events"]
                       if row["trade_date"] <= decision_date]
    event = eligible_events[-1] if eligible_events else None
    target = _normalize((event or {}).get("weights") or {})
    if not target:
        broad = str(trace.get("broad_target") or "").strip()
        reference = str(trace.get("reference_target") or "").strip()
        weight = float(trace.get("used_broad_weight") or 0.0)
        blended: dict[str, float] = {}
        if broad:
            blended[broad] = blended.get(broad, 0.0) + weight
        if reference:
            blended[reference] = blended.get(reference, 0.0) + 1.0 - weight
        target = _normalize(blended)
    score_row = predictions.loc[predictions.trade_date <= basis].sort_values("trade_date").tail(1)
    if score_row.empty:
        raise RuntimeError("adaptive ETF true top1 model has no score for latest basis date")
    score_date = pd.Timestamp(score_row.iloc[0].trade_date)
    score = float(score_row.iloc[0].model_score)
    return {
        "target_weights": target,
        "metadata": {
            "contract_id": CONTRACT_ID,
            "contract_stage": "research_candidate_signal_only_live_blocked",
            "source_model": model.name,
            "source_reference_candidate": guard.name,
            "model_score": round(score, 10),
            "model_signal_positive": bool(score > THRESHOLD),
            "model_score_threshold": THRESHOLD,
            "model_score_date": score_date.strftime("%Y-%m-%d"),
            "decision_trade_date": decision_date,
            "latest_signal_index_trade_date": latest_index.strftime("%Y-%m-%d"),
            "latest_price_trade_date": latest_price.strftime("%Y-%m-%d"),
            "latest_decision_basis_date": basis.strftime("%Y-%m-%d"),
            "synthetic_execution_dates": [decision_date,
                                          (execution + pd.Timedelta(days=1)).strftime("%Y-%m-%d")],
            "model_window_count": len(windows),
            "target_weights_source": "latest_rebalance_event_or_trace",
            "latest_trace": trace,
            "latest_rebalance_event": event,
        },
    }
