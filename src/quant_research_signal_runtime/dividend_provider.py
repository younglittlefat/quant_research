"""Bind a frozen dividend-income packet and a declared role to an account window."""
from pathlib import Path

import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.dividend_income import DividendIncomeResearch, LANE, MECHANISMS


def prepare(request):
    cfg = request["config"]
    if request["lane"] != LANE:
        raise ValueError("dividend-income provider received another lane")
    root = Path(cfg["snapshot_root"])
    context = Context(root, initial_cash=request["execution"]["initial_cash"])
    adapter = DividendIncomeResearch(LANE, context)
    if adapter.sources["packet"] != cfg["packet_sha256"]:
        raise ValueError("dividend-income source identity differs from the frozen provider")
    adapter.start, adapter.end = request["window"]["start"], request["window"]["end"]
    role = cfg["role"]
    key = role if role in MECHANISMS else "DIV01"
    targets, details = adapter.targets(key, role)
    return dict(adapter=adapter, targets=targets, sessions=adapter.evaluation_sessions, details=details)
