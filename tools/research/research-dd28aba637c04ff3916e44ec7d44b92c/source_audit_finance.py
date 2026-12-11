"""Joint legal-pool checks for extra annual finance fields, without targets or returns."""
from pathlib import Path
import importlib.util
import json
import pandas as pd
from quant_research.adapters.storage import write_json

ROOT=Path(__file__).resolve().parents[3]
RUN='research-dd28aba637c04ff3916e44ec7d44b92c'
OUT=ROOT/'artifacts/research-sessions'/RUN
SOURCE=Path(r'\\FNOS\backtesting_archive\quant_research\objects\sha256\f2\73\f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93')
OLD=ROOT/'tools/research/research-217e30aeefc8448e86965e2e3792bc03/study.py'
spec=importlib.util.spec_from_file_location('fire62_source_helper_fin',OLD)
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


def main():
    f=pd.read_parquet(SOURCE)
    f.formation_date=pd.to_datetime(f.formation_date)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    rows=[]
    for day in days:
        p=old._common_pool(f,day)
        p=p[p.f57_source_nonfinancial & ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')].copy()
        valid_receipt=(p[['fin_c_fr_sale_sg','revenue','prior_balance_total_assets']].notna().all(axis=1)
                       &p.fin_available.le(day)&p.available_at.le(day)&p.prior_balance_visible.lt(day)
                       &p.fin_c_fr_sale_sg.gt(0)&p.revenue.gt(0)&p.prior_balance_total_assets.gt(0))
        valid_finance=(p[['fin_n_cashflow_act','fin_c_pay_acq_const_fiolta',
                          'fin_c_prepay_amt_borr','fin_c_recp_borrow','prior_balance_total_assets']].notna().all(axis=1)
                       &p.fin_available.le(day)&p.prior_balance_total_assets.gt(0)
                       &p.prior_balance_visible.lt(day)
                       &p.fin_c_pay_acq_const_fiolta.ge(0)
                       &p.fin_c_prepay_amt_borr.ge(0)&p.fin_c_recp_borrow.ge(0))
        rows.append({'formation':str(day.date()),'common':len(p),
                     'customer_cash_accrual':int(valid_receipt.sum()),
                     'listed_repayment_gap':int(valid_finance.sum())})
    result={'kind':'source_only','source_sha256':'f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93',
            'source_vintage':'current revised vendor, not certified first PIT',
            'units':'annual cash/income/balance CNY; total assets CNY; no imputation',
            'no_targets_or_returns_observed':True,'formations':rows,
            'minimums':{k:min(r[k] for r in rows) for k in rows[0] if k!='formation'}}
    OUT.mkdir(parents=True,exist_ok=True)
    write_json(OUT/'source-audit-finance-draft.json',result)
    print(json.dumps(result['minimums'],ensure_ascii=False,indent=2))


if __name__=='__main__':main()
