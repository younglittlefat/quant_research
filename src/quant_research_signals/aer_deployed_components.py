"""Pure AER deployed decision mechanisms, migrated from the actual live call closure.

The older audit modules are an engineering oracle only. This module has no IO.
Only functions needed to produce the daily deployed target are retained.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd

SIGNAL_INDEX = "000300.SH"
RISK_ON_ETF = "510300.SH"
SENSITIVITY_RISK_OFF_ETF = "511260.SH"
UNIVERSE_CODES = ["510050.SH", "510180.SH", "510300.SH", "510500.SH", "510880.SH", "510900.SH", "159915.SZ", "159920.SZ", "512000.SH", "512010.SH", "512100.SH", "512880.SH", "513100.SH", "513500.SH", "515000.SH", "588000.SH", "512690.SH"]
PROXY_CODES = {"nasdaq_60d_positive": "513100.SH", "sp500_60d_positive": "513500.SH", "gold_60d_positive": "518880.SH", "usd_bond_60d_positive": "501300.SH"}
EXTERNAL_FEATURES = ["hsgt_20d_positive", "shibor_not_tight", "yield_curve_steep", "lpr_1y_not_rising_6m", *PROXY_CODES]

def map_signal_to_trade_dates(signal, trade_dates, *, target_resolver):
    ordered = sorted(pd.Timestamp(day) for day in trade_dates)
    targets = pd.Series(index=pd.Index(ordered, name="trade_date"), dtype=object)
    index = pd.Index(ordered)
    for row in signal[["trade_date", "target"]].itertuples(index=False):
        pos = index.searchsorted(pd.Timestamp(row.trade_date), side="right")
        if pos < len(ordered):
            targets.iloc[int(pos)] = target_resolver(row.target)
    carried, previous = [], None
    for value in targets.tolist():
        if not pd.isna(value):
            previous = value
        carried.append(previous)
    return pd.Series(carried, index=targets.index, dtype=object)


def apply_return_with_cost(*, start_nav, price_return, side_count, cost_bps_per_side):
    return float(start_nav) * (1.0 - float(side_count) * float(cost_bps_per_side) / 10000.0) * (1.0 + float(price_return))


# Mechanisms migrated from adaptive_etf_rotation_technical_state_machine_audit.py.
def build_features(index_daily: pd.DataFrame) -> pd.DataFrame:
    frame = index_daily[["trade_date", "signal_close"]].copy()
    frame.sort_values("trade_date", inplace=True)
    frame["ret"] = frame["signal_close"].pct_change()
    frame["vol20"] = frame["ret"].rolling(20, min_periods=20).std()
    frame["vol_base_mean"] = frame["vol20"].rolling(252, min_periods=252).mean()
    frame["vol_base_median"] = frame["vol20"].rolling(252, min_periods=252).median()
    frame["sma50"] = frame["signal_close"].rolling(50, min_periods=50).mean()
    frame["sma200"] = frame["signal_close"].rolling(200, min_periods=200).mean()
    frame["sma50_slope10"] = frame["sma50"].pct_change(10)
    frame["rolling_high20_prev"] = (
        frame["signal_close"].shift(1).rolling(20, min_periods=20).max()
    )
    frame["ready"] = frame[
        [
            "vol20",
            "vol_base_mean",
            "vol_base_median",
            "sma50",
            "sma200",
            "sma50_slope10",
            "rolling_high20_prev",
        ]
    ].notna().all(axis=1)
    return frame[frame["ready"]].reset_index(drop=True)

def build_signal_targets(features: pd.DataFrame) -> pd.Series:
    """The deployed baseline_511260 vote has confirm=1 and no hold/cooldown."""
    targets: dict[pd.Timestamp, str] = {}
    for row in features.itertuples(index=False):
        signal_date = pd.Timestamp(row.trade_date)
        baseline_ok = float(row.signal_close) > float(row.sma50) and float(row.vol20) < float(row.vol_base_mean)
        targets[signal_date] = RISK_ON_ETF if baseline_ok else SENSITIVITY_RISK_OFF_ETF
    return pd.Series(targets, dtype=object).sort_index()


# Mechanisms migrated from adaptive_etf_rotation_macro_liquidity_gate_audit.py.
def align_macro_features(
    signal_dates: pd.Series,
    shibor: pd.DataFrame,
    hsgt: pd.DataFrame,
    yields: pd.DataFrame,
) -> pd.DataFrame:
    index = pd.Index(pd.to_datetime(signal_dates), name="trade_date")
    frame = pd.DataFrame(index=index)
    shibor_series = shibor.set_index("trade_date")["rate_1w"].sort_index()
    hsgt_series = hsgt.set_index("trade_date")["north_money"].sort_index()
    spread_series = yields.set_index("trade_date")["yield_spread_10y_1y"].sort_index()
    frame["shibor_1w"] = shibor_series.reindex(index).ffill()
    frame["north_money"] = hsgt_series.reindex(index).ffill()
    frame["yield_spread_10y_1y"] = spread_series.reindex(index).ffill()
    frame["north_money_20d_sum"] = frame["north_money"].rolling(20, min_periods=10).sum()
    frame["shibor_1w_median_252"] = frame["shibor_1w"].rolling(252, min_periods=120).median()
    frame["yield_spread_median_252"] = (
        frame["yield_spread_10y_1y"].rolling(252, min_periods=120).median()
    )
    frame["hsgt_positive"] = frame["north_money_20d_sum"] > 0
    frame["shibor_not_tight"] = frame["shibor_1w"] <= frame["shibor_1w_median_252"]
    frame["yield_curve_steep"] = frame["yield_spread_10y_1y"] >= frame[
        "yield_spread_median_252"
    ]
    gate_columns = ["hsgt_positive", "shibor_not_tight", "yield_curve_steep"]
    frame["macro_score"] = frame[gate_columns].astype(float).sum(axis=1)
    # Use only information available before the close-to-next-open signal.
    shifted = frame.shift(1)
    shifted["macro_ready"] = shifted[gate_columns].notna().all(axis=1)
    return shifted.reset_index()

def build_macro_gated_targets(
    baseline_signal_targets: pd.Series,
    macro_features: pd.DataFrame,
) -> pd.Series:
    macro_by_date = macro_features.set_index("trade_date")
    rows: dict[pd.Timestamp, str] = {}
    for signal_date, target in baseline_signal_targets.items():
        if signal_date not in macro_by_date.index:
            continue
        macro_row = macro_by_date.loc[signal_date]
        if not bool(macro_row["macro_ready"]):
            continue
        if str(target) == RISK_ON_ETF and bool(macro_row["hsgt_positive"]):
            rows[pd.Timestamp(signal_date)] = RISK_ON_ETF
        else:
            rows[pd.Timestamp(signal_date)] = SENSITIVITY_RISK_OFF_ETF
    return pd.Series(rows, dtype=object).sort_index()


# Mechanisms migrated from adaptive_etf_rotation_single_external_signal_audit.py.
@dataclass(frozen=True)
class ExternalSignalGuardSpec:
    name: str
    signal_column: str
    weak_max_broad_weight: float = 0.25

def lagged_proxy_positive(
    *,
    signal_dates: pd.Index,
    daily_frame: pd.DataFrame,
    lookback_days: int,
) -> pd.Series:
    index = pd.Index(pd.to_datetime(signal_dates), name="trade_date")
    prices = (
        daily_frame.set_index("trade_date")["signal_close"]
        .sort_index()
        .reindex(index)
        .ffill()
    )
    signal = prices.div(prices.shift(lookback_days)).sub(1.0).shift(1) > 0.0
    return signal.astype("boolean")

def align_external_features(
    *,
    signal_dates: pd.Index,
    macro_features: pd.DataFrame,
    lpr: pd.DataFrame,
    daily: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    index = pd.Index(pd.to_datetime(signal_dates), name="trade_date")
    frame = pd.DataFrame(index=index)
    macro = macro_features.set_index("trade_date").reindex(index)
    frame["hsgt_20d_positive"] = macro["hsgt_positive"].astype("boolean")
    frame["shibor_not_tight"] = macro["shibor_not_tight"].astype("boolean")
    frame["yield_curve_steep"] = macro["yield_curve_steep"].astype("boolean")

    lpr_rates = lpr.set_index("trade_date")["rate_1y"].sort_index()
    lpr_change_6m = lpr_rates.sub(lpr_rates.shift(6))
    lpr_state = lpr_change_6m.le(0.0).reindex(index, method="ffill").shift(1)
    frame["lpr_1y_not_rising_6m"] = lpr_state.astype("boolean")

    for column, code in PROXY_CODES.items():
        frame[column] = lagged_proxy_positive(
            signal_dates=index,
            daily_frame=daily[code],
            lookback_days=60,
        )

    return frame.reset_index()

def map_external_signal_to_trade_dates(
    signal_values: pd.Series,
    trade_dates: list[pd.Timestamp],
) -> pd.Series:
    clean = signal_values.dropna()
    signal_frame = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(clean.index),
            "target": clean.map(lambda item: "1" if bool(item) else "0").to_numpy(),
        }
    )
    return map_signal_to_trade_dates(
        signal_frame,
        trade_dates,
        target_resolver=lambda item: str(item) == "1",
    )

def simulate_external_signal_guard(
    *,
    spec: ExternalSignalGuardSpec,
    base_guard_spec: RelativeStrengthGuardSpec,
    trade_dates: list[pd.Timestamp],
    reference_trade_targets: pd.Series,
    broad_trade_targets: pd.Series,
    external_trade_signal: pd.Series,
    price_maps: dict[str, pd.Series],
    cost_bps_per_side: float,
) -> dict[str, Any]:
    active_dates = [
        date
        for date in trade_dates
        if pd.notna(reference_trade_targets.get(date))
        and pd.notna(broad_trade_targets.get(date))
    ]
    nav_values = [1.0]
    rebalance_events: list[dict[str, Any]] = []
    trace_rows: list[dict[str, Any]] = []
    broad_shadow_nav = 1.0
    broad_shadow_peak = 1.0
    reference_shadow_nav = 1.0
    broad_shadow_history = [1.0]
    reference_shadow_history = [1.0]
    broad_returns_so_far: list[float] = []
    previous_broad_target: str | None = None
    previous_reference_target: str | None = None
    portfolio_weights: dict[str, float] | None = None
    portfolio_budget_broad_weight = 0.0

    for idx, (current_date, next_date) in enumerate(zip(active_dates[:-1], active_dates[1:])):
        broad_target = str(broad_trade_targets.loc[current_date])
        reference_target = str(reference_trade_targets.loc[current_date])
        broad_ret = price_return(
            target=broad_target,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        reference_ret = price_return(
            target=reference_target,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        if broad_ret is None or reference_ret is None:
            continue

        broad_drawdown = broad_shadow_nav / broad_shadow_peak - 1.0
        raw_weight, weight_meta = dynamic_broad_weight(
            spec=base_guard_spec.base_spec.budget_spec,
            broad_drawdown=broad_drawdown,
            broad_returns_so_far=broad_returns_so_far,
        )
        relative_guarded_weight, guard_meta = relative_strength_guard_weight(
            raw_weight=raw_weight,
            spec=base_guard_spec,
            broad_shadow_history=broad_shadow_history,
            reference_shadow_history=reference_shadow_history,
        )
        external_raw = external_trade_signal.get(current_date)
        external_ready = pd.notna(external_raw)
        external_positive = bool(external_raw) if external_ready else None
        final_weight = relative_guarded_weight
        external_guard_active = False
        if external_ready and external_positive is False:
            final_weight = min(final_weight, spec.weak_max_broad_weight)
            external_guard_active = True

        desired_weights: dict[str, float] = {}
        desired_weights[broad_target] = desired_weights.get(broad_target, 0.0) + final_weight
        desired_weights[reference_target] = desired_weights.get(reference_target, 0.0) + (
            1.0 - final_weight
        )
        desired_weights = {
            key: round(value, 10)
            for key, value in desired_weights.items()
            if abs(value) > 1e-12
        }
        target_turnover = turnover_between(portfolio_weights, desired_weights)
        rebalance, rebalance_reason = should_rebalance(
            spec=base_guard_spec.base_spec,
            current_weights=portfolio_weights,
            desired_weights=desired_weights,
            target_turnover=target_turnover,
        )
        day_turnover = 0.0
        if rebalance:
            day_turnover = target_turnover
            portfolio_weights = desired_weights
            portfolio_budget_broad_weight = final_weight
        if portfolio_weights is None:
            raise RuntimeError("portfolio_weights should be initialized")

        gross_return = portfolio_price_return(
            weights=portfolio_weights,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        if gross_return is None:
            continue

        start_nav = nav_values[-1]
        end_nav = apply_return_with_cost(
            start_nav=start_nav,
            price_return=gross_return,
            side_count=day_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        nav_values.append(end_nav)
        if day_turnover > 0.0:
            rebalance_events.append(
                {
                    "trade_date": current_date.strftime("%Y-%m-%d"),
                    "broad_target": broad_target,
                    "reference_target": reference_target,
                    "raw_broad_weight": round(float(raw_weight), 6),
                    "relative_guarded_broad_weight": round(float(relative_guarded_weight), 6),
                    "external_guarded_broad_weight": round(float(final_weight), 6),
                    "used_broad_weight": round(float(portfolio_budget_broad_weight), 6),
                    "external_signal_ready": external_ready,
                    "external_signal_positive": external_positive,
                    "external_guard_active": external_guard_active,
                    "turnover_notional": round(float(day_turnover), 6),
                    "rebalance_reason": rebalance_reason,
                    "weights": portfolio_weights,
                    **weight_meta,
                    **guard_meta,
                }
            )

        broad_turnover = single_asset_turnover(previous_broad_target, broad_target)
        broad_shadow_start = broad_shadow_nav
        broad_shadow_nav = apply_return_with_cost(
            start_nav=broad_shadow_nav,
            price_return=broad_ret,
            side_count=broad_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        broad_returns_so_far.append(broad_shadow_nav / broad_shadow_start - 1.0)
        broad_shadow_peak = max(broad_shadow_peak, broad_shadow_nav)
        reference_turnover = single_asset_turnover(
            previous_reference_target,
            reference_target,
        )
        reference_shadow_nav = apply_return_with_cost(
            start_nav=reference_shadow_nav,
            price_return=reference_ret,
            side_count=reference_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        broad_shadow_history.append(broad_shadow_nav)
        reference_shadow_history.append(reference_shadow_nav)
        used_broad_weight = realized_broad_budget_weight(
            portfolio_budget_weight=portfolio_budget_broad_weight,
            broad_target=broad_target,
            reference_target=reference_target,
            portfolio_weights=portfolio_weights,
        )
        trace_rows.append(
            {
                "trade_date": current_date.strftime("%Y-%m-%d"),
                "next_date": next_date.strftime("%Y-%m-%d"),
                "broad_target": broad_target,
                "reference_target": reference_target,
                "broad_return": round(float(broad_ret), 10),
                "reference_return": round(float(reference_ret), 10),
                "raw_broad_weight": round(float(raw_weight), 6),
                "relative_guarded_broad_weight": round(float(relative_guarded_weight), 6),
                "external_guarded_broad_weight": round(float(final_weight), 6),
                "used_broad_weight": round(float(used_broad_weight), 6),
                "external_signal_ready": external_ready,
                "external_signal_positive": external_positive,
                "external_guard_active": external_guard_active,
                "rebalance": rebalance,
                "rebalance_reason": rebalance_reason,
                "target_turnover": round(float(target_turnover), 6),
                "actual_turnover": round(float(day_turnover), 6),
                "portfolio_return": round(float(end_nav / start_nav - 1.0), 10),
                "shadow_broad_nav": round(float(broad_shadow_nav), 10),
                "shadow_reference_nav": round(float(reference_shadow_nav), 10),
                **weight_meta,
                **guard_meta,
            }
        )
        previous_broad_target = broad_target
        previous_reference_target = reference_target

    return {"trace_rows": trace_rows, "rebalance_events": rebalance_events}



# Mechanisms migrated from adaptive_etf_rotation_broad_universe_selector_audit.py.
def build_score_series(frame: pd.DataFrame, spec: TailRiskSelectorSpec) -> pd.Series:
    ordered = frame[["trade_date", "signal_close"]].copy()
    ordered.sort_values("trade_date", inplace=True)
    ordered.set_index("trade_date", inplace=True)
    daily_ret = ordered["signal_close"].pct_change()
    trailing_ret = ordered["signal_close"].pct_change(spec.lookback_days)
    vol20 = daily_ret.rolling(20, min_periods=20).std().replace(0.0, np.nan)
    score = trailing_ret / vol20
    return score

def build_score_panel(
    universe_frames: dict[str, pd.DataFrame],
    signal_dates: pd.Index,
    spec: TailRiskSelectorSpec,
) -> pd.DataFrame:
    panel = pd.DataFrame(index=pd.Index(signal_dates, name="trade_date"))
    for code, frame in universe_frames.items():
        score = build_score_series(frame, spec)
        panel[code] = score.reindex(signal_dates)
    return panel


# Mechanisms migrated from adaptive_etf_rotation_broad_universe_hold_or_score_floor_audit.py.
def select_target_with_thresholds(
    *,
    baseline_target: str,
    macro_row: pd.Series,
    score_row: pd.Series,
    spec: Any,
) -> tuple[str, dict[str, Any]]:
    if not bool(macro_row["macro_ready"]):
        return SENSITIVITY_RISK_OFF_ETF, {
            "reason": "macro_not_ready",
            "selected_code": SENSITIVITY_RISK_OFF_ETF,
            "selected_score": None,
        }
    if str(baseline_target) != RISK_ON_ETF:
        return SENSITIVITY_RISK_OFF_ETF, {
            "reason": "baseline_risk_off",
            "selected_code": SENSITIVITY_RISK_OFF_ETF,
            "selected_score": None,
        }
    if not bool(macro_row["hsgt_positive"]):
        return SENSITIVITY_RISK_OFF_ETF, {
            "reason": "macro_gate_off",
            "selected_code": SENSITIVITY_RISK_OFF_ETF,
            "selected_score": None,
        }

    valid_scores = score_row.dropna()
    if valid_scores.empty:
        return SENSITIVITY_RISK_OFF_ETF, {
            "reason": "no_eligible_candidate",
            "selected_code": SENSITIVITY_RISK_OFF_ETF,
            "selected_score": None,
        }

    best_code = str(valid_scores.idxmax())
    best_score = float(valid_scores.loc[best_code])
    if spec.score_floor is not None and best_score <= spec.score_floor:
        fallback = RISK_ON_ETF
        return fallback, {
            "reason": f"score_floor_to_{spec.weak_score_fallback}",
            "selected_code": fallback,
            "selected_score": round(best_score, 10),
            "best_candidate": best_code,
        }

    if spec.relative_score_margin is not None and best_code != RISK_ON_ETF:
        core_score = valid_scores.get(RISK_ON_ETF)
        if core_score is not None and np.isfinite(float(core_score)):
            score_advantage = best_score - float(core_score)
            if score_advantage <= spec.relative_score_margin:
                return RISK_ON_ETF, {
                    "reason": "relative_margin_to_core",
                    "selected_code": RISK_ON_ETF,
                    "selected_score": round(best_score, 10),
                    "core_score": round(float(core_score), 10),
                    "score_advantage": round(score_advantage, 10),
                    "best_candidate": best_code,
                }

    return best_code, {
        "reason": "selected_broad_universe_candidate",
        "selected_code": best_code,
        "selected_score": round(best_score, 10),
    }

def _apply_min_hold(
    *,
    raw_target: str,
    previous_target: str | None,
    held_days: int,
    spec: Any,
) -> tuple[str, bool]:
    if previous_target is None or raw_target == previous_target:
        return raw_target, False
    if spec.min_hold_days <= 0:
        return raw_target, False
    if previous_target == SENSITIVITY_RISK_OFF_ETF:
        return raw_target, False
    if raw_target in {SENSITIVITY_RISK_OFF_ETF, RISK_ON_ETF}:
        return raw_target, False
    if held_days < spec.min_hold_days:
        return previous_target, True
    return raw_target, False


# Mechanisms migrated from adaptive_etf_rotation_broad_universe_tail_risk_filter_audit.py.
@dataclass(frozen=True)
class TailRiskSelectorSpec:
    name: str
    score_mode: str = "return_over_vol"
    lookback_days: int = 120
    score_floor: float | None = 0.0
    min_hold_days: int = 5
    relative_score_margin: float | None = 1.0
    weak_score_fallback: str = "core"
    tail_metric: str = "none"
    tail_window: int = 0
    tail_threshold: float | None = None
    tail_comparison: str = "none"
    tail_fallback: str = "core"

def build_tail_metric_panel(
    universe_frames: dict[str, pd.DataFrame],
    signal_dates: pd.Index,
    spec: TailRiskSelectorSpec,
) -> pd.DataFrame:
    panel = pd.DataFrame(index=pd.Index(signal_dates, name="trade_date"))
    for code, frame in universe_frames.items():
        ordered = frame[["trade_date", "signal_close"]].copy()
        ordered.sort_values("trade_date", inplace=True)
        ordered.set_index("trade_date", inplace=True)
        close = ordered["signal_close"]
        metric = close.pct_change(spec.tail_window)
        panel[code] = metric.reindex(signal_dates)
    return panel

def _passes_tail_filter(value: float | None, spec: TailRiskSelectorSpec) -> bool:
    return value is not None and np.isfinite(float(value)) and float(value) >= spec.tail_threshold

def apply_tail_filter(
    *,
    raw_target: str,
    signal_date: pd.Timestamp,
    tail_panel: pd.DataFrame,
    spec: TailRiskSelectorSpec,
) -> tuple[str, dict[str, Any]]:
    if raw_target == SENSITIVITY_RISK_OFF_ETF:
        return raw_target, {
            "tail_filter_triggered": False,
            "tail_metric_value": None,
            "tail_reason": "no_tail_filter",
        }
    value: float | None = None
    if signal_date in tail_panel.index and raw_target in tail_panel.columns:
        raw_value = tail_panel.loc[signal_date, raw_target]
        if pd.notna(raw_value):
            value = float(raw_value)
    if _passes_tail_filter(value, spec):
        return raw_target, {
            "tail_filter_triggered": False,
            "tail_metric_value": round(value, 10) if value is not None else None,
            "tail_reason": "tail_filter_passed",
        }
    fallback = RISK_ON_ETF
    return fallback, {
        "tail_filter_triggered": True,
        "tail_metric_value": round(value, 10) if value is not None else None,
        "tail_reason": f"{spec.tail_metric}_{spec.tail_window}_{spec.tail_comparison}_failed",
        "tail_fallback_target": fallback,
    }

def build_tail_signal_targets(
    *,
    baseline_signal_targets: pd.Series,
    macro_features: pd.DataFrame,
    score_panel: pd.DataFrame,
    tail_panel: pd.DataFrame,
    spec: TailRiskSelectorSpec,
) -> pd.Series:
    macro_by_date = macro_features.set_index("trade_date")
    targets: dict[pd.Timestamp, str] = {}
    previous_target: str | None = None
    held_days = 0
    for signal_date, baseline_target in baseline_signal_targets.items():
        signal_date = pd.Timestamp(signal_date)
        if signal_date not in macro_by_date.index or signal_date not in score_panel.index:
            continue
        raw_target, _ = select_target_with_thresholds(
            baseline_target=str(baseline_target), macro_row=macro_by_date.loc[signal_date],
            score_row=score_panel.loc[signal_date], spec=spec)
        filtered_target, _ = apply_tail_filter(
            raw_target=raw_target, signal_date=signal_date, tail_panel=tail_panel, spec=spec)
        final_target, _ = _apply_min_hold(
            raw_target=filtered_target, previous_target=previous_target,
            held_days=held_days, spec=spec)
        if previous_target is None or final_target != previous_target:
            held_days = 1
        else:
            held_days += 1
        previous_target = final_target
        targets[signal_date] = final_target
    return pd.Series(targets, dtype=object).sort_index()


# Mechanisms migrated from adaptive_etf_rotation_dynamic_risk_budget_audit_core.py.
@dataclass(frozen=True)
class DynamicBudgetSpec:
    name: str
    max_broad_weight: float
    target_annual_volatility: float
    vol_window: int = 20

def build_broad_selector_spec() -> TailRiskSelectorSpec:
    return TailRiskSelectorSpec(
        name="tail_ret20_0p0_core",
        score_mode="return_over_vol",
        lookback_days=120,
        score_floor=0.0,
        min_hold_days=5,
        relative_score_margin=1.0,
        weak_score_fallback="core",
        tail_metric="ret",
        tail_window=20,
        tail_threshold=0.0,
        tail_comparison="floor",
        tail_fallback="core",
    )

def map_signal_targets_to_trade_dates(
    signal_targets: pd.Series,
    trade_dates: list[pd.Timestamp],
) -> pd.Series:
    target_frame = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(signal_targets.index),
            "target": signal_targets.to_numpy(),
        }
    )
    return map_signal_to_trade_dates(
        target_frame,
        trade_dates,
        target_resolver=str,
    )

def price_return(
    *,
    target: str,
    current_date: pd.Timestamp,
    next_date: pd.Timestamp,
    price_maps: dict[str, pd.Series],
) -> float | None:
    prices = price_maps.get(target)
    if prices is None or current_date not in prices.index or next_date not in prices.index:
        return None
    return float(prices.loc[next_date] / prices.loc[current_date] - 1.0)

def turnover_between(previous: dict[str, float] | None, current: dict[str, float]) -> float:
    if previous is None:
        return float(sum(abs(value) for value in current.values()))
    keys = set(previous) | set(current)
    return float(sum(abs(current.get(key, 0.0) - previous.get(key, 0.0)) for key in keys))

def single_asset_turnover(previous: str | None, current: str) -> float:
    if previous is None:
        return 1.0
    return 0.0 if previous == current else 2.0

def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))

def dynamic_broad_weight(
    *,
    spec: DynamicBudgetSpec,
    broad_drawdown: float,
    broad_returns_so_far: list[float],
) -> tuple[float, dict[str, Any]]:
    weight = float(spec.max_broad_weight)
    ann_vol: float | None = None
    if len(broad_returns_so_far) >= spec.vol_window:
        recent = np.array(broad_returns_so_far[-spec.vol_window :], dtype=float)
        daily_vol = float(np.std(recent, ddof=1))
        ann_vol = daily_vol * math.sqrt(252)
        if math.isfinite(ann_vol) and ann_vol > 0:
            weight = min(weight, spec.target_annual_volatility / ann_vol)
    dd_factor = 1.0
    return clamp(float(weight)), {
        "weight_reason": "vol_target",
        "shadow_broad_drawdown": round(float(broad_drawdown), 10),
        "shadow_broad_annual_volatility": round(ann_vol, 10) if ann_vol is not None else None,
        "drawdown_factor": round(float(dd_factor), 10),
    }


# Mechanisms migrated from adaptive_etf_rotation_dynamic_budget_cost_cushion_audit.py.
@dataclass(frozen=True)
class CostCushionSpec:
    name: str
    budget_spec: DynamicBudgetSpec
    min_rebalance_turnover: float = 0.05

def make_vol_spec(
    *,
    name: str,
    target_volatility: float,
    max_broad_weight: float,
    min_rebalance_turnover: float = 0.05,
) -> CostCushionSpec:
    return CostCushionSpec(
        name=name,
        budget_spec=DynamicBudgetSpec(
            name=name,
            max_broad_weight=max_broad_weight,
            target_annual_volatility=target_volatility,
        ),
        min_rebalance_turnover=min_rebalance_turnover,
    )

def realized_broad_budget_weight(
    *,
    portfolio_budget_weight: float,
    broad_target: str,
    reference_target: str,
    portfolio_weights: dict[str, float],
) -> float:
    if broad_target == reference_target:
        return portfolio_budget_weight
    return float(portfolio_weights.get(broad_target, 0.0))

def should_rebalance(
    *,
    spec: CostCushionSpec,
    current_weights: dict[str, float] | None,
    desired_weights: dict[str, float],
    target_turnover: float,
) -> tuple[bool, str]:
    if current_weights is None:
        return True, "initial_position"
    desired_keys = {key for key, value in desired_weights.items() if abs(value) > 1e-12}
    current_keys = {key for key, value in current_weights.items() if abs(value) > 1e-12}
    if desired_keys != current_keys:
        return True, "asset_change"
    if target_turnover >= max(spec.min_rebalance_turnover, 1e-12):
        return True, "turnover_threshold"
    return False, "deadband"

def portfolio_price_return(
    *,
    weights: dict[str, float],
    current_date: pd.Timestamp,
    next_date: pd.Timestamp,
    price_maps: dict[str, pd.Series],
) -> float | None:
    gross_return = 0.0
    for target, weight in weights.items():
        ret = price_return(
            target=target,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        if ret is None:
            return None
        gross_return += float(weight) * float(ret)
    return gross_return


# Mechanisms migrated from adaptive_etf_rotation_dynamic_budget_relative_strength_guard_audit.py.
@dataclass(frozen=True)
class RelativeStrengthGuardSpec:
    name: str
    base_spec: CostCushionSpec
    lookback_days: int
    threshold: float
    weak_max_broad_weight: float

def relative_strength_guard_weight(
    *,
    raw_weight: float,
    spec: RelativeStrengthGuardSpec,
    broad_shadow_history: list[float],
    reference_shadow_history: list[float],
) -> tuple[float, dict[str, Any]]:
    if spec.lookback_days <= 0 or len(broad_shadow_history) <= spec.lookback_days:
        return raw_weight, {
            "relative_strength_guard_active": False,
            "relative_strength_delta": None,
            "guard_reason": "no_guard_or_not_enough_history",
        }
    broad_window_return = broad_shadow_history[-1] / broad_shadow_history[-1 - spec.lookback_days] - 1.0
    reference_window_return = (
        reference_shadow_history[-1] / reference_shadow_history[-1 - spec.lookback_days] - 1.0
    )
    relative_strength_delta = broad_window_return - reference_window_return
    if relative_strength_delta < spec.threshold:
        return min(raw_weight, spec.weak_max_broad_weight), {
            "relative_strength_guard_active": True,
            "relative_strength_delta": round(float(relative_strength_delta), 10),
            "guard_reason": "broad_relative_strength_below_threshold",
            "broad_window_return": round(float(broad_window_return), 10),
            "reference_window_return": round(float(reference_window_return), 10),
        }
    return raw_weight, {
        "relative_strength_guard_active": False,
        "relative_strength_delta": round(float(relative_strength_delta), 10),
        "guard_reason": "broad_relative_strength_ok",
        "broad_window_return": round(float(broad_window_return), 10),
        "reference_window_return": round(float(reference_window_return), 10),
    }

def simulate_guarded_budget(
    *,
    spec: RelativeStrengthGuardSpec,
    trade_dates: list[pd.Timestamp],
    reference_trade_targets: pd.Series,
    broad_trade_targets: pd.Series,
    price_maps: dict[str, pd.Series],
    cost_bps_per_side: float,
) -> dict[str, Any]:
    active_dates = [
        date
        for date in trade_dates
        if pd.notna(reference_trade_targets.get(date))
        and pd.notna(broad_trade_targets.get(date))
    ]
    nav_values = [1.0]
    rebalance_events: list[dict[str, Any]] = []
    trace_rows: list[dict[str, Any]] = []
    broad_shadow_nav = 1.0
    broad_shadow_peak = 1.0
    reference_shadow_nav = 1.0
    broad_shadow_history = [1.0]
    reference_shadow_history = [1.0]
    broad_returns_so_far: list[float] = []
    previous_broad_target: str | None = None
    previous_reference_target: str | None = None
    portfolio_weights: dict[str, float] | None = None
    portfolio_budget_broad_weight = 0.0

    for idx, (current_date, next_date) in enumerate(zip(active_dates[:-1], active_dates[1:])):
        broad_target = str(broad_trade_targets.loc[current_date])
        reference_target = str(reference_trade_targets.loc[current_date])
        broad_ret = price_return(
            target=broad_target,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        reference_ret = price_return(
            target=reference_target,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        if broad_ret is None or reference_ret is None:
            continue
        broad_drawdown = broad_shadow_nav / broad_shadow_peak - 1.0
        raw_weight, weight_meta = dynamic_broad_weight(
            spec=spec.base_spec.budget_spec,
            broad_drawdown=broad_drawdown,
            broad_returns_so_far=broad_returns_so_far,
        )
        guarded_weight, guard_meta = relative_strength_guard_weight(
            raw_weight=raw_weight,
            spec=spec,
            broad_shadow_history=broad_shadow_history,
            reference_shadow_history=reference_shadow_history,
        )
        desired_weights: dict[str, float] = {}
        desired_weights[broad_target] = desired_weights.get(broad_target, 0.0) + guarded_weight
        desired_weights[reference_target] = desired_weights.get(reference_target, 0.0) + (
            1.0 - guarded_weight
        )
        desired_weights = {
            key: round(value, 10)
            for key, value in desired_weights.items()
            if abs(value) > 1e-12
        }
        target_turnover = turnover_between(portfolio_weights, desired_weights)
        rebalance, rebalance_reason = should_rebalance(
            spec=spec.base_spec,
            current_weights=portfolio_weights,
            desired_weights=desired_weights,
            target_turnover=target_turnover,
        )
        day_turnover = 0.0
        if rebalance:
            day_turnover = target_turnover
            portfolio_weights = desired_weights
            portfolio_budget_broad_weight = guarded_weight
        if portfolio_weights is None:
            raise RuntimeError("portfolio_weights should be initialized")
        gross_return = portfolio_price_return(
            weights=portfolio_weights,
            current_date=current_date,
            next_date=next_date,
            price_maps=price_maps,
        )
        if gross_return is None:
            continue
        start_nav = nav_values[-1]
        end_nav = apply_return_with_cost(
            start_nav=start_nav,
            price_return=gross_return,
            side_count=day_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        nav_values.append(end_nav)
        if day_turnover > 0.0:
            rebalance_events.append(
                {
                    "trade_date": current_date.strftime("%Y-%m-%d"),
                    "broad_target": broad_target,
                    "reference_target": reference_target,
                    "raw_broad_weight": round(float(raw_weight), 6),
                    "guarded_broad_weight": round(float(guarded_weight), 6),
                    "used_broad_weight": round(float(portfolio_budget_broad_weight), 6),
                    "turnover_notional": round(float(day_turnover), 6),
                    "rebalance_reason": rebalance_reason,
                    "weights": portfolio_weights,
                    **weight_meta,
                    **guard_meta,
                }
            )

        broad_turnover = single_asset_turnover(previous_broad_target, broad_target)
        broad_shadow_start = broad_shadow_nav
        broad_shadow_nav = apply_return_with_cost(
            start_nav=broad_shadow_nav,
            price_return=broad_ret,
            side_count=broad_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        broad_returns_so_far.append(broad_shadow_nav / broad_shadow_start - 1.0)
        broad_shadow_peak = max(broad_shadow_peak, broad_shadow_nav)
        reference_turnover = single_asset_turnover(
            previous_reference_target,
            reference_target,
        )
        reference_shadow_nav = apply_return_with_cost(
            start_nav=reference_shadow_nav,
            price_return=reference_ret,
            side_count=reference_turnover,
            cost_bps_per_side=cost_bps_per_side,
        )
        broad_shadow_history.append(broad_shadow_nav)
        reference_shadow_history.append(reference_shadow_nav)
        used_broad_weight = realized_broad_budget_weight(
            portfolio_budget_weight=portfolio_budget_broad_weight,
            broad_target=broad_target,
            reference_target=reference_target,
            portfolio_weights=portfolio_weights,
        )
        trace_rows.append(
            {
                "trade_date": current_date.strftime("%Y-%m-%d"),
                "next_date": next_date.strftime("%Y-%m-%d"),
                "broad_target": broad_target,
                "reference_target": reference_target,
                "broad_return": round(float(broad_ret), 10),
                "reference_return": round(float(reference_ret), 10),
                "raw_broad_weight": round(float(raw_weight), 6),
                "guarded_broad_weight": round(float(guarded_weight), 6),
                "used_broad_weight": round(float(used_broad_weight), 6),
                "rebalance": rebalance,
                "rebalance_reason": rebalance_reason,
                "target_turnover": round(float(target_turnover), 6),
                "actual_turnover": round(float(day_turnover), 6),
                "portfolio_return": round(float(end_nav / start_nav - 1.0), 10),
                "shadow_broad_nav": round(float(broad_shadow_nav), 10),
                "shadow_reference_nav": round(float(reference_shadow_nav), 10),
                **weight_meta,
                **guard_meta,
            }
        )
        previous_broad_target = broad_target
        previous_reference_target = reference_target

    return {"trace_rows": trace_rows, "rebalance_events": rebalance_events}



# Mechanisms migrated from adaptive_etf_rotation_state_model_walk_forward_audit.py.
@dataclass(frozen=True)
class WalkForwardModelSpec:
    name: str
    feature_set: str
    feature_columns: tuple[str, ...]
    target_column: str = "future_excess_20d"
    min_train_rows: int = 504
    ridge_lambda: float = 1.0
    weak_max_broad_weight: float = 0.25

def map_numeric_feature_to_trade_dates(
    signal_values: pd.Series,
    trade_dates: list[pd.Timestamp],
) -> pd.Series:
    clean = signal_values.dropna()
    signal_frame = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(clean.index),
            "target": clean.astype(float).to_numpy(),
        }
    )
    return map_signal_to_trade_dates(
        signal_frame,
        trade_dates,
        target_resolver=float,
    ).astype(float)

def build_trade_feature_frame(
    *,
    external_features: pd.DataFrame,
    reference_result: dict[str, Any],
    trade_dates: list[pd.Timestamp],
) -> pd.DataFrame:
    trace = pd.DataFrame(reference_result["trace_rows"])
    trace["trade_date"] = pd.to_datetime(trace["trade_date"])
    trace = trace.sort_values("trade_date").reset_index(drop=True)
    external_by_date = external_features.set_index("trade_date")
    frame = pd.DataFrame({"trade_date": pd.to_datetime(trace["trade_date"])})
    for column in EXTERNAL_FEATURES:
        mapped = map_numeric_feature_to_trade_dates(
            external_by_date[column].astype("float"),
            trade_dates,
        )
        frame[column] = frame["trade_date"].map(mapped)

    broad_nav = pd.Series(trace["shadow_broad_nav"].astype(float).to_numpy())
    reference_nav = pd.Series(trace["shadow_reference_nav"].astype(float).to_numpy())
    broad_returns = pd.Series(trace["broad_return"].astype(float).to_numpy())
    frame["broad_shadow_nav"] = broad_nav
    frame["reference_shadow_nav"] = reference_nav
    frame["relative_strength_20d"] = broad_nav.div(broad_nav.shift(20)).sub(
        reference_nav.div(reference_nav.shift(20))
    )
    frame["relative_strength_60d"] = broad_nav.div(broad_nav.shift(60)).sub(
        reference_nav.div(reference_nav.shift(60))
    )
    frame["broad_shadow_drawdown"] = broad_nav.div(broad_nav.cummax()).sub(1.0)
    frame["broad_return_20d"] = broad_nav.div(broad_nav.shift(20)).sub(1.0)
    frame["reference_return_20d"] = reference_nav.div(reference_nav.shift(20)).sub(1.0)
    frame["broad_vol_20d"] = broad_returns.rolling(20, min_periods=20).std().mul(np.sqrt(252.0))
    frame["current_guarded_broad_weight"] = trace["used_broad_weight"].astype(float)
    frame["future_broad_return_20d"] = broad_nav.shift(-20).div(broad_nav).sub(1.0)
    frame["future_reference_return_20d"] = reference_nav.shift(-20).div(reference_nav).sub(1.0)
    frame["future_excess_20d"] = frame["future_broad_return_20d"].sub(
        frame["future_reference_return_20d"]
    )
    frame["year"] = frame["trade_date"].dt.year
    return frame

def fit_ridge_predict(
    *,
    train: pd.DataFrame,
    test: pd.DataFrame,
    feature_columns: tuple[str, ...],
    target_column: str,
    ridge_lambda: float,
) -> tuple[np.ndarray, dict[str, Any]]:
    train_x = train.loc[:, feature_columns].astype(float)
    test_x = test.loc[:, feature_columns].astype(float)
    medians = train_x.median(axis=0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    train_x = train_x.replace([np.inf, -np.inf], np.nan).fillna(medians)
    test_x = test_x.replace([np.inf, -np.inf], np.nan).fillna(medians)
    means = train_x.mean(axis=0)
    stds = train_x.std(axis=0).replace(0.0, 1.0).fillna(1.0)
    train_z = (train_x - means) / stds
    test_z = (test_x - means) / stds
    x = np.column_stack([np.ones(len(train_z)), train_z.to_numpy(dtype=float)])
    y = train[target_column].astype(float).to_numpy()
    penalty = np.eye(x.shape[1]) * ridge_lambda
    penalty[0, 0] = 0.0
    weights = np.linalg.pinv(x.T @ x + penalty) @ x.T @ y
    test_matrix = np.column_stack([np.ones(len(test_z)), test_z.to_numpy(dtype=float)])
    predictions = test_matrix @ weights
    coefficients = {
        "intercept": round(float(weights[0]), 10),
        **{
            column: round(float(value), 10)
            for column, value in zip(feature_columns, weights[1:])
        },
    }
    model_meta = {
        "train_rows": int(len(train)),
        "target_mean": round(float(np.mean(y)), 10),
        "target_positive_ratio": round(float(np.mean(y > 0.0)), 10),
        "coefficients": coefficients,
    }
    return predictions, model_meta


