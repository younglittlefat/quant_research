"""FIRE65 source-only feasibility probe; deliberately creates no rankings or targets."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-38381bda386d486ba71bc6c91848bf38'
OUT = ROOT / 'artifacts/research-sessions' / RUN
FRAME_SHA = 'f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'
FRAME = Path('\\\\FNOS/backtesting_archive/quant_research/objects/sha256/f2/73/' + FRAME_SHA)
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')

def probe():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest() == FRAME_SHA
    f = pd.read_parquet(FRAME)
    market = FIRERound6(Context(SNAPSHOTS, initial_cash=1e6)).market
    actions = pd.DataFrame(market.actions).drop_duplicates('event_id').copy()
    assert actions.event_id.is_unique
    for c in ('record_date', 'ex_date', 'pay_date', 'share_available_date'):
        actions[c] = pd.to_datetime(actions[c], errors='coerce')
    formations = pd.DatetimeIndex(sorted(f.formation_date.unique()))
    formations = formations[(formations >= '2022-01-04') & (formations <= '2025-12-31')][::12]
    assert len(formations) == 17
    annual = actions[actions.cash_per_share.gt(0) & actions.record_date.notna() & actions.ex_date.notna() & actions.pay_date.notna()]
    annual = annual[annual.record_date.le(annual.ex_date) & annual.ex_date.le(annual.pay_date)].copy()
    annual['pay_year'] = annual.pay_date.dt.year
    annual['pay_quarter'] = annual.pay_date.dt.quarter
    paid_years = annual.groupby('ts_code').pay_year.apply(set).to_dict()
    stock_snap = FIRERound6(Context(SNAPSHOTS, initial_cash=1e6)).context.snapshot('stocks')
    adjusted_raw = stock_snap.table('formation_features')[['ts_code','formation_date','adjusted_close']].copy()
    adjusted_raw.formation_date = pd.to_datetime(adjusted_raw.formation_date)
    adjusted = adjusted_raw.pivot(index='formation_date', columns='ts_code', values='adjusted_close')
    sampled_days = pd.DatetimeIndex(sorted(adjusted.index))
    rows = []
    for day in formations:
        g = f[f.formation_date.eq(day)].copy()
        base = (g.paid_yield_1y.gt(0) & g.momentum.notna() & g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
                & g.circ_mv.gt(0) & g.adv20.gt(1e7) & g.payout.gt(0)
                & (g.formation_date-g.end_date).dt.days.between(0,550) & g.available_at.le(day))
        p = g[base].copy()
        p = p[p.groupby('industry').ts_code.transform('size').ge(4)]
        nonfin = p[p.f57_source_nonfinancial & ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')]
        prev = day.year-1
        years = {prev-2, prev-1, prev}
        triple = p.ts_code.map(lambda x: years.issubset(paid_years.get(x,set())))
        p_triple = p[triple]
        relevant = annual[annual.ts_code.isin(p_triple.ts_code) & annual.pay_year.isin(years)]
        quarterly_codes = {q:set(relevant.loc[relevant.pay_quarter.eq(q),'ts_code']) for q in (1,2,3,4)}
        industry_by_code = p_triple.set_index('ts_code').industry.to_dict()
        def four_slot_feasible(order=(1,4,3,2), selected=(), industry_counts=None):
            if industry_counts is None: industry_counts={}
            if not order: return True
            q=order[0]
            for code in sorted(quarterly_codes[q]):
                ind=industry_by_code[code]
                if code in selected or industry_counts.get(ind,0)>=2: continue
                next_counts=dict(industry_counts);next_counts[ind]=next_counts.get(ind,0)+1
                if four_slot_feasible(order[1:],selected+(code,),next_counts):return True
            return False
        receipts = (nonfin.p_cash_available.le(day) & nonfin.prior_p_cash_available.lt(day)
                    & nonfin.p_income_available.le(day) & nonfin.prior_p_income_available.lt(day)
                    & nonfin[['p_cash_c_fr_sale_sg','prior_p_cash_c_fr_sale_sg','p_income_operate_profit','prior_p_income_operate_profit','prior_p_balance_total_assets']].notna().all(axis=1)
                    & nonfin.prior_p_balance_total_assets.gt(0)
                    & pd.to_datetime(nonfin.prior_p_cash_fiscal_end).eq(nonfin.end_date-pd.DateOffset(years=1))
                    & pd.to_datetime(nonfin.prior_p_income_fiscal_end).eq(nonfin.end_date-pd.DateOffset(years=1)))
        liquidity = (nonfin.p_balance_available.le(day) & nonfin.prior_p_balance_available.lt(day)
                    & nonfin[['p_balance_money_cap','p_balance_st_borr','p_balance_non_cur_liab_due_1y',
                               'prior_p_balance_money_cap','prior_p_balance_st_borr','prior_p_balance_non_cur_liab_due_1y',
                               'prior_p_balance_total_assets']].notna().all(axis=1)
                    & nonfin.prior_p_balance_total_assets.gt(0)
                    & pd.to_datetime(nonfin.prior_p_balance_fiscal_end).eq(nonfin.end_date-pd.DateOffset(years=1)))
        prior_dates = sampled_days[sampled_days <= day][-25:]
        if len(prior_dates) == 25:
            price = adjusted.reindex(index=prior_dates,columns=p.ts_code)
            priced_codes = price.columns[(price.notna() & price.gt(0)).all(axis=0)]
            priced = p[p.ts_code.isin(priced_codes)]
        else:
            priced = p.iloc[:0]
        rows.append({'formation':str(day.date()),'admitted_paid_pool':len(p),'nonfinancial':len(nonfin),
                     'three_complete_pay_calendar_years':len(p_triple),'receipts_profit_joint':int(receipts.sum()),
                     'liquid_balance_debt_both_years':int(liquidity.sum()),'price_25_five_session_points':len(priced),
                     'observed_five_session_points':len(prior_dates),
                     'industry_capacity_three_year':int(p_triple.groupby('industry').size().clip(upper=2).sum()),
                     'industry_capacity_receipts':int(nonfin[receipts].groupby('industry').size().clip(upper=2).sum()),
                     'industry_capacity_liquidity':int(nonfin[liquidity].groupby('industry').size().clip(upper=2).sum()),
                     'industry_capacity_price':int(priced.groupby('industry').size().clip(upper=2).sum())})
        rows[-1]['eligible_paid_names_by_quarter']={str(q):len(v) for q,v in quarterly_codes.items()}
        rows[-1]['four_distinct_quarter_slots_with_industry_cap']=four_slot_feasible()
    result={'schema':'fire65_source_probe_v3','source_frame_sha256':FRAME_SHA,
            'actions_count':len(actions),'cash_events_valid_dates':len(annual),
            'formation_rows':rows,'minimums':{k:min(r[k] for r in rows) for k in rows[0] if k not in ('formation','eligible_paid_names_by_quarter','four_distinct_quarter_slots_with_industry_cap')},
            'all_formations_four_quarter_slots_feasible':all(r['four_distinct_quarter_slots_with_industry_cap'] for r in rows),
            'quarterly_minimums':{str(q):min(r['eligible_paid_names_by_quarter'][str(q)] for r in rows) for q in (1,2,3,4)},
            'minimum_active_price_pool':min(r['price_25_five_session_points'] for r in rows if r['observed_five_session_points']==25),
            'returns_observed':False,'targets_generated':False,
            'limits':'Source-only counts; no field value ranking, target formation, trade intervention or power. Vendor current revision is not certified first-publication PIT.'}
    OUT.mkdir(parents=True,exist_ok=True)
    path=OUT/'source-probe-v4.json'
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':str(path),'minimums':result['minimums']},ensure_ascii=False))

if __name__=='__main__':
    probe()
