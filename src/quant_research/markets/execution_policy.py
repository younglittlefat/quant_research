# Adapted from backtesting/common/daily_signal_execution_policy.py; see docs/migration-source-manifest.json.
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import lru_cache
from typing import Any


POLICY_VERSION = 1

DEFAULT_FORCED_EXIT_REASON_TOKENS = (
    "risk",
    "stop",
    "circuit",
    "force",
    "forced",
    "trend reversal",
    "strategy sell signal",
    "target_out",
    "exit",
)


@dataclass(frozen=True)
class ExecutionPolicyConfig:
    enabled: bool = True
    min_notional: float = 500.0
    reversal_lookback_days: int = 3
    reversal_notional: float = 2000.0
    deferred_accumulation_enabled: bool = True
    deferred_accumulation_days: int = 5
    commission_rate: float = 0.0003
    min_fee: float = 5.0
    forced_exit_reason_tokens: tuple[str, ...] = DEFAULT_FORCED_EXIT_REASON_TOKENS

    @classmethod
    def from_mapping(cls, payload: dict[str, Any] | None) -> ExecutionPolicyConfig:
        if not isinstance(payload, dict):
            return cls()
        tokens = payload.get("forced_exit_reason_tokens")
        if isinstance(tokens, (list, tuple)):
            reason_tokens = tuple(str(item).strip().lower() for item in tokens if str(item).strip())
        else:
            reason_tokens = DEFAULT_FORCED_EXIT_REASON_TOKENS
        return cls(
            enabled=_as_bool(payload.get("enabled"), True),
            min_notional=_as_float(payload.get("min_notional"), cls.min_notional),
            reversal_lookback_days=max(
                _as_int(payload.get("reversal_lookback_days"), cls.reversal_lookback_days),
                0,
            ),
            reversal_notional=_as_float(payload.get("reversal_notional"), cls.reversal_notional),
            deferred_accumulation_enabled=_as_bool(
                payload.get("deferred_accumulation_enabled"),
                cls.deferred_accumulation_enabled,
            ),
            deferred_accumulation_days=max(
                _as_int(payload.get("deferred_accumulation_days"), cls.deferred_accumulation_days),
                0,
            ),
            commission_rate=max(
                _as_float(payload.get("commission_rate"), cls.commission_rate),
                0.0,
            ),
            min_fee=max(_as_float(payload.get("min_fee"), cls.min_fee), 0.0),
            forced_exit_reason_tokens=reason_tokens,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "min_notional": self.min_notional,
            "reversal_lookback_days": self.reversal_lookback_days,
            "reversal_notional": self.reversal_notional,
            "deferred_accumulation_enabled": self.deferred_accumulation_enabled,
            "deferred_accumulation_days": self.deferred_accumulation_days,
            "commission_rate": self.commission_rate,
            "min_fee": self.min_fee,
            "forced_exit_reason_tokens": list(self.forced_exit_reason_tokens),
        }


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _normalize_order(order: Any) -> dict[str, Any]:
    if hasattr(order, "__dataclass_fields__"):
        return asdict(order)
    if isinstance(order, dict):
        return dict(order)
    return {
        key: getattr(order, key)
        for key in dir(order)
        if not key.startswith("_") and not callable(getattr(order, key))
    }


def _normalize_symbol(row: dict[str, Any]) -> str:
    return str(row.get("symbol") or row.get("ts_code") or "").strip()


def _normalize_action(row: dict[str, Any]) -> str:
    return str(row.get("action") or "").strip().lower()


def _row_price(row: dict[str, Any]) -> float:
    for key in ("execution_price", "current_price", "price", "close", "raw_close"):
        value = _as_float(row.get(key), 0.0)
        if value > 0:
            return value
    return 0.0


def _row_shares(row: dict[str, Any]) -> int:
    return abs(_as_int(row.get("shares"), 0))


def _row_notional(row: dict[str, Any]) -> float:
    estimated = abs(_as_float(row.get("estimated_value"), 0.0))
    if estimated > 0:
        return estimated
    return float(_row_shares(row)) * _row_price(row)


def _parse_date(value: Any) -> datetime | None:
    text = str(value or "").strip()
    return _parse_date_text(text)


@lru_cache(maxsize=8192)
def _parse_date_text(text: str) -> datetime | None:
    # Replayed policy history repeats the same dates millions of times.
    # Cache only immutable normalized text; preserve parsing and policy semantics.
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(text[:10] if fmt == "%Y-%m-%d" else text[:8], fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _row_date(row: dict[str, Any], fallback: str | None = None) -> datetime | None:
    for key in ("as_of_date", "trade_date", "signal_date", "order_date", "date", "price_date"):
        parsed = _parse_date(row.get(key))
        if parsed is not None:
            return parsed
    return _parse_date(fallback)


def _is_forced_exit(row: dict[str, Any], config: ExecutionPolicyConfig) -> bool:
    if _normalize_action(row) != "sell":
        return False
    reason = str(row.get("reason") or "").strip().lower()
    if reason == "sell":
        return True
    return any(token and token in reason for token in config.forced_exit_reason_tokens)


def _history_row_is_deferred(row: dict[str, Any]) -> bool:
    status = str(row.get("execution_status") or "").strip().lower()
    decision = str(row.get("execution_policy_decision") or "").strip().lower()
    return status == "deferred" or decision == "defer"


def _history_row_is_executed(row: dict[str, Any]) -> bool:
    status = str(row.get("execution_status") or "").strip().lower()
    if not status:
        return not _history_row_is_deferred(row)
    return status in {"executed", "filled", "actionable", "kept"}


def _is_below_min_deferred_history(row: dict[str, Any]) -> bool:
    if not _history_row_is_deferred(row):
        return False
    reason = str(row.get("defer_reason") or "").strip()
    reasons = {str(item).strip() for item in list(row.get("defer_reasons") or [])}
    return reason == "below_min_notional" or "below_min_notional" in reasons


def _estimate_fee(notional: float, config: ExecutionPolicyConfig) -> float:
    if notional <= 0:
        return 0.0
    return max(float(notional) * config.commission_rate, config.min_fee)


def _history_match(
    *,
    current_row: dict[str, Any],
    current_date: datetime | None,
    history_rows: Sequence[dict[str, Any]],
    config: ExecutionPolicyConfig,
) -> dict[str, Any] | None:
    if current_date is None or config.reversal_lookback_days <= 0:
        return None
    symbol = _normalize_symbol(current_row)
    action = _normalize_action(current_row)
    if not symbol or action not in {"buy", "sell"}:
        return None
    opposite = "sell" if action == "buy" else "buy"
    distinct_prior_dates = sorted(
        {
            history_date.date()
            for history_row in history_rows
            for history_date in [_row_date(dict(history_row or {}))]
            if _history_row_is_executed(dict(history_row or {}))
            and history_date is not None
            and history_date.date() < current_date.date()
        },
        reverse=True,
    )
    recent_prior_dates = set(distinct_prior_dates[: config.reversal_lookback_days])
    best_match: dict[str, Any] | None = None
    best_rank: int | None = None
    for history_row in history_rows:
        row = dict(history_row or {})
        if not _history_row_is_executed(row):
            continue
        if _normalize_symbol(row) != symbol or _normalize_action(row) != opposite:
            continue
        history_date = _row_date(row)
        if history_date is None:
            continue
        history_day = history_date.date()
        if history_day not in recent_prior_dates:
            continue
        date_rank = distinct_prior_dates.index(history_day) + 1
        if best_rank is None or date_rank < best_rank:
            best_rank = date_rank
            best_match = {
                "symbol": symbol,
                "action": opposite,
                "as_of_date": history_date.strftime("%Y-%m-%d"),
                "trade_days_ago": date_rank,
                "shares": _row_shares(row),
                "estimated_value": _row_notional(row),
                "reason": str(row.get("reason") or ""),
            }
    return best_match


def _deferred_accumulation_match(
    *,
    current_row: dict[str, Any],
    current_date: datetime | None,
    history_rows: Sequence[dict[str, Any]],
    config: ExecutionPolicyConfig,
) -> dict[str, Any] | None:
    if (
        current_date is None
        or not config.deferred_accumulation_enabled
        or config.deferred_accumulation_days <= 0
    ):
        return None
    symbol = _normalize_symbol(current_row)
    action = _normalize_action(current_row)
    if not symbol or action not in {"buy", "sell"}:
        return None
    distinct_prior_dates = sorted(
        {
            history_date.date()
            for history_row in history_rows
            for history_date in [_row_date(dict(history_row or {}))]
            if history_date is not None and history_date.date() < current_date.date()
        },
        reverse=True,
    )
    recent_prior_dates = set(distinct_prior_dates[: config.deferred_accumulation_days])
    matched_rows: list[dict[str, Any]] = []
    for history_row in history_rows:
        row = dict(history_row or {})
        if not _is_below_min_deferred_history(row):
            continue
        if _normalize_symbol(row) != symbol or _normalize_action(row) != action:
            continue
        history_date = _row_date(row)
        if history_date is None or history_date.date() not in recent_prior_dates:
            continue
        matched_rows.append(row)
    current_notional = _row_notional(current_row)
    prior_notional = sum(_row_notional(row) for row in matched_rows)
    cumulative_notional = current_notional + prior_notional
    return {
        "symbol": symbol,
        "action": action,
        "prior_deferred_count": len(matched_rows),
        "prior_deferred_value": prior_notional,
        "current_value": current_notional,
        "estimated_cumulative_value": cumulative_notional,
        "threshold_met": cumulative_notional >= config.min_notional,
        "lookback_days": config.deferred_accumulation_days,
        "prior_dates": sorted(
            {
                parsed.strftime("%Y-%m-%d")
                for row in matched_rows
                for parsed in [_row_date(row)]
                if parsed is not None
            }
        ),
    }


def apply_daily_signal_execution_policy(
    orders: Iterable[Any],
    *,
    as_of_date: str | None = None,
    strategy_id: str | None = None,
    config: ExecutionPolicyConfig | dict[str, Any] | None = None,
    history_orders: Iterable[Any] | None = None,
) -> dict[str, Any]:
    policy_config = (
        config
        if isinstance(config, ExecutionPolicyConfig)
        else ExecutionPolicyConfig.from_mapping(config)
    )
    original_orders = list(orders or [])
    raw_orders = []
    actionable_orders = []
    deferred_orders = []
    decisions = []
    history_rows = [
        _normalize_order(row)
        for row in list(history_orders or [])
    ]

    if not policy_config.enabled:
        for index, order in enumerate(original_orders):
            raw_row = _normalize_order(order)
            raw_row.setdefault("raw_index", index)
            raw_orders.append(raw_row)
        return {
            "orders": original_orders,
            "raw_orders": raw_orders,
            "deferred_orders": [],
            "decisions": [],
            "execution_policy": _build_summary(
                config=policy_config,
                strategy_id=strategy_id,
                raw_orders=raw_orders,
                actionable_rows=raw_orders,
                deferred_orders=[],
                decisions=[],
                history_count=len(history_rows),
            ),
        }

    for index, order in enumerate(original_orders):
        raw_row = _normalize_order(order)
        raw_row.setdefault("raw_index", index)
        symbol = _normalize_symbol(raw_row)
        action = _normalize_action(raw_row)
        shares = _row_shares(raw_row)
        notional = _row_notional(raw_row)
        current_date = _row_date(raw_row, fallback=as_of_date)
        raw_row.setdefault(
            "as_of_date",
            current_date.strftime("%Y-%m-%d") if current_date else as_of_date,
        )
        raw_row.setdefault("estimated_value", notional)
        raw_orders.append(raw_row)

        keep = True
        reasons: list[str] = []
        history_match = None
        deferred_accumulation = None
        forced_exit = _is_forced_exit(raw_row, policy_config)
        if not forced_exit:
            below_min_notional = (
                symbol
                and action in {"buy", "sell"}
                and shares > 0
                and notional < policy_config.min_notional
            )
            if below_min_notional:
                deferred_accumulation = _deferred_accumulation_match(
                    current_row=raw_row,
                    current_date=current_date,
                    history_rows=history_rows,
                    config=policy_config,
                )
                keep = False
                reasons.append("below_min_notional")
            if notional < policy_config.reversal_notional:
                history_match = _history_match(
                    current_row=raw_row,
                    current_date=current_date,
                    history_rows=history_rows,
                    config=policy_config,
                )
                if history_match is not None:
                    keep = False
                    reasons.append("adjacent_reversal_cooldown")

        decision = {
            "raw_index": index,
            "symbol": symbol,
            "action": action,
            "shares": shares,
            "estimated_value": notional,
            "estimated_fee": _estimate_fee(notional, policy_config),
            "decision": "keep" if keep else "defer",
            "reasons": reasons,
            "forced_exit_exempt": forced_exit,
            "history_match": history_match,
            "deferred_accumulation": deferred_accumulation,
        }
        decisions.append(decision)

        if keep:
            actionable_order = _normalize_order(order)
            actionable_orders.append(actionable_order if isinstance(order, dict) else order)
            continue

        deferred_row = dict(raw_row)
        deferred_row["execution_policy_decision"] = "defer"
        deferred_row["defer_reason"] = reasons[0] if reasons else "execution_policy_deferred"
        deferred_row["defer_reasons"] = list(reasons)
        deferred_row["estimated_fee"] = decision["estimated_fee"]
        deferred_row["history_match"] = history_match
        deferred_row["deferred_accumulation"] = deferred_accumulation
        deferred_orders.append(deferred_row)

    actionable_rows = [_normalize_order(order) for order in actionable_orders]
    for index, row in enumerate(actionable_rows):
        row.setdefault("raw_index", index)

    return {
        "orders": actionable_orders,
        "raw_orders": raw_orders,
        "deferred_orders": deferred_orders,
        "decisions": decisions,
        "execution_policy": _build_summary(
            config=policy_config,
            strategy_id=strategy_id,
            raw_orders=raw_orders,
            actionable_rows=actionable_rows,
            deferred_orders=deferred_orders,
            decisions=decisions,
            history_count=len(history_rows),
        ),
    }


def _build_summary(
    *,
    config: ExecutionPolicyConfig,
    strategy_id: str | None,
    raw_orders: Sequence[dict[str, Any]],
    actionable_rows: Sequence[dict[str, Any]],
    deferred_orders: Sequence[dict[str, Any]],
    decisions: Sequence[dict[str, Any]],
    history_count: int,
) -> dict[str, Any]:
    reason_counts: dict[str, int] = {}
    all_reason_counts: dict[str, int] = {}
    risk_exit_exempt_count = 0
    deferred_accumulation_observation_count = 0
    deferred_accumulation_threshold_met_count = 0
    for decision in decisions:
        if decision.get("forced_exit_exempt"):
            risk_exit_exempt_count += 1
        if decision.get("deferred_accumulation"):
            deferred_accumulation_observation_count += 1
            if (decision.get("deferred_accumulation") or {}).get("threshold_met"):
                deferred_accumulation_threshold_met_count += 1
        reasons = list(decision.get("reasons") or [])
        if reasons:
            reason_counts[reasons[0]] = reason_counts.get(reasons[0], 0) + 1
        for reason in reasons:
            all_reason_counts[reason] = all_reason_counts.get(reason, 0) + 1

    return {
        "version": POLICY_VERSION,
        "enabled": config.enabled,
        "strategy_id": strategy_id,
        "config": config.to_dict(),
        "raw_order_count": len(raw_orders),
        "actionable_order_count": len(actionable_rows),
        "deferred_order_count": len(deferred_orders),
        "history_order_count": history_count,
        "risk_exit_exempt_count": risk_exit_exempt_count,
        "estimated_raw_value": sum(_row_notional(row) for row in raw_orders),
        "estimated_actionable_value": sum(_row_notional(row) for row in actionable_rows),
        "estimated_deferred_value": sum(_row_notional(row) for row in deferred_orders),
        "estimated_raw_fee": sum(_estimate_fee(_row_notional(row), config) for row in raw_orders),
        "estimated_actionable_fee": sum(
            _estimate_fee(_row_notional(row), config) for row in actionable_rows
        ),
        "estimated_deferred_fee": sum(
            _estimate_fee(_row_notional(row), config) for row in deferred_orders
        ),
        "deferred_accumulation_observation_count": deferred_accumulation_observation_count,
        "deferred_accumulation_threshold_met_count": deferred_accumulation_threshold_met_count,
        "defer_reason_counts": reason_counts,
        "defer_all_reason_counts": all_reason_counts,
    }


def filter_target_portfolio_for_actionable_orders(
    target_portfolio: dict[str, Any] | None,
    actionable_orders: Iterable[Any],
) -> dict[str, Any]:
    target = {
        "to_buy": list((target_portfolio or {}).get("to_buy") or []),
        "to_sell": list((target_portfolio or {}).get("to_sell") or []),
        "to_hold": list((target_portfolio or {}).get("to_hold") or []),
        "target_positions": dict((target_portfolio or {}).get("target_positions") or {}),
    }
    actionable_keys: set[tuple[str, str]] = set()
    for order in actionable_orders:
        row = _normalize_order(order)
        symbol = _normalize_symbol(row)
        action = _normalize_action(row)
        if symbol and action:
            actionable_keys.add((symbol, action))

    target["to_buy"] = [
        item
        for item in target["to_buy"]
        if (_normalize_symbol(dict(item or {})), "buy") in actionable_keys
    ]
    target["to_sell"] = [
        item
        for item in target["to_sell"]
        if (_normalize_symbol(dict(item or {})), "sell") in actionable_keys
    ]
    return target


def build_execution_policy_history_entries(
    orders: Iterable[Any],
    *,
    as_of_date: str | None,
    strategy_id: str | None = None,
    execution_status: str = "executed",
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for order in orders or []:
        row = _normalize_order(order)
        symbol = _normalize_symbol(row)
        action = _normalize_action(row)
        if not symbol or action not in {"buy", "sell"}:
            continue
        entries.append(
            {
                "strategy_id": strategy_id,
                "as_of_date": as_of_date,
                "symbol": symbol,
                "action": action,
                "shares": _row_shares(row),
                "estimated_value": _row_notional(row),
                "reason": str(row.get("reason") or ""),
                "execution_status": execution_status,
                "execution_policy_decision": row.get("execution_policy_decision"),
                "defer_reason": row.get("defer_reason"),
                "defer_reasons": list(row.get("defer_reasons") or []),
            }
        )
    return entries


def merge_execution_policy_history(
    existing: Iterable[Any] | None,
    new_entries: Iterable[Any],
    *,
    max_entries: int = 200,
) -> list[dict[str, Any]]:
    rows = [_normalize_order(row) for row in list(existing or [])]
    incoming = [_normalize_order(row) for row in list(new_entries or [])]
    executed_keys = {
        (
            str(row.get("strategy_id") or ""),
            _normalize_symbol(row),
            _normalize_action(row),
        )
        for row in incoming
        if _history_row_is_executed(row)
    }
    if executed_keys:
        rows = [
            row
            for row in rows
            if not (
                _history_row_is_deferred(row)
                and (
                    str(row.get("strategy_id") or ""),
                    _normalize_symbol(row),
                    _normalize_action(row),
                )
                in executed_keys
            )
        ]
    rows.extend(incoming)
    keyed: dict[tuple[str, str, str, str, int], dict[str, Any]] = {}
    for row in rows:
        key = (
            str(row.get("strategy_id") or ""),
            str(row.get("as_of_date") or ""),
            _normalize_symbol(row),
            _normalize_action(row),
            _row_shares(row),
        )
        keyed[key] = row
    sorted_rows = sorted(
        keyed.values(),
        key=lambda row: (str(row.get("as_of_date") or ""), _normalize_symbol(row)),
        reverse=True,
    )
    return sorted_rows[:max_entries]


__all__ = [
    "ExecutionPolicyConfig",
    "apply_daily_signal_execution_policy",
    "build_execution_policy_history_entries",
    "filter_target_portfolio_for_actionable_orders",
    "merge_execution_policy_history",
]
