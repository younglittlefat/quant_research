"""Source-only FIRE63 probe. Never calls target selection or account execution."""
from pathlib import Path
import importlib.util
import json
import calendar
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-dd28aba637c04ff3916e44ec7d44b92c'
OUT = ROOT / 'artifacts/research-sessions' / RUN
OLD = ROOT / 'tools/research/research-217e30aeefc8448e86965e2e3792bc03/study.py'
spec = importlib.util.spec_from_file_location('fire62_source_helper', OLD)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


def main():
    a = FIRERound6(Context(old.SNAPSHOTS, initial_cash=1e6))
    actions = old._actions(a.market)
    f = old._feature_frame(a, actions)
    snap = a.context.snapshot('stocks')
    for table, fields, prefix in (
        ('balance_detail', ['cip', 'fix_assets', 'total_assets', 'contract_liab', 'adv_receipts'], 'prior63_balance'),
        ('income_detail', ['operate_profit', 'revenue', 'total_revenue'], 'prior63_income'),
        ('cashflow', ['n_cashflow_act', 'c_pay_acq_const_fiolta'], 'prior63_cash'),
    ):
        f = f.merge(old.f55._previous(snap, table, fields, prefix), on=['ts_code', 'end_date'],
                    how='left', validate='many_to_one')
    raw = snap.table('formation_features')[['ts_code', 'formation_date', 'adjusted_close']].copy()
    raw.formation_date = pd.to_datetime(raw.formation_date)
    prices = raw.pivot(index='formation_date', columns='ts_code', values='adjusted_close')
    formation_days = pd.DatetimeIndex(sorted(prices.index))
    rows=[]
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    for day in days:
        pool=old._common_pool(f, day)
        stats={'formation':str(day.date()),'common':len(pool)}
        # A: historical downside stock/bond linkage; no scores or ranking.
        dates=formation_days[formation_days<=day][-25:]
        valid_prices=0
        if len(dates)==25:
            grid=prices.loc[dates,pool.ts_code]
            valid_prices=int(((grid>0)&grid.notna()).all(axis=0).sum())
        stats['tail_grid_25']=valid_prices
        if valid_prices:
            bond=old._bond_log_grid(a.market,actions,dates)
            # Conditional counts are source-availability diagnostics, never target ranks.
            logret=np.diff(np.log(grid.loc[:,((grid>0)&grid.notna()).all(axis=0)].to_numpy(dtype=float)),axis=0)
            stats['bond_negative_segments']=int((bond<0).sum())
            stats['stock_at_least_three_joint_losses']=int(((((logret<0)&(bond[:,None]<0)).sum(axis=0))>=3).sum())
        else:
            stats['bond_negative_segments']=None
            stats['stock_at_least_three_joint_losses']=0
        # B: prior capital investment followed by operating earnings response.
        prior_profit=pool.prior63_income_operate_profit
        prev_capex=pool.prior63_cash_c_pay_acq_const_fiolta
        income_visible=pool.prior63_income_visible.lt(day)
        cash_visible=pool.prior63_cash_visible.lt(day)
        ok=prior_profit.notna()&pool.operate_profit.notna()&prev_capex.gt(0)&income_visible&cash_visible
        stats['capex_profit_bridge']=int(ok.sum())
        # C: construction in progress vs actual paid capex and CFO.
        nonfin=~pool.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
        ok=pool[['cip','prior63_balance_cip','fix_assets','prior63_balance_fix_assets',
                 'prior63_balance_total_assets']].notna().all(axis=1)
        ok &= nonfin & pool.prior63_balance_visible.lt(day)&pool.prior63_balance_total_assets.gt(0)
        stats['construction_cash_pressure']=int(ok.sum())
        actual_conversion=ok & (pool.fix_assets-pool.prior63_balance_fix_assets).gt(0) & (pool.prior63_balance_cip-pool.cip).gt(0)
        stats['joint_fixed_up_cip_down']=int(actual_conversion.sum())
        stats['joint_positive_max_selectable']=int(pool.loc[actual_conversion].groupby('industry').size().clip(upper=2).sum())
        # D: cash-payment seasonal history. Need prior three full 365-day spans.
        recent=actions[(actions.cash_per_share.gt(0))&(actions.pay_date.lt(day))&
                       (actions.pay_date.ge(day-pd.Timedelta(days=1095)))&
                       actions.record_date.notna()&actions.ex_date.notna()]
        stats['three_year_paid_names']=int(pool.ts_code.isin(recent.ts_code).sum())
        annual=[]
        for j in range(1,4):
            lo=day-pd.Timedelta(days=365*j)
            hi=day-pd.Timedelta(days=365*(j-1))
            annual.append(set(recent.loc[recent.pay_date.ge(lo)&recent.pay_date.lt(hi),'ts_code']))
        all_three=set.intersection(*annual)
        stats['paid_all_three_rolling_years']=int(pool.ts_code.isin(all_three).sum())
        # Historical payment in the same coming 90-calendar-day season in any
        # of the three previous years. No future action or price is examined.
        seasonal=set(); seasonal180=set()
        for j in range(1,4):
            shifted=recent.pay_date+pd.DateOffset(years=j)
            seasonal.update(recent.loc[shifted.gt(day)&shifted.le(day+pd.Timedelta(days=90)),'ts_code'])
            seasonal180.update(recent.loc[shifted.gt(day)&shifted.le(day+pd.Timedelta(days=180)),'ts_code'])
        stats['paid_same_next_90d_season']=int(pool.ts_code.isin(seasonal).sum())
        stats['paid_same_next_180d_season']=int(pool.ts_code.isin(seasonal180).sum())
        stats['three_years_and_next_180d_season']=int(pool.ts_code.isin(all_three & seasonal180).sum())
        prior_years={day.year-1,day.year-2,day.year-3}
        calendar_paid=actions[(actions.cash_per_share.gt(0))&(actions.pay_date.lt(day))
                              &actions.pay_date.dt.year.isin(prior_years)
                              &actions.record_date.notna()&actions.record_date.lt(day)
                              &actions.ex_date.notna()&actions.ex_date.lt(day)]
        by_year={year:set(calendar_paid.loc[calendar_paid.pay_date.dt.year.eq(year),'ts_code'])
                 for year in prior_years}
        full_calendar=set.intersection(*by_year.values())
        calendar_season=set()
        for e in calendar_paid.itertuples():
            date=pd.Timestamp(year=day.year,month=e.pay_date.month,
                              day=min(e.pay_date.day,calendar.monthrange(day.year,e.pay_date.month)[1]))
            if date<=day:
                date=pd.Timestamp(year=day.year+1,month=e.pay_date.month,
                                  day=min(e.pay_date.day,calendar.monthrange(day.year+1,e.pay_date.month)[1]))
            if date<=day+pd.Timedelta(days=90):calendar_season.add(e.ts_code)
        stats['paid_each_prior_calendar_year']=int(pool.ts_code.isin(full_calendar).sum())
        stats['calendar_90d_season_nonzero']=int(pool.ts_code.isin(calendar_season).sum())
        stats['calendar_three_years_and_90d_season']=int(pool.ts_code.isin(full_calendar & calendar_season).sum())
        # E: actual paid cash and CFO/capex both observed.
        ok=pool[['n_cashflow_act','c_pay_acq_const_fiolta','total_assets']].notna().all(axis=1)
        ok &= pool.cashflow_visible.le(day)&pool.n_cashflow_act.gt(0)&pool.paid_yield_1y.gt(0)
        stats['paid_cfo_capex']=int(ok.sum())
        rows.append(stats)
    result={'source_vintage':'current revised supplier snapshot, first PIT unverified',
            'no_targets_or_returns_observed':True,
            'units':'income/cash/balance CNY; paid native cash CNY per record share; prices CNY/share',
            'cohort':'2022-01-04 to 2025-12-31, 17 formation60 dates',
            'formations':rows,
            'minimums':{k:min(r[k] for r in rows if r[k] is not None) for k in rows[0] if k!='formation'},
            'maximums':{k:max(r[k] for r in rows if r[k] is not None) for k in rows[0] if k!='formation'},
            'native_actions':len(actions),'native_event_ids_unique':bool(actions.event_id.is_unique)}
    OUT.mkdir(parents=True,exist_ok=True)
    write_json(OUT/'source-audit-draft.json',result)
    print(json.dumps({'minimums':result['minimums'],'maximums':result['maximums'],
                      'native_actions':result['native_actions']},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
