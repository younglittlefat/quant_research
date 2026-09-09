import ast
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, Snapshot, file_hash, write_json
from quant_research.core.evaluation import holm, paired_metrics
from quant_research.core.experiment import EvidenceError


def test_frozen_definition_and_corrupted_snapshot_fail(tmp_path):
    store = RunStore(tmp_path/"run")
    store.freeze("design.json", {"window": "2022"})
    with pytest.raises(EvidenceError, match="overwrite"):
        store.freeze("design.json", {"window": "2023"})
    path = tmp_path/"data.parquet"
    pd.DataFrame({"value": [1.]}).to_parquet(path)
    write_json(tmp_path/"manifest.json", {"entries": {"prices": {"file": path.name, "sha256": file_hash(path)}}})
    Snapshot(tmp_path)
    pd.DataFrame({"value": [2.]}).to_parquet(path)
    with pytest.raises(EvidenceError, match="hash mismatch"):
        Snapshot(tmp_path)


def test_unmatched_comparison_and_family_adjustment():
    a = pd.DataFrame({"trade_date": pd.date_range("2024-01-01", periods=3), "daily_return": [0., .01, -.01]})
    with pytest.raises(EvidenceError, match="calendars"):
        paired_metrics(a, a.iloc[1:])
    assert holm([.01, .04, .2]).tolist() == pytest.approx([.03, .08, .2])


def test_core_has_no_old_project_or_platform_dependencies():
    root = Path(__file__).parents[1]/"src/quant_research/core"
    banned = ("scripts", "common", "web_api", "sqlalchemy", "pymysql", "requests", "quant_research.adapters", "quant_research.lanes")
    for path in root.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [x.name for x in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not any(name == b or name.startswith(b+".") for name in names for b in banned), str(path)
