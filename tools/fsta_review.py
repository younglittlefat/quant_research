"""Read frozen accounts, reconcile PnL and build the fifth lane's review evidence."""
import argparse
from collections import Counter
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash
from quant_research.core.evaluation import metrics,paired_metrics,holm
from quant_research.lanes.fsta_definitions import LANE,POLICY

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/runs/fsta-round02'
REPORT=ROOT/'reports/fsta-round02'
DETAIL=ROOT/'artifacts/review/fsta-round02'


@lru_cache(maxsize=16)
def table(account,name):
    folder=RUN/'_accounts/accounts'/account
    manifest=read_json(folder/'manifest.json');ref=manifest['tables'][name]
    path=folder/ref['file']
    if file_hash(path)!=ref['sha256']:raise ValueError('Corrupt review input: '+str(path))
    frame=pd.read_parquet(path)
    if len(frame)!=ref['rows']:raise ValueError('Review input row mismatch')
    return frame


def returns(result,role):
    return table(result['accounts'][role]['account_id'],'daily_equity').set_index('trade_date').daily_return


def regress(a,b):
    a,b=a.align(b,join='inner')
    if len(a)<60 or b.var()<1e-16:return {'observations':len(a),'beta':None,'annual_intercept':None}
    beta=float(a.cov(b)/b.var())
    return {'observations':len(a),'beta':beta,'annual_intercept':float((a-beta*b).mean()*252)}


def account_attribution(account,prices,dates):
    h=table(account,'holdings');o=table(account,'trade_ledger');d=table(account,'daily_equity')
    codes=sorted(h.ts_code.unique())
    close=prices.pivot(index='trade_date',columns='ts_code',values='close').reindex(index=dates,columns=codes)
    op=prices.pivot(index='trade_date',columns='ts_code',values='open').reindex(index=dates,columns=codes)
    q=h.pivot(index='trade_date',columns='ts_code',values='shares').reindex(index=dates,columns=codes).fillna(0.)
    fill=o.groupby(['trade_date','ts_code']).fill_quantity.sum().unstack().reindex(index=dates,columns=codes).fillna(0.)
    fee=o.groupby(['trade_date','ts_code']).cost.sum().unstack().reindex(index=dates,columns=codes).fillna(0.)
    previous=q.shift(1).fillna(0.)
    overnight=(previous*(op-close.shift(1))).where(previous.ne(0),0.).fillna(0.)
    intraday=((previous+fill)*(close-op)).where((previous+fill).ne(0),0.).fillna(0.)
    pnl=overnight+intraday-fee
    nav=d.set_index('trade_date').nav*POLICY['initial_cash']
    observed=nav-nav.shift(1,fill_value=POLICY['initial_cash'])
    error=float((pnl.sum(axis=1)-observed).abs().max())
    if error>1e-5:raise ValueError(f'Unexplained PnL {account}: {error}')
    invested=h.groupby('trade_date').weight.sum().reindex(dates,fill_value=0)
    filled=o[o.fill_quantity.ne(0)].copy()
    part=filled.fill_notional.abs()/filled.adv20.replace(0,np.nan)
    capacities={str(p):float(part.le(p).mean()) for p in [.02,.05,.1]}
    active=q.gt(1e-8)&close.gt(0)
    starts=(active&~active.shift(1,fill_value=False)).sum().sum()
    ends=(~active&active.shift(1,fill_value=False)).sum().sum()
    summary={'terminal_wealth_cny':float(nav.iloc[-1]),'cost_cny':float(d.cost.sum()),'gross_turnover':float(d.turnover.sum()),
             'filled_orders':len(filled),'blocked_rows':int(o.status.eq('deferred').sum()),'average_invested_weight':float(invested.mean()),
             'max_single_weight':float(h.weight.max()),'max_adv_participation':float(part.max()),'adv_coverage':float(part.notna().mean()),
             'adv_pass_rates':capacities,'max_pnl_reconciliation_error_cny':error,
             'positive_value_holding_segments':int(starts),'closed_value_segments':int(ends),
             'zero_value_units_retained':int((q.gt(1e-8)&close.eq(0)).sum().sum())}
    return {'pnl':pnl,'overnight':overnight,'intraday':intraday,'fees':fee,'quantity':q,'summary':summary}


def choose_windows(candidate,base):
    active=(candidate-base).rolling(20,min_periods=20).sum()
    br=base.rolling(20,min_periods=20).sum()
    available=active.dropna()
    if available.empty:raise ValueError('No diagnostic windows')
    missed=available[br.reindex(available.index).gt(0)&available.lt(0)]
    defensive=available[br.reindex(available.index).lt(0)&available.gt(0)]
    ordinary=(available-available.median()).abs().idxmin()
    return [('worst_active',available.idxmin()),('best_active',available.idxmax()),
            ('missed_upside',missed.idxmin() if len(missed) else None),
            ('defensive_success',defensive.idxmax() if len(defensive) else None),('ordinary',ordinary)]


def entry_trace(result,role,code,end,features):
    ref=result['accounts'][role];account=ref['account_id']
    h=table(account,'holdings');orders=table(account,'trade_ledger');targets=table(account,'frozen_targets')
    prior_h=h[h.ts_code.eq(code)&h.trade_date.le(end)].sort_values('trade_date')
    if prior_h.empty:return {'role':role,'instrument':code,'status':'no_position'}
    positive=prior_h[prior_h.shares.gt(1e-8)&prior_h.market_value.gt(0)]
    if positive.empty:return {'role':role,'instrument':code,'status':'zero_value_or_no_active_position'}
    # Find the latest uninterrupted positive-value segment, not an arbitrary
    # ranking row just before the diagnostic window.
    daily=table(account,'daily_equity').trade_date
    presence=positive.set_index('trade_date').shares.reindex(daily[daily.le(end)]).fillna(0).gt(1e-8)
    beginnings=presence[presence&~presence.shift(1,fill_value=False)].index
    entry=beginnings[-1]
    buys=orders[orders.ts_code.eq(code)&orders.trade_date.eq(entry)&orders.fill_quantity.gt(0)]
    if buys.empty:raise ValueError('Active exposure entry has no buy evidence: '+code)
    order=buys.iloc[0];formation=pd.Timestamp(order.formation_date)
    feature=features[features.ts_code.eq(code)&features.formation_date.eq(formation)]
    desired=targets[targets.ts_code.eq(code)&pd.to_datetime(targets.formation_date).eq(formation)]
    if role in ['candidate','control'] and (feature.empty or desired.empty):raise ValueError('Entry lacks exact formation source/target')
    after=orders[orders.ts_code.eq(code)&orders.trade_date.ge(entry)&orders.trade_date.le(end)]
    latest=after[after.fill_quantity.ne(0)].tail(1)
    latest_formation=pd.Timestamp(latest.formation_date.iloc[0])
    latest_features=features[features.ts_code.eq(code)&features.formation_date.eq(latest_formation)]
    latest_targets=targets[targets.ts_code.eq(code)&pd.to_datetime(targets.formation_date).eq(latest_formation)]
    return {'role':role,'instrument':code,'status':'reconstructed','entry_date':entry,'formation_date':formation,
             'target_weight':float(desired.target_weight.iloc[0]),'entry_order':order.to_dict(),
             'formation_observable_state':feature.iloc[0].to_dict(),'filled_buy_count_to_window_end':int(after.fill_quantity.gt(0).sum()),
             'filled_sell_count_to_window_end':int(after.fill_quantity.lt(0).sum()),'last_holding':prior_h.iloc[-1].to_dict(),
             'latest_filled_order':latest.iloc[0].to_dict(),'latest_filled_formation_features':latest_features.to_dict('records'),
             'latest_filled_target':latest_targets.to_dict('records'),
             'source_account':str((RUN/'_accounts/accounts'/account).relative_to(ROOT)),
             'interpretation':'Continuous adjusted units; reductions are rebalances, not necessarily full exits; zero-recovery delisting remains in quantity book.'}


def review_item(result,prices,features,index_controls):
    item=result['item_id'];folder=DETAIL/item;folder.mkdir(parents=True,exist_ok=True)
    a,b=returns(result,'candidate'),returns(result,'control')
    ca=account_attribution(result['accounts']['candidate']['account_id'],prices,a.index)
    ba=account_attribution(result['accounts']['control']['account_id'],prices,b.index)
    active=ca['pnl'].sub(ba['pnl'],fill_value=0)
    gross=ca['pnl'].add(ca['fees'],fill_value=0).sub(ba['pnl'].add(ba['fees'],fill_value=0),fill_value=0)
    daily=pd.DataFrame({'candidate_pnl_cny':ca['pnl'].sum(axis=1),'base_pnl_cny':ba['pnl'].sum(axis=1),
                       'active_pnl_cny':active.sum(axis=1),'fixed_fill_gross_active_pnl_cny':gross.sum(axis=1),
                       'candidate_return':a,'base_return':b})
    daily.to_parquet(folder/'daily_attribution.parquet')
    active.to_parquet(folder/'instrument_active_pnl.parquet')
    windows=[]
    for label,end in choose_windows(a,b):
        if end is None:
            windows.append({'label':label,'status':'no_qualifying_episode','rule':'No substitute episode is relabeled a defensive success or missed upside.'});continue
        i=a.index.get_loc(end);start=a.index[max(0,i-19)]
        contribution=active.loc[start:end].sum().sort_values()
        code=contribution.abs().idxmax()
        quote=prices[prices.ts_code.eq(code)&prices.trade_date.between(start,end)].copy()
        # Public prices after an episode are diagnostics, never signal inputs.
        close=prices[prices.ts_code.eq(code)].set_index('trade_date').close.reindex(a.index)
        future={str(h):float(close.iloc[i+h]/close.loc[end]-1) if i+h<len(close) and close.loc[end]>0 else None for h in [1,5,20,60]}
        window_orders={}
        for role in ['candidate','control']:
            orders=table(result['accounts'][role]['account_id'],'trade_ledger')
            window_orders[role]=orders[orders.ts_code.eq(code)&orders.trade_date.between(start,end)].to_dict('records')
        windows.append({'label':label,'status':'reconstructed','start':start,'end':end,'sessions':i-a.index.get_loc(start)+1,
                        'comparison':paired_metrics(a.loc[start:end],b.loc[start:end]),'active_pnl_cny':float(daily.loc[start:end].active_pnl_cny.sum()),
                        'largest_instrument':code,'instrument_active_pnl_cny':float(contribution[code]),
                        'top_losses':contribution.head(3).to_dict(),'top_gains':contribution.tail(3).to_dict(),
                        'candidate_entry':entry_trace(result,'candidate',code,end,features),
                        'base_entry':entry_trace(result,'control',code,end,features),
                        'window_instrument_orders':window_orders,
                        'window_quotes':quote.to_dict('records'),'post_window_close_return':future,
                        'timing_note':'Window selected ex post for diagnosis; first entry uses its actual formation date. Post-window paths are not tradeable features.'})
    write_json(folder/'windows.json',windows)
    split_masks={
        '2017_2019':a.index.year<=2019,'2020_2022':(a.index.year>=2020)&(a.index.year<=2022),
        '2023_end':a.index.year>=2023,'recent_2y':a.index>=a.index[-1]-pd.DateOffset(years=2),
        'recent_1y':a.index>=a.index[-1]-pd.DateOffset(years=1)}
    cohorts={name:paired_metrics(a[mask],b[mask]) for name,mask in split_masks.items()}
    random=paired_metrics(a,returns(result,'random'))
    cost_ladder={str(cost):paired_metrics(returns(result,c),returns(result,r)) for cost,c,r in
                 [(5,'candidate_cost5','control_cost5'),(10,'candidate_cost10','control_cost10'),(20,'candidate','control'),(50,'candidate_cost','control_cost')]}
    cm=result['comparison'];am=cm['candidate'];bm=cm['control']
    sharpe_gap=am['sharpe']-bm['sharpe']
    gates={'return_uplift_1pp':cm['annual_return_gap']>=.01,'volatility_not_worse':cm['volatility_increment']<=1e-12,
           'drawdown_not_worse':cm['drawdown_increment']<=1e-12,'sharpe_uplift_0_1':sharpe_gap>=.1,
           'cost50_positive':cost_ladder['50']['annual_return_gap']>0,'delay_positive':result['delay_comparison']['annual_return_gap']>0,
           'reverse_beaten':result['reverse_comparison']['annual_return_gap']>0,'random_beaten':random['annual_return_gap']>0,
           'recent_2y_positive':cohorts['recent_2y']['annual_return_gap']>0,
           'fixed_split_breadth':sum(cohorts[c]['annual_return_gap']>0 for c in ['2017_2019','2020_2022','2023_end'])>=2 and cohorts['2023_end']['annual_return_gap']>0,
           'capacity_2pct':ca['summary']['adv_coverage']==1. and ca['summary']['max_adv_participation']<=.02}
    economic=all(gates[k] for k in ['return_uplift_1pp','volatility_not_worse','drawdown_not_worse','sharpe_uplift_0_1'])
    retain=economic and all(gates[k] for k in ['cost50_positive','delay_positive','reverse_beaten','random_beaten','recent_2y_positive','fixed_split_breadth'])
    decision='watch_insufficient_evidence' if retain else 'close_exact_design'
    row={'item_id':item,'lane':LANE,'round':2,'mechanism':result['design']['mechanism'],**am,
         'annual_return_gap':cm['annual_return_gap'],'control_annual_return':bm['annual_return'],
         'volatility_increment':cm['volatility_increment'],'drawdown_increment':cm['drawdown_increment'],'sharpe_gap':sharpe_gap,
         'cost_return_gap':cost_ladder['50']['annual_return_gap'],'delay_return_gap':result['delay_comparison']['annual_return_gap'],
         'reverse_return_gap':result['reverse_comparison']['annual_return_gap'],'random_return_gap':random['annual_return_gap'],
         'economic_pass':economic,'scientific_pass':False,'deployment_allowed':False,'decision':decision,
         'failed_gates':[k for k,v in gates.items() if not v],'formation_interventions':result['interventions'],
         'p_raw':result['inference']['one_sided_p'],**ca['summary'],'deep_review_completed':False}
    betas={name:regress(a,returns(result,name)) for name in ['control','financial','bank']}
    for name,series in index_controls.items():betas[name]=regress(a,series)
    instrument=active.sum().sort_values()
    detail={'item_id':item,'candidate':ca['summary'],'control':ba['summary'],'gates':gates,'cohorts':cohorts,
            'cost_ladder':cost_ladder,'random_comparison':random,'factor_attribution':betas,
            'net_active_pnl_cny':float(active.sum().sum()),'fixed_fill_gross_active_pnl_cny':float(gross.sum().sum()),
            'fee_tax_saving_cny':float(ba['summary']['cost_cny']-ca['summary']['cost_cny']),
            'top_loss_contributors':instrument.head(5).to_dict(),'top_gain_contributors':instrument.tail(5).to_dict(),
            'trace':{'windows':str((folder/'windows.json').relative_to(ROOT)),'daily_attribution':str((folder/'daily_attribution.parquet').relative_to(ROOT)),
                     'command':f'python tools/trace_fsta.py --item {item} --date YYYY-MM-DD --symbol CODE'},
            'windows_reconstructed':sum(w['status']=='reconstructed' for w in windows),'window_labels':len(windows),
            'limitations':['No independent OOS','Adjusted continuous units, not raw shares or dividend taxes','Daily close paths do not reveal intraday MAE/MFE','Financial and membership first-vintage history is not reconstructable']}
    write_json(folder/'summary.json',detail)
    return row,detail


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--completed-only',action='store_true');parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    snapshot=Snapshot(ROOT/'artifacts/snapshots-fsta-v4/fsta')
    prices=snapshot.table('prices').copy();prices.trade_date=pd.to_datetime(prices.trade_date)
    features=pd.read_parquet(ROOT/'artifacts/fsta-preparation/design-preflight/formation_features.parquet')
    features.formation_date=pd.to_datetime(features.formation_date)
    indexes=snapshot.table('bank_index').copy();indexes.trade_date=pd.to_datetime(indexes.trade_date)
    index_controls={code:g.sort_values('trade_date').set_index('trade_date').close_price.pct_change(fill_method=None).dropna() for code,g in indexes.groupby('ts_code')}
    files=sorted((RUN/LANE/'items').glob('*/result.json'))
    if len(files)!=15 and not args.completed_only:raise ValueError('Round incomplete; use --completed-only for draft evidence')
    rows=[];details=[]
    for file in files:
        result=read_json(file);item=result['item_id'];folder=DETAIL/item
        receipt=folder/'review_identity.json'
        expected={'result_sha256':file_hash(file),'review_code_sha256':file_hash(Path(__file__)),'features_sha256':file_hash(ROOT/'artifacts/fsta-preparation/design-preflight/formation_features.parquet')}
        if not args.refresh and receipt.exists() and read_json(receipt)==expected:
            row=read_json(folder/'result_row.json');detail=read_json(folder/'summary.json')
        else:
            row,detail=review_item(result,prices,features,index_controls)
            write_json(folder/'result_row.json',row);write_json(receipt,expected)
        rows.append(row);details.append(detail)
        print(item,row['decision'],'gap_pp',round(row['annual_return_gap']*100,4),'failed',row['failed_gates'],flush=True)
    REPORT.mkdir(parents=True,exist_ok=True)
    if len(rows)==15:
        adjusted=holm([r['p_raw'] for r in rows])
        for row,p in zip(rows,adjusted):row['p_holm_15']=float(p)
    write_json(REPORT/'review_results.json',{'completed':len(rows),'results':rows,'status':'draft_evidence_pending_primary_mechanism_review'})
    write_json(REPORT/'deep_evidence.json',{'items':details,'review_scope':'Full account attribution and exact-entry representative windows; primary economic judgments published separately.'})


if __name__=='__main__':main()
