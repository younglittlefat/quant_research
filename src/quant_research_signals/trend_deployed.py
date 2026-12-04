"""Pure daily decision rules for the frozen trend family mix.

Frames, the account snapshot, and component signals are supplied by the caller.
No legacy project module or data service is imported here.  The component
scanner is kept explicit because its historical Backtest end state is a
separate financial dependency, not an indicator crossover shortcut.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Mapping

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform


def _through(frame, cutoff):
    # Service windows are sorted and already stop on the formation date.
    if len(frame) and frame.index.is_monotonic_increasing and frame.index[-1] <= cutoff:
        return frame
    return frame.loc[frame.index <= cutoff]


def macd_cross_signal(frame: pd.DataFrame, day: str, component: Mapping) -> int:
    """Frozen MACD component's date signal, including active buy filters."""
    selected = _through(frame, pd.Timestamp(day))
    if selected.empty or selected.index[-1] != pd.Timestamp(day) or len(selected) < 2:
        return 0
    params = component["params"]
    runtime = component["runtime_config"]
    filters = runtime["filters"]
    anti = runtime["anti_whipsaw"]
    close = selected["close"]
    macd = close.ewm(span=params["fast_period"], adjust=False).mean() - close.ewm(
        span=params["slow_period"], adjust=False).mean()
    signal = macd.ewm(span=params["signal_period"], adjust=False).mean()
    if pd.isna(macd.iloc[-2]) or pd.isna(signal.iloc[-2]) or pd.isna(macd.iloc[-1]) or pd.isna(signal.iloc[-1]):
        return 0
    if macd.iloc[-2] <= signal.iloc[-2] and macd.iloc[-1] > signal.iloc[-1]:
        if filters["enable_volume_filter"]:
            mean = selected["volume"].rolling(window=filters["volume_period"]).mean().iloc[-1]
            if pd.isna(mean) or mean == 0 or not selected["volume"].iloc[-1] > mean * filters["volume_ratio"]:
                return 0
        if filters["enable_slope_filter"]:
            lag = filters["slope_lookback"]
            if len(selected)-1 < lag or not (macd.iloc[-1] - macd.iloc[-1-lag])/lag > 0:
                return 0
        if filters["enable_confirm_filter"] and filters["confirm_bars"] > 1:
            n = filters["confirm_bars"]
            if len(selected) < n or any(macd.iloc[-i] <= signal.iloc[-i] for i in range(1,n+1)):
                return 0
        if anti["enable_zero_axis"] and not (macd.iloc[-1] > 0 and signal.iloc[-1] > 0):
            return 0
        if anti["enable_hysteresis"]:
            histogram=macd-signal
            if anti["hysteresis_mode"] == "std":
                window=max(5,anti["hysteresis_window"])
                if len(selected)<window or not histogram.iloc[-1]>max(histogram.tail(window).std()*anti["hysteresis_k"],0):
                    return 0
            elif not histogram.iloc[-1]>anti["hysteresis_abs"]:
                return 0
        return 1
    if macd.iloc[-2] >= signal.iloc[-2] and macd.iloc[-1] < signal.iloc[-1]:
        if anti["enable_zero_axis"] and not (macd.iloc[-1]<0 and signal.iloc[-1]<0):
            return 0
        if anti["enable_hysteresis"]:
            histogram=macd-signal
            if anti["hysteresis_mode"] == "std":
                window=max(5,anti["hysteresis_window"])
                if len(selected)<window or not abs(histogram.iloc[-1])>max(histogram.tail(window).std()*anti["hysteresis_k"],0):
                    return 0
            elif not abs(histogram.iloc[-1])>anti["hysteresis_abs"]:
                return 0
        bars=anti["confirm_bars_sell"]
        if bars>1 and (len(selected)<bars or any(macd.iloc[-i]>=signal.iloc[-i] for i in range(1,bars+1))):
            return 0
        return -1
    return 0


def momentum_scores(data: Mapping[str, pd.DataFrame], day: str, weights: Mapping[str, float]) -> pd.DataFrame:
    periods = [int(k.replace("d", "")) for k in sorted(weights)]
    factors = [weights[k] for k in sorted(weights)]
    if not np.isclose(sum(factors), 1.0, atol=1e-6):
        raise ValueError("momentum weights must sum to one")
    rows = []
    cutoff = pd.Timestamp(day)
    for symbol, frame in data.items():
        selected = _through(frame, cutoff)
        score = np.nan
        if len(selected) >= min(periods):
            score = 0.0
            valid = 0
            close = selected["close"]
            prices = close.to_numpy()
            log_changes = None
            if prices.dtype == np.float64 and min(periods) > 0:
                recent_prices = prices[-max(periods):]
                if np.isfinite(recent_prices).all() and (recent_prices > 0).all():
                    # The first return in each historical tail was dropped.
                    # All the other adjacent returns are shared across tails.
                    log_changes = np.log(recent_prices[1:] / recent_prices[:-1])
            for period, weight in zip(periods, factors):
                if len(selected) < period + 1:
                    continue
                period_return = close.iloc[-1] / close.iloc[-(period + 1)] - 1.0
                if log_changes is None:
                    recent = close.tail(period)
                    log_returns = np.log(recent / recent.shift(1)).dropna()
                else:
                    if period < 3:
                        continue
                    log_returns = pd.Series(log_changes[-(period - 1):], copy=False)
                if len(log_returns) < 2:
                    continue
                vol = log_returns.std() * np.sqrt(252)
                if vol < 1e-8:
                    continue
                score += weight * (period_return / vol)
                valid += 1
            if not valid:
                score = np.nan
        rows.append({"symbol": symbol, "raw_score": score})
    result = pd.DataFrame(rows).dropna(subset=["raw_score"])
    if result.empty:
        return pd.DataFrame(columns=["symbol", "raw_score", "rank"])
    result = result.sort_values("raw_score", ascending=False).reset_index(drop=True)
    result["rank"] = range(1, len(result) + 1)
    return result


def cluster_assignments(data: Mapping[str, pd.DataFrame], *, window: int = 60,
                        threshold: float = 0.5, method: str = "average") -> dict[str, int]:
    returns = {}
    for symbol, frame in data.items():
        if frame.empty or "close" not in frame:
            continue
        close = frame.tail(window + 1)["close"]
        prices = close.to_numpy()
        if prices.dtype == np.float64 and len(prices) > 1 and np.isfinite(prices).all() and (prices > 0).all():
            # Preserve each symbol's own dates before the outer alignment below.
            series = pd.Series(prices[1:] / prices[:-1] - 1., index=close.index[1:])
        else:
            series = close.pct_change(fill_method=None).dropna()
        if len(series) >= window * 0.5:
            returns[symbol] = series
    if not returns:
        raise ValueError("No valid returns data available for clustering")
    aligned = pd.DataFrame(returns).ffill(limit=5).dropna()
    if aligned.empty:
        raise ValueError("No overlapping date ranges found across ETFs")
    correlation = aligned.corr(method="pearson")
    np.fill_diagonal(correlation.values, 1.0)
    correlation = correlation.fillna(0)
    distance = np.sqrt(2 * (1 - correlation.clip(-1.0, 1.0)))
    np.fill_diagonal(distance.values, 0.0)
    symbols = distance.index.tolist()
    if len(symbols) < 2:
        return {symbol: 0 for symbol in symbols}
    labels = fcluster(linkage(squareform(distance.values, checks=False), method=method),
                      t=np.sqrt(2 * (1 - threshold)), criterion="distance")
    return {symbol: int(label - 1) for symbol, label in zip(symbols, labels)}


def execution_quote(frame: pd.DataFrame, day: str) -> dict[str, Any]:
    selected = _through(frame, pd.Timestamp(day))
    if selected.empty:
        return dict(price=0.0, price_source="missing", execution_price=0.0,
                    execution_price_source="missing", price_date="", close=None,
                    raw_close=None, adj_close=None)
    row = selected.iloc[-1]
    source = next((key for key in ("raw_close", "execution_close", "close")
                   if key in row and pd.notna(row[key]) and float(row[key]) > 0), None)
    if source is None:
        raise ValueError("no positive execution close")
    price = float(row[source])
    close = float(row["close"]) if "close" in row and pd.notna(row["close"]) else None
    raw = float(row["raw_close"]) if "raw_close" in row and pd.notna(row["raw_close"]) else close
    adjusted = float(row["adj_close"]) if "adj_close" in row and pd.notna(row["adj_close"]) else None
    return dict(price=price, price_source=source, execution_price=price,
                execution_price_source=source, price_date=selected.index[-1].strftime("%Y%m%d"),
                close=close, raw_close=raw, adj_close=adjusted)


def risk_status(data: Mapping[str, pd.DataFrame], holdings: dict[str, dict], day: str,
                *, atr_window: int = 14, atr_multiplier: float = 2.0,
                time_stop_days: int = 60, time_stop_threshold: float = -0.05) -> dict[str, dict]:
    status = {}
    for symbol, holding in holdings.items():
        if symbol not in data:
            continue
        frame = _through(data[symbol], pd.Timestamp(day))
        if frame.empty:
            continue
        close_col = "raw_close" if "raw_close" in frame else "close"
        try:
            entered = pd.Timestamp(holding.get("entry_date", day))
            since = frame[frame.index >= entered]
            result = {"stop_loss": False, "time_stop": False, "reason": ""}
            current = frame[close_col].iloc[-1]
            cost = holding.get("cost_basis", 0)
            if len(since) >= atr_window:
                high = since["raw_high" if "raw_high" in since else "high"]
                low = since["raw_low" if "raw_low" in since else "low"]
                close = since[close_col]
                tr = pd.DataFrame({"tr1": high-low, "tr2": abs(high-close.shift(1)),
                                   "tr3": abs(low-close.shift(1))}).max(axis=1)
                atr = tr.rolling(window=atr_window).mean().iloc[-1]
                highest = high.max()
                stop = max(highest - atr * atr_multiplier, holding.get("stop_level", 0))
                holding["stop_level"] = stop
                if current < stop:
                    result["stop_loss"] = True
                    result["reason"] = f"Chandelier Exit triggered (price={current:.2f}, stop={stop:.2f}, highest={highest:.2f})"
            held_days = (pd.Timestamp(day) - entered).days
            if held_days >= time_stop_days and not result["stop_loss"]:
                if len(since) >= atr_window:
                    profit = current - cost
                    profit_atr = profit / atr if atr > 0 else 0
                    if profit_atr < 1.0 and highest <= cost:
                        result["time_stop"] = True
                        result["reason"] += f" Time stop triggered (days={held_days}, profit={profit_atr:.2f}×ATR, no new high)"
                elif cost > 0:
                    pnl = (current-cost)/cost
                    if pnl < time_stop_threshold:
                        result["time_stop"] = True
                        result["reason"] += f" Time stop triggered (days={held_days}, PnL={pnl:.2%})"
            status[symbol] = result
        except Exception:
            continue
    return status


def _sizing_input(frame, day, sizing):
    frame = _through(frame, pd.Timestamp(day))
    if frame.empty:
        return None
    changes = frame["close"].pct_change().dropna()
    if changes.empty:
        return None
    method = sizing["volatility_method"]
    if method == "ewma":
        vol = changes.ewm(alpha=1-sizing["ewma_lambda"], adjust=False).std().iloc[-1]
    elif method == "std":
        vol = changes.rolling(window=60).std().iloc[-1] if len(changes) >= 60 else np.nan
    else:
        raise ValueError("unsupported volatility method")
    if pd.isna(vol) or vol < 0.0001:
        vol = 0.0001
    return vol, execution_quote(frame, day)


def _component_target(data, day, signals, scores, holdings, risk, clusters, capital, config, sizing_inputs):
    scoring = config["scoring"]
    sizing = config["position_sizing"]
    clustering = config["clustering"]
    top_n = scoring["buffer_thresholds"]["buy_top_n"]
    hold_rank = scoring["buffer_thresholds"]["hold_until_rank"]
    to_sell, to_buy, to_hold = [], [], []
    # The frozen pipeline serializes the portfolio snapshot with sorted JSON
    # keys before its engine reads it.  Preserve that holdings iteration order
    # when replay passes the account's in-memory insertion-ordered mapping.
    for symbol in sorted(holdings):
        state = risk.get(symbol, {})
        if state.get("stop_loss") or state.get("time_stop"):
            to_sell.append({"symbol": symbol, "reason": state.get("reason", "Risk exit")})
        elif signals.get(symbol) == -1:
            to_sell.append({"symbol": symbol, "reason": "Strategy sell signal (trend reversal)"})
        else:
            row = scores[scores.symbol == symbol]
            if not row.empty and row["rank"].iloc[0] > hold_rank:
                rank = row["rank"].iloc[0]
                to_sell.append({"symbol": symbol, "reason": f"Dropped out of buffer zone (rank={rank} > {hold_rank})"})
            else:
                to_hold.append(symbol)
    top_symbols = set(scores.head(top_n).symbol.tolist())
    candidates = [s for s, sig in signals.items() if sig == 1 and s in top_symbols and s not in to_hold]
    score_col = "adjusted_score" if "adjusted_score" in scores else "raw_score"
    ranked = [(symbol, scores.loc[scores.symbol == symbol, score_col].iloc[0]) for symbol in candidates]
    ranked.sort(key=lambda item: item[1], reverse=True)
    counts = defaultdict(int)
    for symbol in to_hold:
        if symbol in clusters:
            counts[clusters[symbol]] += 1
    for symbol, score in ranked:
        if len(to_hold) + len(to_buy) >= sizing["max_positions"]:
            break
        group = clusters.get(symbol)
        if group is not None and counts[group] >= clustering["max_positions_per_cluster"]:
            continue
        if group is not None:
            counts[group] += 1
        to_buy.append({"symbol": symbol, "shares": 0, "reason": f"Top N buy signal (score={score:.4f})"})
    selected = to_hold + [item["symbol"] for item in to_buy]
    if not selected:
        return dict(to_buy=to_buy, to_sell=to_sell, to_hold=to_hold, target_positions={})
    vols, quotes = {}, {}
    for symbol in selected:
        if symbol not in data:
            continue
        if symbol not in sizing_inputs:
            sizing_inputs[symbol] = _sizing_input(data[symbol], day, sizing)
        values = sizing_inputs[symbol]
        if values is not None:
            vols[symbol], quotes[symbol] = values
    if not vols:
        return dict(to_buy=to_buy, to_sell=to_sell, to_hold=to_hold, target_positions={})
    inv = {s: 1.0/v for s, v in vols.items()}
    inv_sum = sum(inv.values())
    weights = {s: min(v/inv_sum, sizing["max_position_size"]) for s, v in inv.items()}
    group_weights = defaultdict(float)
    members = defaultdict(list)
    for symbol, weight in weights.items():
        group = clusters.get(symbol)
        if group is not None:
            group_weights[group] += weight
            members[group].append(symbol)
    for group, total in group_weights.items():
        if total > sizing["max_cluster_size"]:
            scale = sizing["max_cluster_size"] / total
            for symbol in members[group]:
                weights[symbol] = float(weights[symbol]) * scale
    total = sum(weights.values())
    if total > sizing["max_total_exposure"]:
        scale = sizing["max_total_exposure"] / total
        weights = {s: w*scale for s, w in weights.items()}
    targets = {}
    available = capital * sizing["max_total_exposure"]
    for symbol, weight in weights.items():
        quote = quotes[symbol]
        price = quote["price"]
        if price <= 0:
            continue
        shares = int((available*weight)/price/100)*100
        if shares > 0:
            targets[symbol] = {"shares": shares, "weight": weight, "price": price,
                               "value": shares*price, **{k:v for k,v in quote.items() if k != "price"}}
    for item in to_buy:
        symbol = item["symbol"]
        if symbol in targets:
            item["shares"] = targets[symbol]["shares"]
            item["target_weight"] = targets[symbol]["weight"]
    return dict(to_buy=to_buy, to_sell=to_sell, to_hold=to_hold, target_positions=targets)


def family_mix_market_statistics(data: Mapping[str, pd.DataFrame], day: str,
                                 config: Mapping[str, Any]) -> tuple[pd.DataFrame, dict[str, int]]:
    """Compute market-only scores and clusters for one formation window."""
    scores = momentum_scores(data, day, config["scoring"]["momentum_weights"])
    cc = config.get("clustering") or {}
    clusters = cluster_assignments(data, window=cc.get("correlation_window",60),
                                   threshold=cc.get("cut_threshold",0.5), method=cc.get("linkage_method","average"))
    return scores, clusters


def family_mix_target(data: Mapping[str, pd.DataFrame], day: str, portfolio: Mapping[str, Any],
                      component_signals: Mapping[str, Mapping[str, int]], config: Mapping[str, Any],
                      *, market_statistics=None, sizing_inputs=None) -> dict:
    """Compose component decisions against this account's actual snapshot."""
    holdings = {s:dict(h) for s,h in sorted(portfolio["holdings"].items())}
    cc = config.get("clustering") or {}
    scores, clusters = (family_mix_market_statistics(data, day, config)
                        if market_statistics is None else market_statistics)
    rc = config.get("risk") or {}
    risk = risk_status(data, holdings, day, atr_window=rc.get("atr_window",14),
                       atr_multiplier=rc.get("atr_multiplier",2.0),
                       time_stop_days=rc.get("time_stop_days",60),
                       time_stop_threshold=rc.get("time_stop_threshold",-0.05))
    components = config["production"]["manifest"]["family_mix_config"]["components"]
    if sizing_inputs is None:
        sizing_inputs = {}
    factor_total = sum(float(c["weight"]) for c in components)
    blended, reasons, runs = {}, {}, []
    for component in components:
        cid = component["component_id"]
        signals = dict(component_signals[cid])
        target = _component_target(data,day,signals,scores,holdings,risk,clusters,
                                   float(portfolio["total_value"]),config,sizing_inputs)
        factor = float(component["weight"])/factor_total
        for symbol, position in target["target_positions"].items():
            blended[symbol] = blended.get(symbol,0.0)+factor*float(position.get("weight") or 0.0)
            reasons.setdefault(symbol,f"family_mix:{cid}")
        runs.append({"component_id":cid,"label":component.get("label") or cid,
                     "strategy":component["strategy"],"configured_weight":float(component["weight"]),
                     "effective_weight":factor,"signals":signals,"target_portfolio":target})
    sizing = config["position_sizing"]
    constrained, counts = {}, defaultdict(int)
    for symbol, weight in sorted(blended.items(),key=lambda pair:pair[1],reverse=True):
        if len(constrained)>=sizing["max_positions"]: break
        group=clusters.get(symbol)
        if group is not None:
            if counts[group]>=cc.get("max_positions_per_cluster",2): continue
            counts[group]+=1
        constrained[symbol]=min(float(weight),sizing["max_position_size"])
    total=sum(constrained.values())
    if total>sizing["max_total_exposure"] and total>0:
        scale=sizing["max_total_exposure"]/total
        constrained={s:float(w)*float(scale) for s,w in constrained.items()}
    positions={}
    for symbol,weight in constrained.items():
        quote=execution_quote(data[symbol],day)
        if quote["price"]<=0: continue
        shares=int((float(portfolio["total_value"])*float(weight))/quote["price"]/100)*100
        if shares>0:
            positions[symbol]={"shares":shares,"weight":float(weight),"price":quote["price"],
                               "value":float(shares)*quote["price"],
                               **{k:v for k,v in quote.items() if k!="price"}}
    current=set(holdings); target=set(positions)
    buys=[{"symbol":s,"shares":int(positions[s]["shares"]),"target_weight":float(positions[s]["weight"]),
           "reason":reasons.get(s,"family_mix_target_in")} for s in sorted(target-current)]
    sells=[]
    for symbol in sorted(current-target):
        reason=reasons.get(symbol)
        if not reason and symbol in risk:
            reason=str(risk[symbol].get("reason") or "risk_exit")
        sells.append({"symbol":symbol,"reason":reason or "family_mix_target_out"})
    for symbol,state in risk.items():
        if symbol in target and (state.get("stop_loss") or state.get("time_stop")):
            sells.append({"symbol":symbol,"reason":str(state.get("reason") or "risk_exit")})
    seen=set();sells=[item for item in sells if not(item["symbol"] in seen or seen.add(item["symbol"]))]
    target_portfolio={"to_buy":buys,"to_sell":sells,"to_hold":sorted(current&target-seen),
                      "target_positions":positions}
    signals={symbol:0 for symbol in data}
    for symbol in target-current: signals[symbol]=1
    for item in sells: signals[item["symbol"]]=-1
    return {"scores":scores,"risk_status":risk,"component_runs":runs,
            "target_portfolio":target_portfolio,"signals":signals,"clusters":clusters,
            "effective_component_weights":{c["component_id"]:float(c["weight"])/factor_total for c in components}}
