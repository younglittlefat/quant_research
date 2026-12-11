"""Same-fiscal bank deposit/loan source join and availability audit."""
from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
COLS = ['depos', 'decr_in_disbur', 'total_assets',
        'depos_ib_deposits', 'depos_oth_bfi', 'client_depos']


def main():
    manifest = json.loads((OUT / 'bank-balance-manifest.json').read_text(encoding='utf-8'))
    assert not manifest['errors'] and len(manifest['pages']) == 12
    pieces = []
    for page in manifest['pages']:
        raw = Path(page['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == page['sha256']
        body = json.loads(raw)
        assert body['code'] == 0
        d = body['data']
        assert d['fields'] == page['fields'] and len(d['items']) == page['rows']
        if d['items']:
            pieces.append(pd.DataFrame(d['items'], columns=d['fields']))
    a = pd.concat(pieces, ignore_index=True)
    assert a.comp_type.astype(str).eq('2').all()
    assert a.report_type.astype(str).eq('1').all()
    for c in ('ann_date', 'f_ann_date', 'end_date'):
        a[c] = pd.to_datetime(a[c], errors='coerce')
    a['visible'] = a[['ann_date', 'f_ann_date']].max(axis=1)
    for c in COLS:
        a[c] = pd.to_numeric(a[c], errors='coerce')
    raw_stats = {'rows': int(len(a)), 'codes': int(a.ts_code.nunique()),
                 'non_null': {c: int(a[c].notna().sum()) for c in COLS}}
    a = a.sort_values(['ts_code', 'end_date', 'visible', 'update_flag'])
    selected = a.drop_duplicates(['ts_code', 'end_date'], keep='last').copy()
    bank = pd.read_parquet(OUT / 'bank-source-grid-paired.parquet')
    current = selected[['ts_code', 'end_date', 'visible'] + COLS].rename(columns={
        'end_date': 'bank_fiscal_end', 'visible': 'bank_bs_visible',
        **{c: 'bank_bs_' + c for c in COLS}})
    bank = bank.merge(current, on=['ts_code', 'bank_fiscal_end'], how='left',
                      validate='many_to_one')
    prior = current.copy()
    prior['bank_fiscal_end'] = prior.bank_fiscal_end + pd.DateOffset(years=1)
    prior = prior.rename(columns={c: 'prior_' + c for c in prior
                                   if c not in ('ts_code', 'bank_fiscal_end')})
    bank = bank.merge(prior, on=['ts_code', 'bank_fiscal_end'], how='left',
                      validate='many_to_one')
    bank['balance_pair_ok'] = (bank.bank_pair_ok
        & bank.bank_bs_visible.lt(bank.formation_date)
        & bank.prior_bank_bs_visible.lt(bank.formation_date)
        & bank.bank_bs_depos.gt(0) & bank.prior_bank_bs_depos.gt(0)
        & bank.bank_bs_decr_in_disbur.gt(0)
        & bank.prior_bank_bs_decr_in_disbur.gt(0))
    bank['deposit_growth'] = (bank.bank_bs_depos /
                               bank.prior_bank_bs_depos - 1).where(bank.balance_pair_ok)
    bank['loan_growth'] = (bank.bank_bs_decr_in_disbur /
                            bank.prior_bank_bs_decr_in_disbur - 1).where(bank.balance_pair_ok)
    bank['deposit_minus_loan_growth'] = (bank.deposit_growth - bank.loan_growth).where(bank.balance_pair_ok)
    dest = OUT / 'bank-source-grid-full.parquet'
    assert not dest.exists()
    bank.to_parquet(dest, index=False)
    counts = bank.groupby('formation_date').balance_pair_ok.sum().astype(int)
    result = {'kind': 'source_only', 'raw': raw_stats,
              'distinct_company_years': int(len(selected)),
              'manifest_sha256': hashlib.sha256((OUT/'bank-balance-manifest.json').read_bytes()).hexdigest(),
              'grid_sha256': hashlib.sha256(dest.read_bytes()).hexdigest(),
              'formation_counts': {str(k.date()): int(v) for k, v in counts.items()},
              'growth_gap': {'min': float(bank.deposit_minus_loan_growth.min()),
                             'median': float(bank.deposit_minus_loan_growth.median()),
                             'max': float(bank.deposit_minus_loan_growth.max())},
              'unit_and_semantics': 'CNY period-end balances; deposits less loan balance growth is a balance-sheet expansion proxy, not cash flow, LCR, or funding-tenor gap',
              'timing': 'same issuer and exact income fiscal year/current and prior; both balance max announcement strictly before formation; latest vendor revision, not first-publication PIT',
              'target_generation_called': False, 'returns_observed': False}
    receipt = OUT / 'bank-balance-audit.json'
    assert not receipt.exists()
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
