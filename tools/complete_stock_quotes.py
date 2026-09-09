"""Fill newly required native quote scope from existing MySQL, using its loader."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile
from scripts.research.equity_market_neutral import emn52_data_native_replay as legacy

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT/"artifacts/snapshots/stocks"


def main():
    f = pd.read_parquet(ROOT/"formation_features.parquet")
    q = pd.read_parquet(ROOT/"quotes.parquet")
    missing = sorted(set(f.ts_code)-set(q.ts_code))
    if not missing:
        print("No missing instrument quote scope")
        return
    apply_research_mysql_profile("local-defaults")
    legacy.OUT = PROJECT/"artifacts/preparation/stock_quote_supplement"
    legacy.OUT.mkdir(parents=True, exist_ok=True)
    prices, reference = legacy.load_prices(MySQLManager(initialize_schema=False), missing, "20220104", "20260908")
    target = ROOT/"quote_supplement.parquet"
    prices.to_parquet(target, index=False)
    manifest = json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
    manifest["entries"]["quote_supplement"] = {"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "source_reference": reference, "rows": len(prices), "columns": list(prices), "required_codes": missing,
        "provider_requests": 0, "source": "existing MySQL instrument_daily/stk_limit/suspend_d via native loader"}
    (ROOT/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"new_scope_codes": len(missing), "returned_codes": prices.ts_code.nunique(), "rows": len(prices), "provider_requests": 0}))


if __name__ == "__main__":
    main()
