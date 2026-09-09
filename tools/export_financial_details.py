"""Read existing 8000-point-compatible statement fields, no provider requests."""
import hashlib
import json
from pathlib import Path
import pandas as pd
from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile

ROOT = Path(__file__).resolve().parents[1]/"artifacts/snapshots/stocks"
TABLES = {
    "balance_detail": ("research_emn51_balance_detail", "ts_code ann_date f_ann_date end_date report_type update_flag total_assets accounts_receiv notes_receiv receiv_financing inventories contract_liab adv_receipts notes_payable acct_payable accounts_pay fix_assets cip intan_assets", "report_type='1' AND end_date BETWEEN '20170331' AND '20260630'"),
    "income_detail": ("research_emn51_income_detail", "ts_code ann_date f_ann_date end_date report_type update_flag revenue total_revenue operate_profit n_income_attr_p total_cogs oper_cost rd_exp", "report_type='1' AND end_date BETWEEN '20170331' AND '20260630'"),
    "indicator": ("stock_financial_indicator", "ts_code ann_date end_date eps dt_eps roe roa bps ocfps debt_to_assets assets_to_eqt tr_yoy netprofit_yoy", "end_date BETWEEN '20170331' AND '20260630'"),
}


def main():
    apply_research_mysql_profile("local-defaults")
    m = MySQLManager(initialize_schema=False)
    manifest = json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
    codes = set(pd.read_parquet(ROOT/"formation_features.parquet", columns=["ts_code"]).ts_code)
    for name, (table, fields, where) in TABLES.items():
        sql = "SELECT "+fields.replace(" ", ",")+" FROM "+table+" WHERE "+where
        f = pd.DataFrame(m._fetchall(sql))
        f = f[f.ts_code.isin(codes)].reset_index(drop=True)
        for column in f:
            if column not in {"ts_code", "ann_date", "f_ann_date", "end_date", "report_type", "update_flag"}:
                f[column] = pd.to_numeric(f[column], errors="coerce").astype(float)
            else:
                f[column] = f[column].fillna("").astype(str)
        target = ROOT/(name+".parquet")
        f.to_parquet(target, index=False)
        pd.testing.assert_frame_equal(f, pd.read_parquet(target))
        manifest["entries"][name] = {"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "rows": len(f), "columns": list(f),
            "source": table, "sql": sql, "scope": "formation-universe instruments", "provider_requests": 0,
            "pit_policy": "actual announcement date plus one session; retain provider revisions, no first-vintage claim",
            "retrieved_at_utc": pd.Timestamp.now(tz="UTC").isoformat()}
        print(json.dumps({"exported": name, "rows": len(f), "instruments": f.ts_code.nunique()}), flush=True)
    (ROOT/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
