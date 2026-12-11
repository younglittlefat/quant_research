"""Interpret actual accounts immediately per candidate, without replay."""
import argparse
import numpy as np
import pandas as pd
from common import *
from study import CANDIDATES
from quant_research.adapters.storage import RunStore,Snapshot
from quant_research.core.evaluation import paired_metrics,block_evidence

def daily(t):return t['daily_equity'].set_index('trade_date').daily_return

def exposure(t,features):
    p=t['positions'].query('position_after > 0').copy();nav=t['daily_equity'].set_index('trade_date').nav_cny
    p['w']=p.market_value/p.trade_date.map(nav)
    g=pd.merge_asof(p.sort_values('trade_date'),features.sort_values('formation_date'),left_on='trade_date',right_on='formation_date',by='ts_code',direction='backward',allow_exact_matches=False)
    if g[['industry','beta120','circ_mv']].isna().any().any():raise RuntimeError('actual exposure input missing')
    rows=[]
    for d,a in g.groupby('trade_date'):
        rows.append({'trade_date':d,'beta':float((a.w*a.beta120).sum()),'logcap':float((a.w*np.log(a.circ_mv)).sum()/a.w.sum()),'industry':float(a.groupby('industry').w.sum().max())})
    return pd.DataFrame(rows).set_index('trade_date')

def costs(t):
    o=t['orders'];f=o[o.fill_quantity.ne(0)];notional=f.fill_quantity.abs()*f.execution_price
    commission=float(np.maximum(notional*.001,5).sum())
    stamp=float((notional.where(f.fill_quantity.lt(0),0)*.0005).sum())
    transfer=float((notional*.00001).sum());trade=float(o.fee_cny.sum());divtax=float(o.dividend_tax_cny.sum())
    if not np.isclose(trade,commission+stamp+transfer,atol=1e-6):raise RuntimeError('normal trade fees decomposition differs')
    return {'commission_cny':commission,'stamp_cny':stamp,'transfer_cny':transfer,'trade_fee_cny':trade,'dividend_tax_cny':divtax,'total_cost_cny':trade+divtax,'filled_orders':len(f),
            'cash_weight_mean':float((t['daily_equity'].cash_cny/t['daily_equity'].nav_cny).mean()),'max_adv_fraction':float((notional/f.adv20_cny).max())}

def main(index):
    row=CANDIDATES[index-1];item=row['item_id'];folder=REPORT/'candidates'/item
    if (folder/'economic-review.json').exists():raise RuntimeError('Review already frozen; do not overwrite')
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('economic_review',item_id=item):
        cache=RunStore(OUT/'campaign/_accounts');result_path=OUT/'campaign'/LANE/'items'/item/'result.json';result=read_json(result_path)
        refs={**result['accounts'],**result['base_accounts']};accounts={role:cache.load_account(r['account_id'],r['identity'],required=True)[0] for role,r in refs.items()}
        c=accounts['candidate'];b=accounts['base:candidate'];p=accounts['parent'];primary=paired_metrics(daily(c),daily(b));parent=paired_metrics(daily(c),daily(p))
        cand=primary['candidate'];base_metric=primary['control'];scenarios={role:paired_metrics(daily(accounts[role]),daily(accounts['base:'+role])) for role in ('candidate_cost','candidate_delay')}
        infer=block_evidence(daily(c)-daily(b),block=20,draws=2000,seed=731);bonferroni=min(1.,infer['one_sided_p']*5)
        financial=Snapshot(read_json(OUT/'mandate.json')['benchmarks']['research_base']['config']['snapshot_root']+'/stocks').table('formation_features')
        feature=financial[['formation_date','ts_code','industry','beta120','circ_mv']].copy();feature.formation_date=pd.to_datetime(feature.formation_date)
        ce=exposure(c,feature);me=exposure(accounts['control'],feature);join=ce.join(me,lsuffix='_c',rsuffix='_m')
        if join.isna().any().any():raise RuntimeError('actual exposure calendar mismatch')
        ex={'max_industry':float(ce.industry.max()),'max_beta_gap':float((join.beta_c-join.beta_m).abs().max()),'max_logcap_gap':float((join.logcap_c-join.logcap_m).abs().max())}
        cost={name:costs(t) for name,t in [('candidate',c),('base',b),('parent',p),('matched',accounts['control'])]}
        years=[{'year':int(y),**paired_metrics(daily(c)[daily(c).index.year==y],daily(b)[daily(b).index.year==y])} for y in sorted(daily(c).index.year.unique())]
        pnl=c['positions'].groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        targets=c['frozen_targets'];parent_targets=p['frozen_targets']
        a=targets.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0);z=parent_targets.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
        parent_changes=int(a.sub(z,fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
        failures=[]
        if primary['annual_return_gap']<.01:failures.append('相对真实Base年化不足+1个百分点')
        if cand['sharpe']-base_metric['sharpe']<.1:failures.append('Sharpe改善不足0.1')
        if primary['volatility_increment']>0:failures.append('波动高于Base')
        if primary['drawdown_increment']>0:failures.append('回撤幅度大于Base')
        if scenarios['candidate_cost']['annual_return_gap']<=0:failures.append('双倍交易费用后未胜Base')
        if scenarios['candidate_delay']['annual_return_gap']<=0:failures.append('T+2未胜Base')
        if result['comparison']['annual_return_gap']<=0 or result['reverse_comparison']['annual_return_gap']<=0:failures.append('未同时胜过匹配与反向控制')
        if ex['max_industry']>.15:failures.append('实际行业权重超过15%')
        if ex['max_beta_gap']>.1:failures.append('实际匹配beta差超过0.1')
        if ex['max_logcap_gap']>.5:failures.append('实际匹配对数市值差超过0.5')
        if cost['candidate']['max_adv_fraction']>.010001:failures.append('单笔ADV容量超过合同上限')
        if bonferroni>.05:failures.append('五候选Bonferroni统计显著性未通过')
        failures.append('保留财报版本及已暴露历史窗口，无独立未来确认；统计功效未计算，未重新认证EMN52完整资格')
        d={'item_id':item,'name':row['name'],'classification':'variant','formula':row['formula'],'parent_formula':row['parent_formula'],'parent':row['parent'],'delta':row['delta'],
            'cohort':{**WINDOW,'sessions':len(daily(c)),'initial_cash':1000000,'formations':25,'historically_exposed':True},'primary':primary,'parent_comparison':parent,
            'scenarios':scenarios,'matched_control':result['comparison'],'reverse':result['reverse_comparison'],'base_inference':infer,'bonferroni_p':bonferroni,'statistics_note':'p values test significance, not power. Final Holm family values reported in summary, without rewriting this first review.',
            'costs':cost,'exposure':ex,'year_windows':years,'top_pnl_cny':pnl.tail(3).to_dict(),'worst_pnl_cny':pnl.head(3).to_dict(),'target_interventions_vs_parent':parent_changes,
            'target_interventions_vs_matched':result['interventions'],'qualification':{'passed':False,'failures':failures,'deployment_allowed':False},'decision':'本候选完整描述性比较与经济复盘完成，保留真实研究Base，不替代、不部署。',
            'account_refs':{role:{'account_id':ref['account_id'],'manifest_ref':session.reference(cache.root/'accounts'/ref['account_id']/'manifest.json')} for role,ref in refs.items()},
            'mechanism_audit':{'frozen_design_matches':result['design']['formula']==row['formula'],'source_code_ref':session.reference(Path(__file__).with_name('study.py')),'first_target_feature_examples':targets[['formation_date','ts_code','feature']].head(5).to_dict('records'),
            'parent_target_feature_examples':parent_targets[['formation_date','ts_code','feature']].head(5).to_dict('records'),'layer':'Annual financial feature -> industry/risk residual rank -> 50 physical long positions; never actual shorting.','trade_fees_separate_from_dividend_tax':True,'parent_is_same_mask_projection_not_legacy_account':True}}
        write_json(folder/'economic-details.json',d)
        pct=lambda x:f'{100*x:.4f}%';gap=lambda x:f'{100*x:+.4f}个百分点'
        worst=min(years,key=lambda x:x['annual_return_gap']);cc=cost['candidate'];bc=cost['base'];pc=cost['parent']
        meaning=('本次定义相对直接父公式提高了历史收益，但' if parent['annual_return_gap']>0 else '本次定义连直接父公式的历史收益也未超过，')
        meaning+=('仍落后真实研究Base，不能据局部控制改善推荐替代。' if primary['annual_return_gap']<=0 else '相对Base的历史领先仍须结合风险、控制、暴露及未来确认判断。')
        meaning+=('波动和回撤都更高，未达成相同或更低风险下增益。' if primary['volatility_increment']>0 and primary['drawdown_increment']>0 else '收益与波动、回撤并非同步改善，应按原风险门槛保留失败而非只选一个好指标。')
        meaning+=('交易总成本虽低于Base，却仍跑输；费用不是这次落后的充分解释。' if cc['total_cost_cny']<bc['total_cost_cny'] and primary['annual_return_gap']<0 else '成本已从实际净收益扣除，不能把费用或换手差单独解释为选股信息有效。')
        text=f'''# {item} · {row['name']}

{row['hypothesis']}

## 冻结机制与实际比较

本轮 variant，父项为 {row['parent']}。公式 `{row['formula']}`；直接父公式 `{row['parent_formula']}`。{row['delta']} 原父机制在本轮相同可用数据掩码、行业/风险残差排序、50名额下回放，**不是旧E53十名额账户的复现**。候选相对这份父公式在{parent_changes}/25个形成日改变目标，目标变化不是成交干预或统计功效。

Cohort：2024-03-26—2026-04-21，共501交易会话、25次形成。各账户100万元空仓独立起账，不提款。候选与父公式均主板50股、每股目标2%、每行业最多7股；实际Base为EMN42-B1原始1250行/500股全板块目标，以同资金/现金规则重新计算。证券集合差异意味着相对Base不能独立证明纯信息增益。这条lane的本轮实现是只做多残差选股，没有真实融券做空。

两年报都披露后的下一交易日才可形成特征，来源缺失不补零、账龄最多550天；保留版本并非完整历史修订序列。8个原生角色（含直接父公式）及3个Base角色全部回测。普通T+1原始开盘成交，佣金10bps/最低5元，另加印花及过户费，FIFO分红税另记；成本情景翻倍交易费用，**不表示分红税翻倍**；延迟为T+2。停牌、涨跌停、现金、板块数量及ADV20的1%上限均执行。

| 指标 | 候选 | 真实研究Base | 差 |
|---|---:|---:|---:|
| 年化收益 | {pct(cand['annual_return'])} | {pct(base_metric['annual_return'])} | {gap(primary['annual_return_gap'])} |
| 年化波动 | {pct(cand['annual_volatility'])} | {pct(base_metric['annual_volatility'])} | {gap(primary['volatility_increment'])} |
| 最大回撤 | {pct(cand['max_drawdown'])} | {pct(base_metric['max_drawdown'])} | 幅度{gap(primary['drawdown_increment'])} |
| Sharpe | {cand['sharpe']:.4f} | {base_metric['sharpe']:.4f} | {cand['sharpe']-base_metric['sharpe']:+.4f} |
| 总成本（元） | {cc['total_cost_cny']:,.2f} | {bc['total_cost_cny']:,.2f} | {cc['total_cost_cny']-bc['total_cost_cny']:+,.2f} |

直接父公式年化{pct(parent['control']['annual_return'])}、波动{pct(parent['control']['annual_volatility'])}、回撤{pct(parent['control']['max_drawdown'])}，候选年化差{gap(parent['annual_return_gap'])}。匹配控制差{gap(result['comparison']['annual_return_gap'])}，反向控制差{gap(result['reverse_comparison']['annual_return_gap'])}。双倍交易费用相对Base差{gap(scenarios['candidate_cost']['annual_return_gap'])}，T+2差{gap(scenarios['candidate_delay']['annual_return_gap'])}。

经济判断：{meaning}

## 收益来源与风险

持仓净损益贡献（已含权益及交易费/分红税）前三为{d['top_pnl_cny']}元，拖累前三为{d['worst_pnl_cny']}元；这是实际持仓贡献，不是财务因子的因果证明。最差相对年度切片{worst['year']}，年化差{gap(worst['annual_return_gap'])}；年度切片不是单独起账的新cohort。

候选平均现金{pct(cc['cash_weight_mean'])}，Base {pct(bc['cash_weight_mean'])}，父公式{pct(pc['cash_weight_mean'])}；{cc['filled_orders']}筆真实成交。实际最大行业权重{pct(ex['max_industry'])}，与匹配控制最大beta差{ex['max_beta_gap']:.4f}、条件对数市值差{ex['max_logcap_gap']:.4f}。目标每行业14%并不保证价格漂移后的15%上限。最大单笔成交/ADV为{pct(cc['max_adv_fraction'])}。

交易费{cc['trade_fee_cny']:,.2f}元（佣金{cc['commission_cny']:,.2f}、印花{cc['stamp_cny']:,.2f}、过户{cc['transfer_cny']:,.2f}），分红补税另计{cc['dividend_tax_cny']:,.2f}元。相对父公式总成本差{cc['total_cost_cny']-pc['total_cost_cny']:+,.2f}元、交易费差{cc['trade_fee_cny']-pc['trade_fee_cny']:+,.2f}元、分红税差{cc['dividend_tax_cny']-pc['dividend_tax_cny']:+,.2f}元。费用、成交笔数或收益差都不能单独证明机制有效。

## 资格与决定

对真实Base按冻结20日区块/2000次bootstrap，单侧p={infer['one_sided_p']:.5f}；事先固定五候选族，首项采用保守Bonferroni p={bonferroni:.5f}，最终另报五项Holm。此处检验统计显著性，**统计功效未计算**。来源公司年报对数量、25形成日、{result['interventions']}次匹配目标差异各有单位，不互换。

未通过：{'；'.join(failures)}。

{d['decision']} 新定义和历史母机制区分记录；不为失败更改门槛或调参重跑。
'''
        (folder/'review.md').write_text(text,encoding='utf8')
        analysis={'hypothesis':row['hypothesis']+' '+row['delta'],'pnl_drivers':f"相对Base年化{gap(primary['annual_return_gap'])}，相对直接父公式{gap(parent['annual_return_gap'])}；贡献与拖累见实际持仓表，不能独立归因。",
          'risk_and_regimes':f"波动差{gap(primary['volatility_increment'])}，回撤幅度差{gap(primary['drawdown_increment'])}；最差相对年度{worst['year']}，行业/beta实际暴露见原表。",
          'cost_and_exposure':f"交易费{cc['trade_fee_cny']:.2f}元、分红补税{cc['dividend_tax_cny']:.2f}元分列；现金{pct(cc['cash_weight_mean'])}对Base{pct(bc['cash_weight_mean'])}；双费及T+2真实回测。",
          'controls_and_qualification':'真实Base、同口径直接父公式、匹配和反向控制均回测；'+ '；'.join(failures),'decision':d['decision']}
        review=session.economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=session.reference(folder/'review.md'),analysis=analysis,
            evidence_refs=[session.reference(folder/'economic-details.json'),session.reference(result_path)],output=folder/'economic-review.json')
        session.record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review',comparison_id=result['delivery_comparison_id'],classification='variant',status='completed',result_ref=session.reference(result_path),economic_review_ref=review)
        progress=session.task_progress(l);write_json(REPORT/'receipts'/f'progress-after-{item}.json',progress)
        timer.event('efficiency_review',reason='Economic review completed before next candidate',item_id=item,N=progress['N'],M=progress['M'],R=progress['R'])
        print({'item':item,'review':review,'N':progress['N'],'M':progress['M'],'R':progress['R'],'primary':primary,'parent':parent,'costs':cost,'failures':failures})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('index',type=int);a=p.parse_args();main(a.index)
