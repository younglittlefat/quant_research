"""Independently bind FIRE77 financial source rows to both original captures."""
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
OUT = CHILD / 'artifacts/research-sessions' / RUN
DEST = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-09/source-raw-row-check.json'
assert not DEST.exists()
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and not body['comparisons']
refs = []
def local(path):
    refs.append(reference(path))
    return read_json(path)

source = local(OUT / 'source-audit-v2.json')
assert not any(source[k] for k in ('rankings_generated', 'targets_generated', 'returns_observed'))
assert file_hash(Path(source['source_ref']['path'])) == source['source_ref']['sha256']
refs.append(source['source_ref'])
pool_path = OUT / 'source-common-pool-v2.parquet'
refs.append(reference(pool_path))
pool = pd.read_parquet(pool_path)
assert not pool.duplicated(['source_key', 'formation_date', 'ts_code']).any()
keys = ('investment_cash_book_gap', 'fairvalue_adjustment_discontinuity', 'cash_tax_discontinuity')
financial = pool[pool.source_key.isin(keys)].copy()
assert financial.prior64_balance_total_assets.gt(0).all()
assert financial.prior64_balance_fiscal_end.eq(financial.end_date - pd.DateOffset(years=1)).all()
assert financial.prior64_balance_visible.lt(financial.formation_date).all()
assert financial.available_at.le(financial.formation_date).all()
assert (financial.formation_date - financial.end_date).dt.days.between(0, 550).all()
assert not financial.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托').any()
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))

def annual(manifest, fields, endpoint=None):
    assert not manifest['errors']
    parts = []
    count = 0
    for page in manifest['pages']:
        if endpoint and page['endpoint'] != endpoint:
            continue
        raw_path = store.resolve(page['sha256'])
        assert file_hash(raw_path) == page['sha256']
        refs.append(reference(raw_path))
        raw = read_json(raw_path)
        assert raw['code'] == 0 and raw['data']['fields'] == page['fields']
        assert len(raw['data']['items']) == page['rows']
        count += 1
        if page['rows']:
            parts.append(pd.DataFrame(raw['data']['items'], columns=raw['data']['fields']))
    raw = pd.concat(parts, ignore_index=True)
    for column in ('ann_date', 'f_ann_date', 'end_date'):
        raw[column] = pd.to_datetime(raw[column], errors='coerce')
    raw = raw[raw.report_type.astype(str).eq('1') & raw.end_date.dt.month.eq(12) & raw.end_date.dt.day.eq(31)].copy()
    raw['visible'] = raw[['ann_date', 'f_ann_date']].max(axis=1)
    raw = raw.dropna(subset=['visible']).sort_values(['ts_code', 'end_date', 'visible', 'update_flag']).drop_duplicates(['ts_code', 'end_date'], keep='last')
    for column in fields:
        raw[column] = pd.to_numeric(raw[column], errors='coerce')
    index = a.market.calendar.searchsorted(raw.visible.to_numpy(), side='right')
    raw['available'] = pd.to_datetime([a.market.calendar[i] if i < len(a.market.calendar) else pd.NaT for i in index])
    return raw, count

captured76 = local(OUT / 'provider-cashcomponents-manifest-v2.json')
raw76, pages76 = annual(captured76, ['c_recp_return_invest', 'invest_loss', 'loss_fv_chg', 'n_cashflow_act'])
assert pages76 == 40
def verify_join(frame, raw, columns, prefix, previous=False):
    copied = raw[['ts_code', 'end_date', 'visible', 'available', *columns]].copy()
    copied['original_fiscal_end'] = copied.end_date
    if previous:
        copied.end_date += pd.DateOffset(years=1)
    copied = copied.rename(columns={c: 'source_' + c for c in copied if c not in ('ts_code', 'end_date')})
    joined = frame.merge(copied, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
    assert len(joined) == len(frame)
    for column in columns:
        assert joined[prefix + column].notna().all()
        assert joined[prefix + column].eq(joined['source_' + column]).all(), (prefix, column)
    assert joined[prefix + 'visible'].eq(joined.source_visible).all()
    assert joined[prefix + 'available'].eq(joined.source_available).all()
    assert joined.source_visible.lt(joined.formation_date).all()
    assert joined.source_available.le(joined.formation_date).all()
    if previous:
        assert joined.source_original_fiscal_end.eq(joined.end_date - pd.DateOffset(years=1)).all()
    return len(joined)

investment = financial[financial.source_key.eq(keys[0])]
fairvalue = financial[financial.source_key.eq(keys[1])]
verify_join(investment, raw76, ['c_recp_return_invest', 'invest_loss', 'n_cashflow_act'], 'cash76_')
verify_join(fairvalue, raw76, ['loss_fv_chg', 'invest_loss', 'n_cashflow_act'], 'cash76_')
verify_join(fairvalue, raw76, ['loss_fv_chg'], 'prior77_cash76_', previous=True)
assert investment.cash76_c_recp_return_invest.ge(0).all()
assert (fairvalue.cash76_loss_fv_chg.ne(0) | fairvalue.prior77_cash76_loss_fv_chg.ne(0)).all()
assert fairvalue.prior77_fiscal_end.eq(fairvalue.end_date - pd.DateOffset(years=1)).all()
for frame in (investment, fairvalue):
    matched = frame.merge(raw76[['ts_code', 'end_date', 'comp_type']], on=['ts_code', 'end_date'], how='left', validate='many_to_one')
    assert matched.cash76_comp_type.astype(str).eq('1').all()
    assert matched.comp_type.astype(str).eq('1').all()

retired58 = local(ROOT / 'reports/fire-ten-rounds-20261001/receipts/round-10/retirement.json')
assert retired58['run_id'] == 'research-eb07bfd254b7436fac6c1fef342cef2d'
manifest58_path = Path(retired58['preserved_destination']) / 'artifacts/research-sessions' / retired58['run_id'] / 'provider-manifest.json'
manifest58_ref = reference(manifest58_path)
assert file_hash(store.resolve(manifest58_ref['sha256'])) == manifest58_ref['sha256']
refs.append(manifest58_ref)
raw58, pages58 = annual(read_json(manifest58_path), ['c_paid_for_taxes', 'n_cashflow_act'], 'cashflow_vip')
assert pages58 == 40 and 'comp_type' not in raw58.columns
tax = financial[financial.source_key.eq(keys[2])]
verify_join(tax, raw58, ['c_paid_for_taxes', 'n_cashflow_act'], 'p_cash_')
verify_join(tax, raw58, ['c_paid_for_taxes', 'n_cashflow_act'], 'prior_p_cash_', previous=True)
assert tax.prior_p_cash_fiscal_end.eq(tax.end_date - pd.DateOffset(years=1)).all()
assert tax.p_cash_c_paid_for_taxes.ge(0).all() and tax.prior_p_cash_c_paid_for_taxes.ge(0).all()

assets = stocks.annual_source(a.context.snapshot('stocks'), 'balance_detail', ['total_assets'])
assets['source_fiscal_end'] = assets.end_date
assets.end_date += pd.DateOffset(years=1)
assets = assets.rename(columns={'total_assets': 'source_assets', 'balance_detail_visible': 'source_assets_visible'})
joined = financial.merge(assets[['ts_code', 'end_date', 'source_fiscal_end', 'source_assets', 'source_assets_visible']], on=['ts_code', 'end_date'], how='left', validate='many_to_one')
assert joined.prior64_balance_total_assets.eq(joined.source_assets).all()
assert joined.prior64_balance_fiscal_end.eq(joined.source_fiscal_end).all()
assert joined.prior64_balance_visible.eq(joined.source_assets_visible).all()
refs += [reference(ROOT / 'tools/research' / retired58['run_id'] / name) for name in ('source_frame.py', 'source_consistency.py')]
refs.append(reference(Path(__file__)))
refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
archived = store.archive_evidence(refs, ROOT)
store.resolve_many(ref['sha256'] for ref in refs)
write_json(DEST, {
    'run_id': RUN, 'sequence': 9, 'checked_at': datetime.now(timezone.utc).isoformat(),
    'session_revision': revision, 'candidate_comparisons_at_read': 0,
    'status': 'passed', 'parent_backtests': 0, 'financial_formation_groups': 51,
    'financial_rows_checked': len(financial),
    'rows_by_source': {key: int(financial.source_key.eq(key).sum()) for key in keys},
    'cash76_original_response_pages': pages76, 'FIRE58_original_cashflow_response_pages': pages58,
    'tax_comp_type_captured': False,
    'proof': 'Actual current and exact previous statement values, fiscal ends, own announcement visibility and next-session availability, original prior assets, source industry and age checked for every financial company-formation row.',
    'limits': 'Vendor revisions do not establish original first-publication PIT. Prior source audit is upstream provenance, not a replacement for this current pool. No targets or economic accounts generated.',
    'refs': refs, 'archive': archived, 'NAS_readback': True
})
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE77 financial source rows passed:', len(financial), 'rows; 80 original pages; no parent backtests.', flush=True)
