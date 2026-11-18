"""Pure AER deployed decision mechanisms, migrated from the actual live call closure.

The older audit modules are an engineering oracle only. This module has no IO.
Only functions needed to produce the daily deployed target are retained.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Any, Callable
import numpy as np
import pandas as pd

SIGNAL_INDEX = "000300.SH"
RISK_ON_ETF = "510300.SH"
SENSITIVITY_RISK_OFF_ETF = "511260.SH"
UNIVERSE_CODES = ["510050.SH", "510180.SH", "510300.SH", "510500.SH", "510880.SH", "510900.SH", "159915.SZ", "159920.SZ", "512000.SH", "512010.SH", "512100.SH", "512880.SH", "513100.SH", "513500.SH", "515000.SH", "588000.SH", "512690.SH"]
PROXY_CODES = {"nasdaq_60d_positive": "513100.SH", "sp500_60d_positive": "513500.SH", "gold_60d_positive": "518880.SH", "usd_bond_60d_positive": "501300.SH"}
EXTERNAL_FEATURES = ["hsgt_20d_positive", "shibor_not_tight", "yield_curve_steep", "lpr_1y_not_rising_6m", *PROXY_CODES]

def map_signal_to_trade_dates(signal: pd.Series, trade_dates: pd.DatetimeIndex, *, target_resolver):
    index = trade_dates.rename("trade_date")
    positions = index.searchsorted(signal.index, side="right")
    targets = [None] * len(index)
    for pos, value in zip(positions, signal):
        if pos < len(index):
            targets[pos] = target_resolver(value)
    carried, previous = [], None
    for value in targets:
        if not pd.isna(value):
            previous = value
        carried.append(previous)
    return pd.Series(carried, index=index, dtype=object)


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
    ready = (features["signal_close"] > features["sma50"]) & (features["vol20"] < features["vol_base_mean"])
    targets = pd.Series(np.where(ready, RISK_ON_ETF, SENSITIVITY_RISK_OFF_ETF),
                        index=pd.DatetimeIndex(features["trade_date"], name=None), dtype=object)
    targets.index.name = None
    return targets[~targets.index.duplicated(keep="last")].sort_index()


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
    days = baseline_signal_targets.index.intersection(macro_by_date.index)
    ready_days = days[macro_by_date.loc[days, "macro_ready"].to_numpy(dtype=bool)]
    risk_on = (baseline_signal_targets.loc[ready_days] == RISK_ON_ETF).to_numpy()
    risk_on &= macro_by_date.loc[ready_days, "hsgt_positive"].to_numpy(dtype=bool)
    return pd.Series(np.where(risk_on, RISK_ON_ETF, SENSITIVITY_RISK_OFF_ETF),
                     index=ready_days, dtype=object).sort_index()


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
    trade_dates: pd.DatetimeIndex,
) -> pd.Series:
    return map_signal_to_trade_dates(signal_values.dropna(), trade_dates, target_resolver=bool)

# Mechanisms migrated from adaptive_etf_rotation_broad_universe_selector_audit.py.
def build_selector_panels(
    universe_frames: dict[str, pd.DataFrame],
    signal_dates: pd.Index,
    spec: TailRiskSelectorSpec,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    scores, tails = {}, {}
    index = pd.Index(signal_dates, name="trade_date")
    for code, frame in universe_frames.items():
        close = frame.set_index("trade_date")["signal_close"].sort_index()
        daily_ret = close.pct_change()
        trailing_ret = close.pct_change(spec.lookback_days)
        vol20 = daily_ret.rolling(20, min_periods=20).std().replace(0.0, np.nan)
        scores[code] = (trailing_ret / vol20).reindex(index)
        tails[code] = close.pct_change(spec.tail_window).reindex(index)
    return pd.DataFrame(scores, index=index), pd.DataFrame(tails, index=index)


# Mechanisms migrated from adaptive_etf_rotation_broad_universe_hold_or_score_floor_audit.py.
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

def build_tail_signal_targets(
    *,
    baseline_signal_targets: pd.Series,
    macro_features: pd.DataFrame,
    score_panel: pd.DataFrame,
    tail_panel: pd.DataFrame,
    spec: TailRiskSelectorSpec,
) -> pd.Series:
    macro = macro_features.set_index("trade_date")
    dates = baseline_signal_targets.index.intersection(macro.index).intersection(score_panel.index)
    risk_on = (baseline_signal_targets.loc[dates] == RISK_ON_ETF).to_numpy()
    risk_on &= macro.loc[dates, "macro_ready"].to_numpy(dtype=bool)
    risk_on &= macro.loc[dates, "hsgt_positive"].to_numpy(dtype=bool)
    targets = np.full(len(dates), SENSITIVITY_RISK_OFF_ETF, dtype=object)
    positions = np.flatnonzero(risk_on)
    codes = score_panel.columns.to_numpy()
    scores = score_panel.loc[dates[positions]].to_numpy(dtype=float)
    valid = ~np.isnan(scores)
    eligible = valid.any(axis=1)
    positions, valid, scores = positions[eligible], valid[eligible], scores[eligible]
    if positions.size:
        maxima = np.max(scores, axis=1, where=valid, initial=-np.inf)
        # The first valid maximum wins ties, including a valid -inf score.
        best = (valid & (scores == maxima[:, None])).argmax(axis=1)
        choice = codes[best].copy()
        if spec.score_floor is not None:
            choice[maxima <= spec.score_floor] = RISK_ON_ETF
        if spec.relative_score_margin is not None and RISK_ON_ETF in score_panel.columns:
            core = scores[:, score_panel.columns.get_loc(RISK_ON_ETF)]
            compare = (choice != RISK_ON_ETF) & np.isfinite(core)
            advantage = maxima[compare] - core[compare]
            choice[np.flatnonzero(compare)[advantage <= spec.relative_score_margin]] = RISK_ON_ETF
        for code in set(choice) - {SENSITIVITY_RISK_OFF_ETF, RISK_ON_ETF}:
            chosen = np.flatnonzero(choice == code)
            values = (tail_panel[code].reindex(dates[positions[chosen]]).to_numpy(dtype=float)
                      if code in tail_panel.columns else np.full(len(chosen), np.nan))
            choice[chosen[~(np.isfinite(values) & (values >= spec.tail_threshold))]] = RISK_ON_ETF
        targets[positions] = choice

    previous_target: str | None = None
    held_days = 0
    for idx, raw_target in enumerate(targets):
        final_target, _ = _apply_min_hold(
            raw_target=raw_target, previous_target=previous_target,
            held_days=held_days, spec=spec)
        held_days = 1 if final_target != previous_target else held_days + 1
        previous_target = final_target
        targets[idx] = final_target
    return pd.Series(targets, index=dates, dtype=object).sort_index()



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
    trade_dates: pd.DatetimeIndex,
) -> pd.Series:
    return map_signal_to_trade_dates(signal_targets, trade_dates, target_resolver=str)

@dataclass
class GuardTimeline:
    dates: list[pd.Timestamp]
    reference_targets: list[str]
    broad_targets: list[str]
    returns: dict[str, list[float | None]]


def prepare_guard_timeline(
    trade_dates: pd.DatetimeIndex,
    reference_targets: pd.Series,
    broad_targets: pd.Series,
    price_maps: dict[str, pd.Series],
    *,
    require_selected_quotes: bool,
) -> GuardTimeline:
    dates = trade_dates
    reference = reference_targets.reindex(dates)
    broad = broad_targets.reindex(dates)
    active = reference.notna() & broad.notna()
    dates = dates[active.to_numpy()]
    reference_codes = reference[active].astype(str).tolist()
    broad_codes = broad[active].astype(str).tolist()
    returns: dict[str, list[float | None]] = {}
    valid_quotes: dict[str, np.ndarray] = {}
    for code in set(reference_codes + broad_codes):
        prices = price_maps.get(code)
        present = prices.index.get_indexer(dates) >= 0 if prices is not None else np.zeros(len(dates), dtype=bool)
        quotes = prices.reindex(dates).to_numpy(dtype=float) if prices is not None else np.full(len(dates), np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            daily_returns = (quotes[1:] / quotes[:-1] - 1.0).astype(object)
        daily_returns[~(present[:-1] & present[1:])] = None
        returns[code] = daily_returns.tolist()
        if require_selected_quotes:
            valid_quotes[code] = present & np.isfinite(quotes) & (quotes > 0.0)
    if require_selected_quotes:
        bad = np.zeros(len(dates[:-1]), dtype=bool)
        for codes in (reference_codes, broad_codes):
            for code, valid in valid_quotes.items():
                invalid_intervals = ~(valid[:-1] & valid[1:])
                bad |= (np.asarray(codes[:-1], dtype=object) == code) & invalid_intervals
        if bad.any():
            first = int(bad.argmax())
            for code in (reference_codes[first], broad_codes[first]):
                for pos in (first, first + 1):
                    if not valid_quotes[code][pos]:
                        raise RuntimeError(f"selected quote missing or invalid: {code} {dates[pos]:%Y-%m-%d}")
    return GuardTimeline(dates.tolist(), reference_codes, broad_codes, returns)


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


def annualized_sample_volatility(returns: tuple[float, ...]) -> float:
    recent = np.array(returns, dtype=float)
    return float(np.std(recent, ddof=1)) * math.sqrt(252)


def dynamic_broad_weight(
    *,
    spec: DynamicBudgetSpec,
    broad_drawdown: float,
    broad_returns_so_far: list[float],
    volatility: Callable[[tuple[float, ...]], float],
) -> tuple[float, dict[str, Any]]:
    weight = float(spec.max_broad_weight)
    ann_vol: float | None = None
    if len(broad_returns_so_far) >= spec.vol_window:
        ann_vol = volatility(tuple(broad_returns_so_far[-spec.vol_window:]))
        if math.isfinite(ann_vol) and ann_vol > 0:
            weight = min(weight, spec.target_annual_volatility / ann_vol)
    dd_factor = 1.0
    return clamp(float(weight)), {
        "weight_reason": "vol_target",
        "shadow_broad_drawdown": broad_drawdown,
        "shadow_broad_annual_volatility": ann_vol,
        "drawdown_factor": dd_factor,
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
    position: int,
    returns: dict[str, list[float | None]],
) -> float | None:
    gross_return = 0.0
    for target, weight in weights.items():
        ret = returns[target][position]
        if ret is None:
            return None
        gross_return += float(weight) * ret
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
            "relative_strength_delta": relative_strength_delta,
            "guard_reason": "broad_relative_strength_below_threshold",
            "broad_window_return": broad_window_return,
            "reference_window_return": reference_window_return,
        }
    return raw_weight, {
        "relative_strength_guard_active": False,
        "relative_strength_delta": relative_strength_delta,
        "guard_reason": "broad_relative_strength_ok",
        "broad_window_return": broad_window_return,
        "reference_window_return": reference_window_return,
    }


_GUARD_RECEIPT_PRECISION = {
    "broad_return": 10, "reference_return": 10,
    "raw_broad_weight": 6, "relative_guarded_broad_weight": 6,
    "external_guarded_broad_weight": 6, "used_broad_weight": 6,
    "turnover_notional": 6, "target_turnover": 6, "actual_turnover": 6,
    "portfolio_return": 10, "shadow_broad_nav": 10, "shadow_reference_nav": 10,
    "shadow_broad_drawdown": 10, "shadow_broad_annual_volatility": 10,
    "drawdown_factor": 10, "relative_strength_delta": 10,
    "broad_window_return": 10, "reference_window_return": 10,
}


def _format_guard_receipt(row: dict[str, Any] | None) -> None:
    if row is None:
        return
    for name in ("trade_date", "next_date"):
        if name in row:
            row[name] = row[name].strftime("%Y-%m-%d")
    for name, decimals in _GUARD_RECEIPT_PRECISION.items():
        if row.get(name) is not None:
            row[name] = round(float(row[name]), decimals)


def simulate_guarded_budget(
    *,
    spec: RelativeStrengthGuardSpec,
    timeline: GuardTimeline,
    cost_bps_per_side: float,
    volatility: Callable[[tuple[float, ...]], float] = annualized_sample_volatility,
    external_trade_signal: pd.Series | None = None,
    external_spec: ExternalSignalGuardSpec | None = None,
) -> dict[str, Any]:
    active_dates = timeline.dates
    external_values = (external_trade_signal.reindex(active_dates).to_numpy()
                       if external_trade_signal is not None else None)
    nav = 1.0
    latest_trace = None
    latest_rebalance_event = None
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
        broad_target = timeline.broad_targets[idx]
        reference_target = timeline.reference_targets[idx]
        broad_ret = timeline.returns[broad_target][idx]
        reference_ret = timeline.returns[reference_target][idx]
        if broad_ret is None or reference_ret is None:
            continue

        broad_drawdown = broad_shadow_nav / broad_shadow_peak - 1.0
        raw_weight, weight_meta = dynamic_broad_weight(
            spec=spec.base_spec.budget_spec,
            broad_drawdown=broad_drawdown,
            broad_returns_so_far=broad_returns_so_far,
            volatility=volatility,
        )
        relative_guarded_weight, guard_meta = relative_strength_guard_weight(
            raw_weight=raw_weight,
            spec=spec,
            broad_shadow_history=broad_shadow_history,
            reference_shadow_history=reference_shadow_history,
        )
        external_raw = external_values[idx] if external_values is not None else None
        external_ready = external_raw is not None and pd.notna(external_raw)
        external_positive = bool(external_raw) if external_ready else None
        final_weight = relative_guarded_weight
        external_guard_active = False
        if external_ready and external_positive is False:
            final_weight = min(final_weight, external_spec.weak_max_broad_weight)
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
            spec=spec.base_spec,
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
            weights=portfolio_weights, position=idx, returns=timeline.returns)
        if gross_return is None:
            continue

        start_nav = nav
        if external_spec is not None:
            nav = apply_return_with_cost(
                start_nav=start_nav,
                price_return=gross_return,
                side_count=day_turnover,
                cost_bps_per_side=cost_bps_per_side,
            )
        if external_spec is not None and day_turnover > 0.0:
            latest_rebalance_event = {
                "trade_date": current_date,
                "broad_target": broad_target,
                "reference_target": reference_target,
                "raw_broad_weight": raw_weight,
                "relative_guarded_broad_weight": relative_guarded_weight,
                "external_guarded_broad_weight": final_weight,
                "used_broad_weight": portfolio_budget_broad_weight,
                "external_signal_ready": external_ready,
                "external_signal_positive": external_positive,
                "external_guard_active": external_guard_active,
                "turnover_notional": day_turnover,
                "rebalance_reason": rebalance_reason,
                "weights": portfolio_weights,
                **weight_meta,
                **guard_meta,
            }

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
        if external_spec is None:
            trace_rows.append({
                "trade_date": current_date,
                "broad_return": round(float(broad_ret), 10),
                "used_broad_weight": round(float(used_broad_weight), 6),
                "shadow_broad_nav": round(float(broad_shadow_nav), 10),
                "shadow_reference_nav": round(float(reference_shadow_nav), 10),
            })
        else:
            latest_trace = {
                "trade_date": current_date,
                "next_date": next_date,
                "broad_target": broad_target,
                "reference_target": reference_target,
                "broad_return": broad_ret,
                "reference_return": reference_ret,
                "raw_broad_weight": raw_weight,
                "relative_guarded_broad_weight": relative_guarded_weight,
                "external_guarded_broad_weight": final_weight,
                "used_broad_weight": used_broad_weight,
                "external_signal_ready": external_ready,
                "external_signal_positive": external_positive,
                "external_guard_active": external_guard_active,
                "rebalance": rebalance,
                "rebalance_reason": rebalance_reason,
                "target_turnover": target_turnover,
                "actual_turnover": day_turnover,
                "portfolio_return": nav / start_nav - 1.0,
                "shadow_broad_nav": broad_shadow_nav,
                "shadow_reference_nav": reference_shadow_nav,
                **weight_meta,
                **guard_meta,
            }
        previous_broad_target = broad_target
        previous_reference_target = reference_target

    _format_guard_receipt(latest_trace)
    _format_guard_receipt(latest_rebalance_event)
    return {"trace_rows": trace_rows, "latest_trace": latest_trace,
            "latest_rebalance_event": latest_rebalance_event}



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

def build_trade_feature_frame(
    *,
    external_features: pd.DataFrame,
    reference_result: dict[str, Any],
    trade_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    trace = pd.DataFrame(reference_result["trace_rows"])
    trace = trace.sort_values("trade_date").reset_index(drop=True)
    external_by_date = external_features.set_index("trade_date")
    positions = trade_dates.searchsorted(external_by_date.index, side="right")
    # Several observations can land on the same next trade date. Preserve the
    # last nonmissing observation separately for each feature before carrying.
    mapped = (external_by_date[EXTERNAL_FEATURES].astype(float).groupby(positions).last()
              .reindex(range(len(trade_dates))).ffill().set_axis(trade_dates))
    frame = mapped.reindex(trace["trade_date"]).reset_index(drop=True)
    frame.insert(0, "trade_date", trace["trade_date"])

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

@dataclass(frozen=True)
class FittedRidge:
    medians: pd.Series
    means: pd.Series
    stds: pd.Series
    weights: np.ndarray

    def predict(self, test_x: pd.DataFrame) -> np.ndarray:
        test_x = test_x.replace([np.inf, -np.inf], np.nan).fillna(self.medians)
        test_z = (test_x - self.means) / self.stds
        matrix = np.column_stack([np.ones(len(test_z)), test_z.to_numpy(dtype=float)])
        return matrix @ self.weights


def fit_ridge(train: pd.DataFrame, spec: WalkForwardModelSpec) -> FittedRidge:
    train_x = train.loc[:, spec.feature_columns].astype(float)
    medians = train_x.median(axis=0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    train_x = train_x.replace([np.inf, -np.inf], np.nan).fillna(medians)
    means = train_x.mean(axis=0)
    stds = train_x.std(axis=0).replace(0.0, 1.0).fillna(1.0)
    train_z = (train_x - means) / stds
    x = np.column_stack([np.ones(len(train_z)), train_z.to_numpy(dtype=float)])
    y = train[spec.target_column].astype(float).to_numpy()
    penalty = np.eye(x.shape[1]) * spec.ridge_lambda
    penalty[0, 0] = 0.0
    weights = np.linalg.pinv(x.T @ x + penalty) @ x.T @ y
    return FittedRidge(medians, means, stds, weights)


