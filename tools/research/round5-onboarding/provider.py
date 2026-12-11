"""Read-only Base target providers for FIRE and FSTA onboarding review.

The module prepares frozen targets after the corresponding snapshots have been
restored.  It intentionally has no EMN path because no replacement Base is
certified for that lane.
"""
from pathlib import Path

import pandas as pd

from quant_research.core.experiment import EvidenceError
from quant_research.lanes.adapters import Context, StockResearch
from quant_research.lanes.fsta import FSTAResearch


SUPPORTED = {"bank_fire_cashflow", "financial_sector_tactical_allocation"}
FSTA_BASE_ID = "fsta_nonbank_equal_weight_control_v1"


def _window_sessions(calendar, window):
    sessions = pd.DatetimeIndex(calendar)
    start = pd.Timestamp(window["start"])
    end = pd.Timestamp(window["end"])
    return sessions[(sessions >= start) & (sessions <= end)]


def _fire_targets(adapter):
    targets = adapter.context.snapshot("fire").table("base_targets").copy()
    targets = targets.rename(columns={"formation": "formation_date"})
    required = {"formation_date", "ts_code", "target_weight"}
    if not required <= set(targets):
        raise EvidenceError("source", "restored FIRE Base target table has wrong schema")
    targets["formation_date"] = pd.to_datetime(targets["formation_date"])
    decisions = pd.DatetimeIndex(sorted(targets.formation_date.unique()))
    receipt = targets.groupby("formation_date", as_index=False).agg(
        source_qualified=("ts_code", "size"),
        target_gross=("target_weight", "sum"),
    )
    return targets, {"decisions": decisions, "receipt": receipt}


def prepare(request):
    config = request["config"]
    lane = request["lane"]
    if lane not in SUPPORTED or lane != config.get("lane"):
        raise EvidenceError("continuity", "no certified onboarding Base provider", lane=lane)
    snapshot_root = config.get("snapshot_root")
    if not snapshot_root or not Path(snapshot_root).is_absolute():
        raise EvidenceError("source", "onboarding provider requires an explicit absolute restored snapshot root")
    context = Context(snapshot_root, initial_cash=request["execution"]["initial_cash"])
    if lane == "bank_fire_cashflow":
        adapter = StockResearch(lane, context)
        targets, details = _fire_targets(adapter)
        sessions = _window_sessions(adapter.market.calendar, request["window"])
    else:
        if config.get("strategy_id") != FSTA_BASE_ID:
            raise EvidenceError("continuity", "FSTA onboarding provider needs the certified research Base identity")
        adapter = FSTAResearch(lane, context)
        expected_source = config.get("source_identity")
        if not expected_source or adapter.sources.get("fsta") != expected_source:
            raise EvidenceError("source", "restored FSTA snapshot identity differs from the frozen research Base")
        targets, details = adapter.targets("broker_activity_elasticity", direction=0)
        sessions = _window_sessions(adapter.calendar, request["window"])
    if len(sessions) < 2:
        raise EvidenceError("source", "restored Base has no usable sessions in requested window")
    return {"adapter": adapter, "targets": targets, "details": details, "sessions": sessions}
