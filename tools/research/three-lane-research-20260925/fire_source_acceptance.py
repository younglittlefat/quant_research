"""Independently reconstruct valid FIRE47 financial targets from frozen native inputs."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
WORK = Path('D:/git/quant-research-worktrees/sep25-fire47')
RUN = 'research-86d186bef13247ffa385a733c7843416'
OUT = WORK / 'artifacts/research-sessions' / RUN
DEST = ROOT / 'reports/three-lane-research-20260925/receipts/fire-source-acceptance.json'
assert not DEST.exists()
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1_000_000.))
f = a.feature_frame().copy()
age = (f.formation_date - f.end_date).dt.days
valid = age.ge(0) & age.le(550) & f.available_at.le(f.formation_date)
# Reconstruct independently of either research provider, before percentile ranks.
f['parent_resilience'] = f.groupby('formation_date')[['balance_resilience', 'recurring_earnings']].rank(pct=True).min(axis=1).where(f[['balance_resilience', 'recurring_earnings']].notna().all(axis=1))
f['op_cash'] = (f.n_cashflow_act / f.total_assets.where(f.total_assets > 0)).where(valid)
ranks = f.groupby('formation_date')[['balance_resilience', 'recurring_earnings', 'op_cash']].rank(pct=True)
f['cash_covered'] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
f['working_capital'] = (-(f.accounts_receiv + f.inventories - f.acct_payable.fillna(f.accounts_pay)) / f.total_assets.where(f.total_assets > 0)).where(valid)
rev = f.revenue.fillna(f.total_revenue)
f['op_margin'] = (f.operate_profit / rev.where(rev > 0)).where(valid)
f['deducted_yield'] = (f.profit_dedt / (f.circ_mv * 10000).where(f.circ_mv > 0)).where(valid)
f['deducted_assets'] = (f.profit_dedt / f.total_assets.where(f.total_assets > 0)).where(valid)
keys = {'FIRE47-02': ('cash_covered', 'parent_resilience'), 'FIRE47-03': ('working_capital', None),
        'FIRE47-04': ('op_margin', None), 'FIRE47-05': ('deducted_yield', 'deducted_assets')}
fields = ['cash_covered', 'working_capital', 'op_margin', 'deducted_assets', 'deducted_yield', 'op_cash']
for key in fields:
    assert f.loc[~valid, key].isna().all(), key
rows = []
source_refs = []
for item, (key, parent) in keys.items():
    result_path = OUT / 'campaign-corrected/bank_fire_cashflow/items' / item / 'result.json'
    result = read_json(result_path)
    source_refs.append(reference(result_path))
    for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1), ('parent', 0 if parent is None else 1)]:
        expected, _ = stocks.targets(f, a.lane, parent if role == 'parent' and parent else key, direction=direction, end=a.end)
        ref = result['accounts'][role]
        tables, _ = RunStore(OUT / 'campaign-corrected/_accounts').load_account(ref['account_id'], ref['identity'], required=True)
        actual = tables['frozen_targets']
        cols = ['formation_date', 'ts_code', 'target_weight']
        expected = expected[cols].sort_values(cols[:2]).reset_index(drop=True)
        actual = actual[cols].sort_values(cols[:2]).reset_index(drop=True)
        expected.formation_date = pd.to_datetime(expected.formation_date)
        actual.formation_date = pd.to_datetime(actual.formation_date)
        pd.testing.assert_frame_equal(expected, actual, check_exact=False, rtol=1e-13, atol=1e-15)
        chosen = actual[~actual.ts_code.isin(['511010.SH', '511260.SH'])].merge(
            f[['formation_date', 'ts_code', 'end_date', 'available_at']], on=cols[:2], how='left', validate='one_to_one')
        chosen_age = (chosen.formation_date - chosen.end_date).dt.days
        assert len(chosen) == 170 and chosen_age.between(0, 550).all()
        assert chosen.available_at.le(chosen.formation_date).all()
        rows.append({'item_id': item, 'role': role, 'account_id': ref['account_id'], 'targets': len(actual),
                     'stock_targets': len(chosen), 'max_age_days': int(chosen_age.max()), 'all_targets_match_independent_reconstruction': True})
provider = WORK / 'tools/research' / RUN / 'study.py'
assert file_hash(provider) == 'a36ce5ee2b56bf8fb97551b79152e74a6965ec29d4f5ea59ee06e5d606c08508'
source_refs.extend([reference(provider), reference(WORK / 'tools/research' / RUN / 'study_corrected.py'),
                    reference(WORK / 'reports' / RUN / 'source-expiry-correction-plan.md')])
store = CentralStore()
store.archive_evidence(source_refs, ROOT)
store.resolve_many(r['sha256'] for r in source_refs)
write_json(DEST, {'status': 'passed', 'run_id': RUN, 'valid_final_mechanisms': ['original FIRE47-01', 'corrected FIRE47-02', 'corrected FIRE47-03', 'corrected FIRE47-04', 'corrected FIRE47-05'],
    'invalid_original_attempts_preserved': ['FIRE47-02', 'FIRE47-03', 'FIRE47-04', 'FIRE47-05'],
    'whole_pool_mask_before_ranking': True, 'checked_fields': fields, 'roles': rows, 'source_refs': source_refs,
    'scope': 'Read-only frozen source, full feature pool masking, independent native target reconstruction, and real account target comparison. No account rerun; current-vintage PIT limitations remain.'})
store.archive_evidence([reference(DEST)], ROOT)
print(json.dumps({'status': 'passed', 'roles': len(rows), 'stock_targets': sum(r['stock_targets'] for r in rows), 'account_reruns': 0}))
