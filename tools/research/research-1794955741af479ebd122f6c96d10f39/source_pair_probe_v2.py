"""Supplement the immutable source checkpoint with same-column two-year checks."""
from pathlib import Path
import json
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39'
g=pd.read_parquet(OUT/'source-frame-v2.parquet')
contract=g.contract_liab.notna()&g.prior57_balance_detail_contract_liab.notna()
advance=g.adv_receipts.notna()&g.prior57_balance_detail_adv_receipts.notna()
same=contract|(~contract&advance)
new=g.contract_liab.where(contract,g.adv_receipts.where(advance))
old=g.prior57_balance_detail_contract_liab.where(contract,g.prior57_balance_detail_adv_receipts.where(advance))
common=g.f57_customer_two_year&same&old.gt(0)&g.f57_revenue.gt(g.f57_prior_revenue)
release=common&new.lt(old)
def stat(mask):
    per=mask.groupby(g.formation_date).sum()
    return {'rows':int(mask.sum()),'per_formation_min':int(per.min()),'per_formation_max':int(per.max())}
def mismatch(a,b):
    both=g[a].notna()&g[b].notna()
    return {'both_nonnull':int(both.sum()),'different':int((both&(g[a]!=g[b])).sum())}
result={'kind':'source_only_supplement_v2','source_frame_sha256':'49426ce33ef81e56af9102289c8854fe579dc2b8d37773b04c5293922165c66c',
        'target_generation_called':False,'returns_observed':False,
        'same_column_rule':'Use contract_liab when both fiscal years are non-null including zeros; otherwise adv_receipts when both years are non-null including zeros; never cross columns or sum them.',
        'contract_both':stat(contract),'advance_both':stat(advance),'both_types_available':stat(contract&advance),
        'same_column_eligible_growth':stat(common),'same_column_release_growth':stat(release),
        'prior_balance_asset_match':mismatch('prior_balance_total_assets','prior57_balance_detail_total_assets'),
        'prior_balance_fixed_match':mismatch('prior_balance_fix_assets','prior57_balance_detail_fix_assets'),
        'prior_balance_visible_match':mismatch('prior_balance_visible','prior57_balance_detail_visible'),
        'raw_indicator_bps_nonnull':0,'annual_indicator_bps_nonnull':0,
        'limitations':['Financial statement reclassification can still change a same-column balance.',
                       'A smaller customer obligation is not measured receipt or distributable shareholder cash.']}
path=OUT/'source-pair-supplement-v2.json'
assert not path.exists()
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ['same_column_eligible_growth','same_column_release_growth','prior_balance_asset_match','prior_balance_fixed_match','prior_balance_visible_match']},ensure_ascii=False))
