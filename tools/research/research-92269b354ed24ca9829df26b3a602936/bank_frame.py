"""Verify bank income pages and make a source-only formation grid."""
from pathlib import Path
import hashlib
import json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
SOURCE = OUT / 'source-frame-financing-inherited.parquet'
SOURCE_SHA = 'f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'
MANIFEST = OUT / 'bank-income-manifest.json'
COLS = ['total_revenue', 'int_income', 'int_exp', 'n_commis_income',
        'credit_impa_loss', 'n_income_attr_p', 'comshare_payable_dvd']


def main():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    assert not manifest['errors'] and len(manifest['pages']) == 12
    chunks = []
    for page in manifest['pages']:
        raw = Path(page['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == page['sha256']
        response = json.loads(raw)
        assert response['code'] == 0
        data = response['data']
        assert data['fields'] == page['fields'] and len(data['items']) == page['rows']
        if data['items']:
            chunks.append(pd.DataFrame(data['items'], columns=data['fields']))
    b = pd.concat(chunks, ignore_index=True)
    for c in ['ann_date', 'f_ann_date', 'end_date']:
        b[c] = pd.to_datetime(b[c], errors='coerce')
    assert b.comp_type.astype(str).eq('2').all()
    assert b.report_type.astype(str).eq('1').all()
    for c in COLS:
        b[c] = pd.to_numeric(b[c], errors='coerce')
    b['visible'] = b[['ann_date', 'f_ann_date']].max(axis=1)
    b = b.dropna(subset=['visible']).copy()
    b = b.sort_values(['ts_code', 'end_date', 'visible', 'update_flag'])
    duplicate_company_years = int(b.duplicated(['ts_code', 'end_date']).sum())
    selected = b.drop_duplicates(['ts_code', 'end_date'], keep='last').copy()
    source = pd.read_parquet(SOURCE)
    decisions = pd.DatetimeIndex(sorted(source.formation_date.unique())[::12])
    assert len(decisions) == 17
    calendar = pd.DatetimeIndex(sorted(source.formation_date.unique()))
    # Use actual daily market calendar; formation grid is every five sessions.
    from quant_research.lanes.adapters import Context
    from quant_research.lanes.fire_complements import FIRERound6
    market = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),
                                initial_cash=1e6)).market
    trading = market.calendar
    idx = trading.searchsorted(selected.visible.to_numpy(), side='right')
    selected['b_available'] = pd.to_datetime([trading[i] if i < len(trading) else pd.NaT for i in idx])
    selected = selected.dropna(subset=['b_available']).copy()
    selected = selected.rename(columns={c: 'b_' + c for c in COLS})
    bank = source[source.formation_date.isin(decisions) & source.industry_name.eq('银行')].copy()
    # For each formation use the latest fiscal year that was actually visible.
    selected = selected.sort_values(['ts_code', 'b_available', 'end_date'])
    bank = pd.merge_asof(bank.sort_values('formation_date'),
        selected[['ts_code', 'end_date', 'visible', 'b_available', 'update_flag'] +
                 ['b_' + c for c in COLS]].sort_values('b_available'),
        by='ts_code', left_on='formation_date', right_on='b_available',
        direction='backward', suffixes=('', '_bank'))
    bank = bank.rename(columns={'end_date_bank': 'bank_fiscal_end',
                                'visible': 'bank_visible'})
    bank['bank_age_days'] = (bank.formation_date - bank.bank_fiscal_end).dt.days
    bank['bank_recent'] = bank.bank_age_days.between(0, 550)
    bank['bank_liquid'] = (bank.circ_mv.gt(0) & bank.adv20.gt(1e7)
                           & bank.beta120.notna() & bank.vol120.notna()
                           & bank.payout.gt(0))
    bank['bank_nii'] = bank.b_int_income - bank.b_int_exp
    bank['bank_source_ok'] = (bank.bank_recent & bank.bank_liquid
                              & bank.b_total_revenue.gt(0)
                              & bank.b_int_income.gt(0) & bank.b_int_exp.ge(0)
                              & bank.b_n_income_attr_p.gt(0))
    bank['bank_fee_ok'] = bank.bank_source_ok & bank.b_n_commis_income.notna()
    bank['bank_credit_ok'] = bank.bank_source_ok & bank.b_credit_impa_loss.notna()
    p = OUT / 'bank-source-grid.parquet'
    assert not p.exists()
    bank.to_parquet(p, index=False)
    group = bank.groupby('formation_date')
    counts = group[['bank_liquid', 'bank_recent', 'bank_source_ok',
                    'bank_fee_ok', 'bank_credit_ok']].sum().astype(int)
    credit = bank.loc[bank.bank_credit_ok, 'b_credit_impa_loss']
    nii_fee = bank.loc[bank.bank_fee_ok, ['bank_nii', 'b_n_commis_income', 'b_total_revenue']]
    combined = (nii_fee.bank_nii + nii_fee.b_n_commis_income) / nii_fee.b_total_revenue
    audit = {'kind': 'source_only', 'manifest_sha256': hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
             'source_sha256': SOURCE_SHA, 'grid_sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
             'raw_rows': int(len(b)), 'unique_company_years': int(len(selected)),
             'duplicate_company_year_rows': duplicate_company_years,
             'raw_comp_type': b.comp_type.value_counts().to_dict(),
             'raw_nonnull': {c: int(b[c].notna().sum()) for c in COLS},
             'formation_days': len(decisions),
             'formation_counts': {str(k.date()): {c: int(v) for c, v in row.items()}
                                  for k, row in counts.iterrows()},
             'bank_names': int(bank.ts_code.nunique()),
             'credit_loss_sign': {'positive': int(credit.gt(0).sum()),
                                  'zero': int(credit.eq(0).sum()),
                                  'negative': int(credit.lt(0).sum())},
             'nii_plus_fee_over_total_revenue': {'min': float(combined.min()),
                                                  'median': float(combined.median()),
                                                  'max': float(combined.max())},
             'units': 'Tushare annual income monetary fields CNY; market circ_mv 10000 CNY; payout separate vendor feature; paid_cash_1y per share; cash paid only from account actions',
             'vintage': 'Current vendor revision; visible=max(ann_date,f_ann_date), usable next trading session, but first-publication PIT unproven',
             'target_generation_called': False, 'returns_observed': False}
    dest = OUT / 'bank-source-audit.json'
    assert not dest.exists()
    dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
