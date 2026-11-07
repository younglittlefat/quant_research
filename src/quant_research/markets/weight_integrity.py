from __future__ import annotations

import hashlib

import json

import math
import numpy as np

from collections import OrderedDict
from collections.abc import Iterable, Mapping, Sequence

from dataclasses import dataclass

from typing import Any

import pandas as pd

# EP-2: a result that depends only on admitted inputs is derived once per process per exact
# content (keyed by content fingerprints, never by object, name or path). Mutable results are
# handed out as copies, so no account can change what the next account receives. Each kind
# keeps only its few most recent entries.
_INVARIANTS: dict[str, OrderedDict] = {}
_INVARIANT_LIMITS = {'locked_valuation': 2, 'valuation_market': 2, 'share_exchange_prices': 2,
                     'share_exchange_marks': 4, 'target_coverage': 24}


def content_identity(frame: pd.DataFrame) -> str:
    """Values, index, column names and dtypes of one frame."""
    return hashlib.sha256(pd.util.hash_pandas_object(frame, index=True).values.tobytes()
        + str(list(zip(frame.columns, frame.dtypes.astype(str)))).encode()).hexdigest()


def clear_invariant_cache() -> None:
    _INVARIANTS.clear()


def invariant(kind: str, key: Any, build):
    cache = _INVARIANTS.setdefault(kind, OrderedDict())
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    value = cache[key] = build()
    while len(cache) > _INVARIANT_LIMITS[kind]:
        cache.popitem(last=False)
    return value

EXECUTION_CONTRACT_SCHEMA_VERSION = "execution_contract.v1"

EXECUTION_INTEGRITY_SCHEMA_VERSION = "execution_integrity.v1"

EXECUTION_INTEGRITY_REFERENCE_DOC = (
    "requirement_docs/07_engineering_refactor/"
    "20260720_eng_req_cross_lane_backtest_execution_integrity_and_base_reconciliation_harness.md"
)

FORMAL_EXECUTION_POLICY_LEVELS = frozenset(
    {"formal", "promotion", "tradeable", "paper", "live"}
)

class ExecutionIntegrityError(ValueError):
    """Structured fail-closed error for execution-integrity violations."""

    def __init__(self, code: str, message: str, **details: Any) -> None:
        self.code = str(code)
        self.details = details
        suffix = f"; details={details}" if details else ""
        super().__init__(f"{self.code}: {message}{suffix}")

@dataclass(frozen=True)
class ReconciliationTolerance:
    absolute_currency: float = 0.01
    relative_nav: float = 1e-8
    quantity: float = 1e-10

    def nav_tolerance(self, nav: float) -> float:
        return max(self.absolute_currency, abs(float(nav)) * self.relative_nav)

def _json_default(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"unsupported execution-contract value: {type(value).__name__}")

def canonical_payload_hash(payload: Mapping[str, Any]) -> str:
    normalized = json.dumps(
        dict(payload),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        default=_json_default,
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

def symbol_union_hash(symbols: Iterable[str]) -> str:
    return canonical_payload_hash({"symbols": sorted({str(symbol) for symbol in symbols})})

def frame_fingerprint(frame: pd.DataFrame, *, columns: Sequence[str]) -> str:
    _require_columns(frame, columns, frame_name="fingerprint_frame")
    normalized = frame.loc[:, list(columns)].copy()
    normalized.sort_values(list(columns), inplace=True, kind="mergesort")
    normalized.reset_index(drop=True, inplace=True)
    digest = hashlib.sha256()
    digest.update("|".join(columns).encode("utf-8"))
    digest.update(pd.util.hash_pandas_object(normalized, index=False).values.tobytes())
    return digest.hexdigest()

def build_execution_contract(
    *,
    lane_id: str,
    asset_class: str,
    execution_engine_name: str,
    execution_engine_version: str,
    formation_clock: str,
    execution_clock: str,
    valuation_clock: str,
    calendar_id: str,
    target_schema_version: str,
    required_price_fields: Sequence[str],
    missing_execution_price_policy: str,
    missing_valuation_price_policy: str,
    cash_policy: str,
    lot_policy: str,
    cost_model: Mapping[str, Any],
    intended_symbols: Iterable[str],
    source_watermarks: Mapping[str, Any] | None = None,
    execution_panel_fingerprint: str | None = None,
    valuation_panel_fingerprint: str | None = None,
    corporate_action_policy: str = "adapter_declared",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": EXECUTION_CONTRACT_SCHEMA_VERSION,
        "lane_id": str(lane_id),
        "asset_class": str(asset_class),
        "execution_engine": {
            "name": str(execution_engine_name),
            "version": str(execution_engine_version),
        },
        "formation_clock": str(formation_clock),
        "execution_clock": str(execution_clock),
        "valuation_clock": str(valuation_clock),
        "calendar_id": str(calendar_id),
        "target_schema_version": str(target_schema_version),
        "required_price_fields": sorted({str(field) for field in required_price_fields}),
        "missing_execution_price_policy": str(missing_execution_price_policy),
        "missing_valuation_price_policy": str(missing_valuation_price_policy),
        "cash_policy": str(cash_policy),
        "lot_policy": str(lot_policy),
        "cost_model": dict(cost_model),
        "corporate_action_policy": str(corporate_action_policy),
        "intended_universe_hash": symbol_union_hash(intended_symbols),
        "source_watermarks": dict(source_watermarks or {}),
        "execution_panel_fingerprint": execution_panel_fingerprint,
        "valuation_panel_fingerprint": valuation_panel_fingerprint,
    }
    payload["contract_hash"] = canonical_payload_hash(payload)
    return payload

def validate_execution_contract_hash(contract: Mapping[str, Any]) -> dict[str, Any]:
    payload = dict(contract)
    declared = str(payload.pop("contract_hash", ""))
    actual = canonical_payload_hash(payload)
    return {
        "status": "passed" if declared == actual and bool(declared) else "failed",
        "declared_contract_hash": declared or None,
        "actual_contract_hash": actual,
    }

BASE_PARITY_SHARED_FIELDS = (
    "asset_class",
    "execution_engine",
    "formation_clock",
    "execution_clock",
    "valuation_clock",
    "calendar_id",
    "required_price_fields",
    "missing_execution_price_policy",
    "missing_valuation_price_policy",
    "cash_policy",
    "lot_policy",
    "cost_model",
    "corporate_action_policy",
    "source_watermarks",
    "execution_panel_fingerprint",
    "valuation_panel_fingerprint",
)

def _require_columns(frame: pd.DataFrame, columns: Sequence[str], *, frame_name: str) -> None:
    missing = [column for column in columns if column not in frame]
    if missing:
        raise ExecutionIntegrityError(
            "EXECUTION_FRAME_SCHEMA_MISSING",
            f"{frame_name} is missing required columns",
            frame_name=frame_name,
            missing_columns=missing,
        )

def validate_target_weight_contract(
    targets: pd.DataFrame,
    *,
    formation_date_column: str = "formation_date",
    target_weight_column: str = "target_weight",
    allow_short: bool = False,
    allow_leverage: bool = False,
    allow_implicit_cash: bool = True,
    tolerance: float = 1e-10,
) -> dict[str, Any]:
    _require_columns(
        targets,
        (formation_date_column, target_weight_column),
        frame_name="targets",
    )
    frame = targets.copy()
    frame[formation_date_column] = pd.to_datetime(
        frame[formation_date_column], errors="coerce"
    )
    weights = pd.to_numeric(frame[target_weight_column], errors="coerce")
    if frame[formation_date_column].isna().any() or weights.isna().any():
        raise ExecutionIntegrityError(
            "TARGET_WEIGHT_INVALID",
            "target dates or weights contain invalid values",
        )
    if not weights.map(math.isfinite).all():
        raise ExecutionIntegrityError(
            "TARGET_WEIGHT_INVALID",
            "target weights contain non-finite values",
        )
    frame[target_weight_column] = weights
    rows = []
    for formation, group in frame.groupby(formation_date_column, sort=True):
        total = float(group[target_weight_column].sum())
        gross = float(group[target_weight_column].abs().sum())
        minimum = float(group[target_weight_column].min())
        if not allow_short and minimum < -tolerance:
            raise ExecutionIntegrityError(
                "TARGET_WEIGHT_CONTRACT_BROKEN",
                "negative weights require an explicit short-selling policy",
                formation_date=pd.Timestamp(formation).strftime("%Y-%m-%d"),
                minimum_weight=minimum,
            )
        if not allow_leverage and gross > 1.0 + tolerance:
            raise ExecutionIntegrityError(
                "TARGET_WEIGHT_CONTRACT_BROKEN",
                "gross target exposure exceeds one without a leverage policy",
                formation_date=pd.Timestamp(formation).strftime("%Y-%m-%d"),
                gross_weight=gross,
            )
        if not allow_implicit_cash and abs(total - 1.0) > tolerance:
            raise ExecutionIntegrityError(
                "TARGET_WEIGHT_CONTRACT_BROKEN",
                "target weights do not sum to one and implicit cash is disabled",
                formation_date=pd.Timestamp(formation).strftime("%Y-%m-%d"),
                total_weight=total,
            )
        rows.append(
            {
                "formation_date": pd.Timestamp(formation),
                "net_weight": total,
                "gross_weight": gross,
                "implicit_cash_weight": 1.0 - total if allow_implicit_cash else 0.0,
            }
        )
    return {
        "status": "passed",
        "formation_count": len(rows),
        "allow_short": allow_short,
        "allow_leverage": allow_leverage,
        "allow_implicit_cash": allow_implicit_cash,
        "rows": rows,
    }

def _numeric_scalar(value: Any) -> Any:
    """``pd.to_numeric(pd.Series([value]), errors='coerce').iloc[0]`` without a Series for numbers."""
    if isinstance(value, (float, np.floating)) or (
            isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))):
        return value
    return pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]


def validate_target_execution_coverage(
    prices: pd.DataFrame,
    targets: pd.DataFrame,
    *,
    required_fields: Sequence[str] = ("open",),
    formation_date_column: str = "formation_date",
    trade_date_column: str = "trade_date",
    symbol_column: str = "ts_code",
    target_weight_column: str = "target_weight",
    weight_tolerance: float = 1e-12,
    strict: bool = True,
    rejected_orders: pd.DataFrame | None = None,
    missing_execution_price_policy: str = "fail",
) -> dict[str, Any]:
    _require_columns(
        prices,
        (trade_date_column, symbol_column, *required_fields),
        frame_name="prices",
    )
    _require_columns(
        targets,
        (formation_date_column, symbol_column, target_weight_column),
        frame_name="targets",
    )
    price = prices.copy()
    target = targets.copy()
    price[trade_date_column] = pd.to_datetime(price[trade_date_column], errors="coerce")
    target[formation_date_column] = pd.to_datetime(
        target[formation_date_column], errors="coerce"
    )
    if price[trade_date_column].isna().any() or target[formation_date_column].isna().any():
        raise ExecutionIntegrityError(
            "EXECUTION_DATE_INVALID",
            "price or target dates contain invalid values",
        )
    price_keys = [trade_date_column, symbol_column]
    target_keys = [formation_date_column, symbol_column]
    if price.duplicated(price_keys).any():
        raise ExecutionIntegrityError(
            "EXECUTION_PANEL_DUPLICATE_KEY",
            "prices contain duplicate date-symbol keys",
        )
    if target.duplicated(target_keys).any():
        raise ExecutionIntegrityError(
            "TARGET_LEDGER_DUPLICATE_KEY",
            "targets contain duplicate formation-symbol keys",
        )

    calendar = pd.Index(sorted(pd.Timestamp(day) for day in price[trade_date_column].unique()))
    # Keys are unique (checked above): locate (session, symbol) rows only for the execution
    # sessions actually needed and read the same scalars the former MultiIndex lookup
    # returned (EP-3).
    rows_by_session = price.groupby(trade_date_column, sort=False).indices
    symbol_values = price[symbol_column].to_numpy()
    field_values = {field: price[field].array for field in required_fields if field in price}
    located: dict[pd.Timestamp, dict[Any, int]] = {}

    def row_of(session, symbol):
        table = located.get(session)
        if table is None:
            rows = rows_by_session.get(session)
            table = located[session] = {} if rows is None else dict(zip(symbol_values[rows].tolist(), rows.tolist()))
        return table.get(symbol)
    rejected: set[tuple[pd.Timestamp, str]] = set()
    if missing_execution_price_policy == "do_not_trade" and rejected_orders is not None:
        _require_columns(rejected_orders, (trade_date_column, symbol_column, "status",
                         "fill_quantity", "cost", "rejection_reason"), frame_name="rejected_orders")
        for (day, symbol), orders in rejected_orders.groupby([trade_date_column, symbol_column]):
            # A genuine rejected target has no fill or fee in ANY associated order.
            quantity = pd.to_numeric(orders.fill_quantity, errors="coerce")
            costs = pd.to_numeric(orders.cost, errors="coerce")
            if (orders.status.eq("not_filled").all() and quantity.eq(0).all() and costs.eq(0).all()
                and orders.rejection_reason.eq("missing_quote").all()):
                rejected.add((pd.Timestamp(day), str(symbol)))
    audit_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    numeric_weights = pd.to_numeric(target[target_weight_column], errors="coerce")
    if numeric_weights.isna().any() or not numeric_weights.map(math.isfinite).all():
        raise ExecutionIntegrityError(
            "TARGET_WEIGHT_INVALID",
            "target weights contain non-numeric values",
        )
    target[target_weight_column] = numeric_weights
    active = target[numeric_weights.abs() > weight_tolerance]
    execution_dates_by_formation: dict[pd.Timestamp, pd.Timestamp] = {}
    for formation_value, group in active.groupby(formation_date_column, sort=True):
        formation = pd.Timestamp(formation_value)
        position = int(calendar.searchsorted(formation, side="right"))
        execution_date = pd.Timestamp(calendar[position]) if position < len(calendar) else None
        if execution_date is not None and execution_date in execution_dates_by_formation.values():
            raise ExecutionIntegrityError(
                "MULTIPLE_FORMATIONS_SHARE_EXECUTION_DATE",
                "multiple formations map to one execution date",
                execution_date=execution_date.strftime("%Y-%m-%d"),
            )
        if execution_date is not None:
            execution_dates_by_formation[formation] = execution_date
        for row in group.itertuples(index=False):
            symbol = str(getattr(row, symbol_column))
            weight = float(getattr(row, target_weight_column))
            position = row_of(execution_date, symbol) if execution_date is not None else None
            for field in required_fields:
                covered = False
                actual_value: Any = None
                if position is not None:
                    actual_value = field_values[field][position]
                    numeric = _numeric_scalar(actual_value)
                    covered = bool(pd.notna(numeric) and math.isfinite(float(numeric)))
                    if field in {"open", "close", "execution_price", "valuation_price"}:
                        covered = covered and float(numeric) > 0
                audit = {
                    "formation_date": formation,
                    "execution_date": execution_date,
                    "ts_code": symbol,
                    "target_weight": weight,
                    "field": str(field),
                    "covered": covered,
                    "actual_value": actual_value,
                    "quote_covered": covered,
                    "resolution": "quote" if covered else "missing",
                }
                if not covered and (execution_date, symbol) in rejected:
                    audit.update(covered=True, resolution="rejected_missing_quote")
                audit_rows.append(audit)
                if not audit["covered"]:
                    missing_rows.append(audit)

    required_count = len(audit_rows)
    covered_count = sum(1 for row in audit_rows if row["covered"])
    coverage = covered_count / required_count if required_count else 1.0
    result = {
        "status": "failed" if missing_rows else "passed",
        "required_count": required_count,
        "covered_count": covered_count,
        "quoted_count": sum(row["quote_covered"] for row in audit_rows),
        "rejected_missing_quote_count": sum(
            row["resolution"] == "rejected_missing_quote" for row in audit_rows),
        "target_execution_coverage_min": coverage,
        "orphan_target_count": len(
            {(row["formation_date"], row["ts_code"]) for row in missing_rows}
        ),
        "audit_rows": audit_rows,
        "missing_rows": missing_rows,
    }
    if strict and missing_rows:
        first = missing_rows[0]
        raise ExecutionIntegrityError(
            "TARGET_SYMBOL_MISSING_EXECUTION_PANEL",
            "target symbol lacks its required next-execution quote",
            formation_date=pd.Timestamp(first["formation_date"]).strftime("%Y-%m-%d"),
            execution_date=(
                pd.Timestamp(first["execution_date"]).strftime("%Y-%m-%d")
                if first["execution_date"] is not None
                else None
            ),
            symbol=first["ts_code"],
            target_weight=first["target_weight"],
            field=first["field"],
            missing_count=len(missing_rows),
        )
    return result

def require_position_price_coverage(
    rows: pd.DataFrame,
    positions: Mapping[str, float],
    *,
    price_field: str,
    trade_date: pd.Timestamp,
    quantity_tolerance: float = 1e-12,
) -> dict[str, Any]:
    return require_indexed_position_coverage(position_coverage_index(rows, (price_field,)), positions,
                                             price_field=price_field, trade_date=trade_date,
                                             quantity_tolerance=quantity_tolerance)


def position_coverage_index(rows: pd.DataFrame, fields: Sequence[str]) -> dict[str, Any]:
    """One session's symbols and the symbols whose mark fails the holding coverage rule.

    A valid mark is numeric, finite and positive, or zero for a formally delisted row. The
    rule is evaluated once per session and field instead of once per check (EP-3)."""
    invalid = {}
    for field in fields:
        if field not in rows:
            continue
        values = pd.to_numeric(rows[field], errors='coerce')
        zero_recovery = values.eq(0) & (rows['is_delisted'].fillna(False).astype(bool) if 'is_delisted' in rows else False)
        valid = values.notna() & values.map(math.isfinite) & (values.gt(0)|zero_recovery)
        invalid[field] = frozenset(values.index[~valid].tolist())
    return {'symbols': frozenset(rows.index), 'invalid': invalid,
            'rows': rows if rows.index.has_duplicates else None}


def require_indexed_position_coverage(
    index: Mapping[str, Any],
    positions: Mapping[str, float],
    *,
    price_field: str,
    trade_date: pd.Timestamp,
    quantity_tolerance: float = 1e-12,
) -> dict[str, Any]:
    if price_field not in index['invalid']:
        raise ExecutionIntegrityError(
            "HOLDING_SYMBOL_MISSING_VALUATION_PANEL",
            "valuation frame lacks the required price field",
            trade_date=pd.Timestamp(trade_date).strftime("%Y-%m-%d"),
            field=price_field,
        )
    required = [
        str(symbol)
        for symbol, quantity in positions.items()
        if abs(float(quantity)) > quantity_tolerance
    ]
    missing = [symbol for symbol in required if symbol not in index['symbols']]
    if index['rows'] is not None:
        # A repeated symbol in one session keeps the original per-row reporting.
        rows = index['rows']
        present = [symbol for symbol in required if symbol in rows.index]
        values = pd.to_numeric(rows.loc[present,price_field],errors='coerce')
        zero_recovery = values.eq(0) & (rows.loc[present,'is_delisted'].fillna(False).astype(bool) if 'is_delisted' in rows else False)
        valid = values.notna() & values.map(math.isfinite) & (values.gt(0)|zero_recovery)
        missing.extend(values.index[~valid].tolist())
    else:
        bad = index['invalid'][price_field]
        missing.extend(symbol for symbol in required if symbol in index['symbols'] and symbol in bad)
    if missing:
        raise ExecutionIntegrityError(
            "HOLDING_SYMBOL_MISSING_VALUATION_PANEL",
            "held symbols lack required valuation prices",
            trade_date=pd.Timestamp(trade_date).strftime("%Y-%m-%d"),
            field=price_field,
            symbols=sorted(missing),
        )
    return {
        "status": "passed",
        "trade_date": pd.Timestamp(trade_date),
        "field": price_field,
        "required_count": len(required),
        "covered_count": len(required),
        "coverage": 1.0,
    }

def reconcile_portfolio_accounting(
    ledger: pd.DataFrame,
    *,
    tolerance: ReconciliationTolerance | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    required = (
        "trade_date",
        "cash_before",
        "signed_fill_notional",
        "cost",
        "cash_after",
        "market_value",
        "reported_nav",
    )
    _require_columns(ledger, required, frame_name="portfolio_reconciliation")
    tol = tolerance or ReconciliationTolerance()
    result = ledger.copy()
    for column in required[1:]:
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any() or not result[column].map(math.isfinite).all():
            raise ExecutionIntegrityError(
                "PORTFOLIO_RECONCILIATION_VALUE_INVALID",
                "portfolio reconciliation contains invalid numeric values",
                column=column,
            )
    for optional in ("external_cashflow", "settlement_cashflow", "receivables", "liabilities"):
        if optional not in result:
            result[optional] = 0.0
        result[optional] = pd.to_numeric(result[optional], errors="coerce").fillna(0.0)
    result["reconstructed_cash"] = (
        result["cash_before"]
        - result["signed_fill_notional"]
        - result["cost"]
        + result["external_cashflow"]
        + result["settlement_cashflow"]
    )
    result["cash_residual"] = result["cash_after"] - result["reconstructed_cash"]
    result["reconstructed_nav"] = (
        result["cash_after"]
        + result["market_value"]
        + result["receivables"]
        - result["liabilities"]
    )
    result["nav_residual"] = result["reported_nav"] - result["reconstructed_nav"]
    result["nav_tolerance"] = result["reported_nav"].map(tol.nav_tolerance)
    cash_failed = result["cash_residual"].abs() > tol.absolute_currency
    nav_failed = result["nav_residual"].abs() > result["nav_tolerance"]
    status = "failed" if cash_failed.any() or nav_failed.any() else "passed"
    summary = {
        "status": status,
        "row_count": len(result),
        "max_abs_unexplained_cash": float(result["cash_residual"].abs().max())
        if len(result)
        else 0.0,
        "max_abs_nav_residual": float(result["nav_residual"].abs().max())
        if len(result)
        else 0.0,
        "cash_tolerance": tol.absolute_currency,
        "max_nav_tolerance": float(result["nav_tolerance"].max()) if len(result) else 0.0,
        "cash_failure_count": int(cash_failed.sum()),
        "nav_failure_count": int(nav_failed.sum()),
    }
    if status == "failed":
        raise ExecutionIntegrityError(
            "PORTFOLIO_ACCOUNTING_RECONCILIATION_BROKEN",
            "cash or NAV cannot be reconstructed from the execution ledger",
            **summary,
        )
    return result, summary

def reconcile_position_accounting(
    ledger: pd.DataFrame,
    *,
    quantity_tolerance: float = 1e-10,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    required = (
        "trade_date",
        "ts_code",
        "position_before",
        "fill_quantity",
        "position_after",
    )
    _require_columns(ledger, required, frame_name="position_reconciliation")
    result = ledger.copy()
    for column in ("position_before", "fill_quantity", "position_after"):
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any() or not result[column].map(math.isfinite).all():
            raise ExecutionIntegrityError(
                "POSITION_RECONCILIATION_VALUE_INVALID",
                "position reconciliation contains invalid numeric values",
                column=column,
            )
    if "position_adjustment" not in result:
        result["position_adjustment"] = 0.0
    result["position_adjustment"] = pd.to_numeric(
        result["position_adjustment"], errors="coerce"
    ).fillna(0.0)
    result["reconstructed_position"] = (
        result["position_before"]
        + result["fill_quantity"]
        + result["position_adjustment"]
    )
    result["position_residual"] = (
        result["position_after"] - result["reconstructed_position"]
    )
    failed = result["position_residual"].abs() > float(quantity_tolerance)
    summary = {
        "status": "failed" if failed.any() else "passed",
        "row_count": len(result),
        "max_abs_position_residual": float(result["position_residual"].abs().max())
        if len(result)
        else 0.0,
        "quantity_tolerance": float(quantity_tolerance),
        "failure_count": int(failed.sum()),
    }
    if failed.any():
        first = result.loc[failed].iloc[0]
        raise ExecutionIntegrityError(
            "POSITION_CONSERVATION_BROKEN",
            "positions cannot be reconstructed from fills and adjustments",
            trade_date=str(first["trade_date"]),
            symbol=str(first["ts_code"]),
            residual=float(first["position_residual"]),
        )
    return result, summary


def validate_share_exchange_marks(prices: pd.DataFrame, events) -> dict[str, Any]:
    """Independently check source-bound locked marks and release-unit mapping.

    The result depends only on the price view and the frozen events, so a process checks each
    exact content once (EP-2); every account still receives the check's own result."""
    events = tuple(events)
    try:
        key = (content_identity(prices), events)
        hash(key)
    except TypeError:  # unhashable event records: check directly
        return _validate_share_exchange_marks(prices, events)
    return dict(invariant('share_exchange_marks', key, lambda: _validate_share_exchange_marks(prices, events)))


def _validate_share_exchange_marks(prices: pd.DataFrame, events) -> dict[str, Any]:
    _require_columns(prices, ('trade_date', 'ts_code', 'open', 'close', 'is_suspended', 'is_delisted'), frame_name='exchange_prices')
    dates = pd.to_datetime(prices.trade_date)
    calendar = pd.DatetimeIndex(sorted(dates.unique()))
    checked = 0
    for e in events:
        old = prices.loc[prices.ts_code.eq(e.old_symbol)].copy()
        old['trade_date'] = pd.to_datetime(old.trade_date)
        old = old.set_index('trade_date')
        active = calendar[calendar >= pd.Timestamp(e.effective_date)]
        if old.index.has_duplicates or not active.isin(old.index).all():
            raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_AUDIT', 'old rights coverage differs', event_id=e.event_id)
        if not active.empty and (not old.loc[active, 'is_suspended'].eq(True).all() or not old.loc[active, 'is_delisted'].eq(False).all()):
            raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_AUDIT', 'old rights must remain nontradable positive marks', event_id=e.event_id)
        locked_mark = getattr(e, 'pre_release_old_adjusted_mark', None)
        locked = active[active < pd.Timestamp(e.release_date)] if locked_mark is not None else pd.DatetimeIndex([])
        if len(locked):
            for field in ('open', 'close'):
                values = pd.to_numeric(old.loc[locked, field], errors='coerce')
                if not np.isfinite(values).all() or not np.allclose(values, locked_mark, rtol=0, atol=1e-12):
                    raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_AUDIT', 'independent locked mark differs from explicit source', event_id=e.event_id)
        mapped_dates = active[active >= pd.Timestamp(e.release_date)] if locked_mark is not None else active
        new = prices.loc[prices.ts_code.eq(e.new_symbol)].copy()
        new['trade_date'] = pd.to_datetime(new.trade_date)
        new = new.set_index('trade_date')
        if new.index.has_duplicates or not mapped_dates.isin(new.index).all():
            raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_AUDIT', 'successor mark coverage differs', event_id=e.event_id)
        for field in ('open', 'close'):
            incoming = pd.to_numeric(new.loc[mapped_dates, field], errors='coerce')
            actual = pd.to_numeric(old.loc[mapped_dates, field], errors='coerce')
            if (not np.isfinite(incoming).all() or not incoming.gt(0).all() or not np.isfinite(actual).all() or
                    not np.allclose(actual, incoming * e.unit_ratio, rtol=1e-12, atol=1e-10)):
                raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_AUDIT', 'release mark/unit mapping differs', event_id=e.event_id)
        checked += len(active)
    return {'status': 'passed', 'events': len(events), 'checked_event_sessions': checked}


def validate_noncash_transfers(rows: pd.DataFrame) -> dict[str, Any]:
    """An admitted exchange moves value between symbols, never cash or profit."""
    if rows.empty:
        return {'status': 'not_applicable', 'events': 0}
    _require_columns(rows, ('trade_date', 'event_id', 'ts_code', 'position_adjustment',
                            'noncash_transfer_cny', 'cash_delta'), frame_name='noncash_transfers')
    values = rows[['position_adjustment', 'noncash_transfer_cny', 'cash_delta']].apply(pd.to_numeric, errors='coerce')
    if values.isna().any().any() or not values.map(math.isfinite).all().all():
        raise ExecutionIntegrityError('NONCASH_TRANSFER_INVALID', 'nonfinite exchange adjustment')
    grouped = rows.groupby(['trade_date', 'event_id'])
    if (values.cash_delta.ne(0).any() or grouped.ts_code.nunique().ne(2).any() or
            grouped.noncash_transfer_cny.sum().abs().gt(.01).any()):
        raise ExecutionIntegrityError('NONCASH_TRANSFER_UNBALANCED', 'exchange must conserve value and cash')
    return {'status': 'passed', 'events': grouped.ngroups, 'max_value_residual': float(grouped.noncash_transfer_cny.sum().abs().max()), 'cash_delta': 0.0}

def build_execution_integrity_summary(
    *,
    execution_contract: Mapping[str, Any],
    target_coverage: Mapping[str, Any],
    valuation_coverage_min: float,
    order_audit: Mapping[str, Any],
    accounting_audit: Mapping[str, Any],
    position_audit: Mapping[str, Any] | None = None,
    base_candidate_parity: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    parity_status = (
        str(base_candidate_parity.get("status"))
        if isinstance(base_candidate_parity, Mapping)
        else "not_applicable"
    )
    blockers = []
    checks = {
        "execution_contract_hash": validate_execution_contract_hash(execution_contract),
        "target_coverage": dict(target_coverage),
        "order_audit": dict(order_audit),
        "position_audit": dict(position_audit or {"status": "not_applicable"}),
        "accounting_audit": dict(accounting_audit),
    }
    if checks["execution_contract_hash"]["status"] != "passed":
        blockers.append("execution_contract_hash")
    if str(target_coverage.get("status")) != "passed":
        blockers.append("target_execution_coverage")
    if float(valuation_coverage_min) < 1.0:
        blockers.append("holding_valuation_coverage")
    order_status = str(order_audit.get("status"))
    if order_status not in {"passed", "not_applicable"}:
        blockers.append("order_reconciliation")
    position_status = str(checks["position_audit"].get("status"))
    if position_status not in {"passed", "not_applicable"}:
        blockers.append("position_reconciliation")
    if str(accounting_audit.get("status")) != "passed":
        blockers.append("portfolio_accounting")
    if parity_status not in {"passed", "not_applicable"}:
        blockers.append("base_candidate_execution_parity")
    return {
        "schema_version": EXECUTION_INTEGRITY_SCHEMA_VERSION,
        "status": "failed" if blockers else "passed",
        "contract_hash": execution_contract.get("contract_hash"),
        "target_execution_coverage_min": float(
            target_coverage.get("target_execution_coverage_min", 0.0)
        ),
        "holding_valuation_coverage_min": float(valuation_coverage_min),
        "orphan_target_count": int(target_coverage.get("orphan_target_count", 0)),
        "max_abs_nav_residual": float(accounting_audit.get("max_abs_nav_residual", 0.0)),
        "max_abs_unexplained_cash": float(
            accounting_audit.get("max_abs_unexplained_cash", 0.0)
        ),
        "nav_residual_tolerance": float(
            accounting_audit.get("max_nav_tolerance", 0.0)
        ),
        "cash_residual_tolerance": float(
            accounting_audit.get("cash_tolerance", 0.0)
        ),
        "base_candidate_parity": parity_status,
        "blockers": blockers,
        "checks": checks,
        "reference_doc": EXECUTION_INTEGRITY_REFERENCE_DOC,
    }
