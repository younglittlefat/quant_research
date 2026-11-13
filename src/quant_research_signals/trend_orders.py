"""Frozen trend order formation and daily execution policy, without IO."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

import pandas as pd

from .trend_deployed import execution_quote


ORDER_DEFAULTS = dict(signal_strength=0.0,momentum_score=0.0,target_weight=0.0,
                      current_price=0.0,estimated_value=0.0,price_source="",
                      execution_price=0.0,execution_price_source="",price_date="",
                      close=None,raw_close=None,adj_close=None)
FORCED_TOKENS=("risk","stop","circuit","force","forced","trend reversal",
               "strategy sell signal","target_out","exit")


def trade_orders(data,day,portfolio,target,signals,scores,*,enable_t1=True):
    """Build sell first, then buy deltas using this account's holdings."""
    # The deployed engine consumed a sort_keys=True portfolio snapshot.
    holdings=dict(sorted(portfolio["holdings"].items()))
    adjusted={"to_buy":list(target.get("to_buy") or []),"to_sell":list(target.get("to_sell") or []),
              "to_hold":list(target.get("to_hold") or []),"target_positions":dict(target.get("target_positions") or {})}
    buy_entries={str(x.get("symbol") or ""):dict(x) for x in adjusted["to_buy"] if str(x.get("symbol") or "")}
    sell_entries={str(x.get("symbol") or ""):dict(x) for x in adjusted["to_sell"] if str(x.get("symbol") or "")}
    score_col="adjusted_score" if "adjusted_score" in scores else "raw_score"
    orders=[]
    def price_fields(symbol):
        quote=execution_quote(data[symbol],day)
        return quote["price"],{"current_price":quote["price"],**{k:v for k,v in quote.items() if k!="price"}}
    def order(symbol,action,shares,reason,**extra):
        price,fields=price_fields(symbol)
        result={"symbol":symbol,"action":action,"shares":shares,"reason":reason,**ORDER_DEFAULTS}
        result.update(fields);result.update(extra)
        result["estimated_value"]=shares*price
        return result
    def momentum(symbol):
        row=scores[scores.symbol==symbol]
        return float(row[score_col].iloc[0]) if not row.empty else 0.0
    for symbol,holding in holdings.items():
        current=int(holding.get("shares",0) or 0)
        if current<=0:continue
        wanted=int((adjusted["target_positions"].get(symbol) or {}).get("shares",0) or 0)
        delta=wanted-current
        if delta>=0:continue
        if enable_t1 and str(holding.get("entry_date") or "").strip():
            if pd.Timestamp(holding["entry_date"]).date()>=pd.Timestamp(day).date():
                if symbol not in adjusted["to_hold"]:adjusted["to_hold"].append(symbol)
                continue
        reason=sell_entries.get(symbol,{}).get("reason") or ("rebalance_reduce" if wanted>0 else "sell")
        orders.append(order(symbol,"sell",abs(delta),str(reason)))
    processed=set()
    for symbol,position in adjusted["target_positions"].items():
        processed.add(symbol)
        wanted=int((position or {}).get("shares",0) or 0)
        current=int((holdings.get(symbol) or {}).get("shares",0) or 0)
        delta=wanted-current
        if delta<=0:continue
        buy=buy_entries.get(symbol,{})
        orders.append(order(symbol,"buy",delta,str(buy.get("reason") or ("rebalance_add" if current>0 else "buy")),
                            signal_strength=float(signals.get(symbol,0)),momentum_score=momentum(symbol),
                            target_weight=float(position.get("weight") or buy.get("target_weight",0.0) or 0.0)))
    for symbol,buy in buy_entries.items():
        if symbol in processed:continue
        wanted=int(buy.get("shares",0) or 0)
        current=int((holdings.get(symbol) or {}).get("shares",0) or 0)
        delta=wanted-current
        if delta<=0:continue
        orders.append(order(symbol,"buy",delta,str(buy.get("reason") or "buy"),
                            signal_strength=float(signals.get(symbol,0)),momentum_score=momentum(symbol),
                            target_weight=float(buy.get("target_weight",0.0) or 0.0)))
    orders.sort(key=lambda x:0 if x["action"]=="sell" else 1)
    return orders,adjusted


def _date(row, fallback=None):
    for key in ("as_of_date","trade_date","signal_date","order_date","date","price_date"):
        value=str(row.get(key) or "").strip()
        if value:
            try:return pd.Timestamp(value).date()
            except (ValueError,TypeError):pass
    return pd.Timestamp(fallback).date() if fallback else None


def _notional(row):
    value=abs(float(row.get("estimated_value") or 0.0))
    if value>0:return value
    price=next((float(row.get(k) or 0.0) for k in ("execution_price","current_price","price","close","raw_close")
                if float(row.get(k) or 0.0)>0),0.0)
    return abs(int(row.get("shares") or 0))*price


def _history_match(row,day,history,lookback):
    if day is None or lookback<=0:return None
    executed=[h for h in history if str(h.get("execution_status") or "").lower() in ("","executed","filled","actionable","kept")
              and str(h.get("execution_policy_decision") or "").lower()!="defer"]
    dates=sorted({_date(h) for h in executed if _date(h) and _date(h)<day},reverse=True)
    recent=set(dates[:lookback]);opposite="sell" if row["action"]=="buy" else "buy"
    best=None;best_rank=None
    for h in executed:
        hd=_date(h)
        if h.get("symbol")!=row["symbol"] or h.get("action")!=opposite or hd not in recent:continue
        rank=dates.index(hd)+1
        if best_rank is None or rank<best_rank:
            best_rank=rank
            best=dict(symbol=row["symbol"],action=opposite,as_of_date=hd.isoformat(),
                      trade_days_ago=rank,shares=abs(int(h.get("shares") or 0)),
                      estimated_value=_notional(h),reason=str(h.get("reason") or ""))
    return best


def _accumulation(row,day,history,config):
    if day is None or not config["deferred_accumulation_enabled"] or config["deferred_accumulation_days"]<=0:
        return None
    dates=sorted({_date(h) for h in history if _date(h) and _date(h)<day},reverse=True)
    recent=set(dates[:config["deferred_accumulation_days"]])
    matched=[]
    for h in history:
        reasons=set(h.get("defer_reasons") or [])
        if (h.get("execution_status")=="deferred" or h.get("execution_policy_decision")=="defer") and (
            h.get("defer_reason")=="below_min_notional" or "below_min_notional" in reasons) and (
            h.get("symbol")==row["symbol"] and h.get("action")==row["action"] and _date(h) in recent):
            matched.append(h)
    prior=sum(_notional(h) for h in matched);current=_notional(row);cumulative=current+prior
    return dict(symbol=row["symbol"],action=row["action"],prior_deferred_count=len(matched),
                prior_deferred_value=prior,current_value=current,estimated_cumulative_value=cumulative,
                threshold_met=cumulative>=config["min_notional"],lookback_days=config["deferred_accumulation_days"],
                prior_dates=sorted({_date(h).isoformat() for h in matched}))


def execution_policy(orders, day, history=(), *, strategy_id="trend_current_default_family_mix",
                     settings: Mapping[str,Any]|None=None):
    """Apply frozen minimum ticket, reversal cooldown and deferred observations."""
    config=dict(enabled=True,min_notional=500.0,reversal_lookback_days=3,reversal_notional=2000.0,
                deferred_accumulation_enabled=True,deferred_accumulation_days=5,
                commission_rate=.0003,min_fee=5.0,forced_exit_reason_tokens=list(FORCED_TOKENS))
    if settings:
        for key, default in list(config.items()):
            value = settings.get(key, default)
            if isinstance(default, bool):
                config[key] = default if value is None else (value if isinstance(value, bool)
                    else str(value).strip().lower() in {'1', 'true', 'yes', 'on'})
            elif isinstance(default, (float, int)):
                try:
                    config[key] = int(float(value)) if isinstance(default, int) else float(value)
                except (TypeError, ValueError):
                    config[key] = default
            elif isinstance(value, (list, tuple)):
                config[key] = [str(item).strip().lower() for item in value if str(item).strip()]
        for key in ('reversal_lookback_days', 'deferred_accumulation_days', 'commission_rate', 'min_fee'):
            config[key] = max(config[key], 0)
    history=[dict(h) for h in history]
    raw=[];actionable=[];deferred=[];decisions=[]
    def fee(value):return max(value*config["commission_rate"],config["min_fee"]) if value>0 else 0.0
    for index,order in enumerate(orders):
        row=dict(order);row.setdefault("raw_index",index)
        order_day=_date(row,day)
        row.setdefault("as_of_date",order_day.isoformat() if order_day else day)
        value=_notional(row);row.setdefault("estimated_value",value);raw.append(row)
        symbol=str(row.get("symbol") or "").strip();action=str(row.get("action") or "").lower().strip()
        shares=abs(int(row.get("shares") or 0))
        forced=action=="sell" and (str(row.get("reason") or "").lower()=="sell" or any(
            token in str(row.get("reason") or "").lower() for token in config["forced_exit_reason_tokens"]))
        reasons=[];match=None;accum=None
        if not forced:
            if symbol and action in ("buy","sell") and shares>0 and value<config["min_notional"]:
                accum=_accumulation(row,order_day,history,config)
                reasons.append("below_min_notional")
            if value<config["reversal_notional"]:
                match=_history_match(row,order_day,history,config["reversal_lookback_days"])
                if match is not None:reasons.append("adjacent_reversal_cooldown")
        decisions.append(dict(raw_index=index,symbol=symbol,action=action,shares=shares,estimated_value=value,
                              estimated_fee=fee(value),decision="defer" if reasons else "keep",reasons=reasons,
                              forced_exit_exempt=forced,history_match=match,deferred_accumulation=accum))
        if not reasons:actionable.append(dict(order));continue
        deferred.append({**row,"execution_policy_decision":"defer","defer_reason":reasons[0],
                         "defer_reasons":list(reasons),"estimated_fee":fee(value),
                         "history_match":match,"deferred_accumulation":accum})
    first_counts={};all_counts={}
    for dec in decisions:
        if dec["reasons"]:first_counts[dec["reasons"][0]]=first_counts.get(dec["reasons"][0],0)+1
        for reason in dec["reasons"]:all_counts[reason]=all_counts.get(reason,0)+1
    summary=dict(version=1,enabled=config["enabled"],strategy_id=strategy_id,config=config,
                 raw_order_count=len(raw),actionable_order_count=len(actionable),deferred_order_count=len(deferred),
                 history_order_count=len(history),risk_exit_exempt_count=sum(bool(d["forced_exit_exempt"]) for d in decisions),
                 estimated_raw_value=sum(_notional(r) for r in raw),
                 estimated_actionable_value=sum(_notional(r) for r in actionable),
                 estimated_deferred_value=sum(_notional(r) for r in deferred),
                 estimated_raw_fee=sum(fee(_notional(r)) for r in raw),
                 estimated_actionable_fee=sum(fee(_notional(r)) for r in actionable),
                 estimated_deferred_fee=sum(fee(_notional(r)) for r in deferred),
                 deferred_accumulation_observation_count=sum(d["deferred_accumulation"] is not None for d in decisions),
                 deferred_accumulation_threshold_met_count=sum(bool((d["deferred_accumulation"] or {}).get("threshold_met")) for d in decisions),
                 defer_reason_counts=first_counts,defer_all_reason_counts=all_counts)
    return dict(orders=actionable,raw_orders=raw,deferred_orders=deferred,
                execution_policy_decisions=decisions,execution_policy=summary)


def actionable_target(target,orders):
    keys={(o["symbol"],o["action"]) for o in orders}
    return {"to_buy":[x for x in target["to_buy"] if (x["symbol"],"buy") in keys],
            "to_sell":[x for x in target["to_sell"] if (x["symbol"],"sell") in keys],
            "to_hold":list(target["to_hold"]),"target_positions":dict(target["target_positions"])}
