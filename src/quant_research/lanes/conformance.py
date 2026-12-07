"""Read-only engineering probes on the lane's native formation and account paths."""
from collections.abc import Mapping
from copy import copy, deepcopy
from dataclasses import dataclass
from random import Random

import pandas as pd

from quant_research.core.experiment import EvidenceError
from quant_research.core.live_selection import nomination_decision_v2
from quant_research.core.wealth import decompose_wealth_identity


_KINDS = {
    "a_share_dividend_income": "dividend",
    "adaptive_etf_rotation": "etf",
    "trend_following": "etf",
    "bank_fire_cashflow": "stock",
    "equity_market_neutral": "stock",
    "financial_sector_tactical_allocation": "fsta",
}


def check_registry_conformance(registry=None):
    if registry is None:
        from .adapters import REGISTRY as registry
    missing = registry.keys() - _KINDS.keys()
    if missing:
        raise EvidenceError("design", "missing_conformance_adapter", lanes=sorted(missing))


def conformance_adapter(lane, research_instance_or_bundle):
    """Bind a native research instance, or {research (or context), key, direction}."""
    from .adapters import REGISTRY
    check_registry_conformance()
    bundle = (research_instance_or_bundle if isinstance(research_instance_or_bundle, Mapping)
              else {"research": research_instance_or_bundle})
    research = bundle["research"] if "research" in bundle else REGISTRY[lane](lane, bundle["context"])
    if research.lane != lane or not isinstance(research, REGISTRY[lane]):
        raise ValueError(f"Research instance does not belong to {lane}")
    key = bundle["key"] if "key" in bundle else research.keys[0]
    direction = bundle.get("direction", "candidate" if _KINDS[lane] == "dividend" else 1)
    return ConformanceAdapter(research, key, direction)


@dataclass(frozen=True)
class ConformanceAdapter:
    research: object
    key: str
    direction: int | str

    def form(self, view_bundle, dates):
        """Return native (targets, details) for the requested dates, after native warm-up.

        The view supplies the lane's prepared inputs (ETF), features (stock), base
        and features (FSTA), or raw_root (dividend). None uses the bound snapshot.
        """
        research = copy(self.research)
        kind = _KINDS[research.lane]
        if kind == "etf":
            if view_bundle is not None:
                research.inputs = view_bundle.get("inputs", view_bundle)
        elif kind == "stock":
            if view_bundle is not None:
                research.features = view_bundle["features"] if isinstance(view_bundle, Mapping) else view_bundle
        elif kind == "fsta":
            research.frames = {}
            if view_bundle is not None:
                research.base = view_bundle["base"]
                if self.direction in (3, 4):
                    research.snapshot = view_bundle["snapshot"]
                else:
                    research.features = view_bundle["features"]
        else:
            from quant_research_signal_runtime.dividend_features import build, normalize_events
            raw = view_bundle["raw_root"] if view_bundle is not None else research.context.root / "input"
            if not (raw / "record_share_upper_bounds.parquet").is_file():
                raise EvidenceError("source", "missing frozen record_share_upper_bounds", root=str(raw))
            targets, _, _ = build(raw, *normalize_events(raw))
            targets["formation_date"] = pd.to_datetime(targets.formation_date)
            research.packet = {**research.packet, "targets": targets}
        targets, details = research.targets(self.key, self.direction)
        if dates is None:
            return targets, details
        selected = pd.DatetimeIndex(dates)
        def select(frame):
            index = frame["formation_date"] if "formation_date" in frame else frame.index
            return frame.loc[pd.to_datetime(index).isin(selected)].copy()
        decisions = pd.DatetimeIndex(details["decisions"])
        details = {**details, "decisions": decisions[decisions.isin(selected)], "receipt": select(details["receipt"])}
        if "trace" in details:
            details["trace"] = select(details["trace"])
        return select(targets), details

    def declared_sources(self):
        return deepcopy(self.research.sources)

    def instrument_ids(self):
        kind = _KINDS[self.research.lane]
        if kind == "etf":
            return tuple(self.research.inputs["codes"])
        if kind == "fsta":
            return tuple(self.research.prices.ts_code.unique())
        return tuple(self.research.market.codes)

    def calendar(self):
        kind = _KINDS[self.research.lane]
        if kind == "etf":
            days = self.research.inputs["calendar"]
        elif kind == "fsta":
            days = self.research.calendar
        else:
            days = self.research.market.calendar
        return days.copy(deep=True)

    def replay(self, targets):
        """Replay a native formation pair under the ordinary engineering account."""
        weights, details = targets
        if _KINDS[self.research.lane] == "etf":
            # Its native replay advances one row per trading session. Sampled
            # decisions must still execute on the actual next trading session.
            sessions = self.research.evaluation_sessions
            if not weights.index.isin(sessions).all():
                raise ValueError("Formation outside the bound ETF account calendar")
            weights = weights.reindex(sessions, method="ffill", fill_value=0.)
        ledger, _ = self.research.replay(weights, details, cost=1., delay=1, withdrawal=False, account_id=self.key)
        return ledger

    def wealth_decomposition(self, ledger):
        """Reconcile replay books or explicit wealth-period rows without rounding."""
        if not isinstance(ledger, Mapping):
            return decompose_wealth_identity(ledger)
        daily = ledger["daily_equity"].set_index("trade_date")
        def totals(frame, field):
            if frame.empty:
                return pd.Series(0., index=daily.index)
            return frame.groupby("trade_date")[field].sum().reindex(daily.index, fill_value=0.)

        rows = pd.DataFrame(index=daily.index)
        kind = _KINDS[self.research.lane]
        if kind == "etf":
            holdings = totals(ledger["holding_ledger"], "market_value_cny")
            orders = ledger["order_ledger"]
            if not orders.empty:
                orders = orders.assign(notional=orders.filled_shares * orders.execution_price)
            traded = totals(orders, "notional")
            actions = ledger["corporate_action_ledger"]
            if not actions.empty:
                actions = actions.loc[actions.phase.eq("ex_receivable")]
            rows["etf_distribution"] = totals(actions, "entitlement_cny")
            rows["fees"] = daily.commission_cny
        elif kind == "fsta":
            holdings = totals(ledger["holdings"], "market_value")
            traded = totals(ledger["trade_ledger"], "fill_notional")
            rows["fees"] = daily.cost
            rows["direct_stock_dividend"] = daily.get("segregated_claim_accrual_cny", 0.)
        else:
            holdings = totals(ledger["positions"], "market_value")
            traded = ledger["accounting"].set_index("trade_date").signed_fill_notional
            actions = ledger["corporate_actions"]
            if not actions.empty:
                ex = actions.loc[actions.phase.eq("ex_entitlement")]
                stock = ex.ts_code.isin(self.research.market.stocks)
                rows["direct_stock_dividend"] = totals(ex.loc[stock], "cash")
                rows["etf_distribution"] = totals(ex.loc[~stock], "cash")
            rows["taxes"] = totals(ledger["orders"], "dividend_tax_cny")
            rows["fees"] = daily.cost_cny - rows.taxes
            rows["withdrawals"] = daily.withdrawal_cny
        # The account starts in cash. Marked inventory change less signed buys
        # and sells includes the price effect of splits and noncash transfers.
        rows["price_pnl"] = holdings - holdings.shift(fill_value=0.) - traded
        rows["ending_wealth"] = daily.nav_cny if "nav_cny" in daily else daily.nav * self.research.initial_cash
        rows["prior_wealth"] = rows.ending_wealth.shift(fill_value=self.research.initial_cash)
        return decompose_wealth_identity(rows)


def _weights(output, *, through=None):
    """Compare native long or wide targets by (session, instrument), at full precision."""
    from quant_research_signals.model import Calculation
    if isinstance(output, Calculation):
        if len(output.targets) != 1:
            raise ValueError("Probe one native signal role at a time")
        frame = next(iter(output.targets.values()))
    else:
        frame = output[0] if isinstance(output, tuple) else output
    if "formation_date" in frame:
        if through is not None:
            frame = frame.loc[pd.to_datetime(frame.formation_date) <= through]
        if frame.target_weight.isna().any():
            raise ValueError("Missing target weight")
        frame = frame.pivot(index="formation_date", columns="ts_code", values="target_weight").fillna(0.)
    else:
        frame = frame.copy()
    frame.index = pd.DatetimeIndex(frame.index)
    if through is not None:
        frame = frame.loc[frame.index <= through]
    if frame.empty or frame.index.has_duplicates or frame.columns.has_duplicates:
        raise ValueError("Expected nonempty, uniquely indexed targets")
    return frame.sort_index().sort_index(axis=1)


def _prefix(value, day):
    """Slice dated panels and records, including each record's publication boundary."""
    if isinstance(value, Mapping):
        return {key: _prefix(item, day) for key, item in value.items()}
    if isinstance(value, pd.DatetimeIndex):
        return value[value <= day]
    if isinstance(value, (pd.Series, pd.DataFrame)) and isinstance(value.index, pd.DatetimeIndex):
        value = value.loc[value.index <= day]
    if isinstance(value, pd.DataFrame):
        for field in ("trade_date", "formation_date", "valid_from", "known_at", "available_at",
                      "ann_date", "f_ann_date"):
            if field in value:
                stamps = pd.to_datetime(value[field].astype("string"), format="mixed")
                if stamps.dt.tz is not None and day.tzinfo is None:
                    cutoff = day.tz_localize("Asia/Shanghai")
                else:
                    cutoff = day
                value = value.loc[stamps.isna() | stamps.le(cutoff)]
    return value


def u1_future_perturbation_check(form_fn, full_bundle, cutoff_date, perturb_after_fn, perturb_before_fn):
    """Callbacks (bundle, cutoff) return the perturbed inputs. Compare all prefix targets."""
    day = pd.Timestamp(cutoff_date)
    expected = _weights(form_fn(full_bundle), through=day)
    for view in (_prefix(full_bundle, day), perturb_after_fn(deepcopy(full_bundle), day)):
        pd.testing.assert_frame_equal(expected, _weights(form_fn(view), through=day), check_exact=True)
    before = perturb_before_fn(deepcopy(full_bundle), day)
    if expected.equals(_weights(form_fn(before), through=day)):
        raise AssertionError("Past perturbation failed the positive sensitivity control")


def u2_truncation_equivalence_check(form_fn, full_bundle, sample_dates, truncate_fn):
    """For each sampled decision, rerun formation on the supplied prefix only."""
    full = form_fn(full_bundle)
    days = pd.DatetimeIndex(sample_dates)
    if days.empty:
        raise ValueError("At least one decision date is required")
    for day in days:
        expected = _weights(full, through=day)
        if day not in expected.index:
            raise ValueError(f"Missing sampled decision {day}")
        actual = _weights(form_fn(truncate_fn(full_bundle, day)), through=day)
        pd.testing.assert_frame_equal(expected, actual, check_exact=True)


def u6_ticker_rename_blind_test(form_fn, bundle, rename_bundle_fn, *, seed=1964053):
    """rename_bundle_fn(bundle, old_to_blind) renames all source fields consistently.

    Supply the full input universe as a price panel, ts_code rows, bundle['prices'], or bundle['codes'].
    New identifiers are disjoint from the originals so every instrument is tested.
    """
    def universe(view):
        if isinstance(view, pd.DataFrame):
            return view.ts_code.unique() if "ts_code" in view else view.columns
        return view["codes"] if "codes" in view else view["prices"].columns
    codes = sorted(universe(bundle))
    labels = [f"blind_{i}" for i in range(len(codes))]
    if set(labels).intersection(codes) or not codes or len(set(codes)) != len(codes):
        raise ValueError("Expected unique instrument IDs distinct from blind labels")
    Random(seed).shuffle(labels)
    rename = dict(zip(codes, labels))
    original = _weights(form_fn(bundle))
    from quant_research_signals.model import SignalError
    view = rename_bundle_fn(deepcopy(bundle), rename)
    if set(universe(view)) != set(labels):
        raise ValueError("Renamed bundle does not carry the supplied blind identifiers")
    try:
        output = form_fn(view)
    except KeyError as error:
        if error.args[0] not in rename:
            raise
        return {"hardcoded_identifier": True, "divergent_tickers": [error.args[0]],
                "status": "literal_lookup_failed"}
    except SignalError as error:
        # Some frozen trend rules require their literal declared universe at
        # entry. No renamed portfolio was formed to attribute to specific legs.
        if str(error) != "declared trend symbol order differs from frozen universe":
            raise
        return {"hardcoded_identifier": True, "divergent_tickers": [], "status": "named_universe_rejected",
                "reason": str(error)}
    blinded = _weights(output)
    restored = blinded.rename(columns=dict(zip(labels, codes)))
    # An original code emitted literally in the blind world is itself divergent.
    literal = set(blinded.columns).intersection(codes)
    changed = set(literal)
    for code in set(original.columns).union(restored.columns):
        if code not in original or code not in restored or not original[code].equals(restored[code]):
            changed.add(code)
    return {"hardcoded_identifier": bool(changed), "divergent_tickers": sorted(changed)}


def u7_calendar_shift_blind_test(form_fn, bundle, shift_bundle_fn, *, shift_days=365, declared_calendar_input=False):
    """shift_bundle_fn(bundle, days) translates all dated inputs by the same number of days."""
    if not shift_days:
        raise ValueError("A nonzero calendar shift is required")
    original = _weights(form_fn(bundle))
    shifted = _weights(form_fn(shift_bundle_fn(deepcopy(bundle), shift_days)))
    shifted.index -= pd.Timedelta(days=shift_days)
    divergent = not original.equals(shifted)
    return {"hardcoded_calendar": divergent and not declared_calendar_input,
            "calendar_divergence": divergent, "declared_calendar_input": declared_calendar_input}


def u9_evaluator_integrity_check(candidate, incumbent, *, evaluator_contract, stress_checks=None, candidate_overrides=None):
    """Apply the owner's frozen nomination arguments to unrounded ordinary and stress metrics."""
    if candidate_overrides:
        raise EvidenceError("evaluation", "candidate_evaluator_override_rejected", fields=sorted(candidate_overrides))
    cells = {name: (stress_checks or {}).get(name) for name in ("cost_2x", "delay_1d")}
    return nomination_decision_v2(candidate, incumbent, **evaluator_contract, stress_checks=cells)
