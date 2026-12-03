"""Admitted trend quote and account-state bridge for native daily decisions."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from datetime import timedelta
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from io import StringIO
from hashlib import sha256
from threading import local
from typing import Callable, Mapping

import pandas as pd

from quant_research_signals.trend_deployed import family_mix_target, family_mix_market_statistics
from quant_research_signals.trend_components import scan_component as native_scan_component
from quant_research_signals.trend_orders import trade_orders, execution_policy, actionable_target


MARKET_STATISTICS_SCHEMA = 'trend_market_statistics_v1'


@lru_cache(maxsize=1)
def _market_statistics_source_identity():
    from quant_research.adapters.storage import file_hash
    return file_hash(Path(__file__))


def _market_statistics_key(quotes, day, symbols, fingerprints, config):
    from quant_research.core.experiment import canonical_hash
    return canonical_hash({'schema': MARKET_STATISTICS_SCHEMA,
                           'implementation': {'market': quotes.scan_identity,
                                              'bridge': _market_statistics_source_identity()},
                           'day': day, 'ordered_symbols': list(symbols),
                           'frames': fingerprints, 'scoring': config['scoring'],
                           'clustering': config.get('clustering') or {}})


@dataclass(frozen=True)
class PreparedTrendMarket:
    symbols: tuple[str, ...]
    frames: dict[str, pd.DataFrame]
    scan_identity: str | None = None


def prepare_market(quotes: pd.DataFrame, symbols: list[str]) -> PreparedTrendMarket:
    """Project the full admitted history to the frozen per-symbol CSV view once."""
    if len(symbols)!=len(set(symbols)) or not symbols:
        raise ValueError("trend pool must be nonempty with unique symbols")
    required={"ts_code","trade_date","open","high","low","close","adj_factor"}
    if not required<=set(quotes):
        raise ValueError(f"trend quotes lack required fields: {sorted(required-set(quotes))}")
    if quotes.duplicated(["ts_code","trade_date"]).any():
        raise ValueError("duplicate trend quote date and symbol")
    # The Source85 period extension preserves valuation-only rows for the
    # account, while its signal CSV uses observed bars only.  Its projection
    # is recorded in prepare_trend_period_runtime.py and differs from the
    # earlier trend_native_runtime.stage source-admitted projection.
    source85="observed_close" in quotes.columns
    observed={"observed_open","observed_high","observed_low","observed_close",
              "observed_pre_close","observed_vol","observed_amount","observed_adj_factor"}
    if source85 and not observed<=set(quotes):
        raise ValueError(f"Source85 observed bar columns are missing: {sorted(observed-set(quotes))}")
    if not source85 and not {"volume","amount","adj_open","adj_high","adj_low","adj_close"}<=set(quotes):
        raise ValueError("frozen production quote columns are missing")
    table = quotes.copy()
    if source85:
        table=table[table.observed_close.notna()].copy()
        for column in ("open","high","low","close","pre_close","vol","amount","adj_factor"):
            table[column]=table["observed_"+column]
        table["volume"]=table["vol"]*100
        table["amount"]=table["observed_amount"]*1000
        for column in ("open","high","low","close"):
            table["adj_"+column]=table[column]*table["adj_factor"]
    dates = table['trade_date']
    compact = dates.astype(str).str.fullmatch(r'\d{8}').all()
    table["trade_date"] = pd.to_datetime(dates.astype(str), format='%Y%m%d', errors='raise') if compact else pd.to_datetime(dates, errors='raise')
    result = {}
    for symbol in symbols:
        rows = table[table.ts_code == symbol].sort_values("trade_date")
        if rows.empty:
            continue
        if source85:
            # The period stage writes one full-history CSV per asset, then the
            # legacy loader parses it with pandas' default float parser.  A
            # direct product can differ by one ULP in a score or order.
            rows = pd.read_csv(StringIO(rows.to_csv(index=False,date_format="%Y%m%d")))
            rows["trade_date"] = pd.to_datetime(rows["trade_date"],format="%Y%m%d")
        rows = rows.set_index("trade_date")
        rows.index.name = "date"
        if all(key in rows for key in ("adj_open", "adj_high", "adj_low", "adj_close")):
            frame = rows[["adj_open","adj_high","adj_low","adj_close","volume", "amount"]].rename(
                columns={"adj_open":"open","adj_high":"high","adj_low":"low","adj_close":"close"}).copy()
        else:
            frame = rows[["open","high","low","close","volume","amount"]].copy()
        for key in ("open","high","low","close"):
            frame[f"raw_{key}"] = rows[key]
        for key in ("adj_close","adj_factor"):
            if key in rows:
                frame[key] = rows[key]
        frame = frame.sort_index()
        frame = frame[(frame[["open","high","low","close"]] > 0).all(axis=1)]
        reversed_hl = frame.high < frame.low
        if reversed_hl.any():
            highs = frame.loc[reversed_hl,"high"].values.copy()
            lows = frame.loc[reversed_hl,"low"].values.copy()
            frame.loc[reversed_hl,"high"] = lows
            frame.loc[reversed_hl,"low"] = highs
        if not frame.empty:
            result[symbol] = frame
    from quant_research.adapters.storage import file_hash
    from quant_research.core.experiment import canonical_hash
    from quant_research_signals import trend_components, trend_deployed
    identity = canonical_hash({name: file_hash(Path(module.__file__)) for name, module in
        (('components', trend_components), ('dependencies', trend_deployed))})
    return PreparedTrendMarket(tuple(symbols),result,identity)


def market_frames(quotes: pd.DataFrame | PreparedTrendMarket, symbols: list[str], day: str) -> dict[str, pd.DataFrame]:
    """Select the exact 500 calendar day signal window from the prepared pool."""
    prepared = quotes if isinstance(quotes, PreparedTrendMarket) else prepare_market(quotes, symbols)
    if tuple(symbols) != prepared.symbols:
        raise ValueError("trend market pool differs from prepared pool")
    start = pd.Timestamp(day) - timedelta(days=500)
    end = pd.Timestamp(day)
    windows = {symbol: frame.loc[start:end] for symbol, frame in prepared.frames.items()}
    return {symbol: window for symbol, window in windows.items() if not window.empty}


_active_market_cache = ContextVar('trend_family_mix_market_cache', default=None)
_worker_caches = local()


def family_mix_market_scope(phase):
    """Retain bounded market facts across jobs on one worker, independently per phase."""
    return contextmanager(_worker_market_phase)(phase)


def _worker_market_phase(phase):
    from quant_research.adapters.storage import ContentCache
    if phase not in ('replay', 'verify'):
        raise ValueError('unknown trend market phase')
    cache = getattr(_worker_caches, phase, None)
    if cache is None:
        cache = ContentCache(64 << 20)
        setattr(_worker_caches, phase, cache)
    token = _active_market_cache.set(cache)
    try:
        yield
    finally:
        _active_market_cache.reset(token)


def _frozen_market_identity(market, config):
    from quant_research.core.experiment import canonical_hash
    # prepare_market owns sorted numeric frames. Bind actual values, dtypes,
    # timestamps, column order, pool order and policy before sharing any day.
    frames = {}
    for symbol, frame in market.frames.items():
        digest = sha256(frame.index.asi8.tobytes())
        for name in frame:
            digest.update(frame[name].to_numpy().tobytes())
        frames[symbol] = [digest.hexdigest(), list(frame.columns), list(map(str, frame.dtypes)),
                          str(frame.index.dtype), frame.index.name]
    return canonical_hash({'frames': frames, 'pool': list(market.symbols), 'config': config,
                           'scan': market.scan_identity, 'bridge': _market_statistics_source_identity()})


class FrozenFamilyMix:
    """One owned quote snapshot, one policy and one replay or verification phase."""

    def __init__(self, quotes, symbols, config):
        from quant_research.adapters.storage import ContentCache

        self._market = prepare_market(quotes, symbols)
        self._config = effective_config(deepcopy(config))
        self._components = self._config['production']['manifest']['family_mix_config']['components']
        # Window frames and account decisions stay private to the current account.
        shared = _active_market_cache.get()
        self._daily = shared if shared is not None else ContentCache(64 << 20)
        self._source = _frozen_market_identity(self._market, self._config) if shared is not None else None

    def decision(self, day, portfolio):
        frames = market_frames(self._market, self._market.symbols, day)
        cache_key = (self._source, day)
        cached = self._daily.get(cache_key)
        if cached is None:
            signals = {c['component_id']: {
                s: native_scan_component(c['strategy'], f, day, c) for s, f in frames.items()
            } for c in self._components}
            statistics = family_mix_market_statistics(frames, day, self._config)
            scores, clusters = statistics
            size = int(scores.memory_usage(index=True, deep=True).sum())
            # Reserve room for every symbol's lazily calculated sizing inputs.
            size += 1024 + 128 * (len(clusters) + sum(map(len, signals.values()))) + 768 * len(frames)
            sizing_inputs = {}
            self._daily.put(cache_key, (signals, statistics, sizing_inputs), size)
        else:
            signals, statistics, sizing_inputs = cached
        return complete_decision(day, portfolio, frames=frames, config=self._config,
                                 component_signals=signals, market_statistics=statistics,
                                 sizing_inputs=sizing_inputs)


def decision(day: str, portfolio: Mapping, *, quotes: pd.DataFrame | PreparedTrendMarket, symbols: list[str],
             config: Mapping, scan_component: Callable[[str, pd.DataFrame, str, Mapping], int] = native_scan_component):
    """Use the supplied account's current holdings, cash and NAV for this formation."""
    config = effective_config(config)
    frames = market_frames(quotes, symbols, day)
    from quant_research.adapters.storage import content_cache
    cache = content_cache('signal') if isinstance(quotes, PreparedTrendMarket) and quotes.scan_identity else None
    # Explicit scanner injection may change semantics. Only the native scanner
    # with its complete frozen source identity participates in shared reuse.
    if scan_component is not native_scan_component:
        cache = None
    market_cache = content_cache('market') if cache is not None else None
    fingerprints = {}
    if cache is not None:
        from quant_research.runner import frame_identity
        fingerprints = {symbol: (frame_identity(frame), tuple(map(str, frame.dtypes)),
                                  str(frame.index.dtype), tuple(frame.index.names))
                        for symbol, frame in frames.items()}

    def scan(symbol, frame, component):
        if cache is None:
            return int(scan_component(component['strategy'], frame, day, component))
        from quant_research.core.experiment import canonical_hash
        key = canonical_hash({'implementation': quotes.scan_identity, 'frame': fingerprints[symbol],
                              'day': day, 'component': component})
        value = cache.get(key)
        if value is None:
            value = int(scan_component(component['strategy'], frame, day, component))
            # Scalar signals are immutable. Account orders/holdings never enter
            # this cache; keys use content, not paths or Python object identity.
            cache.put(key, value, 256)
        return value
    components = config["production"]["manifest"]["family_mix_config"]["components"]
    scanned = {}
    for component in components:
        scanned[component["component_id"]] = {
            symbol: scan(symbol, frame, component)
            for symbol, frame in frames.items()
        }
    market_statistics = None
    if market_cache is not None:
        key = _market_statistics_key(quotes, day, symbols, fingerprints, config)
        cached = market_cache.get(key)
        if cached is None:
            # Retain one private copy; this decision owns the computed value.
            market_statistics = family_mix_market_statistics(frames, day, config)
            scores, clusters = market_statistics
            saved = (scores.copy(deep=True), dict(clusters))
            size = int(scores.memory_usage(index=True, deep=True).sum()) + len(clusters)*128 + 1024
            market_cache.put(key, saved, size)
        else:
            market_statistics = (cached[0].copy(deep=True), dict(cached[1]))
    return complete_decision(day, portfolio, frames=frames, component_signals=scanned,
                             config=config, market_statistics=market_statistics)


def effective_config(config: Mapping) -> dict:
    """Materialize only the legacy dataclass defaults used by this frozen path."""
    _validate_frozen_family_mix(config)
    result=dict(config)
    result["clustering"]={"correlation_window":60,"cut_threshold":0.5,"linkage_method":"average",
                          "max_positions_per_cluster":2,**dict(config.get("clustering") or {})}
    result["risk"]={"atr_window":14,"atr_multiplier":2.0,"time_stop_days":60,
                    "time_stop_threshold":-0.05,"enable_t1_restriction":True,
                    **dict(config.get("risk") or {})}
    return result


def _validate_frozen_family_mix(config: Mapping) -> None:
    """Reject changes to unimplemented strategy options before a financial run."""
    def same(actual,expected,label):
        if actual!=expected:raise ValueError(f"unsupported trend deployed {label}: {actual!r}")
    same((config.get("modes") or {}).get("lookback_days"),500,"calendar lookback")
    same((config.get("modes") or {}).get("run_mode"),"signal","run mode")
    same((config.get("execution") or {}).get("order_time_strategy","close"),"close","close order time")
    same((config.get("execution_policy") or {}).get("min_notional",500),500,"minimum ticket")
    manifest=(config.get("production") or {}).get("manifest") or {}
    same(manifest.get("mode"),"family_mix","mode")
    mix=manifest.get("family_mix_config") or {}
    same(mix.get("mix_type"),"risk_budgeted_family_mix","mix type")
    if mix.get("allocation_policy"):
        raise ValueError("unsupported trend dynamic allocation policy")
    components=mix.get("components") or []
    same([(c.get("strategy"),c.get("weight")) for c in components],
         [("macd_cross",.56),("supertrend",.24),("aroon_hybrid",.2)],"components and order")
    same([c.get("params") for c in components],
         [{"fast_period":12,"signal_period":9,"slow_period":26},
          {"supertrend_multiplier":3.5,"supertrend_period":10},{"aroon_period":25}],"component parameters")
    for component in components:
        runtime=component.get("runtime_config") or {}
        filters=runtime.get("filters") or {}
        enabled={key for key,value in filters.items() if key.startswith("enable_") and value}
        wanted={"enable_slope_filter","enable_volume_filter"} if component["strategy"]=="macd_cross" else set()
        same(enabled,wanted,"component active filters")
        if component["strategy"]=="macd_cross":
            same((filters.get("slope_lookback"),filters.get("volume_period"),filters.get("volume_ratio")),
                 (5,20,1.2),"MACD filter parameters")
        for family in ("atr_stop","trailing_stop","loss_protection"):
            if family=="loss_protection" and component["strategy"]=="macd_cross":
                # The frozen MACD generator stores this in extra_params and
                # never applies strategy trade-state loss protection.
                continue
            if runtime.get(family,{}).get("enable_"+family):
                raise ValueError(f"unsupported active {family}")
        if any(value for key,value in (runtime.get("anti_whipsaw") or {}).items() if key.startswith("enable_")):
            raise ValueError("unsupported active anti-whipsaw controls")
        if runtime.get("trade_mode",{}).get("allow_short"):
            raise ValueError("unsupported short trading")
    scoring=config.get("scoring") or {}
    same(scoring.get("momentum_weights"),{"20d":.3,"60d":.4,"120d":.3},"score weights")
    same(scoring.get("buffer_thresholds"),{"buy_top_n":10,"hold_until_rank":15},"selection buffer")
    sizing=config.get("position_sizing") or {}
    for key,value in {"volatility_method":"ewma","ewma_lambda":.94,"max_positions":20,
                      "max_position_size":.15,"max_cluster_size":.3,"max_total_exposure":.95}.items():
        same(sizing.get(key),value,f"position {key}")
    for key,value in {"correlation_window":60,"cut_threshold":.5,"linkage_method":"average",
                      "max_positions_per_cluster":2}.items():
        same((config.get("clustering") or {}).get(key,value),value,f"clustering {key}")
    for key,value in {"atr_window":14,"atr_multiplier":2.0,"time_stop_days":60,
                      "time_stop_threshold":-.05,"enable_t1_restriction":True}.items():
        same((config.get("risk") or {}).get(key,value),value,f"risk {key}")


def complete_decision(day: str, portfolio: Mapping, *, frames: Mapping[str,pd.DataFrame],
                      component_signals: Mapping, config: Mapping, market_statistics=None, sizing_inputs=None):
    """Compose signals, orders and policy from admitted frames and account state."""
    values=family_mix_target(frames,day,portfolio,component_signals,config,
                             market_statistics=market_statistics, sizing_inputs=sizing_inputs)
    orders,target=trade_orders(frames,day,portfolio,values["target_portfolio"],
                               values["signals"],values["scores"],
                               enable_t1=(config.get("risk") or {}).get("enable_t1_restriction",True))
    policy=execution_policy(orders,day,(portfolio.get("metadata") or {}).get("execution_policy_history") or (),
                            settings=config.get("execution_policy"))
    values["target_portfolio"]=actionable_target(target,policy["orders"])
    values.update(policy)
    values["circuit_breaker"]=False
    values["max_total_exposure"]=float(config["position_sizing"]["max_total_exposure"])
    manifest=config["production"]["manifest"]
    mix=manifest["family_mix_config"]
    values["allocation_diagnostics"]={"weighting_mode":"static","allocation_policy_present":False,
                                       "allocation_policy_applied":False}
    values["metadata"]={"as_of_date":day,"execution_mode":"family_mix",
                        "mix_label":str(mix.get("mix_label") or manifest.get("label") or manifest["manifest_id"]),
                        "mix_type":str(mix.get("mix_type") or "risk_budgeted_family_mix"),
                        "component_count":len(values["component_runs"]),"weighting_mode":"static",
                        "num_buy_orders":sum(o["action"]=="buy" for o in orders),
                        "num_sell_orders":sum(o["action"]=="sell" for o in orders),
                        "execution_policy":policy["execution_policy"],
                        "num_raw_orders":len(policy["raw_orders"]),
                        "num_deferred_orders":len(policy["deferred_orders"]),
                        "num_actionable_orders":len(policy["orders"])}
    values.pop("clusters")
    values["scores"]=values["scores"].to_dict("records")
    return values
