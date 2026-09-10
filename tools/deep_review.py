"""Historical microstructure review. Run with python -S; no signal optimization."""
from frozen_runtime import activate,ROOT
wheel,package=activate()
from pathlib import Path
import argparse,time
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.lanes.stocks import residual_score
from quant_research.runner import frame_identity
from closeout import account_pnl,lifecycle_summary

RUN=ROOT/'artifacts/runs/initial-v2'
OUT=ROOT/'artifacts/review/second-pass-v1'
REPORT=ROOT/'reports/second-pass-v1'
RAW_COLUMNS='end_date source_ann_date available_at total_assets accounts_receiv inventories contract_liab adv_receipts acct_payable accounts_pay fix_assets cip intan_assets revenue total_revenue operate_profit n_income_attr_p oper_cost total_cogs rd_exp n_income n_cashflow_act c_pay_acq_const_fiolta debt_to_assets profit_dedt payout circ_mv adv20 beta120 vol120'.split()


def orders(t):
    o=t.get('orders',t.get('order_ledger')).copy()
    o=o.rename(columns={'filled_shares':'fill_quantity','commission_cny':'fee_cny','signal_date':'formation','requested_shares':'requested_quantity'})
    if 'dividend_tax_cny' not in o:o['dividend_tax_cny']=0.
    if 'status' not in o:o['status']=o.reason
    return o


def account(t):
    d=t['daily_equity'].set_index('trade_date').copy();p=account_pnl(t);o=orders(t)
    expected=d.nav_cny.diff();expected.iloc[0]=d.nav_cny.iloc[0]-50000
    if 'withdrawal_cny' in d:expected+=d.withdrawal_cny
    got=p.groupby('trade_date').pnl_contribution_cny.sum().reindex(d.index,fill_value=0)
    assert np.allclose(got,expected,atol=1e-6,rtol=0),'instrument PnL must close to NAV plus spending'
    fees=o.groupby('trade_date').fee_cny.sum().reindex(d.index,fill_value=0)
    tax=o.groupby('trade_date').dividend_tax_cny.sum().reindex(d.index,fill_value=0)
    invested=p.groupby('trade_date').market_value_cny.sum().reindex(d.index,fill_value=0)/d.nav_cny
    nominal=o.fill_quantity.abs()*o.execution_price
    filled=o[o.fill_quantity.ne(0)]
    summary={'net_pnl_cny':float(expected.sum()),'gross_fixed_fill_pnl_cny':float((expected+fees+tax).sum()),'fee_cny':float(fees.sum()),'dividend_tax_cny':float(tax.sum()),
             'mean_invested_weight':float(invested.mean()),'filled_orders':len(filled),'gross_turnover_initial_nav':float(nominal.sum()/50000),
             'orders_under_minimum_commission_notional':int((filled.fill_quantity.abs()*filled.execution_price<5/(.001 if 'positions' in t else .0003)).sum()),
             'order_status_counts':o.status.value_counts().to_dict(),'reconciliation_max_cny':float((got-expected).abs().max()),
             'stock_weight_convention':'recomputed market value / current NAV; native stock position weight uses prior NAV'}
    frame=pd.DataFrame({'net_pnl_cny':expected,'fee_cny':fees,'tax_cny':tax,'invested_weight':invested,'daily_return':d.daily_return,'nav_cny':d.nav_cny})
    return summary,p,o,frame


def signals(adapter,key,ca,co):
    days=pd.DatetimeIndex(ca['formation_receipt'].formation_date)
    rows=[]
    if adapter.lane in ['adaptive_etf_rotation','trend_following']:
        inp=adapter.inputs;features=inp['features'][key].replace([np.inf,-np.inf],np.nan)
        c=ca['frozen_targets'].set_index('formation_date');b=co['frozen_targets'].set_index('formation_date')
        for day in days:
            valid=inp['eligible'].loc[day]&features.loc[day].notna()
            values=features.loc[day,valid];z=(values-values.mean())/max(values.std(),1e-9)
            base=inp['score'].loc[day,valid]
            ranked=base+z if adapter.lane=='adaptive_etf_rotation' else base.where((inp['mom'].loc[day]>0)&(inp['mom126'].loc[day]>0))
            rank=ranked.rank(ascending=False,method='first')
            for code in values.index:
                rows.append({'formation_date':day,'ts_code':code,'family':inp['family'][code],'feature':values[code],'feature_z':z[code],'base_score':base[code],
                             'selection_score':ranked[code],'rank_before_family_cap':rank[code],'momentum63':inp['mom'].at[day,code],'momentum126':inp['mom126'].at[day,code],
                             'candidate_weight':c.at[day,code],'control_weight':b.at[day,code],'derived_at':str(day.date())+' 23:59:00+08:00',
                             'decision_rule':'top 4 distinct families; AER adds z; trend requires positive 63/126 momentum and clips confirmation weight',
                             'source_clock':'snapshot available_at <= formation 23:59; rolling inputs backward only; archived 0.1.0 implementation'})
    else:
        ct=ca['frozen_targets'];bt=co['frozen_targets']
        for day,g in adapter.features[adapter.features.formation_date.isin(days)].groupby('formation_date'):
            valid=g[key].notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)
            if adapter.is_fire:valid &= g.payout.notna()&g.payout.gt(0)
            pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
            pool['selection_score']=residual_score(pool,pool[key]);pool=pool.sort_values(['selection_score','ts_code'],ascending=[False,True])
            pool['rank_before_industry_cap']=np.arange(1,len(pool)+1)
            c=ct[ct.formation_date.eq(day)].set_index('ts_code').target_weight
            b=bt[bt.formation_date.eq(day)].set_index('ts_code').target_weight
            pool['candidate_weight']=pool.ts_code.map(c).fillna(0);pool['control_weight']=pool.ts_code.map(b).fillna(0)
            # All qualified names permit inspection of rejected ranks, not just winners.
            pool['feature']=pool[key];pool['source_qualified_count']=len(pool)
            cols=['formation_date','ts_code','industry','feature','selection_score','rank_before_industry_cap','candidate_weight','control_weight','source_qualified_count']+RAW_COLUMNS
            rows.extend(pool[cols].to_dict('records'))
    return pd.DataFrame(rows)


class PathReview:
    def __init__(self,adapter):
        self.adapter=adapter;self.series={};self.issue_dates={}
        if adapter.lane in ['adaptive_etf_rotation','trend_following']:
            q=adapter.snapshot.table('etf_quotes')
            for c,g in q.groupby('ts_code'):self.series[c]=g.set_index('trade_date').total_return_index.sort_index()
        else:
            market=adapter.market
            for issue in market.action_issues:
                day=pd.to_datetime(issue.get('ex_date'),errors='coerce')
                if pd.notna(day):self.issue_dates.setdefault(issue['ts_code'],[]).append(day)
            self.actions={}
            for e in market.actions:self.actions.setdefault(e['ts_code'],[]).append(e)
    def series_for(self,code):
        if code not in self.series:
            m=self.adapter.market;c=pd.Series(m.arrays['close'][:,m.code_index[code]],index=m.calendar)
            factor=c/c.shift(1)
            for e in self.actions.get(code,[]):
                day=e['ex_date']
                if day in c.index:
                    # Frictionless gross distribution-adjusted close index, NOT an account.
                    factor.loc[day]=((1+e['share_ratio'])*c.loc[day]+e['cash_per_share'])/c.shift(1).loc[day]
            # Never bridge an unexplained missing quote in a diagnostic path.
            self.series[code]=factor
        return self.series[code]
    def returns(self,code,start,end):
        s=self.series_for(code);segment=s.loc[start:end]
        if len(segment)<1 or segment.isna().any() or any(start<d<=end for d in self.issue_dates.get(code,[])):return None
        if self.adapter.lane in ['adaptive_etf_rotation','trend_following']:
            return segment/segment.iloc[0]-1
        f=segment.copy();f.iloc[0]=1.
        return f.cumprod()-1


def lifecycle(pnl,o,path,calendar,trace,role):
    life=lifecycle_summary(pnl);output=[]
    for r in life.to_dict('records'):
        if r['maximum_weight']<=0:continue
        start=pd.Timestamp(r['entry']);closed=pd.notna(r.get('exit'));end=pd.Timestamp(r['exit']) if closed else calendar[-1]
        code=r['ts_code'];value=path.returns(code,start,end)
        r['role']=role;r['close_mfe']=None if value is None else float(value.max());r['close_mae']=None if value is None else float(value.min())
        r['path_basis']='gross distribution-adjusted close path from entry close through exit close; exit was at open so final close is already post-sale; excludes intraday high/low, taxes and execution; diagnostic asset path, not actual trade MFE/MAE'
        r['path_status']='available' if value is not None else 'missing_quote_or_unresolved_action'
        sells=o[o.ts_code.eq(code)&o.trade_date.eq(end)&o.fill_quantity.lt(0)] if closed else o.iloc[:0]
        r['exit_reason']=';'.join(sorted(set(sells.reason.astype(str)))) if closed else 'open_at_sample_end'
        prior=trace[trace.ts_code.eq(code)&trace.formation_date.lt(end)]
        if len(prior):
            last=prior.sort_values('formation_date').iloc[-1]
            r['last_observable_rank']=last.get('rank_before_industry_cap',last.get('rank_before_family_cap'))
            r['last_formation']=last.formation_date
        for h in [1,5,20,60]:
            index=calendar.get_indexer([end])[0]+h
            target=calendar[index] if 0<=index<len(calendar) and closed else None
            future=path.returns(code,end,target) if target is not None else None
            r[f'exit_forward_{h}']=float(future.iloc[-1]) if future is not None else None
        output.append(r)
    return pd.DataFrame(output)


def choose_windows(a,b):
    idx=a.index;active=(a.daily_return-b.daily_return).rolling(20).sum().dropna()
    ar=(1+a.daily_return).rolling(20).apply(np.prod,raw=True)-1
    br=(1+b.daily_return).rolling(20).apply(np.prod,raw=True)-1
    nav=(1+a.daily_return).cumprod();dd=nav/nav.cummax()-1
    choices=[('worst_active',active.sort_values()),('best_active',active.sort_values(ascending=False)),('ordinary',(active-active.median()).abs().sort_values()),
             ('drawdown_damage',dd.loc[active.index].sort_values()),('missed_upside',(ar-br).where(br>0).dropna().sort_values())]
    picked=[]
    for label,rank in choices:
        if rank.empty:continue
        end=next((d for d in rank.index if all(abs(idx.get_loc(d)-idx.get_loc(e))>=20 for _,_,e in picked)),rank.index[0])
        picked.append((label,idx[max(0,idx.get_loc(end)-19)],end))
    return picked


def fire_cash(t):
    a=t['accounting'];d=t['daily_equity'];o=orders(t);actions=t['corporate_actions']
    balance=50000-a.signed_fill_notional.sum()-a.cost.sum()+a.settlement_cashflow.sum()+a.external_cashflow.sum()
    assert abs(balance-d.cash_cny.iloc[-1])<1e-6
    monthly=a.assign(month=pd.to_datetime(a.trade_date).dt.to_period('M').astype(str)).groupby('month').agg(opening_cash=('cash_before','first'),signed_purchases=('signed_fill_notional','sum'),fees_and_tax=('cost','sum'),paid_dividends=('settlement_cashflow','sum'),spending=('external_cashflow','sum'),closing_cash=('cash_after','last'),receivables=('receivables','last'))
    paid=float(a.settlement_cashflow.sum());tax=float(o.dividend_tax_cny.sum());spend=float(d.withdrawal_cny.sum())
    return {'opening_cash':50000,'gross_buy_cny':float((o.fill_quantity.clip(lower=0)*o.execution_price).sum()),'gross_sale_cny':float((-o.fill_quantity.clip(upper=0)*o.execution_price).sum()),
            'paid_dividends':paid,'dividend_tax':tax,'fees':float(o.fee_cny.sum()),'withdrawals':spend,'closing_cash':float(d.cash_cny.iloc[-1]),'closing_receivables':float(d.receivable_cny.iloc[-1]),
            'paid_dividends_after_realized_tax_over_spending':(paid-tax)/spend,'minimum_cash':float(d.cash_cny.min()),'mean_cash_weight':float((d.cash_cny/d.nav_cny).mean()),
            'bond_max_market_value':float(t['positions'].loc[t['positions'].ts_code.isin(['511010.SH','511260.SH']),'market_value'].max()) if t['positions'].ts_code.isin(['511010.SH','511260.SH']).any() else 0,
            'funding_interpretation':'cash is fungible; identity separates paid distributions and net security sales, does not assign each yuan spent to a particular source; receivables excluded from spendable cash','closure_error':float(balance-d.cash_cny.iloc[-1])},monthly


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--lane');args=parser.parse_args()
    context=Context(ROOT/'artifacts/snapshots-v3');cache=RunStore(RUN/'_accounts');all_summaries=[]
    contract=REPORT/'diagnostic_contract.json'
    for lane,cls in REGISTRY.items():
        if args.lane and lane!=args.lane:continue
        adapter=cls(lane,context);paths=PathReview(adapter)
        for spec,key in zip(adapter.specs,adapter.keys):
            start_clock=time.perf_counter();item=spec.item_id;folder=OUT/item;folder.mkdir(parents=True,exist_ok=True)
            r=read_json(RUN/lane/'items'/item/'result.json')
            t={role:cache.load_account(r['accounts'][role]['account_id'],r['accounts'][role]['identity'])[0] for role in ['candidate','control']}
            trace=signals(adapter,key,t['candidate'],t['control']);trace.to_parquet(folder/'decision_trace.parquet',index=False)
            stats={};pnl={};os={};daily={};life={}
            for role in t:
                stats[role],pnl[role],os[role],daily[role]=account(t[role])
                life[role]=lifecycle(pnl[role],os[role],paths,daily[role].index,trace,role)
                life[role].to_parquet(folder/(role+'_lifecycles.parquet'),index=False)
                stats[role]['median_holding_sessions']=float(life[role].observed_sessions.median())
                stats[role]['closed_segments']=int(life[role]['exit'].notna().sum())
                stats[role]['forward20_available']=int(life[role].exit_forward_20.notna().sum())
                stats[role]['median_exit_forward20']=float(life[role].exit_forward_20.median())
            joined=pd.concat(daily,axis=1);joined.columns=['_'.join(c) for c in joined.columns];joined.to_parquet(folder/'daily_attribution.parquet')
            a=daily['candidate'];b=daily['control'];summary={'item_id':item,'lane':lane,'mechanism':r['design']['mechanism'],'candidate':stats['candidate'],'control':stats['control'],
                'net_active_pnl_cny':stats['candidate']['net_pnl_cny']-stats['control']['net_pnl_cny'],
                'fixed_fill_gross_active_pnl_cny':stats['candidate']['gross_fixed_fill_pnl_cny']-stats['control']['gross_fixed_fill_pnl_cny'],
                'fee_tax_saving_cny':stats['control']['fee_cny']+stats['control']['dividend_tax_cny']-stats['candidate']['fee_cny']-stats['candidate']['dividend_tax_cny'],
                'up_control_days_active_sum':float((a.daily_return-b.daily_return).where(b.daily_return>0,0).sum()),'down_control_days_active_sum':float((a.daily_return-b.daily_return).where(b.daily_return<0,0).sum()),
                'interpretation':'fixed-fill fee addback is exact currency attribution, not a zero-cost alternative account; conditional sums are not CAGR',
                'signal_rows':len(trace),'contract_sha256':file_hash(contract),'frozen_wheel_sha256':file_hash(wheel),'diagnostic_sources':adapter.sources,'episodes':[]}
            chosen=trace[trace.candidate_weight.gt(0)]
            summary['selected_feature']={'median':float(chosen.feature.median()),'zero_fraction':float(chosen.feature.eq(0).mean()),'negative_fraction':float(chosen.feature.lt(0).mean())}
            if 'available_at' in chosen:
                summary['selected_feature']['median_statement_age_days']=float((chosen.formation_date-pd.to_datetime(chosen.end_date)).dt.days.median())
            assert abs(summary['net_active_pnl_cny']-summary['fixed_fill_gross_active_pnl_cny']-summary['fee_tax_saving_cny'])<1e-6
            for label,start,end in choose_windows(a,b):
                window=folder/label;window.mkdir(exist_ok=True)
                prior=trace.loc[trace.formation_date<start,'formation_date'].max()
                if pd.isna(prior):prior=trace.formation_date.min()
                state=trace[trace.formation_date.between(prior,end)]
                state.to_parquet(window/'signals.parquet',index=False)
                ep={'kind':label,'start':start,'end':end,'candidate_return':float((1+a.loc[start:end,'daily_return']).prod()-1),'control_return':float((1+b.loc[start:end,'daily_return']).prod()-1),'selection':'ex-post diagnostics, never tradable foresight','roles':{}}
                for role in t:
                    fills=os[role][os[role].trade_date.between(start,end)];fills.to_parquet(window/(role+'_orders.parquet'),index=False)
                    hold=pnl[role][pnl[role].trade_date.between(start,end)];hold.to_parquet(window/(role+'_path.parquet'),index=False)
                    # Complete lifecycle may begin before the window; keep its entry and exit orders.
                    involved=life[role][(pd.to_datetime(life[role].entry)<=end)&(pd.to_datetime(life[role]['exit']).fillna(a.index[-1])>=start)]
                    involved.to_parquet(window/(role+'_lifecycles.parquet'),index=False)
                    boundary=[];formation_dates=set()
                    for lc in involved.itertuples():
                        ends=[pd.Timestamp(lc.entry)]+([pd.Timestamp(lc.exit)] if pd.notna(lc.exit) else [])
                        oo=os[role][os[role].ts_code.eq(lc.ts_code)&os[role].trade_date.isin(ends)]
                        boundary.append(oo);formation_dates.update(pd.to_datetime(oo.formation).dropna().tolist())
                    bo=pd.concat(boundary,ignore_index=True).drop_duplicates() if boundary else fills.iloc[:0]
                    bo.to_parquet(window/(role+'_boundary_orders.parquet'),index=False)
                    trace[trace.formation_date.isin(formation_dates)].to_parquet(window/(role+'_boundary_signals.parquet'),index=False)
                    contributions=hold.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
                    ep['roles'][role]={'pnl_cny':float(contributions.sum()),'worst':contributions.head(3).to_dict(),'best':contributions.tail(3).to_dict(),'filled_orders':int(fills.fill_quantity.ne(0).sum()),'blocked_status':fills[fills.fill_quantity.eq(0)].status.value_counts().to_dict(),'lifecycles':len(involved)}
                write_json(window/'episode.json',ep);summary['episodes'].append(ep)
            if adapter.is_fire:
                summary['cashflow']={}
                for role in ['candidate_withdrawal','control_withdrawal']:
                    wt,_=cache.load_account(r['accounts'][role]['account_id'],r['accounts'][role]['identity'])
                    summary['cashflow'][role],monthly=fire_cash(wt);monthly.to_csv(folder/(role+'_cash_bridge.csv'),encoding='utf-8-sig')
            write_json(folder/'summary.json',summary);all_summaries.append(summary)
            print(item,'deep chain',len(trace),'signal rows',len(summary['episodes']),'windows',round(time.perf_counter()-start_clock,1),'sec',flush=True)
    # Individual summaries are the durable source; projection supports incremental per-lane runs.
    all_summaries=[read_json(p) for p in sorted(OUT.glob('*/summary.json'))]
    write_json(REPORT/'deep_evidence.json',{'schema':'deep_review.v1','items':all_summaries,'completed':len(all_summaries),'script_sha256':file_hash(__file__),'source_limits':'v3 issuer-corrected diagnostic paths; original v2 accounts preserved and 270 cash accounts proved unaffected; current financial vintage remains exploratory'})


if __name__=='__main__':main()
