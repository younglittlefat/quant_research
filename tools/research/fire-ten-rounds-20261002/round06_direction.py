"""Read and archive FIRE74 source evidence; do not rank or replay candidates."""
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-06')
RUN = 'research-7afc15b58d80462b8ad047f3257504db'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-06/final-direction-check.json'
assert not DEST.exists()
s = CentralStore()
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 74 and not body['comparisons']
refs = []
def local(path):
    ref = reference(path)
    refs.append(ref)
    return read_json(path)

source = local(OUT / 'source-audit-v1.json')
component = local(OUT / 'source-component-proof.json')
mapping = local(OUT / 'financial-raw-mapping.json')
for doc in (source, component, mapping):
    assert not any(doc[k] for k in ('ranking_generated', 'targets_generated', 'returns_observed'))
    for key, ref in doc.items():
        if key.endswith('_ref'):
            assert file_hash(Path(ref['path'])) == ref['sha256']
            refs.append(ref)
rows = source['rows']
assert len(rows) == 85 and min(r['common_pool'] for r in rows) == 131
assert min(r['industry_capacity'] for r in rows) == 42
credit = [r for r in component['rows'] if r['key'] == 'credit_loss_concentration']
peer = [r for r in component['rows'] if r['key'] == 'peer_asymmetric_beta']
assert len(credit) == len(peer) == 15
assert all(r['identity_max_abs_error'] < r['tolerance'] == 1e-12 for r in credit)
assert all(r['ownpairedmask_each_beta'] and r['peer_final_pool'] == r['pool'] for r in peer)
assert all(r['positive_count_min'] >= 15 and r['negative_count_min'] >= 15 and
           r['positive_var_min'] > 0 and r['negative_var_min'] > 0 for r in peer)
details = pd.read_parquet(component['proof_ref']['path'])
c = details[details.key.eq('credit_loss_concentration')]
assert np.max(np.abs(c.HHI - (1 + c.positive_decline_CV2) / c.positive_decline_count)) < 1e-12
assert np.max(np.abs(c.decline_frequency - c.positive_decline_count / c.valid_sessions)) < 1e-15
assert len(mapping['rows']) == 51
assert all(r['actual_raw_value_and_own_dates_match'] and r['previous_assets_rawvalue_exactyear_match'] for r in mapping['rows'])
financial = pd.read_parquet(source['financial_proof_ref']['path'])
assert (financial.prior64_balance_fiscal_end == financial.end_date - pd.DateOffset(years=1)).all()
assert financial.prior64_balance_total_assets.gt(0).all()
assert (financial.prior64_balance_visible < financial.formation).all()
assert (financial.available_at <= financial.formation).all()
for key, prefix, fields in (
    ('cash_tax_refund', 'cash74_', ['n_cashflow_act', 'recp_tax_rends']),
    ('cash_equivalent_scope', 'fin_', ['c_cash_equ_end_period']),
    ('equity_capital_dependence', 'fin_', ['n_cashflow_act', 'c_recp_cap_contrib']),
):
    selected = financial[financial.key.eq(key)]
    assert np.isfinite(selected[[prefix + f for f in fields]].to_numpy(float)).all()
    assert (selected[prefix + 'visible'] < selected.formation).all()
    assert (selected[prefix + 'available'] <= selected.formation).all()
    if key == 'cash_equivalent_scope':
        assert selected.p_balance_money_cap.gt(0).all()
        assert (selected.p_balance_visible < selected.formation).all()
        assert (selected.p_balance_available <= selected.formation).all()
newcash = local(Path(mapping['new_cash_manifest']['path']))
assert not newcash['errors'] and len(newcash['pages']) == 40
for page in newcash['pages']:
    path = Path(page['path'])
    assert file_hash(path) == page['sha256']
    refs.append(reference(path))
for period in newcash['periods']:
    assert [p for p in newcash['pages'] if p['period'] == period][-1]['rows'] == 0
old_page_count = {}
for name in ('source_balance_manifest', 'old_cash_manifest'):
    ref = mapping[name]
    manifest = read_json(s.resolve(ref['sha256']))
    s.resolve_many(p['sha256'] for p in manifest['pages'])
    old_page_count[name] = len(manifest['pages'])
audit = read_json(Path(source['cashcomponents_audit_ref']['path']))
assert audit['samevisible_formed_CFO_rows'] == 28578 and audit['CFO_different_at_samevisible'] == 0
originals = []
for name in ('history-originals.json', 'history-extra-originals.json'):
    original = local(OUT / name)
    for ref in original['references']:
        assert file_hash(Path(ref['readback'])) == ref['sha256']
        assert file_hash(s.resolve(ref['sha256'])) == ref['sha256']
        originals.append(ref)
assert any('FSTA05-04' in r['path'] for r in originals)
assert any('research-b5a04c47f3e54551abb98245e3d6d0d1/plan.md' in r['path'].replace('\\', '/') for r in originals)
rep_ref = local(CHILD / 'reports' / RUN / 'receipts/representative.json')
rep = local(Path(rep_ref['path']))
assert reference(Path(rep_ref['path'])) == rep_ref
assert rep['initial_cash'] == 1e6 and rep['adapter_engine'] == 'FIRERound6'
steps = {'archive', 'audit', 'comparison', 'prepare', 'readback', 'replay', 'report'}
assert set(rep['steps']) == steps and all(x['status'] == 'passed' for x in rep['steps'].values())
for path, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / path) == sha
    assert file_hash(CHILD / 'src/quant_research' / path) == sha
refs.extend(r for step in rep['steps'].values() for r in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest', 'study_ref'))
refs.extend(reference(CHILD / 'tools/research' / RUN / name) for name in
            ('sources.py', 'policy.py', 'source_components.py', 'provenance.py', 'capture_cashcomponents.py', 'cashcomponents_frame.py'))
refs.extend([reference(CHILD / 'reports' / RUN / 'plan-draft-v2.md'), reference(Path(__file__)),
             reference(REPORT / 'round-06-final-direction-review.md')])
refs = list({(r['path'], r['sha256']): r for r in refs}.values())
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
write_json(DEST, {
    'sequence': 6, 'run_id': RUN, 'session_revision': revision,
    'checked_at': datetime.now(timezone.utc).isoformat(), 'candidate_comparisons_at_read': 0,
    'source_formation_rows': 85, 'financial_formations': 51, 'financial_rows_checked': len(financial),
    'component_rows_checked': len(details), 'maximum_HHI_identity_error': max(r['identity_max_abs_error'] for r in credit),
    'new_cash_pages': 40, 'old_provider_page_counts': old_page_count,
    'history_originals_read_back': len({r['sha256'] for r in originals}),
    'representative_steps': {k: rep['steps'][k]['status'] for k in sorted(steps)},
    'parent_backtests': 0, 'NAS_readback': True, 'archive': archive, 'refs': refs,
    'status': 'Five revised definitions accepted for native freeze/prepare; target and account evidence still required',
    'limits': 'Current vendor revisions, source-selected pools and exposed cohort. No first-vintage, all-history novelty, independent power or replacement certification. Original source/helper/read-only failures and parent history-label correction remain.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE74 pre-return direction passed:', len(financial), 'financial rows,', len(details), 'component rows, seven representative steps and NAS.', flush=True)
