"""FIRE59 source-only pre-target audit. No prices, targets, or accounts."""
from pathlib import Path
import hashlib
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-b5a04c47f3e54551abb98245e3d6d0d1"
SOURCE = ROOT / "artifacts/research-sessions" / RUN / "source-frame-inherited.parquet"
OUT = ROOT / "artifacts/research-sessions" / RUN / "source-audit.json"
EXPECTED = "02fce19dd059d44b6e50af3d113feffe52b91ac83bc079e49818399929a84e7d"


def main():
    sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    assert sha == EXPECTED
    f = pd.read_parquet(SOURCE)
    source_days = sorted(f.formation_date.unique())
    days = source_days[::12]
    assert len(days) == 17
    g = f.loc[f.formation_date.isin(days)].copy()
    base = (
        g.f57_source_liquid & g.f57_source_nonfinancial
        & g.available_at.le(g.formation_date)
        & (g.formation_date - g.end_date).dt.days.between(0, 550)
    )
    current_cash = g.p_cash_available.le(g.formation_date)
    prior_cash = g.prior_p_cash_available.le(g.formation_date)
    current_balance = g.p_balance_available.le(g.formation_date)
    prior_balance = g.prior_p_balance_available.le(g.formation_date)
    current_income = g.p_income_available.le(g.formation_date)
    prior_income = g.prior_p_income_available.le(g.formation_date)
    positive_assets = g.p_balance_total_assets.gt(0)
    positive_prior_assets = g.prior_p_balance_total_assets.gt(0)
    revenue = g.p_income_revenue.combine_first(g.p_income_total_revenue)
    prior_revenue = g.prior_p_income_revenue.combine_first(g.prior_p_income_total_revenue)
    debt = g.p_balance_st_borr + g.p_balance_non_cur_liab_due_1y
    prior_debt = g.prior_p_balance_st_borr + g.prior_p_balance_non_cur_liab_due_1y
    cfo_capex = g.p_cash_n_cashflow_act - g.c_pay_acq_const_fiolta
    masks = {
        "full_operating_payments": base & current_cash & current_balance & positive_assets
        & g.p_cash_c_fr_sale_sg.gt(0)
        & g.p_cash_c_paid_goods_s.ge(0)
        & g.p_cash_c_paid_to_for_empl.ge(0)
        & g.p_cash_c_paid_for_taxes.ge(0)
        & g.p_cash_n_cashflow_act.notna(),
        "receipt_receivable_bridge": base & current_cash & prior_cash & current_balance
        & prior_balance & current_income & prior_income & positive_prior_assets
        & g.p_cash_c_fr_sale_sg.gt(0) & g.prior_p_cash_c_fr_sale_sg.gt(0)
        & revenue.gt(0) & prior_revenue.gt(0)
        & g.p_balance_accounts_receiv.ge(0) & g.prior_p_balance_accounts_receiv.ge(0),
        "cash_debt_capex_buffer": base & current_cash & current_balance & positive_assets
        & g.p_balance_money_cap.ge(0) & debt.gt(0)
        & g.p_cash_n_cashflow_act.notna() & g.c_pay_acq_const_fiolta.ge(0),
        "distribution_financing_pressure": base & current_cash & current_balance
        & prior_balance & positive_assets & positive_prior_assets
        & g.paid_cash_1y.gt(0) & g.p_balance_money_cap.ge(0)
        & debt.ge(0) & prior_debt.ge(0)
        & g.p_cash_n_cashflow_act.notna() & g.c_pay_acq_const_fiolta.ge(0),
    }
    pools = {}
    for name, mask in masks.items():
        part = g.loc[mask, ["formation_date", "ts_code", "industry"]]
        part = part.loc[part.groupby(["formation_date", "industry"]).ts_code.transform("size").ge(4)]
        counts = part.groupby("formation_date").size().reindex(days, fill_value=0)
        pools[name] = {
            "formation_counts": {str(pd.Timestamp(k).date()): int(v) for k, v in counts.items()},
            "minimum": int(counts.min()),
            "maximum": int(counts.max()),
            "unique_issuers": int(part.ts_code.nunique()),
        }
    out = {
        "source_sha256": sha,
        "source_rows": len(g),
        "source_grid_days": len(source_days),
        "formation_days": len(days),
        "first_formation": str(pd.Timestamp(days[0]).date()),
        "last_formation": str(pd.Timestamp(days[-1]).date()),
        "source_units": "CNY for cashflow/balance/income from FIRE58 same-field source audit; market value and shares require separate conversion",
        "source_vintage": "current vendor revision; source release and original first-publication PIT unresolved",
        "counts_are": "source-only field/availability/nonfinancial/industry counts, not target interventions or qualified comparisons",
        "pools": pools,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
