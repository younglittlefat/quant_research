"""One-time, source-hashed extraction of pure native market mechanics.

Existing files are never overwritten. Further improvements are ordinary source
edits with tests, not repeated generation from the legacy checkout.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess

PROJECT = Path(__file__).resolve().parents[1]
LEGACY = Path("D:/git/backtesting")
FILES = {
    "common/daily_signal_execution_policy.py": "execution_policy.py",
    "scripts/research/adaptive_etf_rotation/broad194_replay.py": "etf_account.py",
    "scripts/research/bank_fire_cashflow/fire_iter39_account.py": "cash_account.py",
}


def main():
    records = []
    for relative, name in FILES.items():
        source = LEGACY/relative
        target = PROJECT/"src/quant_research/markets"/name
        if target.exists():
            raise RuntimeError("Refuse to overwrite extracted source: "+str(target))
        body = source.read_text(encoding="utf-8")
        body = body.replace("from common.daily_signal_execution_policy import", "from quant_research.markets.execution_policy import")
        annotation = "# Adapted from backtesting/"+relative+"; see docs/migration-source-manifest.json.\n"
        target.write_text(annotation+body, encoding="utf-8")
        records.append({"source": str(source), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "target": str(target.relative_to(PROJECT)), "initial_target_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                        "changes": "package import rewritten; market logic initially preserved"})
    shutil.copy2(LEGACY/"LICENSE.md", PROJECT/"LICENSE.md")
    payload = {"legacy_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=LEGACY, text=True).strip(),
               "files": records, "license": "AGPL-3.0-or-later; original license retained"}
    (PROJECT/"docs/migration-source-manifest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"extracted": len(records), "legacy_commit": payload["legacy_commit"]}))


if __name__ == "__main__":
    main()
