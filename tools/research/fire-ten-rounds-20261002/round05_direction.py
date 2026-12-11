"""Archive the read-only FIRE73 source/definition review; never form targets."""
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-05')
RUN = 'research-4d4f36dbb67c48f2b42c3bfbf5176a46'
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
OUT = CHILD / 'artifacts/research-sessions' / RUN
DEST = REPORT / 'receipts/round-05/final-direction-check.json'
assert not DEST.exists()
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 73
assert not body['comparisons'], 'Direction review must precede candidate accounts.'
source_path = CHILD / 'reports' / RUN / 'receipts/source-final.json'
source = read_json(source_path)
assert not any(source[k] for k in ('ranking_generated', 'targets_generated', 'returns_observed'))
refs = [reference(source_path)]
for key, value in source.items():
    if key.endswith('_ref'):
        assert file_hash(Path(value['path'])) == value['sha256'], key
        refs.append(value)
audit = read_json(Path(source['audit_ref']['path']))
rows = audit['rows']
assert len(rows) == 85 and min(r['common_pool'] for r in rows) == 214
assert min(r['industry_capacity'] for r in rows) >= 10
active = [r for r in rows if not r['warmup'] and r['key'] != 'supplier_cost_cash_gap']
assert len(active) == 60
assert all(r['window_sessions'] == 120 and r['previous_session_cutoff'] for r in active)
assert all(r['window_end'] < r['formation'] and r['valid_min'] >= 90 and r['pairs_min'] >= 60 for r in active)
peer = [r for r in active if r['key'] == 'peer_lag_response']
assert len(peer) == 15
assert all(r['peer_reference_pool_equals_final_pool'] and r['peer_final_source_pool'] == r['common_pool'] for r in peer)
peer_fields = ('own_negative_pairs_min', 'own_nonnegative_pairs_min', 'peer_negative_pairs_min', 'peer_nonnegative_pairs_min')
assert all(r[k] >= 15 for r in peer for k in peer_fields)
cross = [r for r in active if r['key'] == 'cross_session_offset']
assert all(r['bridge_identity_max_abs_error'] < r['tolerance'] == 1e-12 for r in cross)
credit = [r for r in active if r['key'] == 'credit_decline_duration']
financial = pd.read_parquet(source['financial_detail_ref']['path'])
fields = ['p_income_oper_cost', 'fin_c_paid_goods_s', 'fin_n_cashflow_act', 'supplier_payable', 'prior64_balance_total_assets']
assert np.isfinite(financial[fields].to_numpy(float)).all()
assert financial.prior64_balance_total_assets.gt(0).all()
assert (financial.prior64_balance_fiscal_end == financial.end_date - pd.DateOffset(years=1)).all()
for key in ('p_income_available', 'fin_available'):
    assert (financial[key] <= financial.formation).all(), key
for key in ('p_income_visible', 'fin_visible', 'balance_detail_visible', 'prior64_balance_visible'):
    assert (financial[key] < financial.formation).all(), key
financial_source = read_json(source['financial_proof_ref']['path'])
assert len(financial_source['rows']) == 17
assert all(r['exact_income_cash_period_value_available'] and r['previous_asset_exact_year'] for r in financial_source['rows'])
for label in ('income_manifest', 'cash_manifest'):
    sha = financial_source[label]['sha256']
    assert file_hash(store.resolve(sha)) == sha
rep_path = OUT / 'representative/representative.json'
rep = read_json(rep_path)
assert rep['initial_cash'] == 1e6 and rep['adapter_engine'] == 'FIRERound6'
expected = {'archive', 'audit', 'comparison', 'prepare', 'readback', 'replay', 'report'}
assert set(rep['steps']) == expected
assert all(step['status'] == 'passed' for step in rep['steps'].values())
for relative, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / relative) == sha
    assert file_hash(CHILD / 'src/quant_research' / relative) == sha
refs.append(reference(rep_path))
refs.extend(r for step in rep['steps'].values() for r in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest', 'study_ref'))
for name in ('history-originals.json', 'history-extra-originals.json', 'history-final-originals.json', 'withdrawn-payment-proof.json'):
    refs.append(reference(OUT / name))
for name in ('common.py', 'provenance_v4.py', 'source_final_audit.py'):
    refs.append(reference(CHILD / 'tools/research' / RUN / name))
refs.extend([reference(Path(__file__)), reference(REPORT / 'round-05-final-direction-review.md')])
refs = list({(r['path'], r['sha256']): r for r in refs}.values())
for ref in refs:
    assert file_hash(Path(ref['path'])) == ref['sha256']
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(ref['sha256'] for ref in refs)
result = {'sequence': 5, 'run_id': RUN, 'session_revision': revision,
          'checked_at': datetime.now(timezone.utc).isoformat(), 'candidate_comparisons_at_read': 0,
          'source_formation_rows': len(rows), 'financial_rows_checked': len(financial),
          'financial_periods_checked': 17, 'financial_original_pages': {'income': 38, 'cashflow': 40},
          'peer_conditional_pair_minima': {key: min(r[key] for r in peer) for key in peer_fields},
          'maximum_bridge_identity_error': max(r['bridge_identity_max_abs_error'] for r in cross),
          'maximum_tie_group_fraction': max(r['largest_exact_tie_fraction'] for r in credit),
          'representative_steps': {key: rep['steps'][key]['status'] for key in sorted(expected)},
          'parent_backtests': 0, 'NAS_readback': True, 'archive': archive, 'refs': refs,
          'status': 'Five definitions approved for native freeze/prepare; targets and accounts require subsequent checks',
          'limits': 'Current vendor source; no first-vintage PIT or all-history novelty certification. Original serialized legacy bytes remain unverified. Parent read-only wrong paths and truncated terminal output retained; no account was rerun.'}
write_json(DEST, result)
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE73 direction, 85 source rows,', len(financial), 'financial rows, seven representative steps and NAS passed.', flush=True)
