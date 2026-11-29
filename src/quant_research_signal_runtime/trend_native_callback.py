"""Run the frozen trend daily policy against a live replay account snapshot."""

from contextlib import contextmanager, nullcontext
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from quant_research.adapters.storage import json_value, write_json
from quant_research.continuity.contracts import require


# This carrier's entry and pure market helpers were checked against their frozen
# implementations. Other engine versions still run the original file boundary.
_MEMORY_ENGINE = 'a3bdca0f09a0a34d65b38f3f2c77729b695de2b02fa765b15955d9ba13bd4cf4'


def _positive_float_prices(series):
    closes = series.to_numpy(copy=False)
    if closes.dtype == np.float64 and np.isfinite(closes).all() and (closes > 0).all():
        return closes
    return None


def _market_score(original):
    def score(df, as_of_date=None, periods=(20, 60, 120), weights=(.4, .3, .3), min_periods_required=None):
        if (df.empty or 'close' not in df or not df.index.is_monotonic_increasing
                or not isinstance(df.index, pd.DatetimeIndex) or df.index.tz is not None
                or (as_of_date is not None and not isinstance(as_of_date, pd.Timestamp))
                or len(periods) != len(weights) or len(periods) == 0
                or any(not isinstance(period, int) or period < 1 for period in periods)
                or not np.isclose(sum(weights), 1.0, atol=1e-6)):
            return original(df, as_of_date, periods, weights, min_periods_required)
        end = len(df) if as_of_date is None else df.index.searchsorted(as_of_date, side='right')
        required = min(periods) if min_periods_required is None else min_periods_required
        if end < required:
            return np.nan
        close = _positive_float_prices(df['close'].iloc[max(0, end - max(periods) - 1):end])
        if close is None:
            return original(df, as_of_date, periods, weights, min_periods_required)
        result = 0.0
        valid = 0
        for period, weight in zip(periods, weights, strict=True):
            if len(close) < period + 1 or period < 3:
                continue
            window = close[-period:]
            log_returns = np.log(window[1:] / window[:-1])
            if np.isnan(log_returns).any():
                return original(df, as_of_date, periods, weights, min_periods_required)
            # Keep pandas' sample standard deviation and the frozen operation
            # order. The leading missing return from shift(1) is already absent.
            vol = pd.Series(log_returns, copy=False).std() * np.sqrt(252)
            if vol < 1e-8:
                continue
            period_return = close[-1] / close[-(period + 1)] - 1.0
            result += weight * (period_return / vol)
            valid += 1
        return result if valid else np.nan

    return score


def _cluster_returns(original):
    def returns(data_dict, lookback_days=120, price_col='close'):
        if not isinstance(lookback_days, int) or lookback_days < 1:
            return original(data_dict, lookback_days, price_col)
        values = {}
        for symbol, frame in data_dict.items():
            if frame.empty or price_col not in frame or len(frame) < 2:
                continue
            recent = frame[price_col].iloc[-(lookback_days + 1):]
            prices = _positive_float_prices(recent)
            if prices is None:
                return original(data_dict, lookback_days, price_col)
            if len(recent) - 1 >= lookback_days * 0.5:
                values[symbol] = pd.Series(prices[1:] / prices[:-1] - 1, index=recent.index[1:], copy=False)
        if not values:
            raise ValueError('No valid returns data available for clustering')
        aligned = pd.DataFrame(values).ffill(limit=5).dropna()
        if aligned.empty:
            raise ValueError('No overlapping date ranges found across ETFs')
        return aligned

    return returns


@contextmanager
def _memory_decisions(run, configuration, boundary, runtime, encode, sort_keys):
    from etf_trend_following_v2.src import clustering, scoring
    from etf_trend_following_v2.src.signal_pipeline import entry

    require(run is entry.run_daily_signal and all(Path(module.__file__).is_relative_to(runtime['engine'])
            for module in (entry, scoring, clustering)), 'loaded trend callback differs from the pinned engine')
    config = entry.load_config(configuration)
    policy = entry._load_execution_policy_config(configuration, config)
    symbols = entry._load_universe_symbols(config)
    active = None

    def load_snapshot(*, portfolio_snapshot, as_of_date):
        nonlocal active
        require(active is not None and active[0] == as_of_date and portfolio_snapshot is None,
                'native callback requested a different portfolio snapshot')
        _, snapshot = active
        active = None
        return entry.PortfolioSnapshot(
            as_of_date=snapshot['as_of_date'], holdings=snapshot['holdings'], cash=snapshot['cash'],
            total_value=snapshot['total_value'], cluster_assignments=snapshot.get('cluster_assignments', {}),
            metadata=snapshot.get('metadata', {}))

    def decide(day, portfolio):
        nonlocal active
        # The archive's JSON representation determines holdings order and scalar
        # types. Materialize the same fresh object without a filesystem handoff.
        active = day, json.loads(json.dumps(encode(portfolio), sort_keys=sort_keys, allow_nan=False))
        try:
            result = run(config_path=str(configuration), as_of_date=day, dry_run=True, strategy_id=boundary.STRATEGY)
            require(active is None, 'native callback did not consume the account snapshot')
            return boundary.normalize(result['result'])
        finally:
            active = None

    with (patch.object(entry, 'load_config', lambda path: deepcopy(config)),
          patch.object(entry, '_load_execution_policy_config', lambda path, config: deepcopy(policy)),
          patch.object(entry, '_load_universe_symbols', lambda config: list(symbols)),
          patch.object(entry, '_load_portfolio_snapshot', load_snapshot),
          patch.object(scoring, 'calculate_momentum_score', _market_score(scoring.calculate_momentum_score)),
          patch.object(clustering, 'calculate_returns', _cluster_returns(clustering.calculate_returns))):
        yield decide


@contextmanager
def native_decisions(runtime, boundary, scratch, vintage, *, market=None, sort_snapshot_keys=True):
    """Bind the native decision callback to one replay and its verified market."""
    run = boundary.load_engine(runtime)
    configuration = boundary.config_for(runtime, scratch, vintage)
    snapshot = scratch / 'portfolio.json'
    writer, encode = ((write_json, json_value) if sort_snapshot_keys else (boundary.write, boundary.normalize))

    def decide_from_file(day, portfolio):
        writer(snapshot, portfolio)
        return boundary.normalize(run(config_path=str(configuration), as_of_date=day,
                                      portfolio_snapshot=str(snapshot), dry_run=True,
                                      strategy_id=boundary.STRATEGY))['result']

    with boundary.cached_scans(runtime, vintage), (market if market is not None else nullcontext()):
        if vintage == 'new' and runtime.get('engine_sha256') == _MEMORY_ENGINE:
            with _memory_decisions(run, configuration, boundary, runtime, encode, sort_snapshot_keys) as decide:
                yield decide
        else:
            yield decide_from_file
