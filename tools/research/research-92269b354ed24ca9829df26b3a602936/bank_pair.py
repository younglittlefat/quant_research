"""Add prior fiscal bank income only when its source date precedes formation."""
from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
COLS = ['total_revenue', 'int_income', 'int_exp', 'n_commis_income',
        'credit_impa_loss', 'n_income_attr_p']


def main():
    manifest = json.loads((OUT / 'bank-income-manifest.json').read_text(encoding='utf-8'))
    pieces = []
    for p in manifest['pages']:
        raw = Path(p['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == p['sha256']
        d = json.loads(raw)['data']
        if d['items']:
            pieces.append(pd.DataFrame(d['items'], columns=d['fields']))
    a = pd.concat(pieces, ignore_index=True)
    for c in ('ann_date', 'f_ann_date', 'end_date'):
        a[c] = pd.to_datetime(a[c], errors='coerce')
    a['visible'] = a[['ann_date', 'f_ann_date']].max(axis=1)
    a = a.sort_values(['ts_code', 'end_date', 'visible', 'update_flag'])
    a = a.drop_duplicates(['ts_code', 'end_date'], keep='last')
    for c in COLS:
        a[c] = pd.to_numeric(a[c], errors='coerce')
    bank = pd.read_parquet(OUT / 'bank-source-grid.parquet')
    prior = a[['ts_code', 'end_date', 'visible'] + COLS].copy()
    prior['end_date'] = prior.end_date + pd.DateOffset(years=1)
    prior = prior.rename(columns={'end_date': 'bank_fiscal_end',
                                  'visible': 'prior_bank_visible',
                                  **{c: 'prior_bank_' + c for c in COLS}})
    bank = bank.merge(prior, on=['ts_code', 'bank_fiscal_end'], how='left',
                      validate='many_to_one')
    bank['bank_pair_ok'] = (bank.bank_source_ok & bank.prior_bank_visible.lt(bank.formation_date)
                            & bank.prior_bank_int_income.gt(0)
                            & bank.prior_bank_int_exp.ge(0)
                            & bank.prior_bank_n_income_attr_p.gt(0))
    bank['bank_pair_credit_ok'] = (bank.bank_pair_ok & bank.b_credit_impa_loss.notna()
                                   & bank.prior_bank_credit_impa_loss.notna())
    bank['bank_pair_fee_ok'] = (bank.bank_pair_ok & bank.b_n_commis_income.notna()
                                & bank.prior_bank_n_commis_income.notna())
    p = OUT / 'bank-source-grid-paired.parquet'
    assert not p.exists()
    bank.to_parquet(p, index=False)
    c = bank.groupby('formation_date')[['bank_pair_ok', 'bank_pair_credit_ok',
                                         'bank_pair_fee_ok']].sum().astype(int)
    result = {'kind': 'source_only', 'paired_sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
              'counts': {str(k.date()): {col: int(v) for col, v in row.items()}
                         for k, row in c.iterrows()},
              'pair_rule': 'same issuer immediately prior fiscal year, latest captured vendor revision, prior max announcement strictly before formation; no missing value imputation',
              'target_generation_called': False, 'returns_observed': False}
    dest = OUT / 'bank-pair-audit.json'
    assert not dest.exists()
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
