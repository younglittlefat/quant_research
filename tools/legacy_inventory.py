"""Read-only legacy-process bridge; run from the old checkout with its Python.

No legacy imports are permitted in quant_research.core. This one-time inventory
uses the old repository's public reader and does not modify its artifacts.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from common.mysql_manager import MySQLManager
from common.research_artifact_reader import ResearchArtifactReader
from common.research_artifact_repository import ResearchArtifactRepository
from common.research_mysql_profile import apply_research_mysql_profile

PROJECT = Path(__file__).resolve().parents[1]
LANES = {
    "adaptive_etf_rotation": ["20260909_iter194_broad_fifteen_v1"],
    "bank_fire_cashflow": ["20260909_fire_iter39_seven_formal"],
    "trend_following": ["20260908_trend_iter41_accounting_structure"],
    "equity_market_neutral": ["20260909_equity_market_neutral_emn52_broad_mainboard_formal"],
}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main():
    apply_research_mysql_profile("local-defaults")
    manager = MySQLManager(initialize_schema=False)
    repo = ResearchArtifactRepository(manager)
    reader = ResearchArtifactReader(repo)
    inventory = {"created_at": datetime.now(timezone.utc).isoformat(), "lanes": {}}
    for lane, expected in LANES.items():
        runs = repo.search_runs(strategy_family=lane, limit=60)
        compact = [{k: row.get(k) for k in ("run_id", "run_type", "status", "source_path", "code_commit", "updated_at")} for row in runs]
        selected = list(dict.fromkeys(expected + [r["run_id"] for r in compact if r["run_type"] in ("research_backtest", "research_round")][:4]))
        records = []
        for run_id in selected:
            row = repo.get_run(run_id)
            if not row:
                records.append({"run_id": run_id, "status": "identity_not_found"})
                continue
            docs = repo.list_documents(run_id)
            entry = {"run_id": run_id, "source_path": row.get("source_path"), "documents": [{k: d.get(k) for k in ("logical_name", "content_format", "object_uri", "sha256")} for d in docs]}
            for name in ("summary.json", "decision_index.json"):
                try:
                    payload = reader.read_json(run_id, name)
                    dest = PROJECT / "artifacts/legacy/history" / run_id / name
                    save(dest, payload)
                    entry[name] = {"path": str(dest), "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()}
                except Exception as exc:
                    entry[name] = {"error_type": type(exc).__name__}
            if row.get("source_path"):
                root = Path(row["source_path"])
                if root.is_dir():
                    entry["root_files"] = [{"name": f.name, "bytes": f.stat().st_size if f.is_file() else None} for f in root.iterdir()]
            records.append(entry)
        inventory["lanes"][lane] = {"recent_runs": compact, "selected": records}
        print(json.dumps({"lane": lane, "selected": [{"run_id": r["run_id"], "summary": "path" in r.get("summary.json", {}), "source_path": r.get("source_path")} for r in records]}, ensure_ascii=True), flush=True)
    save(PROJECT / "artifacts/legacy/inventory.json", inventory)


if __name__ == "__main__":
    main()
