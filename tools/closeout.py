"""Deterministic review of completed accounts. Never generates or tunes signals."""
from pathlib import Path
import argparse,json,time
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,write_json,read_json,file_hash
from quant_research.core.evaluation import paired_metrics,metrics,holm
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.definitions import ROUNDS

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/runs/initial-v2'
OUT=ROOT/'reports/initial-v1'
DETAIL=ROOT/'artifacts/review/initial-v1'


def account_pnl(tables, initial_cash=50000.):
    d=tables['daily_equity'].set_index('trade_date')
    if 'positions' in tables:
        return tables['positions'][['trade_date','ts_code','pnl_contribution_cny','position_after','market_value','weight']].rename(columns={'position_after':'shares','market_value':'market_value_cny'})
    h=tables['holding_ledger'];o=tables['order_ledger'];a=tables['corporate_action_ledger']
    codes=sorted((set(h.ts_code) if len(h) else set()) | (set(o.ts_code) if len(o) else set()))
    def wide(frame,value):
        if frame.empty: return pd.DataFrame(0.,index=d.index,columns=codes)
        return frame.pivot_table(index='trade_date',columns='ts_code',values=value,aggfunc='sum').reindex(index=d.index,columns=codes).fillna(0)
    mv=wide(h,'market_value_cny');shares=wide(h,'shares')
    trades=o.assign(signed_notional=o.filled_shares*o.execution_price) if len(o) else o
    n=wide(trades,'signed_notional');fee=wide(trades,'commission_cny')
    ex=a[a.phase.eq('ex_receivable')] if len(a) else a
    div=wide(ex,'entitlement_cny') if len(ex) else mv*0
    pnl=mv.diff().fillna(mv.iloc[0])-n-fee+div
    expected=d.nav_cny.diff();expected.iloc[0]=d.nav_cny.iloc[0]-initial_cash
    if not np.allclose(pnl.sum(axis=1),expected,atol=1e-6,rtol=0):raise EvidenceError('attribution','independent ETF instrument PnL fails to reconcile')
    frames=[]
    for c in codes:
        f=pd.DataFrame({'trade_date':d.index,'ts_code':c,'pnl_contribution_cny':pnl[c].to_numpy(),'shares':shares[c].to_numpy(),'market_value_cny':mv[c].to_numpy(),'weight':mv[c].to_numpy()/d.nav_cny.to_numpy()})
        frames.append(f[(f.shares!=0)|(f.pnl_contribution_cny!=0)])
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=[
        'trade_date','ts_code','pnl_contribution_cny','shares','market_value_cny','weight'])


def exposure_review(tables,features=None):
    d=tables['daily_equity'];p=account_pnl(tables)
    weighted=p[p.shares>0].copy()
    summary={'average_invested_weight':float(weighted.groupby('trade_date').weight.sum().reindex(d.trade_date,fill_value=0).mean()),
             'max_single_weight':float(weighted.weight.max()),'mean_hhi':float(weighted.assign(square=weighted.weight**2).groupby('trade_date').square.sum().mean()),
             'instruments':int(weighted.ts_code.nunique())}
    orders=tables.get('orders',tables.get('order_ledger'))
    filled='fill_quantity' if 'fill_quantity' in orders else 'filled_shares'
    fee='fee_cny' if 'fee_cny' in orders else 'commission_cny'
    trades=orders[orders[filled].ne(0)]
    notional=trades[filled].abs()*trades.execution_price
    summary.update(filled_orders=len(trades),cost_cny=float(orders[fee].sum()),gross_turnover_over_initial_nav=float(notional.sum()/50000),
                   deferred_or_unfilled_orders=int((orders[filled].eq(0)&orders.get('requested_quantity',orders.get('requested_shares')).fillna(0).ne(0)).sum()))
    if 'dividend_tax_cny' in orders:summary['dividend_tax_cny']=float(orders.dividend_tax_cny.sum())
    if 'adv20_cny' in trades:summary['max_adv_participation']=float((notional/trades.adv20_cny).max())
    if features is not None and len(weighted):
        columns=['ts_code','formation_date','industry','beta120','circ_mv','adv20','turnover_rate']
        # Last observable source exposure, up to five sessions stale between the source grid dates.
        joined=pd.merge_asof(weighted.sort_values('trade_date'),features[columns].sort_values('formation_date'),by='ts_code',left_on='trade_date',right_on='formation_date',direction='backward')
        stocks=joined[joined.industry.notna()]
        coverage=float(stocks.weight.sum()/max(weighted.weight.sum(),1e-12))
        summary['stock_exposure_coverage']=coverage
        for name,values in [('beta',stocks.beta120),('log_float_cap',np.log(stocks.circ_mv)),('log_adv',np.log(stocks.adv20)),('turnover_rate',stocks.turnover_rate)]:
            summary['weighted_'+name]=float((values*stocks.weight).sum()/max(stocks.weight.sum(),1e-12))
        industry=stocks.groupby(['trade_date','industry']).weight.sum().unstack(fill_value=0)
        summary['average_industry_weights']={str(k):float(v) for k,v in industry.reindex(d.trade_date,fill_value=0).mean().items()}
    return summary,p


def lifecycle_summary(pnl):
    rows=[]
    for code,g in pnl.sort_values(['ts_code','trade_date']).groupby('ts_code'):
        active=None
        for r in g.itertuples():
            if active is None:
                active={'ts_code':code,'entry':r.trade_date,'exit':None,'pnl_cny':0.,'observed_sessions':0,'maximum_weight':0.}
            active['pnl_cny']+=r.pnl_contribution_cny;active['observed_sessions']+=1;active['maximum_weight']=max(active['maximum_weight'],r.weight)
            if r.shares==0:
                active['exit']=r.trade_date;rows.append(active);active=None
        if active:active['open_at_end']=True;rows.append(active)
    return pd.DataFrame(rows)


def episodes(a,b,pnl,targets):
    ca=a['daily_equity'].set_index('trade_date').daily_return
    cb=b['daily_equity'].set_index('trade_date').daily_return
    active=ca-cb;score=active.rolling(20).sum().dropna();selected=[]
    choices=[('largest_active_loss',score.sort_values()),('largest_active_gain',score.sort_values(ascending=False)),('ordinary_window',(score-score.median()).abs().sort_values())]
    for label,rank in choices:
        end=next((d for d in rank.index if all(abs(ca.index.get_loc(d)-ca.index.get_loc(x['end']))>=20 for x in selected)),rank.index[0])
        start=ca.index[max(0,ca.index.get_loc(end)-19)]
        mask=(ca.index>=start)&(ca.index<=end)
        contributions=pnl[pnl.trade_date.between(start,end)].groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        observable=targets[pd.to_datetime(targets.formation_date)<start]
        if len(observable):
            date=pd.to_datetime(observable.formation_date).max();state=observable[pd.to_datetime(observable.formation_date).eq(date)]
            if 'ts_code' in state:state=state[state.target_weight>0].sort_values('target_weight',ascending=False).head(12).to_dict('records')
            else:state=[{'formation_date':date,'ts_code':c,'target_weight':float(v)} for c,v in state.iloc[-1].drop('formation_date').items() if v>0]
        else:state=[]
        selected.append({'role':label,'start':start,'end':end,'candidate_return':float(np.prod(1+ca[mask])-1),'control_return':float(np.prod(1+cb[mask])-1),
                         'lowest_instrument_contribution':contributions.head(3).to_dict(),'highest_instrument_contribution':contributions.tail(3).to_dict(),
                         'observable_formation_targets':state,'selection_status':'ex-post diagnostic window; never used to change signals'})
    return selected


def main():
    OUT.mkdir(parents=True,exist_ok=True);DETAIL.mkdir(parents=True,exist_ok=True)
    cache=RunStore(RUN/'_accounts');all_results=[]
    for lane in ROUNDS:
        paths=sorted((RUN/lane/'items').glob('*/result.json'))
        if len(paths)!=15:raise EvidenceError('closeout','research quota incomplete',lane=lane,completed=len(paths))
        all_results.extend(read_json(p) for p in paths)
    all_holm=holm([r['inference']['one_sided_p'] for r in all_results]);rows=[];decisions=[];reviews=[]
    features=pd.read_parquet(ROOT/'artifacts/snapshots/stocks/formation_features.parquet');features.formation_date=pd.to_datetime(features.formation_date)
    lane_holm={}
    for lane in ROUNDS:
        subset=[r for r in all_results if r['design']['lane']==lane]
        lane_holm.update(dict(zip([r['item_id'] for r in subset],holm([r['inference']['one_sided_p'] for r in subset]))))
    for i,r in enumerate(all_results):
        item=r['item_id'];lane=r['design']['lane'];folder=DETAIL/item;folder.mkdir(exist_ok=True)
        a,_=cache.load_account(r['accounts']['candidate']['account_id'],r['accounts']['candidate']['identity'])
        b,_=cache.load_account(r['accounts']['control']['account_id'],r['accounts']['control']['identity'])
        # Recompute headline metrics from durable tables, not summaries.
        comparison=paired_metrics(a['daily_equity'],b['daily_equity'])
        if any(abs(comparison[k]-r['comparison'][k])>1e-12 for k in ['annual_return_gap','volatility_increment','drawdown_increment']):raise EvidenceError('closeout','persisted metrics differ',item=item)
        c,control=comparison['candidate'],comparison['control'];gap=comparison['annual_return_gap']
        active=a['daily_equity'].daily_return-b['daily_equity'].daily_return
        if active.abs().gt(1e-12).sum()<42:raise EvidenceError('effectiveness','insufficient realized active days',item=item)
        ea,pnl=exposure_review(a,features if 'positions' in a else None);eb,_=exposure_review(b,features if 'positions' in b else None)
        pnl.to_parquet(folder/'instrument_pnl.parquet',index=False)
        lifecycles=lifecycle_summary(pnl);lifecycles.to_parquet(folder/'holding_lifecycles.parquet',index=False)
        episode=episodes(a,b,pnl,a['frozen_targets']);write_json(folder/'episodes.json',episode)
        gates={
            'useful_return':gap>=.01,'volatility_noninferior':comparison['volatility_increment']<=1e-10,
            'drawdown_noninferior':comparison['drawdown_increment']<=1e-10,
            'sharpe_uplift':(c['sharpe'] or 0)-(control['sharpe'] or 0)>=.1,
            'higher_cost_gain':r['cost_comparison']['annual_return_gap']>0,
            'extra_delay_gain':r['delay_comparison']['annual_return_gap']>0,
            'beats_inverse_information':r['reverse_comparison']['annual_return_gap']>0,
            'all_years_noninferior':all(w['annual_return_gap']>=0 for w in r['year_windows']),
            'holm_15_significant':float(lane_holm[item])<.05,
        }
        if 'household' in r:
            ca=r['household']['candidate_withdrawal'];bc=r['household']['control_withdrawal']
            gates['spending_noninferior']=ca['unmet_withdrawal_cny']<=bc['unmet_withdrawal_cny']+1e-6
            gates['forced_sales_noninferior']=ca['forced_sales']<=bc['forced_sales']
            gates['reserve_noninferior']=ca['reserve_breaches']<=bc['reserve_breaches']
        economic_keys=[k for k in gates if k not in ['holm_15_significant','all_years_noninferior']]
        economic_pass=all(gates[k] for k in economic_keys)
        scientific_pass=all(gates.values())
        failure=[k for k,v in gates.items() if not v]
        decision='prospective_validation_only' if scientific_pass else 'watch_insufficient_evidence' if economic_pass else 'close_exact_design'
        row={'lane':lane,'round':r['design']['round_number'],'item_id':item,'mechanism':r['design']['mechanism'],
             **c,'control_annual_return':control['annual_return'],'annual_return_gap':gap,'volatility_increment':comparison['volatility_increment'],
             'drawdown_increment':comparison['drawdown_increment'],'cost_return_gap':r['cost_comparison']['annual_return_gap'],'delay_return_gap':r['delay_comparison']['annual_return_gap'],
             'reverse_return_gap':r['reverse_comparison']['annual_return_gap'],'p_raw':r['inference']['one_sided_p'],'p_holm_15':float(lane_holm[item]),'p_holm_60':float(all_holm[i]),
             'economic_pass':economic_pass,'scientific_pass':scientific_pass,'deployment_allowed':False,'decision':decision,
             'active_days':int(active.abs().gt(1e-12).sum()),'formation_interventions':r['interventions'],'filled_orders':ea['filled_orders'],'cost_cny':ea['cost_cny'],
             'average_invested_weight':ea['average_invested_weight'],'max_single_weight':ea['max_single_weight'],'gross_turnover':ea['gross_turnover_over_initial_nav'],
             'holding_lifecycles':len(lifecycles),'failed_gates':';'.join(failure)}
        worst=min(r['year_windows'],key=lambda w:w['annual_return_gap']);best=max(r['year_windows'],key=lambda w:w['annual_return_gap'])
        review={'item_id':item,'row':row,'gates':gates,'inference':r['inference'],'candidate_exposures':ea,'control_exposures':eb,
                'annual_windows':r['year_windows'],'household':r.get('household'),'episodes':episode,'best_year':best['year'],'worst_year':worst['year'],
                'largest_positive_lifecycles':lifecycles.sort_values('pnl_cny',ascending=False).head(3).to_dict('records'),'largest_negative_lifecycles':lifecycles.sort_values('pnl_cny').head(3).to_dict('records')}
        write_json(folder/'review.json',review);reviews.append(review);rows.append(row)
        decisions.append({'item_id':item,'lane':lane,'formula_key':r['design']['formula_key'],'formula':r['design']['formula'],'source_identities':r['accounts']['candidate']['identity']['sources'],
                          'decision':decision,'failure_reasons':failure,'reopen_rule':'Provide a materially different economic mechanism, independently new prospective evidence, or a verified source/accounting correction; threshold-only tuning is not sufficient.',
                          'evidence':str((folder/'review.json').relative_to(ROOT)),'account_id':r['accounts']['candidate']['account_id']})
        print(item,'reviewed',decision,flush=True)
    frame=pd.DataFrame(rows);frame.to_csv(OUT/'method_results.csv',index=False,encoding='utf-8-sig')
    write_json(OUT/'decision_index.json',{'schema':'research_memory.v1','decisions':decisions})
    write_json(OUT/'research_summary.json',{'completed':len(rows),'lanes':{lane:{'round':ROUNDS[lane],'completed':int(frame.lane.eq(lane).sum()),'economic_pass':int(frame.loc[frame.lane.eq(lane),'economic_pass'].sum()),'scientific_pass':int(frame.loc[frame.lane.eq(lane),'scientific_pass'].sum()),'deployment_pass':0} for lane in ROUNDS},'results':rows})
    for lane in ROUNDS:
        selected=[r for r in reviews if r['row']['lane']==lane]
        lines=[f'# {lane} · 第 {ROUNDS[lane]} 轮','', '15/15 个独立子项完成原生账户回放、成本/延迟/反向控制、持久读回和逐项复盘。全部历史数据为探索样本；本报告不授权部署。','',
               '| 子项 | 机制 | 净年化 | 对照年化 | 增益(pp) | 最大回撤 | Holm p | 判定 |','| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |']
        for r in selected:
            v=r['row'];lines.append(f"| {v['item_id']} | {v['mechanism']} | {v['annual_return']:.2%} | {v['control_annual_return']:.2%} | {v['annual_return_gap']*100:.2f} | {v['max_drawdown']:.2%} | {v['p_holm_15']:.3f} | {v['decision']} |")
        for r in selected:
            v=r['row'];lo=r['inference']['mean_excess_ci_low'];hi=r['inference']['mean_excess_ci_high']
            lines += ['',f"## {v['item_id']} · {v['mechanism']}",'',f"收益增益 {v['annual_return_gap']*100:.2f}pp；波动增量 {v['volatility_increment']*100:.2f}pp；回撤损失增量 {v['drawdown_increment']*100:.2f}pp。高成本/额外延迟增益分别 {v['cost_return_gap']*100:.2f}/{v['delay_return_gap']*100:.2f}pp；年度相对表现最好在 {r['best_year']}，最差在 {r['worst_year']}。",'',
                      f"区块重采样平均主动收益年化95%区间 [{lo:.2%}, {hi:.2%}]。实际形成干预 {v['formation_interventions']} 次、有效主动日 {v['active_days']}、成交 {v['filled_orders']} 笔；费用 {v['cost_cny']:.2f} 元，平均投资比例 {v['average_invested_weight']:.1%}。",'',
                      '未通过：'+v['failed_gates']+'。下一步：'+('保留前瞻验证线索，先解决统计与数据版本边界。' if v['decision']!='close_exact_design' else '关闭本精确定义；不围绕现有阈值寻优。'),'',
                      f"逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/{v['item_id']}。窗口标签是复盘信息，未用于改变信号。"]
            if r['household']:
                h=r['household'];ca=h['candidate_withdrawal'];co=h['control_withdrawal']
                lines += ['',f"固定提款：实际支出 {ca['withdrawal_cny']:.2f} 元；缺口 {ca['unmet_withdrawal_cny']:.2f} 元；强卖 {ca['forced_sales']} 次（对照 {co['forced_sales']}）；储备突破 {ca['reserve_breaches']} 日（对照 {co['reserve_breaches']}）；期末可投资资产 {ca['terminal_nav']:.2f} 元。"]
        (OUT/(lane+'.md')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(DETAIL/'all_reviews.json',reviews)


if __name__=='__main__':main()
