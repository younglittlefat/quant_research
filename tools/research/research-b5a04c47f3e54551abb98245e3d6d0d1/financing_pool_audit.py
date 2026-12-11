"""Audit actual cashflow source pools at FIRE59 decision dates, before targets."""
from pathlib import Path
import hashlib
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-b5a04c47f3e54551abb98245e3d6d0d1"
OUT = ROOT / "artifacts/research-sessions" / RUN
FRAME = OUT / "source-frame-financing.parquet"
FRAME_SHA = "f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93"


def main():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest() == FRAME_SHA
    f = pd.read_parquet(FRAME)
    days = sorted(f.formation_date.unique())[::12]
    assert len(days) == 17
    g = f[f.formation_date.isin(days)].copy()
    base = (
        g.f57_source_liquid & g.f57_source_nonfinancial
        & g.available_at.le(g.formation_date)
        & (g.formation_date - g.end_date).dt.days.between(0, 550)
        & g.fin_available.le(g.formation_date)
        & g.p_balance_available.le(g.formation_date)
        & g.p_balance_total_assets.gt(0)
    )
    receipts = g.fin_c_fr_sale_sg
    all_operating = (
        base & receipts.gt(0)
        & g.fin_c_paid_goods_s.ge(0)
        & g.fin_c_paid_to_for_empl.ge(0)
        & g.fin_c_paid_for_taxes.ge(0)
        & g.fin_oth_cash_pay_oper_act.ge(0)
        & g.fin_n_cashflow_act.notna()
    )
    capital_service = (
        base & g.fin_n_cashflow_act.notna()
        & g.fin_c_pay_acq_const_fiolta.ge(0)
        & g.fin_c_pay_dist_dpcp_int_exp.gt(0)
    )
    borrow = g.fin_c_recp_borrow
    repayment = g.fin_c_prepay_amt_borr
    loan_rollover = (
        base & borrow.gt(.01 * g.p_balance_total_assets)
        & repayment.gt(.01 * g.p_balance_total_assets)
    )
    sale = g.fin_n_recp_disp_fiolta
    asset_sale = (
        base & sale.gt(.005 * g.p_balance_total_assets)
        & g.fin_n_cashflow_act.gt(0)
    )
    invest_recovery = (
        base & g.fin_c_disp_withdrwl_invest.gt(.01 * g.p_balance_total_assets)
        & g.fin_n_cashflow_act.gt(0)
    )
    masks = {
        "FIRE59-02_all_listed_operating_cash_payments": all_operating,
        "FIRE59-03_internal_cash_after_capex_to_capital_service": capital_service,
        "FIRE59-04_cash_loan_rollover_two_sides": loan_rollover,
        "FIRE59-05_long_term_asset_disposal_vs_operations": asset_sale,
        "alternative_investment_recovery_vs_operations": invest_recovery,
    }
    source_stats = {}
    for name, mask in masks.items():
        part = g.loc[mask, ["formation_date", "industry", "ts_code"]]
        part = part.loc[part.groupby(["formation_date", "industry"]).ts_code.transform("size").ge(4)]
        counts = part.groupby("formation_date").size().reindex(days, fill_value=0)
        source_stats[name] = {
            "per_formation_after_industry_four": {str(pd.Timestamp(d).date()): int(n) for d, n in counts.items()},
            "minimum": int(counts.min()), "maximum": int(counts.max()),
            "unique_issuers": int(part.ts_code.nunique()),
            "source_rows_before_industry_four": int(mask.sum()),
        }
    value_stats = {}
    for c in (
        "fin_n_cashflow_act", "fin_c_pay_acq_const_fiolta", "fin_c_pay_dist_dpcp_int_exp",
        "fin_c_recp_borrow", "fin_proc_issue_bonds", "fin_c_prepay_amt_borr",
        "fin_n_recp_disp_fiolta", "fin_n_recp_disp_sobu", "fin_c_disp_withdrwl_invest",
        "fin_oth_cash_pay_oper_act",
    ):
        value_stats[c] = {
            "available_nonnull": int((base & g[c].notna()).sum()),
            "available_positive": int((base & g[c].gt(0)).sum()),
            "available_reported_zero": int((base & g[c].eq(0)).sum()),
        }
    out = {
        "kind": "source_only", "run_id": RUN, "frame_sha256": FRAME_SHA,
        "formation_days": len(days), "formation_rows": len(g),
        "no_target_generation": True, "no_return_observation": True,
        "pools": source_stats, "field_nonnull_and_positive": value_stats,
        "limits": [
            "Annual current vendor revisions, not first-publication PIT.",
            "c_pay_dist_dpcp_int_exp includes dividends, profit distributions and interest; it is not common-share cash dividends.",
            "Borrowing receipts are loans; bond issuance is a separate sparse field and is not filled with zero.",
            "Debt repayment cash is past fiscal-period cash, not future debt maturity schedule.",
            "n_recp_disp_fiolta is net long-term operating-asset disposal cash; subsidiary disposal is separate and sparse.",
            "Missing cashflow lines are excluded, never treated as reported zero.",
        ],
    }
    path = OUT / "financing-pool-audit-v2.json"
    assert not path.exists()
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
