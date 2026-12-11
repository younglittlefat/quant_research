"""Verify FIRE75 input mappings and algebra before target generation; no backtests."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-07')
RUN = 'research-4f336a16ee924bf885421c11ba8b3b7d'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-07/final-direction-check.json'
parser = argparse.ArgumentParser()
parser.add_argument('--clarification', required=True)
args = parser.parse_args()
assert not DEST.exists()
s = CentralStore()
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 75 and not body['comparisons']
refs = []
def local(path):
    refs.append(reference(path))
    return read_json(path)
source = local(OUT / 'source-audit-v2.json')
component = local(OUT / 'source-components.json')
semantics = local(OUT / 'source-semantics.json')
for doc in (source, component, semantics):
    assert not any(doc[k] for k in ('rankings_generated', 'targets_generated', 'returns_observed'))
    for key, ref in doc.items():
        if key.endswith('_ref'):
            assert file_hash(Path(ref['path'])) == ref['sha256']
            refs.append(ref)
assert len(source['rows']) == 85 and len(component['rows']) == 79
assert all(r['common_pool'] >= 40 and r['industry_slot_capacity'] >= 10 for r in source['rows'])
for row in component['rows']:
    assert all(n == row['pool'] for n in row['finite_roles'].values())
entropy_rows = [r for r in component['rows'] if r['key'] == 'sign_transition_entropy']
sector_rows = [r for r in component['rows'] if r['key'] == 'partial_industry_loading']
assert len(entropy_rows) == len(sector_rows) == 15
assert all(r['closedform_vs_jointOLS_max_error'] < r['tolerance'] == 1e-9 and r['max_standardized_condition'] <= 100 for r in sector_rows)
for row in source['rows']:
    if row['key'] == 'partial_industry_loading' and not row['warmup']:
        assert row['min_valid_own_sector_peers'] >= 5 and row['maximum_standardized_condition_number'] <= 100
    if row['key'] == 'sign_transition_entropy' and not row['warmup']:
        assert row['pair_min'] >= 75 and min(row['previous_sign_pair_counts_min'].values()) >= 15
detail = pd.read_parquet(component['detail_ref']['path'])
source_detail = pd.read_parquet(source['detail_ref']['path'])
ent = detail[detail.key.eq('sign_transition_entropy')]
probability = (ent.parent_raw.to_numpy() + 1) / 2
assert np.all((probability >= 0) & (probability <= 1))
expected_entropy = -(probability * np.log2(np.maximum(probability,1e-300)) + (1-probability) * np.log2(np.maximum(1-probability,1e-300)))
assert np.max(np.abs(ent.control_raw.to_numpy() + expected_entropy)) < 1e-12
assert (ent.candidate_raw >= ent.control_raw - 1e-12).all()
assert ent.candidate_raw.between(-1-1e-12, 1e-12).all()
zero = detail[detail.key.eq('zero_price_change')]
assert zero.candidate_raw.between(-1, 0).all()
financial_keys = ['accounting_consumption_cash', 'noncash_reconciliation_residual']
financial = source_detail[source_detail.key.isin(financial_keys)].copy()
assert (financial.prior64_balance_fiscal_end == financial.end_date - pd.DateOffset(years=1)).all()
assert financial.prior64_balance_total_assets.gt(0).all()
assert (financial.prior64_balance_visible < financial.formation).all()
assert (financial.cash75_visible < financial.formation).all()
assert (financial.cash75_available <= financial.formation).all()
assert (financial.available_at <= financial.formation).all()
assert (financial.formation - financial.end_date).dt.days.between(0,550).all()
assert financial.cash75_comp_type.astype(str).eq('1').all()
assert not financial.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托').any()
reuse = local(OUT / 'cashcomponents-reuse.json')
assert reuse['source_calls'] == 0
manifest = read_json(s.resolve(reuse['manifest_sha256']))
assert not manifest['errors']
raw_chunks = []
for page in manifest['pages']:
    page_path = s.resolve(page['sha256'])
    assert file_hash(page_path) == page['sha256']
    if page['rows']:
        raw = read_json(page_path)
        raw_chunks.append(pd.DataFrame(raw['data']['items'], columns=raw['data']['fields']))
raw = pd.concat(raw_chunks, ignore_index=True)
for column in ('ann_date','f_ann_date','end_date'):
    raw[column] = pd.to_datetime(raw[column], errors='coerce')
raw = raw[raw.report_type.astype(str).eq('1') & raw.end_date.dt.month.eq(12) & raw.end_date.dt.day.eq(31)].copy()
raw['visible'] = raw[['ann_date','f_ann_date']].max(axis=1)
raw = raw.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'], keep='last')
fields = ['n_cashflow_act','depr_fa_coga_dpba','amort_intang_assets','lt_amort_deferred_exp','im_net_cashflow_oper_act','net_profit','prov_depr_assets']
for column in fields:
    raw[column] = pd.to_numeric(raw[column], errors='coerce')
joined = financial.merge(raw[['ts_code','end_date','visible',*fields]], on=['ts_code','end_date'], validate='many_to_one')
assert len(joined) == len(financial)
assert joined.cash75_visible.eq(joined.visible).all()
for key in financial_keys:
    rows = joined[joined.key.eq(key)]
    required = fields[:4] if key == financial_keys[0] else fields
    for column in required:
        assert rows['cash75_' + column].eq(rows[column]).all(), (key,column)
merged = detail.merge(financial, on=['key','formation','ts_code'], validate='one_to_one')
D = merged[['cash75_' + c for c in fields[1:4]]].sum(axis=1)
A = merged.prior64_balance_total_assets
expected = np.where(merged.key.eq(financial_keys[0]),
                    (merged.cash75_n_cashflow_act-D)/A,
                    (merged.cash75_im_net_cashflow_oper_act-merged.cash75_net_profit-D-merged.cash75_prov_depr_assets)/A)
assert np.max(np.abs(merged.candidate_raw-expected)) < 1e-12
assert all(r.get('previous_asset_raw_exact_value_year_visible', False) for r in component['rows'] if r['key'] in financial_keys)
originals = []
for name in ('history-originals.json','history-extra-originals.json'):
    for ref in local(OUT / name)['references']:
        assert file_hash(Path(ref['readback'])) == ref['sha256']
        assert file_hash(s.resolve(ref['sha256'])) == ref['sha256']
        originals.append(ref)
latest = local(OUT / 'history-latest-originals.json')
assert latest['previous_completed'] == 'research-7afc15b58d80462b8ad047f3257504db' and len(latest['rows']) == 5
for row in latest['rows']:
    for key in ('machine','report'):
        s.resolve(row[key]['sha256'])
rep_ref = local(CHILD / 'reports' / RUN / 'receipts/representative.json')
rep = local(Path(rep_ref['path']))
assert reference(Path(rep_ref['path'])) == rep_ref
assert rep['initial_cash'] == 1e6 and rep['adapter_engine'] == 'FIRERound6'
steps = {'archive','audit','comparison','prepare','readback','replay','report'}
assert set(rep['steps']) == steps and all(row['status'] == 'passed' for row in rep['steps'].values())
for path, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / path) == sha == file_hash(CHILD / 'src/quant_research' / path)
refs.extend(ref for step in rep['steps'].values() for ref in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest','study_ref'))
refs.extend(reference(CHILD / 'tools/research' / RUN / name) for name in ('sources.py','policy.py','source_components.py','source_audit.py','reuse_cash_source.py','source_semantics.py'))
refs.extend([reference(CHILD / 'reports' / RUN / 'plan-draft.md'), reference(Path(args.clarification)), reference(Path(__file__)), reference(REPORT / 'round-07-final-direction-review.md')])
refs = list({(r['path'],r['sha256']):r for r in refs}.values())
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(ref['sha256'] for ref in refs)
write_json(DEST, {
    'sequence':7,'run_id':RUN,'session_revision':revision,'checked_at':datetime.now(timezone.utc).isoformat(),
    'candidate_comparisons_at_read':0,'source_formation_rows':85,'nonwarmup_component_formations':79,
    'component_security_rows':len(detail),'financial_rows_checked_against_original_pages':len(financial),
    'direct_indirect_CFO_unequal_formation_rows':sum(r.get('direct_vs_indirect_CFO_different') or 0 for r in source['rows']),
    'reused_cash_pages':len(manifest['pages']),'maximum_joint_OLS_diagnostic_error':max(r['closedform_vs_jointOLS_max_error'] for r in sector_rows),
    'history_originals_NAS_verified':len({r['sha256'] for r in originals}),'latest_predecessor_reviews':5,
    'representative_steps':{k:rep['steps'][k]['status'] for k in sorted(steps)},'parent_backtests':0,
    'NAS_readback':True,'archive':archive,'refs':refs,
    'status':'Five source-backed questions accepted for native freeze/prepare; target and account evidence still required',
    'limits':'Current vendor revisions and exposed cohort; incomplete history search is not novelty certification. Specified cashflow components are not all capital consumption or a complete cashflow bridge. Historical references not rerun as exact fathers cannot support upgrade claims.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE75 direction passed',len(financial),'raw-mapped financial rows,',len(detail),'component rows, seven representative steps and NAS', flush=True)
