"""Read exact native books; assess existing FSTA bridge and register each review."""
import importlib.util
import json
import sys
import pandas as pd
import numpy as np
from study import *
from quant_research.core.evaluation import paired_metrics

LABELS={'return_uplift_1pp':'年化收益提升不足1pp','sharpe_uplift_0_1':'Sharpe提升不足0.1','volatility_not_worse':'波动比Base更大','drawdown_not_worse':'回撤比Base更深','cost50_positive':'50bps高费用未优于Base','delay_positive':'T+2延迟未优于Base','reverse_beaten':'未胜过反向排序','random_beaten':'未胜过随机排序','recent_2y_positive':'近两年未优于Base','fixed_split_breadth':'固定阶段改善不稳定','capacity_2pct':'成交超2%ADV或ADV覆盖不足'}

def load_bridge():
    path=ROOT/'tools/research/round5-onboarding/fsta_qualification.py'
    spec=importlib.util.spec_from_file_location('fsta_qualification_r8',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def daily(t):return t['daily_equity'].set_index('trade_date').daily_return
def pair(a,b,start,end):return paired_metrics(a.loc[start:end],b.loc[start:end])
def pct(x):return f'{100*x:.4f}%'
def pp(x):return f'{100*x:.4f}pp'

def account_detail(t):
    d=t['daily_equity'];h=t['holdings'];tr=t['trade_ledger']
    fills=tr.loc[tr.fill_quantity.ne(0)]
    valid=fills.adv20.gt(0)&fills.adv20.notna()
    maxadv=float((fills.loc[valid].fill_notional.abs()/fills.loc[valid].adv20).max())
    # Exact cash/position accounting contribution by actual participating instrument.
    last=h[h.trade_date.eq(d.trade_date.max())].set_index('ts_code').market_value
    flows=tr.groupby('ts_code')[['fill_notional','cost']].sum()
    symbols=sorted(set(h.ts_code)|set(fills.ts_code))
    pnl=last.reindex(symbols,fill_value=0)-flows.fill_notional.reindex(symbols,fill_value=0)-flows.cost.reindex(symbols,fill_value=0)
    expected=(float(d.nav.iloc[-1])-1)*100_000_000
    assert abs(float(pnl.sum())-expected)<1e-5,(pnl.sum(),expected)
    return {'total_cost_cny':float(tr.cost.sum()),'cost_basis':'20bps*absolute filled notional; all-in research cost, no separate commission/tax decomposition in this engine',
        'mean_cash_weight':float(d.cash_weight.mean()),'mean_daily_turnover':float(d.turnover.mean()),
        'fill_rows':len(fills),'max_adv_participation':maxadv,'adv_coverage':float(valid.mean()),
        'terminal_value_cny':float(d.nav.iloc[-1])*100_000_000,'pnl_cny':pnl.to_dict(),
        'pnl_reconciliation_error_cny':float(pnl.sum()-expected)}

def main(item):
    row=next(v for v in CANDIDATES if v['item_id']==item)
    result_path=CAMPAIGN/LANE/'items'/item/'result.json';result=read_json(result_path)
    allrefs={**result['accounts'],**result['base_accounts']};cache=RunStore(CAMPAIGN/'_accounts')
    tables={role:cache.load_account(v['account_id'],v['identity'],required=True)[0] for role,v in allrefs.items()}
    a=daily(tables['candidate']);b=daily(tables['base:candidate'])
    primary=paired_metrics(a,b);fixed={k:pair(a,b,*dates) for k,dates in {
       '2017_2019':('2017-01-03','2019-12-31'),'2020_2022':('2020-01-01','2022-12-31'),'2023_end':('2023-01-01','2026-06-09')}.items()}
    recent=pair(a,b,'2024-06-09','2026-06-09')
    controls={role:paired_metrics(a,daily(tables[role])) for role in ['control','reverse','random','financial','bank']}
    scenarios={role:paired_metrics(daily(tables[role]),daily(tables['base:'+role])) for role in ['candidate_cost5','candidate_cost10','candidate','candidate_cost','candidate_delay']}
    cand=account_detail(tables['candidate']);base=account_detail(tables['base:candidate'])
    source=read_json(ART/'source-audit.json')[item]
    bridge=load_bridge();evidence=bridge.descriptive_evidence(
        comparisons={'normal':primary,'cost50':scenarios['candidate_cost'],'delay':scenarios['candidate_delay'],
           'reverse':controls['reverse'],'random':controls['random'],'recent_2y':recent,**fixed},
        audits={role:value['audit'] for role,value in result['accounts'].items()},
        capacity={'max_adv_participation':cand['max_adv_participation'],'adv_coverage':cand['adv_coverage']},
        interventions=result['interventions'],qualified_formations=source['qualified_formations'],formation_count=source['total_formations'],
        source={'point_in_time_certified':True,'manifest_ref':ref(SNAP/'fsta/manifest.json')})
    qualification=bridge.assess_native(evidence)
    deltas={k:cand['pnl_cny'][k]-base['pnl_cny'].get(k,0.) for k in cand['pnl_cny']}
    best=max(deltas,key=deltas.get);worst=min(deltas,key=deltas.get)
    bestlabel='最大正增量' if deltas[best]>0 else '负差最小'
    years=[{'year':int(year),**paired_metrics(a[a.index.year==year],b[b.index.year==year])} for year in sorted(a.index.year.unique())]
    bestyear=max(years,key=lambda v:v['annual_return_gap']);worstyear=min(years,key=lambda v:v['annual_return_gap'])
    sharpe=primary['candidate']['sharpe']-primary['control']['sharpe']
    failures=[k for k,v in qualification['native_gates'].items() if not v]
    checkfail=[k for k,v in qualification['checks'].items() if not v]
    decision=('候选本轮历史收益高于研究Base，但未取得正式替代资格。' if primary['annual_return_gap']>0 else '候选本轮历史收益落后研究Base，否决本定义作为当前替代。')+'保留原研究Base；已暴露窗口和新五项描述性比较不能自动产生独立确认资格。'
    target=tables['candidate']['frozen_targets'];bt=tables['base:candidate']['frozen_targets']
    merged=target.merge(bt,on=['formation_date','ts_code'],suffixes=('','_base'),validate='one_to_one')
    l1=merged.assign(delta=lambda f:(f.target_weight-f.target_weight_base).abs()).groupby('formation_date').delta.sum()
    # This is the mechanism removal parent, explicitly the actual Base with the rank tilt removed.
    assert allrefs['control']['account_id']==allrefs['base:candidate']['account_id']
    detail={'item_id':item,'name':row['name'],'comparison_id':result['delivery_comparison_id'],
       'cohort':{'start':str(a.index.min().date()),'end':str(a.index.max().date()),'sessions':len(a),'initial_cash':100_000_000,'formation_count':source['total_formations'],'historically_exposed':True},
       'primary':primary,'scenario_comparisons':scenarios,'controls':controls,'fixed_windows':fixed,'recent_2y':recent,'years':years,
       'candidate_account':cand,'base_account':base,'pnl_increment_by_held_asset_cny':deltas,
       'mechanism_audit':{'formula':row['formula'],'target_interventions':int(l1.gt(1e-8).sum()),'target_l1_mean':float(l1.mean()),'target_l1_max':float(l1.max()),
          'event_unit':'monthly target allocation interventions; not source publication counts, fill interventions or independent statistical power',
          'mechanism_removal_parent':'actual research Base, same control account identity','base_control_account_id':allrefs['control']['account_id'],
          'direct_parent_comparison':primary,'code_ref':ref(ROOT/'tools/research'/RUN/'study.py')},
       'original_qualification_evidence':evidence,'qualification':qualification,'inference':result['inference'],'decision':decision}
    folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'economic-details.json',detail)
    analysis={
      'hypothesis':f"{row['hypothesis']} 原代码公式：{row['formula']}。日频量滞后一会话，分子行业rank，Base权重×(0.5+rank)并恢复原子行业预算。{row['delta']}",
      'pnl_drivers':f"候选/真实Base年化为{pct(primary['candidate']['annual_return'])}/{pct(primary['control']['annual_return'])}，差{pp(primary['annual_return_gap'])}。实际参与资产中{bestlabel}为{best}({deltas[best]:,.2f}元)，最负增量为{worst}({deltas[worst]:,.2f}元)。最好/最差年度超额为{bestyear['year']}:{pp(bestyear['annual_return_gap'])}/{worstyear['year']}:{pp(worstyear['annual_return_gap'])}。归因是终值减净买入及成本的账表分解，不能单独证明机制因果。",
      'risk_and_regimes':f"波动{pct(primary['candidate']['annual_volatility'])}对{pct(primary['control']['annual_volatility'])}；回撤{pct(primary['candidate']['max_drawdown'])}对{pct(primary['control']['max_drawdown'])}；Sharpe差{sharpe:.4f}。2017-2019/2020-2022/2023-end年化超额依次为"+'/'.join(pp(v['annual_return_gap']) for v in fixed.values())+f"，近两年{pp(recent['annual_return_gap'])}。",
      'cost_and_exposure':f"候选/Base费用为{cand['total_cost_cny']:,.2f}/{base['total_cost_cny']:,.2f}元。这是按成交额20bps计的综合研究成本，账表没有佣金/税款拆分。平均现金{pct(cand['mean_cash_weight'])}/{pct(base['mean_cash_weight'])}，日均换手{pct(cand['mean_daily_turnover'])}/{pct(base['mean_daily_turnover'])}。最大单股成交/前序ADV20={pct(cand['max_adv_participation'])}，ADV覆盖{pct(cand['adv_coverage'])}；50bps/T+2相对Base年化差为{pp(scenarios['candidate_cost']['annual_return_gap'])}/{pp(scenarios['candidate_delay']['annual_return_gap'])}。",
      'controls_and_qualification':f"直接机制移除父策略与真实研究Base目标/账户身份完全相同；历史命名亲缘项仅引用旧定义，不声称与它们做了本轮增量回测。相对反向/随机年化差为{pp(controls['reverse']['annual_return_gap'])}/{pp(controls['random']['annual_return_gap'])}。实际月度目标干预{result['interventions']}次，不是独立功效。实际调用原assess_native，失败经济项{'；'.join(LABELS[k] for k in failures)}；完整资格失败项{','.join(checkfail)}。bootstrap单侧p={result['inference'].get('one_sided_p')}仅描述，无新确认族Holm结论。",
      'decision':decision,
    }
    lines=[f"# {item} {row['name']}",'',f"同 cohort：2017-01-03—2026-06-09，{len(a)}个交易日，1亿元空仓起账，{source['total_formations']}个月度formation。研究Base `fsta_nonbank_equal_weight_control_v1`，不是已部署或获准champion。原14角色及5个真实Base费用/延迟绑定齐全。",'']
    for title,key in [('假设与真实公式','hypothesis'),('盈亏来自哪里','pnl_drivers'),('风险与阶段','risk_and_regimes'),('费用与持仓','cost_and_exposure'),('控制与资格','controls_and_qualification'),('决策','decision')]:lines += ['## '+title,'',analysis[key],'']
    lines+=['## 原生各场景','', '| 场景 | 候选年化 | Base年化 | 差 | 候选波动 | 候选回撤 |','|---|---:|---:|---:|---:|---:|']
    for role,label in [('candidate_cost5','5bps/T+1'),('candidate_cost10','10bps/T+1'),('candidate','20bps/T+1'),('candidate_cost','50bps/T+1'),('candidate_delay','20bps/T+2')]:
        v=scenarios[role];lines.append(f"| {label} | {pct(v['candidate']['annual_return'])} | {pct(v['control']['annual_return'])} | {pp(v['annual_return_gap'])} | {pct(v['candidate']['annual_volatility'])} | {pct(v['candidate']['max_drawdown'])} |")
    lines+=['','执行边界：复权价格、连续份额、一次性订单的历史研究模型；不含真实股数整手与独立分红税部署验证。归因仅来自真实参与资产，不把未持有的零贡献当成收益来源。机制不是对真实资金流或投资者成本的测量。','']
    (folder/'review.md').write_text('\n'.join(lines),encoding='utf-8');write_json(folder/'analysis.json',analysis)
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('economic_review',item_id=item):
        rr=session.economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=ref(folder/'review.md'),analysis=analysis,
             evidence_refs=[ref(folder/'economic-details.json'),ref(result_path),ref(ROOT/'tools/research/round5-onboarding/fsta_qualification.py')],output=folder/'economic-review.json')
        session.record_delivery(l,item_id=result['delivery_comparison_id']+':review',comparison_id=result['delivery_comparison_id'],classification=row['classification'],status='completed',result_ref=ref(result_path),economic_review_ref=rr)
    progress=session.task_progress(l);write_json(REPORT/'receipts'/f'progress-after-{item}.json',progress)
    print(json.dumps({'item':item,'primary':primary,'cost':cand['total_cost_cny'],'failures':failures,'review_ref':rr},ensure_ascii=False))

if __name__=='__main__':main(sys.argv[1])
