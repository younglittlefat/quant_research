"""Economic review from actual native books; never reruns a strategy."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore,Snapshot,read_json,write_json
from quant_research.continuity import session
from quant_research.core.evaluation import paired_metrics,block_evidence,holm
from campaign import task_paths,CANDIDATES,SETUP,ROOT


def daily(tables):
    return tables['daily_equity'].set_index('trade_date').daily_return


def exposure(tables,features):
    positions=tables['positions'].query('position_after > 0').copy()
    nav=tables['daily_equity'].set_index('trade_date').nav_cny
    positions['actual_weight']=positions.market_value/positions.trade_date.map(nav)
    formed=pd.merge_asof(positions.sort_values('trade_date'),features.sort_values('formation_date'),
        left_on='trade_date',right_on='formation_date',by='ts_code',direction='backward',allow_exact_matches=False)
    if formed[['industry','beta120','circ_mv']].isna().any().any():
        raise RuntimeError('actual holding exposure input is missing')
    rows=[]
    for day,group in formed.groupby('trade_date'):
        gross=group.actual_weight.sum()
        rows.append({'trade_date':day,'beta':float((group.actual_weight*group.beta120).sum()),
            'conditional_log_cap':float((group.actual_weight*np.log(group.circ_mv)).sum()/gross) if gross>0 else np.nan,
            'max_industry':float(group.groupby('industry').actual_weight.sum().max())})
    return pd.DataFrame(rows).set_index('trade_date')


def main():
    ledger,body,out=task_paths();run_root=ROOT/'reports'/body['run_id'];cache=RunStore(out/'campaign/_accounts')
    item_root=out/'campaign/equity_market_neutral/items'
    records=[read_json(item_root/row['item_id']/'result.json') for row in CANDIDATES]
    features=Snapshot('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks').table('formation_features')
    features=features[['formation_date','ts_code','industry','beta120','circ_mv']].copy();features.formation_date=pd.to_datetime(features.formation_date)
    ready=[]
    for row,result in zip(CANDIDATES,records):
        refs={**result['accounts'],**result['base_accounts']}
        accounts={role:cache.load_account(ref['account_id'],ref['identity'],required=True)[0] for role,ref in refs.items()}
        candidate=accounts['candidate'];base=accounts['base:candidate']
        cand,ref=daily(candidate),daily(base);primary=paired_metrics(cand,ref)
        infer=block_evidence(cand-ref,block=20,draws=2000,seed=731)
        annual=[{'year':int(year),**paired_metrics(cand[cand.index.year==year],ref[ref.index.year==year])} for year in sorted(cand.index.year.unique())]
        cexpo=exposure(candidate,features);mexpo=exposure(accounts['control'],features)
        pairs=cexpo.join(mexpo,how='outer',lsuffix='_candidate',rsuffix='_control')
        if pairs.isna().any().any():raise RuntimeError('paired actual holdings exposure calendar is incomplete')
        exposure_check={'max_actual_industry_weight':float(cexpo.max_industry.max()),
            'max_paired_beta_gap':float((pairs.beta_candidate-pairs.beta_control).abs().max()),
            'max_conditional_log_cap_gap':float((pairs.conditional_log_cap_candidate-pairs.conditional_log_cap_control).abs().max())}
        orders=candidate['orders'];fills=orders[orders.fill_quantity.ne(0)]
        capacity=float((fills.fill_quantity.abs()*fills.execution_price/fills.adv20_cny).max())
        pnl=candidate['positions'].groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        risk={'normal':primary,'cost2x':paired_metrics(daily(accounts['candidate_cost']),daily(accounts['base:candidate_cost'])),
              'T+2':paired_metrics(daily(accounts['candidate_delay']),daily(accounts['base:candidate_delay']))}
        detail={'item_id':row['item_id'],'name':row['name'],'classification':'variant','parent':row['parent'],'delta':row['delta'],
            'comparison_id':result['delivery_comparison_id'],'cohort':{'start':'2024-03-26','end':'2026-04-21','sessions':len(cand),'initial_cash':1000000,'formation_count':25},
            'primary':primary,'scenarios':risk,'matched_control':result['comparison'],'reverse':result['reverse_comparison'],
            'base_inference':infer,'matched_inference':result['inference'],'year_windows':annual,
            'cash_weight_mean':float((candidate['daily_equity'].cash_cny/candidate['daily_equity'].nav_cny).mean()),
            'base_cash_weight_mean':float((base['daily_equity'].cash_cny/base['daily_equity'].nav_cny).mean()),
            'cost_cny':float((orders.fee_cny+orders.dividend_tax_cny).sum()),'filled_orders':len(fills),
            'max_adv_fraction':capacity,'exposure':exposure_check,
            'top_pnl':pnl.tail(3).to_dict(),'worst_pnl':pnl.head(3).to_dict(),
            'native_roles':sorted(result['accounts']),'base_roles':sorted(result['base_accounts']),
            'old_target_interventions_vs_matched':result['interventions'],
            'source_limit':'retained financial versions, conditional PIT projection only; historical full-board Base differs from mainboard candidate universe; no pure information or market-neutral claim'}
        ready.append((row,result,detail))
    adjusted=holm([d['base_inference']['one_sided_p'] for _,_,d in ready])
    overview=[]
    for (row,result,detail),pvalue in zip(ready,adjusted):
        primary=detail['primary'];cand=primary['candidate'];base=primary['control'];fail=[]
        if primary['annual_return_gap']<.01:fail.append('年化相对Base不足1个百分点')
        if cand['sharpe']-base['sharpe']<.1:fail.append('Sharpe改善不足0.1')
        if primary['volatility_increment']>0:fail.append('波动高于Base')
        if primary['drawdown_increment']>0:fail.append('最大回撤恶化')
        if detail['scenarios']['cost2x']['annual_return_gap']<=0:fail.append('双倍费用相对Base非正')
        if detail['scenarios']['T+2']['annual_return_gap']<=0:fail.append('T+2相对Base非正')
        if detail['matched_control']['annual_return_gap']<=0 or detail['reverse']['annual_return_gap']<=0:fail.append('未同时胜过匹配与反向控制')
        e=detail['exposure']
        if e['max_actual_industry_weight']>.15:fail.append('实际持仓行业权重超过15%')
        if e['max_paired_beta_gap']>.1:fail.append('实际匹配beta差超过0.1')
        if e['max_conditional_log_cap_gap']>.5:fail.append('实际条件市值对数差超过0.5')
        if detail['max_adv_fraction']>.010001:fail.append('成交超过ADV上限')
        if pvalue>.05:fail.append('对真实Base的Holm调整功效未通过')
        fail.append('历史窗口已暴露且财报为保留版本，无独立未来确认')
        detail['holm_p']=float(pvalue);detail['qualification']={'passed':False,'failures':fail,'deployment_allowed':False}
        detail['decision']='本轮描述性研究完成；保留原Base，不替代、不部署，不调参重跑失败定义。'
        folder=run_root/'candidates'/row['item_id'];folder.mkdir(parents=True,exist_ok=True)
        write_json(folder/'economic-details.json',detail)
        pct=lambda v:f'{v*100:.4f}%';money=lambda x:', '.join(f'{k} {v:,.2f}元' for k,v in x.items())
        worst=min(detail['year_windows'],key=lambda r:r['annual_return_gap'])
        text=f'''# {row['item_id']} · {row['name']}

{row['hypothesis']}

同cohort：2024-03-26至2026-04-21，501交易日，25形成日；各情景100万元空仓独立起账。Base为历史EMN42-B1原1250行/500只股票目标，按同一真实现金模型重建；候选为主板50股选股，科创数量规则仅在Base有实际使用。正常10bps佣金（最低5元）另加原印花/过户/分红税，压力为费用整体2倍，延迟为T+2；不含提款。

| 指标 | 候选 | Base | 差异 |
| --- | ---: | ---: | ---: |
| 年化收益 | {pct(cand['annual_return'])} | {pct(base['annual_return'])} | {pct(primary['annual_return_gap'])} |
| 年化波动 | {pct(cand['annual_volatility'])} | {pct(base['annual_volatility'])} | {pct(primary['volatility_increment'])} |
| 最大回撤 | {pct(cand['max_drawdown'])} | {pct(base['max_drawdown'])} | 幅度差{pct(primary['drawdown_increment'])} |
| Sharpe | {cand['sharpe']:.4f} | {base['sharpe']:.4f} | {cand['sharpe']-base['sharpe']:.4f} |

累计收益为{pct(cand['total_return'])}，Base为{pct(base['total_return'])}。盈利贡献前三：{money(detail['top_pnl'])}；拖累前三：{money(detail['worst_pnl'])}。最差相对年度为{worst['year']}，该年度切片年化差{pct(worst['annual_return_gap'])}；部分年度切片不代表独立起账cohort。

双倍费用相对Base年化差{pct(detail['scenarios']['cost2x']['annual_return_gap'])}，T+2为{pct(detail['scenarios']['T+2']['annual_return_gap'])}；相对匹配控制{pct(detail['matched_control']['annual_return_gap'])}，相对反向控制{pct(detail['reverse']['annual_return_gap'])}。正常候选成交{detail['filled_orders']}笔，费用和分红税合计{detail['cost_cny']:,.2f}元，平均现金占比{pct(detail['cash_weight_mean'])}，Base为{pct(detail['base_cash_weight_mean'])}；最大单笔成交/前序ADV为{pct(detail['max_adv_fraction'])}。

实际最大行业权重{pct(e['max_actual_industry_weight'])}，与匹配控制最大beta差{e['max_paired_beta_gap']:.4f}，条件市值对数差{e['max_conditional_log_cap_gap']:.4f}。25次形成不是25次独立财报事件；20日区块、2000次bootstrap对真实Base的单侧p值{detail['base_inference']['one_sided_p']:.5f}，五候选Holm后{pvalue:.5f}。

资格未通过项：{'；'.join(fail)}。

本策略为已有方向的明确变体：{row['parent']}。{row['delta']} 不把新名称、费用或重复账户算新方向；不宣称有五个新母机制。财报保留版本与主板/全板块范围差异也意味着相对收益不能单独证明纯信息增益。

{detail['decision']} 七个原生角色加三个真实Base情景完整审计；旧失败、原始账户与此经济复盘共同归档。
'''
        (folder/'review.md').write_text(text,encoding='utf8')
        analysis={'hypothesis':row['hypothesis'],
            'pnl_drivers':f"年化相对Base{pct(primary['annual_return_gap'])}；贡献{money(detail['top_pnl'])}；最差{worst['year']}相对{pct(worst['annual_return_gap'])}。",
            'risk_and_regimes':f"波动差{pct(primary['volatility_increment'])}，回撤幅度差{pct(primary['drawdown_increment'])}；Holm p={pvalue:.5f}。",
            'cost_and_exposure':f"费用{detail['cost_cny']:.2f}元；现金{pct(detail['cash_weight_mean'])}对{pct(detail['base_cash_weight_mean'])}；双费{pct(detail['scenarios']['cost2x']['annual_return_gap'])}，T+2{pct(detail['scenarios']['T+2']['annual_return_gap'])}；实际行业/beta/规模见原表。",
            'controls_and_qualification':'匹配/反向和真实Base均实际回放；未通过：'+'；'.join(fail),
            'decision':detail['decision']}
        evidence=[session.reference(folder/'economic-details.json'),session.reference(item_root/row['item_id']/'result.json')]
        review=session.economic_review(ledger,comparison_id=result['delivery_comparison_id'],report_ref=session.reference(folder/'review.md'),analysis=analysis,evidence_refs=evidence,output=folder/'economic-review.json')
        session.record_delivery(ledger,item_id=result['delivery_comparison_id']+':review',comparison_id=result['delivery_comparison_id'],classification='variant',status='completed',result_ref=evidence[1],economic_review_ref=review)
        overview.append(detail)
        print(json.dumps({'item':row['item_id'],'primary':primary,'failures':fail},ensure_ascii=False),flush=True)
    write_json(run_root/'economic-summary.json',overview)
    write_json(run_root/'progress.json',session.task_progress(ledger))


if __name__=='__main__':main()
