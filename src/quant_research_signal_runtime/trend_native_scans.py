"""Cold scans for a compatible pinned deployed trend family mix."""
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
import socket
from unittest.mock import patch

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import require
from quant_research_signals.trend_deployed import macd_cross_signal


_ENGINE = 'a3bdca0f09a0a34d65b38f3f2c77729b695de2b02fa765b15955d9ba13bd4cf4'
_COMPONENTS = ('macd_cross', 'supertrend', 'aroon_hybrid')
_SCAN_SUPPORT = {
    'backtesting/backtesting.py': '85392a80eb88327029e1a3933ad906f6b527fe29d849da34c5cececc7545d1a2',
    'backtesting/_stats.py': '9c8a6df5a78ad852be5a13801adb973b217ffc327738c275f4fc1fcfe5445e3c',
    'strategies/indicators.py': 'df5b7c1a17f991b5ac5402f7393863f4b4cc4e154cfb2b5c9f97467203fff291',
    'strategies/supertrend.py': 'cc20427c86eddd470dfc4a73cd685a417758ea71bd3f8f3c1d3d77a3d6510fc3',
}


def _offline_connection(*args, **kwargs):
    raise RuntimeError('Pinned trend scan attempted an online connection')


@contextmanager
def offline_scan():
    with (patch.object(socket.socket, 'connect', _offline_connection),
          patch.object(socket.socket, 'connect_ex', _offline_connection),
          patch.object(socket, 'create_connection', _offline_connection)):
        yield


def scan_code_identity():
    from quant_research_signals import trend_deployed
    return {name: file_hash(Path(source)) for name, source in
            (('direct_scan', __file__), ('macd_signal', trend_deployed.__file__))}


class NativeTrendScanner:
    def __init__(self, frames, scanners, terminal_macd, broker, indicators, supertrend):
        self.frames = frames
        self.scanners = scanners
        self.terminal_macd = terminal_macd
        self.broker = broker
        self.indicators = indicators
        self.supertrend = supertrend

    def scan(self, day):
        end = pd.Timestamp(day)
        start = end - timedelta(days=500)
        frames = {}
        for symbol, frame in self.frames.items():
            lo = frame.index.searchsorted(start)
            hi = frame.index.searchsorted(end, side='right')
            if lo < hi:
                frames[symbol] = frame.iloc[lo:hi]
        with (patch.object(self.broker, 'compute_stats', _terminal_strategy),
              patch.object(self.supertrend, 'SUPERTREND', self._supertrend)):
            return {key: scan(frames, day) for key, scan in self.scanners}

    def _supertrend(self, high, low, close, period, multiplier):
        if (period <= 0 or multiplier <= 0 or not all(isinstance(item, np.ndarray) for item in (high, low, close))
                or not len(high) == len(low) == len(close)):
            return self.indicators.SUPERTREND(high, low, close, period, multiplier)
        return _supertrend_bands(high, low, close, period, multiplier, self.indicators.ATR)


def _terminal_strategy(*, trades, equity, ohlc_data, risk_free_rate, strategy_instance):
    # The pinned scan adapter reads only this key after the actual broker loop.
    return {'_strategy': strategy_instance}


def _supertrend_bands(high, low, close, period, multiplier, atr):
    """Preserve the native ATR, arithmetic and recursive state using array indexing."""
    high, low, close = pd.Series(high), pd.Series(low), pd.Series(close)
    volatility = atr(high, low, close, period).to_numpy()
    middle = (high + low) / 2.0
    upper = (middle + multiplier * volatility).to_numpy()
    lower = (middle - multiplier * volatility).to_numpy()
    close, middle = close.to_numpy(), middle.to_numpy()
    line, direction, final_upper, final_lower = [np.full(len(close), np.nan) for _ in range(4)]
    valid = np.flatnonzero(~np.isnan(volatility))
    if len(valid):
        first = valid[0]
        final_upper[first], final_lower[first] = upper[first], lower[first]
        direction[first] = 1.0 if close[first] >= middle[first] else -1.0
        line[first] = final_lower[first] if direction[first] > 0 else final_upper[first]
        for i in valid[1:]:
            prev_upper, prev_lower, prev_close = final_upper[i - 1], final_lower[i - 1], close[i - 1]
            final_upper[i] = upper[i] if np.isnan(prev_upper) or upper[i] < prev_upper or prev_close > prev_upper else prev_upper
            final_lower[i] = lower[i] if np.isnan(prev_lower) or lower[i] > prev_lower or prev_close < prev_lower else prev_lower
            previous = direction[i - 1]
            if np.isnan(previous):
                previous = 1.0 if prev_close >= middle[i - 1] else -1.0
            if previous > 0:
                direction[i] = -1.0 if close[i] < final_lower[i] else 1.0
            else:
                direction[i] = 1.0 if close[i] > final_upper[i] else -1.0
            line[i] = final_lower[i] if direction[i] > 0 else final_upper[i]
    return tuple(pd.Series(item) for item in (line, direction, final_upper, final_lower))


def _macd_fast(component, adapter):
    """Match the native generator options before computing only the final event."""
    params = component['params']
    runtime = component['runtime_config']
    filters = runtime.get('filters', {})
    anti = runtime.get('anti_whipsaw', {})
    if (set(params) != {'fast_period', 'slow_period', 'signal_period'}
            or not {'enable_volume_filter', 'enable_slope_filter', 'enable_confirm_filter'} <= filters.keys()
            or not {'enable_zero_axis', 'enable_hysteresis', 'confirm_bars_sell'} <= anti.keys()
            or filters.get('enable_adx_filter')
            or any(getattr(adapter, key, None) != value for key, value in
                   (params | filters | {key: anti[key] for key in
                                        ('enable_zero_axis', 'enable_hysteresis', 'confirm_bars_sell')}).items())
            or filters['enable_confirm_filter'] or anti['enable_zero_axis'] or anti['enable_hysteresis']
            or anti['confirm_bars_sell'] != 0
            or (filters['enable_volume_filter'] and not {'volume_period', 'volume_ratio'} <= filters.keys())
            or (filters['enable_slope_filter'] and 'slope_lookback' not in filters)):
        return None

    def scan(frames, day):
        return {symbol: macd_cross_signal(frame, day, component) for symbol, frame in frames.items()}

    return scan


def prepare_native_scanner(runtime, configuration, signature):
    """Use the already verified offline engine, or retain its original daily path."""
    if runtime['engine_sha256'] != _ENGINE or any(runtime['support_identity'].get(name) != digest
                                                  for name, digest in _SCAN_SUPPORT.items()):
        return None
    from backtesting import backtesting, _stats
    from etf_trend_following_v2.src import config_loader, data_loader
    from etf_trend_following_v2.src.signal_pipeline import core_ops, entry
    from etf_trend_following_v2.src.signal_pipeline.production import adapters, manifest
    from strategies import indicators, supertrend

    for module in (config_loader, data_loader, core_ops, entry, adapters, manifest):
        require(Path(module.__file__).is_relative_to(runtime['engine']), 'trend scan loaded another engine',
                module=module.__name__)
    for module, name in zip((backtesting, _stats, indicators, supertrend), _SCAN_SUPPORT):
        require(Path(module.__file__).resolve() == (Path(runtime['support']) / name).resolve(),
                'trend scan loaded another support module', module=module.__name__)
    config = config_loader.load_config(str(configuration))
    if config.modes.lookback_days != 500 or config.modes.run_mode != 'signal' or config.production.manifest_path:
        return None
    deployed = manifest.load_production_manifest(config, config_path=str(configuration))
    if deployed is None or deployed.mode != 'family_mix':
        return None
    components = deployed.family_mix_config.get('components', [])
    if tuple(item.get('strategy') for item in components) != _COMPONENTS or deployed.family_mix_config.get('allocation_policy'):
        return None
    data_dir = Path(config.env.root_dir) / config.env.data_dir
    require(data_dir.resolve() == (Path(runtime['root']) / 'new-market').resolve(),
            'trend scan requested a market other than the frozen source')
    symbols = entry._load_universe_symbols(config)
    require(symbols and len(set(symbols)) == len(symbols), 'trend scan pool must contain unique symbols')
    frames = {}
    for symbol in symbols:
        path = data_dir / 'etf' / (symbol + '.csv')
        require(path.name in runtime['new_market_identity'] and path.is_file(),
                'trend scan requested a symbol outside the frozen market', symbol=symbol)
        raw = pd.read_csv(path)
        columns = ['open', 'high', 'low', 'close', 'adj_open', 'adj_high', 'adj_low', 'adj_close', 'volume']
        if not set(columns) <= set(raw):
            return None
        if not np.isfinite(raw[columns].to_numpy()).all() or not raw[columns[:-1]].gt(0).all().all():
            return None
        frame = data_loader.load_single_etf(symbol, str(data_dir), use_adj=True)
        if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
            return None
        frames[symbol] = frame
    scanners = []
    terminal_macd = False
    for component in components:
        component_id = component['component_id']
        generator = adapters.build_daily_strategy_adapter(
            manifest.ProductionStrategyManifest(
                manifest_id=f'{deployed.manifest_id}:{component_id}', mode='single_strategy',
                label=component['label'] or component_id, strategy=component['strategy'],
                params=dict(component['params']), runtime_config=dict(component['runtime_config']),
                metadata={'component_id': component_id}),
            config=config)
        scan = _macd_fast(component, generator) if component['strategy'] == 'macd_cross' else None
        if scan is None:
            core = core_ops.CoreOpsMixin()
            core.strategy_generator = generator

            def scan(frames, day, core=core):
                core.data_dict = frames
                return core.scan_signals(day)
        else:
            terminal_macd = True

        scanners.append((signature(generator), scan))
    require(len({key for key, _ in scanners}) == len(scanners), 'duplicate deployed trend scan signatures')
    return NativeTrendScanner(frames, scanners, terminal_macd, backtesting, indicators, supertrend)
