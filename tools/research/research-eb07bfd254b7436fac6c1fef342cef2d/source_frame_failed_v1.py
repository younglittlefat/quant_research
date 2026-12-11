"""Build a source-only FIRE58 frame from immutable Tushare pages and prior verified frame."""
from pathlib import Path
import hashlib
import json
import importlib.util

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-eb07bfd254b7436fac6c1fef342cef2d'
OUT = ROOT / 'artifacts/research-sessions' / RUN
FRAME = OUT / 'prior-source-frame.parquet'
FRAME_SHA = '49426ce33ef81e56af9102289c8854fe579dc2b8d37773b04c5293922165c66c'
OLD = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'

def pages(endpoint):
    manifest = json.loads((OUT / 'provider-manifest.json').read_text(encoding='utf-8'))
    assert not manifest['errors']
    chunks = []
    for page in manifest['pages']:
        if page['endpoint'] != endpoint or page['rows'] == 0:
            continue
        raw = Path(page['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == page['sha256']
        response = json.loads(raw)
        assert response['code'] == 0
        fields = response['data']['fields']
        assert fields == page['fields']
        chunks.append(pd.DataFrame(response['data']['items'], columns=fields))
    return pd.concat(chunks, ignore_index=True)

def annual(endpoint, calendar):
    raw = pages(endpoint)
    for c in ('ann_date','f_ann_date','end_date'):
        raw[c] = pd.to_datetime(raw[c], errors='coerce')
    raw = raw[raw.end_date.dt.month.eq(12) & raw.end_date.dt.day.eq(31)]
    raw = raw[raw.report_type.astype(str).eq('1')].copy()
    raw['visible'] = raw[['ann_date','f_ann_date']].max(axis=1)
    raw = raw.dropna(subset=['visible'])
    cols = [c for c in raw if c not in ('ts_code','ann_date','f_ann_date','end_date','report_type','update_flag','visible')]
    for c in cols:
        raw[c] = pd.to_numeric(raw[c], errors='coerce')
    # Preserve all revisions in the captured raw pages; choose current vendor revision
    # exactly as the existing annual_source does, without claiming first-publication PIT.
    duplicate_full = int(raw.duplicated().sum())
    raw = raw.sort_values(['ts_code','end_date','visible','update_flag'])
    selected = raw.drop_duplicates(['ts_code','end_date'], keep='last').copy()
    idx = calendar.searchsorted(selected.visible.to_numpy(), side='right')
    selected['available'] = pd.to_datetime([calendar[i] if i < len(calendar) else pd.NaT for i in idx])
    short = 'p_cash' if endpoint == 'cashflow_vip' else 'p_balance'
    rename = {c:short+'_'+c for c in cols}
    rename.update({'visible':short+'_visible','available':short+'_available'})
    selected = selected[['ts_code','end_date','visible','available']+cols].rename(columns=rename)
    stats = {'raw_rows':len(raw),'exact_duplicate_rows':duplicate_full,'distinct_company_years':len(selected),
             'field_nonnull':{c:int(selected[short+'_'+c].notna().sum()) for c in cols},
             'earliest_visible':str(selected[short+'_visible'].min().date()),
             'latest_visible':str(selected[short+'_visible'].max().date())}
    return selected, stats

def stat(mask, date):
    count = mask.groupby(date).sum()
    return {'rows':int(mask.sum()),'minimum_per_source_day':int(count.min()),
            'maximum_per_source_day':int(count.max())}

def main():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest() == FRAME_SHA
    source = pd.read_parquet(FRAME)
    spec = importlib.util.spec_from_file_location('fire55_source_dependency',OLD)
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    adapter = FIRERound6(Context(prior.SNAPSHOTS, initial_cash=1e6))
    calendar = adapter.market.calendar
    cash, cash_stats = annual('cashflow_vip', calendar)
    balance, balance_stats = annual('balancesheet_vip', calendar)
    for short, annual_frame in [('p_cash',cash),('p_balance',balance)]:
        source = source.merge(annual_frame, on=['ts_code','end_date'],how='left',validate='many_to_one')
        prior_frame = annual_frame.copy()
        prior_frame[short+'_fiscal_end'] = prior_frame.end_date
        prior_frame.end_date = prior_frame.end_date + pd.DateOffset(years=1)
        prior_frame = prior_frame.rename(columns={c:'prior_'+c for c in prior_frame if c not in ('ts_code','end_date')})
        source = source.merge(prior_frame,on=['ts_code','end_date'],how='left',validate='many_to_one')
    assert source[['ts_code','formation_date']].duplicated().sum() == 0
    days = pd.DatetimeIndex(sorted(source.formation_date.unique()))
    decisions = days[::12]
    assert len(decisions) == 17 and len(days) == 202, (len(days),len(decisions))
    eval_sessions = adapter.evaluation_sessions
    pos = [int(eval_sessions.get_loc(day)) for day in decisions]
    assert all(b-a == 60 for a,b in zip(pos,pos[1:])), pos
    g = source[source.formation_date.isin(decisions)].copy()
    current_cash = g.p_cash_available.le(g.formation_date)
    prior_cash = g.prior_p_cash_available.le(g.formation_date)
    current_balance = g.p_balance_available.le(g.formation_date)
    prior_balance = g.prior_p_balance_available.le(g.formation_date)
    age = (g.formation_date-g.end_date).dt.days
    base = g.f57_source_liquid & g.f57_source_nonfinancial & age.between(0,550)
    same = (g.p_cash_visible.eq(g.cashflow_visible) & g.p_balance_visible.eq(g.balance_detail_visible))
    common = base & current_cash & current_balance
    stats = {'kind':'source_only','target_generation_called':False,'accounts_called':False,'returns_observed':False,
        'run_id':RUN,'prior_frame_sha256':FRAME_SHA,'provider_manifest_sha256':hashlib.sha256((OUT/'provider-manifest.json').read_bytes()).hexdigest(),
        'full_source_days':len(days),'decision_days':len(decisions),'decision_dates':[str(d.date()) for d in decisions],
        'decision_session_gaps':[b-a for a,b in zip(pos,pos[1:])], 'decision_rows':len(g),
        'provider':{'cashflow_vip':cash_stats,'balancesheet_vip':balance_stats},
        'availability':{'base':stat(base,g.formation_date),'current_cash':stat(base&current_cash,g.formation_date),
            'prior_cash':stat(base&current_cash&prior_cash,g.formation_date),
            'current_balance':stat(base&current_balance,g.formation_date),
            'prior_balance':stat(base&current_balance&prior_balance,g.formation_date),
            'current_both':stat(common,g.formation_date),
            'current_same_visible_as_snapshot':stat(common&same,g.formation_date)},
        'nonnull_in_current_both':{c:int((common&g[c].notna()).sum()) for c in [
            'p_cash_c_fr_sale_sg','p_cash_c_paid_goods_s','p_cash_c_paid_to_for_empl','p_cash_c_paid_for_taxes',
            'p_balance_money_cap','p_balance_st_borr','p_balance_non_cur_liab_due_1y']},
        'visible_mismatch_rows':int((common&~same).sum()),
        'source_limitations':['Provider/current snapshot rows are latest revisions, not original first-publication versions.',
             'Current cash receipts may contain tax, advance receipts, and prior-year receivables; no one-to-one mapping to revenue.',
             'Monetary funds are not necessarily unrestricted; due-within-one-year balance is not cash repayment.',
             'Different cashflow and balance statement visible dates are explicitly retained; any candidate must filter separately.']}
    dest = OUT/'source-frame.parquet'
    audit = OUT/'source-audit.json'
    assert not dest.exists() and not audit.exists()
    source.to_parquet(dest,index=False)
    stats['source_frame_sha256'] = hashlib.sha256(dest.read_bytes()).hexdigest()
    audit.write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(stats,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
