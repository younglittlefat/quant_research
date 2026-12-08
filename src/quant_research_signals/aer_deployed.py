"""Actual daily AER true-top1 decision, with all market inputs supplied by caller.

The contract follows the deployed live call, including annual ridge refits on each
physically truncated prefix and two synthetic execution dates. No source is read here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable

import numpy as np
import pandas as pd

from . import aer_deployed_components as c

CONTRACT_ID = "score_gt_neg0p0025_cap25"
MODEL_NAME = "wf_external_plus_endogenous_excess20_cap25"
THRESHOLD = -0.0025
REQUIRED_CODES = tuple(sorted(set(c.UNIVERSE_CODES) | {c.SIGNAL_INDEX, c.SENSITIVITY_RISK_OFF_ETF} | set(c.PROXY_CODES.values())))


def _dates(values: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(values):
        return values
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
    dates = _dates(frame["trade_date"])
    visible = dates <= date
    result = frame.loc[visible].copy()
    result.attrs.update(frame.attrs)
    if c889_prelisting and name == "588000.SH" and date < pd.Timestamp("2020-11-16"):
        if not result.empty:
            raise RuntimeError("588000 prelisting rows conflict with C889 official boundary")
    elif result.empty:
        raise ValueError(f"{name} has no rows through {date:%Y-%m-%d}")
    if not pd.api.types.is_datetime64_any_dtype(frame["trade_date"]):
        result["trade_date"] = _dates(result["trade_date"])
    return result


def _synthetic(frame: pd.DataFrame, basis: pd.Timestamp, execution: pd.Timestamp) -> pd.DataFrame:
    already_ordered = frame.trade_date.is_monotonic_increasing and frame.trade_date.is_unique
    ordered = frame if already_ordered else frame.sort_values("trade_date")
    dates = ordered.trade_date
    pos = dates.searchsorted(basis, side="right")
    if not pos:
        raise ValueError("no synthetic price basis")
    cols = ["trade_date", "signal_close", "exec_open"]
    synthetic = ordered.iloc[[pos - 1, pos - 1]][cols].copy()
    synthetic["trade_date"] = [execution, execution + pd.Timedelta(days=1)]
    if dates.is_unique and dates.iloc[-1] <= execution:
        before_execution = dates.searchsorted(execution, side="left")
        return pd.concat([ordered.iloc[:before_execution][cols], synthetic], ignore_index=True)
    return (pd.concat([ordered[cols], synthetic], ignore_index=True)
            .drop_duplicates("trade_date", keep="last").sort_values("trade_date").reset_index(drop=True))


def _synthetic_opens(frame: pd.DataFrame, basis: pd.Timestamp,
                     execution_dates: pd.DatetimeIndex) -> pd.Series:
    """Attach synthetic opens to an already normalized, physically cropped frame."""
    dates = pd.DatetimeIndex(frame.trade_date)
    last_basis = dates.searchsorted(basis, side="right") - 1
    if last_basis < 0:
        raise ValueError("no synthetic price basis")
    prior = dates.searchsorted(execution_dates[0], side="left")
    values = frame.exec_open.to_numpy()
    return pd.Series(np.concatenate([values[:prior], values[[last_basis, last_basis]]]),
                     index=dates[:prior].append(execution_dates))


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


@dataclass
class _SignalTargets:
    external: pd.DataFrame
    reference: pd.Series
    broad: pd.Series


@dataclass(frozen=True, eq=False)
class _PreparedSignals:
    through_date: pd.Timestamp
    source_frames: tuple[pd.DataFrame, ...]
    features: pd.DataFrame
    feature_dates: pd.DatetimeIndex
    targets: _SignalTargets
    external_dates: pd.DatetimeIndex

    def feature_prefix(self, through: pd.Timestamp) -> pd.DataFrame:
        return self.features.iloc[:self.feature_dates.searchsorted(through, side="right")]

    def target_prefix(self, through: pd.Timestamp) -> _SignalTargets:
        return _SignalTargets(
            self.targets.external.iloc[:self.external_dates.searchsorted(through, side="right")],
            self.targets.reference.loc[:through],
            self.targets.broad.loc[:through],
        )


@dataclass
class _StreamCalculations:
    """Run-local causal signals and fits keyed by exact ordered training inputs."""

    models: dict[int, tuple[bytes, c.FittedRidge]] = field(default_factory=dict)
    # The ordered window is the full input, including actual shadow turnover costs.
    volatility: Callable[[tuple[float, ...]], float] = field(
        default_factory=lambda: lru_cache(maxsize=8192)(c.annualized_sample_volatility))
    prepared_signals: _PreparedSignals | None = None


def _build_signal_targets(prices, shibor, hsgt, yields, lpr, signal_features) -> _SignalTargets:
    baseline = c.build_signal_targets(signal_features)
    macro = c.align_macro_features(baseline.index, shibor, hsgt, yields)
    external = c.align_external_features(signal_dates=baseline.index,
                                         macro_features=macro, lpr=lpr, daily=prices)
    reference = c.build_macro_gated_targets(baseline, macro)
    selector = c.build_broad_selector_spec()
    universe = {code: prices[code] for code in c.UNIVERSE_CODES}
    score_panel, tail_panel = c.build_selector_panels(universe, baseline.index, selector)
    broad = c.build_tail_signal_targets(baseline_signal_targets=baseline, macro_features=macro,
                                        score_panel=score_panel, tail_panel=tail_panel, spec=selector)
    return _SignalTargets(external, reference, broad)


def _source_prefixes(requested, daily, macros, *, c889_prelisting):
    missing = set(REQUIRED_CODES) - set(daily)
    if missing:
        raise ValueError(f"AER required daily frames missing: {sorted(missing)}")
    prices = {code: _prefix(daily[code], requested, code, c889_prelisting=c889_prelisting)
              for code in REQUIRED_CODES}
    macro_names = ("market_shibor", "market_moneyflow_hsgt", "market_yield_curve_cb", "market_lpr")
    macro_prefixes = tuple(_prefix(frame, requested, name)
                           for frame, name in zip(macros, macro_names, strict=True))
    return prices, macro_prefixes


def _prepare_c889_stream_calculations(
    *, through_date: str, daily: dict[str, pd.DataFrame], shibor: pd.DataFrame,
    hsgt: pd.DataFrame, yields: pd.DataFrame, lpr: pd.DataFrame,
) -> _StreamCalculations:
    """Prepare causal feature prefixes for one verified, immutable C889 source load.

    The runtime verifies the policy and calendar before calling this helper.
    Recovery can rebuild the preparation with the same inputs and batch end.
    """
    through = pd.Timestamp(through_date)
    macros = (shibor, hsgt, yields, lpr)
    prices, macro_prefixes = _source_prefixes(through, daily, macros, c889_prelisting=True)
    features = c.build_features(prices[c.SIGNAL_INDEX])
    # These targets depend only on trailing observations and forward-carried state.
    # The synthetic opens, guard timeline and fitted model remain decision-local.
    targets = _build_signal_targets(prices, *macro_prefixes, features)
    prepared = _PreparedSignals(
        through, (*(daily[code] for code in REQUIRED_CODES), *macros),
        features, pd.DatetimeIndex(features.trade_date), targets, pd.DatetimeIndex(targets.external.trade_date),
    )
    return _StreamCalculations(prepared_signals=prepared)


def _predict(frame: pd.DataFrame, spec: c.WalkForwardModelSpec, models=None):
    rows = []
    train_cols = [*spec.feature_columns, spec.target_column]
    for year in sorted(frame["year"].dropna().unique()):
        test = frame.loc[frame.year == year, ["trade_date", *spec.feature_columns]].copy()
        train = frame.loc[frame.year < year, train_cols].dropna()
        if len(train) < spec.min_train_rows or test.empty:
            continue
        # A new prefix can mature a label or replace a synthetic execution row.
        # Reuse a fit only when the entire ordered training matrix is identical.
        train_bytes = train.to_numpy(dtype=float).tobytes() if models is not None else None
        cached = models.get(year) if models is not None else None
        if cached is not None and cached[0] == train_bytes:
            fitted = cached[1]
        else:
            fitted = c.fit_ridge(train, spec)
            if models is not None:
                models[year] = (train_bytes, fitted)
        scores = fitted.predict(test.loc[:, spec.feature_columns].astype(float))
        rows.append(pd.DataFrame({"trade_date": test["trade_date"], "model_score": scores}))
    if not rows:
        return pd.DataFrame(columns=["trade_date", "model_score"]), 0
    return pd.concat(rows, ignore_index=True).sort_values("trade_date"), len(rows)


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
                                yields: pd.DataFrame, lpr: pd.DataFrame,
                                calculations: _StreamCalculations | None = None) -> dict[str, Any]:
    """Limited historical Base calculation; runtime must verify the C889 policy."""
    return _compute_decision(as_of_date, daily=daily, shibor=shibor, hsgt=hsgt,
                             yields=yields, lpr=lpr, c889_prelisting=True, calculations=calculations)


def _compute_decision(as_of_date: str, *, daily: dict[str, pd.DataFrame],
                      shibor: pd.DataFrame, hsgt: pd.DataFrame,
                      yields: pd.DataFrame, lpr: pd.DataFrame,
                      c889_prelisting: bool, live_predict=None,
                      calculations: _StreamCalculations | None = None) -> dict[str, Any]:
    requested = pd.Timestamp(as_of_date)
    macros = (shibor, hsgt, yields, lpr)
    prices, macro_prefixes = _source_prefixes(requested, daily, macros, c889_prelisting=c889_prelisting)
    signal_prices = prices[c.SIGNAL_INDEX]
    prepared = calculations.prepared_signals if c889_prelisting and calculations is not None else None
    if prepared is None:
        signal_features = c.build_features(signal_prices)
    else:
        if requested > prepared.through_date:
            raise ValueError("AER decision cutoff exceeds C889 stream preparation")
        supplied_frames = (*(daily[code] for code in REQUIRED_CODES), *macros)
        if any(actual is not expected for actual, expected in zip(
                supplied_frames, prepared.source_frames, strict=True)):
            raise ValueError("AER C889 stream preparation belongs to different source frames")
        signal_features = prepared.feature_prefix(signal_prices.trade_date.max())

    latest_index = pd.Timestamp(signal_features.trade_date.max())
    price_frames = {code: frame for code, frame in prices.items() if code != c.SIGNAL_INDEX}
    latest_price = min(pd.Timestamp(frame.trade_date.max()) for frame in price_frames.values()
                       if not frame.empty)
    basis = min(latest_index, latest_price)
    execution = requested if requested > basis else basis + pd.Timedelta(days=1)
    execution_dates = pd.DatetimeIndex([execution, execution + pd.Timedelta(days=1)])
    use_synthetic_opens = calculations is not None and execution > latest_index
    if use_synthetic_opens:
        # Synthetic opens beyond the final signal date are needed only by the guard.
        price_maps = {code: _synthetic_opens(frame, latest_price, execution_dates)
                      for code, frame in price_frames.items() if not frame.empty}
    else:
        for code, frame in price_frames.items():
            if not frame.empty:
                prices[code] = _synthetic(frame, latest_price, execution)
        price_maps = {code: prices[code].set_index("trade_date")["exec_open"].sort_index()
                      for code in price_frames if not prices[code].empty}
    # Overlapping synthetic quotes can change selector inputs on the final signal date.
    targets = (prepared.target_prefix(latest_index) if prepared is not None and use_synthetic_opens else
               _build_signal_targets(prices, *macro_prefixes, signal_features))
    base_dates = pd.DatetimeIndex(signal_features.trade_date).intersection(
        pd.DatetimeIndex(prices[c.SENSITIVITY_RISK_OFF_ETF].trade_date))
    trade_dates = base_dates.union(execution_dates)
    reference_trade = c.map_signal_targets_to_trade_dates(targets.reference, trade_dates)
    broad_trade = c.map_signal_targets_to_trade_dates(targets.broad, trade_dates)
    timeline = c.prepare_guard_timeline(trade_dates, reference_trade, broad_trade, price_maps,
                                        require_selected_quotes=c889_prelisting)
    guard = _guard_spec()
    volatility = calculations.volatility if calculations is not None else c.annualized_sample_volatility
    reference_result = c.simulate_guarded_budget(
        spec=guard, timeline=timeline, cost_bps_per_side=5.0, volatility=volatility)
    feature_frame = c.build_trade_feature_frame(
        external_features=targets.external, reference_result=reference_result, trade_dates=trade_dates)
    model = _model_spec()
    if live_predict is not None:
        predictions, window_count = live_predict(feature_frame, model, trade_dates, requested, execution)
    else:
        predictions, window_count = _predict(feature_frame, model, calculations.models if calculations else None)
    if predictions.empty:
        raise RuntimeError("adaptive ETF true top1 model produced no live predictions")
    signal = predictions.set_index("trade_date")["model_score"] > THRESHOLD
    external_trade = c.map_external_signal_to_trade_dates(signal.astype("boolean"), trade_dates)
    candidate = c.simulate_guarded_budget(
        spec=guard, timeline=timeline, external_trade_signal=external_trade,
        cost_bps_per_side=5.0, volatility=volatility, external_spec=c.ExternalSignalGuardSpec(
            CONTRACT_ID, "model_score_threshold", model.weak_max_broad_weight))
    decision_date = execution.strftime("%Y-%m-%d")
    # The date after execution ends the last possible interval in this prefix.
    trace = candidate["latest_trace"]
    if trace is None:
        raise IndexError("list index out of range")
    event = candidate["latest_rebalance_event"]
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
            "model_window_count": window_count,
            "target_weights_source": "latest_rebalance_event_or_trace",
            "latest_trace": trace,
            "latest_rebalance_event": event,
        },
    }
