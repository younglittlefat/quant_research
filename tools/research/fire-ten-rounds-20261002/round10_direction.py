"""Bind FIRE78 source-only definitions and original financial rows before targets."""
from datetime import datetime, timezone
from pathlib import Path
import ast
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-10/direction-check.json'
assert not DEST.exists()
s = CentralStore()
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 78 and not body['comparisons']
refs = []
def local(path):
    refs.append(reference(path))
    return read_json(path)
def bind(ref):
    assert file_hash(Path(ref['path'])) == ref['sha256'], ref
    refs.append(ref)

evidence = local(CHILD / 'reports' / RUN / 'receipts/direction-evidence-v2.json')
assert not evidence['targets_generated'] and not evidence['returns_observed']
for name, ref in evidence['refs'].items():
    if name == 'study.py':
        old = CHILD / 'tools/research' / RUN / 'study-draft-v2-before-metadata.py'
        assert file_hash(old) == ref['sha256']
        refs.append(reference(old))
    else:
        bind(ref)
metadata_correction = local(CHILD / 'reports' / RUN / 'receipts/study-metadata-correction.json')
old_study = CHILD / 'tools/research' / RUN / 'study-draft-v2-before-metadata.py'
new_study = CHILD / 'tools/research' / RUN / 'study.py'
assert old_study.read_text(encoding='utf-8').replace('candidateandthreecontrolsfivecases', 'candidateandnecessarycontrolsfivecases') == new_study.read_text(encoding='utf-8')
bind(reference(new_study))
for path in (CHILD / 'tools/research' / RUN).glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    refs.append(reference(path))
source = local(OUT / 'source-audit-v3.json')
probe = local(OUT / 'input-formula-probe-v1.json')
control_probe = local(OUT / 'input-formula-control-summary-v2.json')
assert len(control_probe['rows']) == 85 and not control_probe['targets_generated'] and not control_probe['returns_observed']
for original, current in zip(probe['rows'], control_probe['rows']):
    assert (original['key'], original['formation'], original['pool']) == (current['key'], current['formation'], current['pool'])
    assert original['score_stats']['candidate'] == current['score_stats']['candidate']
    if not original['warmup'] and original['key'] == 'own_state_variance_asymmetry':
        assert current['score_stats']['parent']['min'] == -original['score_stats']['parent']['max']
        assert current['score_stats']['parent']['max'] == -original['score_stats']['parent']['min']
    if not original['warmup'] and original['key'] == 'central_return_kurtosis':
        assert current['score_stats']['extra']['min'] == -original['score_stats']['control']['max']
        assert current['score_stats']['extra']['max'] == -original['score_stats']['control']['min']
        assert current['score_stats']['risk'] == original['score_stats']['extra']
assert all(not z[k] for z in (source, probe) for k in ('rankings_generated', 'targets_generated', 'returns_observed'))
assert len(source['rows']) == len(probe['rows']) == 85
assert all(row['pool'] >= 40 and row['industry_capacity'] >= 8 for row in source['rows'])
pool = pd.read_parquet(OUT / 'source-common-pool-v3.parquet')
assert not pool.duplicated(['source_key', 'formation_date', 'ts_code']).any()
for row in source['rows']:
    g = pool[pool.source_key.eq(row['key']) & pool.formation_date.eq(pd.Timestamp(row['formation']))]
    assert len(g) == row['pool']
    assert int(g.groupby('industry').size().clip(upper=2).sum()) == row['industry_capacity']
    assert (g.close_price * 100 <= 38000).all()

a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
baskets = [row for row in source['rows'] if row['key'] == 'basket_covariance_selection']
assert sum(row['warmup'] for row in baskets) == 3
bond_events = set()
for row in baskets:
    if row['warmup']:
        continue
    day = pd.Timestamp(row['formation']); i = a.market.day_index[day]
    assert row['window_sessions'] == row['valid_min'] == 120
    assert pd.Timestamp(row['window_start']) == a.market.calendar[i - 120]
    assert pd.Timestamp(row['window_end']) == a.market.calendar[i - 1]
    assert row['pool'] >= 1112
    for e in row['bond_gross_ex_events']:
        assert pd.Timestamp(e['pay_date']) <= a.market.calendar[i - 1]
        bond_events.add((e['ts_code'], e['ex_date'], e['cash_per_share']))
assert len(bond_events) == 2
action_path = OUT / 'source-actions-v1.parquet'
refs.append(reference(action_path))
actions = pd.read_parquet(action_path)
all_bonds = actions[actions.ts_code.isin(['511010.SH', '511260.SH'])]
assert len(all_bonds) == 4
assert int(all_bonds.ex_date.gt(pd.Timestamp(baskets[-1]['formation'])).sum()) == 2
for row in probe['rows']:
    for role, stat in row['score_stats'].items():
        assert np.isfinite(stat['min']) and np.isfinite(stat['max']) and stat['unique'] > 0
    for field in ('mixture_variance_identity_max_error', 'kurtosis_identity_max_error', 'diagonal_variance_error'):
        if field in row:
            assert row[field] < 1e-12

def originals(manifest):
    assert not manifest['errors']
    parts = []
    for page in manifest['pages']:
        path = Path(page['path'])
        if not path.exists():
            path = s.resolve(page['sha256'])
        assert file_hash(path) == page['sha256']
        raw = local(path)
        assert raw['code'] == 0 and raw['data']['fields'] == page['fields']
        assert len(raw['data']['items']) == page['rows']
        parts.append(pd.DataFrame(raw['data']['items'], columns=raw['data']['fields']))
    raw = pd.concat(parts, ignore_index=True).drop_duplicates()
    for c in ('ann_date', 'f_ann_date', 'end_date'):
        raw[c] = pd.to_datetime(raw[c], format='%Y%m%d', errors='coerce')
    raw['visible'] = raw[['ann_date', 'f_ann_date']].max(axis=1)
    raw['available'] = raw.visible.map(lambda d: a.market.calendar[a.market.calendar.searchsorted(d, side='right')] if pd.notna(d) and a.market.calendar.searchsorted(d, side='right') < len(a.market.calendar) else pd.NaT)
    raw['update_flag'] = pd.to_numeric(raw.update_flag, errors='coerce')
    return raw

manifest = local(OUT / 'provider-goodwill-manifest-v2.json')
assert len(manifest['pages']) == 40 and manifest['permission_points_ceiling'] == 8000
balance = originals(manifest)
assert len(balance) == 59498
cash_manifest = local(OUT / 'provider-cashcomponents-manifest-v2.json')
assert len(cash_manifest['pages']) == 40
cash = originals(cash_manifest)
financial = pool[pool.source_key.eq('goodwill_balance_intensity')].copy()
assert len(financial) == 12070
assert financial.balance78_goodwill.gt(0).all() and financial.balance78_intan_assets.ge(0).all()
assert financial.balance78_total_assets.gt(0).all() and financial.prior64_balance_total_assets.gt(0).all()
assert financial.prior64_balance_fiscal_end.eq(financial.end_date - pd.DateOffset(years=1)).all()
assert financial.prior64_balance_visible.lt(financial.formation_date).all()
assert (financial.formation_date - financial.end_date).dt.days.between(0, 550).all()
assert not financial.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托').any()
for day, frame in financial.groupby('formation_date'):
    for raw, prefix, fields in ((balance, 'balance78_', ['goodwill', 'intan_assets', 'total_assets']), (cash, 'cash76_', ['n_cashflow_act'])):
        z = raw[raw.visible.lt(day) & raw.available.le(day) & raw.report_type.astype(str).eq('1') & raw.comp_type.astype(str).eq('1')]
        z = z.sort_values(['ts_code', 'end_date', 'visible', 'update_flag'], kind='mergesort').drop_duplicates(['ts_code', 'end_date'], keep='last')
        z = z[['ts_code', 'end_date', 'visible', 'available', *fields]].rename(columns={c: 'raw_' + c for c in ['visible', 'available', *fields]})
        joined = frame.merge(z, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
        assert joined[prefix + 'comp_type'].astype(str).str.replace('.0', '', regex=False).eq('1').all()
        for c in ['visible', 'available']:
            assert joined[prefix + c].eq(joined['raw_' + c]).all(), (day, prefix, c)
        for c in fields:
            assert joined[prefix + c].eq(pd.to_numeric(joined['raw_' + c])).all(), (day, prefix, c)
assets = stocks.annual_source(a.context.snapshot('stocks'), 'balance_detail', ['total_assets'])
assets = assets.rename(columns={'total_assets': 'raw_assets', 'balance_detail_visible': 'raw_asset_visible'})
assets.end_date += pd.DateOffset(years=1)
z = financial.merge(assets[['ts_code', 'end_date', 'raw_assets', 'raw_asset_visible']], on=['ts_code', 'end_date'], how='left', validate='many_to_one')
assert z.prior64_balance_total_assets.eq(z.raw_assets).all()
assert z.prior64_balance_visible.eq(z.raw_asset_visible).all()
assert financial.balance78_total_assets.eq(financial.total_assets).all()

history_objects = set()
for name in ('history-originals.json', 'history-focused-originals.json', 'history-exact-originals.json'):
    h = local(OUT / name)
    for ref in h['references']:
        assert file_hash(Path(ref['readback'])) == ref['sha256'] == file_hash(s.resolve(ref['sha256']))
        refs.append(reference(Path(ref['readback'])))
        history_objects.add(ref['sha256'])
h = local(OUT / 'history-entry-originals.json')
assert h['previous_run'] == 'research-8f71cf0e948e4323b0b41952c98a1ba6' and len(h['refs']) == 11
assert {r['label'] for r in h['refs']} == {f'FIRE77-{i:02}/{name}' for i in range(1, 6) for name in ('economic-review.json', 'review.md')} | {'closeout.json'}
for ref in h['refs']:
    assert file_hash(Path(ref['restored'])) == ref['original']['sha256'] == file_hash(s.resolve(ref['original']['sha256']))
    refs.append(reference(Path(ref['restored'])))
    history_objects.add(ref['original']['sha256'])
h = local(OUT / 'history-previous-campaign-originals-v2.json')
assert len(h['refs']) == 10 and h['no_separate_trials']
for ref in h['refs']:
    assert file_hash(Path(ref['readback'])) == ref['sha256'] == file_hash(s.resolve(ref['sha256']))
    refs.append(reference(Path(ref['readback'])))
    history_objects.add(ref['sha256'])

rep_ref = local(CHILD / 'reports' / RUN / 'receipts/representative.json')
bind(rep_ref)
rep = local(Path(rep_ref['path']))
steps = {'archive', 'audit', 'comparison', 'prepare', 'readback', 'replay', 'report'}
assert rep['initial_cash'] == 1e6 and set(rep['steps']) == steps
assert all(z['status'] == 'passed' for z in rep['steps'].values())
for path, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / path) == sha == file_hash(CHILD / 'src/quant_research' / path)
refs.extend(ref for step in rep['steps'].values() for ref in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest', 'study_ref'))
refs += [reference(REPORT / 'round-10-direction-review.md'), reference(Path(__file__))]
refs += [reference(ROOT / 'artifacts/fire-ten-rounds-20261002' / name) for name in ('round10_direction.before-bond-count.py', 'round10-direction-review.before-bond-count.md', 'logs/round10-direction-check.bond-count-failure.stdout.txt')]
refs += [reference(ROOT / 'artifacts/fire-ten-rounds-20261002' / name) for name in ('round10_direction.before-history-count.py', 'logs/round10-direction-check-v2.stdout.txt')]
refs = list({(r['path'], r['sha256']): r for r in refs}.values())
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
write_json(DEST, {
    'sequence': 10, 'run_id': RUN, 'session_revision': revision,
    'checked_at': datetime.now(timezone.utc).isoformat(), 'candidate_comparisons_at_read': 0,
    'status': 'approved to freeze definitions and prepare targets; actual target gate before first comparison, first economic review before remaining four',
    'source_formation_groups': 85, 'financial_rows_checked': len(financial),
    'expected_role_paths': {'FIRE78-01': 26, 'FIRE78-02': 26, 'FIRE78-03': 26, 'FIRE78-04': 26, 'FIRE78-05': 31, 'total': 135},
    'goodwill_original_pages': 40, 'cashflow_original_pages': 40,
    'basket_active_formations': 14, 'bond_ledger_events': 4, 'bond_event_records_actually_in_signal': sorted(bond_events),
    'history_exact_unique_objects_verified': len(history_objects),
    'representative_steps': {k: rep['steps'][k]['status'] for k in sorted(steps)},
    'parent_backtests': 0, 'NAS_readback': True, 'archive': archive, 'refs': refs,
    'limits': 'Current vendor revisions are not certified original PIT; source rows are not independent events. Source-only code computes an unused 35/15 bondproxy; actual selector explicitly uses bondreturns @ (25%,15%).',
    'parent_read_error': 'An initial read requested nonexistent round09_initial.py and run.ps1; corrected by inventory. Initial stdout redirect failed because the logs directory was absent, before Python started; it was created and rerun. The initial source assertion confused four ledger bond events with the two actually in formation lookbacks. A second assertion expected only ten predecessor reviews but the child correctly included its closeout as the eleventh original. Original scripts, draft and failed stdout are preserved. No source or economic account mutation.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE78 direction approved: 85 pools, 12070 financial rows, 80 original pages, seven representative steps, zero parent backtests.', flush=True)
