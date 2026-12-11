"""Candidate field-common source pool counts only; no target or return access."""
from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
SOURCE = OUT / 'bank-source-grid-full.parquet'
EXPECTED = '225ebd5da696bb42a360c9afde7c0d4cf051236b43d0835ad476e364ec3a9aa1'


def main():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
    f = pd.read_parquet(SOURCE)
    nii = f.b_int_income - f.b_int_exp
    old_nii = f.prior_bank_int_income - f.prior_bank_int_exp
    core = nii + f.b_n_commis_income
    old_core = old_nii + f.prior_bank_n_commis_income
    pools = {
        'FIRE60-01': f.bank_pair_ok & old_nii.gt(0),
        'FIRE60-02': f.bank_pair_fee_ok & f.prior_bank_total_revenue.gt(0),
        'FIRE60-03': f.bank_pair_credit_ok & core.gt(0) & old_core.gt(0),
        'FIRE60-04': f.balance_pair_ok & f.prior_bank_bs_total_assets.gt(0),
        'FIRE60-05': f.bank_pair_credit_ok & old_nii.gt(0)
                      & core.gt(0) & old_core.gt(0),
    }
    counts = pd.DataFrame({k: mask.groupby(f.formation_date).sum().astype(int)
                           for k, mask in pools.items()})
    mainboard = f.ts_code.str.match(r'^(000|001|002|600|601|603)\d{3}\.(SZ|SH)$')
    st = f.pit_name.fillna('').astype(str).str.contains('ST')
    result = {'kind': 'source_only', 'source_sha256': EXPECTED,
              'counts': {str(k.date()): {col: int(v) for col, v in row.items()}
                         for k, row in counts.iterrows()},
              'minima': counts.min().astype(int).to_dict(),
              'mainboard_rows': int(mainboard.sum()), 'rows': int(len(f)),
              'st_name_rows': int(st.sum()),
              'count_unit': 'formation-by-issuer source rows; not target interventions, fills, or independent statistical events',
              'source_limit': 'current-vintage revisions and current industry classification; first-publication PIT unproven',
              'target_generation_called': False, 'returns_observed': False}
    dest = OUT / 'bank-common-pool-audit.json'
    assert not dest.exists()
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'minima': result['minima'], 'rows': result['rows'],
                      'mainboard_rows': result['mainboard_rows'],
                      'st_name_rows': result['st_name_rows']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
