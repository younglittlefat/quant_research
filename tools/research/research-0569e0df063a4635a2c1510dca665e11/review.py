"""Read exact native books; assess existing FSTA bridge and register each review."""
import importlib.util
import json
import sys
import pandas as pd
import numpy as np
from study_v2 import *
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
    symbols=sorted(set(h.loc[h.shares.gt(0),'ts_code'])|set(fills.ts_code))
    pnl=last.reindex(symbols,fill_value=0)-flows.fill_notional.reindex(symbols,fill_value=0)-flows.cost.reindex(symbols,fill_value=0)
    expected=(float(d.nav.iloc[-1])-1)*100_000_000
    assert abs(float(pnl.sum())-expected)<1e-5,(pnl.sum(),expected)
    return {'total_cost_cny':float(tr.cost.sum()),'cost_basis':'20bps*absolute filled notional; all-in research cost, no separate commission/tax decomposition in this engine',
        'mean_cash_weight':float(d.cash_weight.mean()),'mean_daily_turnover':float(d.turnover.mean()),
        'fill_rows':len(fills),'max_adv_participation':maxadv,'adv_coverage':float(valid.mean()),
        'held_asset_count':len(symbols),'mean_held_names':float(h[h.shares.gt(0)].groupby('trade_date').ts_code.nunique().reindex(pd.DatetimeIndex(d.trade_date),fill_value=0).mean()),'max_single_stock_weight':float((h.market_value/h.trade_date.map(d.set_index('trade_date').nav*100_000_000)).max()),'terminal_value_cny':float(d.nav.iloc[-1])*100_000_000,'pnl_cny':pnl.to_dict(),
        'pnl_reconciliation_error_cny':float(pnl.sum()-expected)}

def main(item):
    row=next(v for v in CANDIDATES if v['item_id']==item)
    result_path=CAMPAIGN/LANE/'items'/item/'result.json';result=read_json(result_path)
    allrefs={**result['accounts'],**result['base_accounts']};cache=RunStore(CAMPAIGN/'_accounts')
    tables={role:cache.load_account(v['account_id'],v['identity'],required=True)[0] for role,v in allrefs.items()}
    from quant_research.continuity.implementation import inspect_participation
    from quant_research.runner import frame_identity
    frozen_preflight=read_json(ART/'source-audit.json')[item]['implementation']
    job_targets={role:target for role,target,*_ in read_json(CAMPAIGN/LANE/'plan.json')['account_jobs']}
    participation={}
    for role,value in result['accounts'].items():
        check=value['identity']['implementation_check']
        assert check==frozen_preflight[job_targets[role]],(role,'prepare receipt differs')
        books=tables[role]
        assert frame_identity(books['frozen_targets'])==check['targets_sha256']
        assert frame_identity(books['formation_receipt'])==check['receipt_sha256']
        actual=inspect_participation(books,check,value['identity']['delay'])
        assert actual==value['audit']['implementation'] and actual['status']=='passed'
        participation[role]={'account_id':value['account_id'],'prepare_check':check,'participation':actual,
            'target_and_receipt_hashes_matched':True,'held_assets':int(books['holdings'].loc[books['holdings'].shares.gt(0),'ts_code'].nunique()),
            'base_exception':False}
    folder=REPORT/'candidates'/item
    write_json(folder/'participation-readback.json',{'roles':participation,'base_roles':list(result['base_accounts']),'base_uses_original_exception':True})
    a=daily(tables['candidate']);b=daily(tables['base:candidate'])
    primary=paired_metrics(a,b);fixed={k:pair(a,b,*dates) for k,dates in {
       '2017_2019':('2017-01-03','2019-12-31'),'2020_2022':('2020-01-01','2022-12-31'),'2023_end':('2023-01-01','2026-06-09')}.items()}
    recent=pair(a,b,'2024-06-09','2026-06-09')
    controls={role:paired_metrics(a,daily(tables[role])) for role in ['control','reverse','random','financial','bank','direct_parent']}
    scenarios={role:paired_metrics(daily(tables[role]),daily(tables['base:'+role])) for role in ['candidate_cost5','candidate_cost10','candidate','candidate_cost','candidate_delay']}
    cand=account_detail(tables['candidate']);base=account_detail(tables['base:candidate'])
    source=read_json(ART/'source-audit.json')[item]
    bridge=load_bridge();evidence=bridge.descriptive_evidence(
        comparisons={'normal':primary,'cost50':scenarios['candidate_cost'],'delay':scenarios['candidate_delay'],
           'reverse':controls['reverse'],'random':controls['random'],'recent_2y':recent,**fixed},
        audits={role:result['accounts'][role]['audit'] for role in bridge.NATIVE_ROLES},
        capacity={'max_adv_participation':cand['max_adv_participation'],'adv_coverage':cand['adv_coverage']},
        interventions=result['interventions'],qualified_formations=source['qualified_formations'],formation_count=source['total_formations'],
        source={'point_in_time_certified':row['key']!='annual_profitability_level','basis':('Original admitted historical PIT membership and snapshot; daily adjusted prices/amount/dv_ttm lag one session verified by frozen source/target code. Provider revisions retain original historical limitations.' if row['key']!='annual_profitability_level' else 'Actual annual announcement lag, age26..515 and finite-value audit passed, but independent first-release revision chain absent; not certified.'),'timing_probe_ref':ref(ART/'source-timing-check.json'),'manifest_ref':ref(SNAP/'fsta/manifest.json')})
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
    pd.testing.assert_frame_equal(tables['control']['frozen_targets'], tables['base:candidate']['frozen_targets'], check_exact=True)
    parent=account_detail(tables['direct_parent'])
    parent_pair=controls['direct_parent']
    signal_start=pd.Timestamp(allrefs['candidate']['identity']['implementation_check']['declaration']['signal_start'])
    first_execution=pd.Timestamp(allrefs['candidate']['audit']['implementation']['first_execution'])
    new_mask=a.index>=first_execution
    period={'signal_start':str(signal_start.date()),'first_execution':str(first_execution.date()),'full_sessions':len(a),'new_rule_sessions':int(new_mask.sum()),'full_period':primary,'new_rule_period':paired_metrics(a[new_mask],b[new_mask])}
    beta=float(np.cov(a,b,ddof=1)[0,1]/np.var(b,ddof=1))
    history_judgment=('对该精确增量的支持增强' if parent_pair['annual_return_gap']>0 and parent_pair['volatility_increment']<=0 and parent_pair['drawdown_increment']<=0 else '对该精确增量的支持削弱') if row['parent_key'] else ('当前配置假设得到描述性支持' if primary['annual_return_gap']>0 else '当前配置假设被本样本削弱')
    followup='最小后续检验是在独立预注册后续窗口保留同一公式与直接父/去机制控制，并用原容量门及有效独立事件核验；当前历史窗口不再调参。'
    if row['key']=='annual_profitability_level': followup='最小后续检验先取得首发财报与修订时间链，按同一ROE水平式和Base复算时点合法版本；当前供应商历史版本限制未消除，不以结果补证首发可得。'
    if row['key']=='dividend_price_trap_filter': followup='最小后续检验在独立预注册后续窗口比较同一价格门与carry父；若要声称分红现金策略，还需原始份额和税务共同Base。趋势暴露解释未排除。'
    decision += history_judgment+'；'+followup
    detail={'item_id':item,'name':row['name'],'comparison_id':result['delivery_comparison_id'],
       'cohort':{'start':str(a.index.min().date()),'end':str(a.index.max().date()),'sessions':len(a),'initial_cash':100_000_000,'formation_count':source['total_formations'],'historically_exposed':True},
       'primary':primary,'direct_parent':parent_pair,'parent_account':parent,'periods':period,'base_beta_descriptive':beta,'scenario_comparisons':scenarios,'controls':controls,'fixed_windows':fixed,'recent_2y':recent,'years':years,
       'candidate_account':cand,'base_account':base,'pnl_increment_by_held_asset_cny':deltas,
       'mechanism_audit':{'formula':row['formula'],'target_interventions':int(l1.gt(1e-8).sum()),'target_l1_mean':float(l1.mean()),'target_l1_max':float(l1.max()),
          'event_unit':'monthly target allocation interventions; not source publication counts, fill interventions or independent statistical power',
          'mechanism_removal_parent':row['parent_key'] or 'actual research Base, no mechanism tilt','base_control_account_id':allrefs['control']['account_id'],
          'direct_parent_comparison':parent_pair,'code_ref':ref(ROOT/'tools/research'/RUN/'study_v2.py')},
       'original_qualification_evidence':evidence,'qualification':qualification,'inference':result['inference'],'decision':decision,'history_judgment':history_judgment,'next_minimal_check':followup,'statistical_power':'not computed; family_confirmed=False is a separate original confirmation boundary'}
    folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'economic-details.json',detail)
    analysis={
      'hypothesis':f"{row['hypothesis']} 原代码公式：{row['formula']}。日频量滞后一会话、财报公告后下一交易日生效且最新报告不超过550日，分子行业rank，Base权重×(0.5+rank)并恢复原子行业预算。{row['delta']}",
      'pnl_drivers':f"候选/真实Base年化为{pct(primary['candidate']['annual_return'])}/{pct(primary['control']['annual_return'])}，差{pp(primary['annual_return_gap'])}。实际参与资产中{bestlabel}为{best}({deltas[best]:,.2f}元)，最负增量为{worst}({deltas[worst]:,.2f}元)。最好/最差年度超额为{bestyear['year']}:{pp(bestyear['annual_return_gap'])}/{worstyear['year']}:{pp(worstyear['annual_return_gap'])}。归因是终值减净买入及成本的账表分解，不能单独证明机制因果。",
      'risk_and_regimes':f"波动{pct(primary['candidate']['annual_volatility'])}对{pct(primary['control']['annual_volatility'])}；回撤{pct(primary['candidate']['max_drawdown'])}对{pct(primary['control']['max_drawdown'])}；Sharpe差{sharpe:.4f}。2017-2019/2020-2022/2023-end年化超额依次为"+'/'.join(pp(v['annual_return_gap']) for v in fixed.values())+f"，近两年{pp(recent['annual_return_gap'])}。",
      'cost_and_exposure':f"候选/Base费用为{cand['total_cost_cny']:,.2f}/{base['total_cost_cny']:,.2f}元。这是按成交额20bps计的综合研究成本，账表没有佣金/税款拆分。实际参与资产{cand['held_asset_count']}只，日均持仓{cand['mean_held_names']:.2f}只，最大单股权重{pct(cand['max_single_stock_weight'])}；平均现金{pct(cand['mean_cash_weight'])}/{pct(base['mean_cash_weight'])}，日均换手{pct(cand['mean_daily_turnover'])}/{pct(base['mean_daily_turnover'])}。最大单股成交/前序ADV20={pct(cand['max_adv_participation'])}，ADV覆盖{pct(cand['adv_coverage'])}；50bps/T+2相对Base年化差为{pp(scenarios['candidate_cost']['annual_return_gap'])}/{pp(scenarios['candidate_delay']['annual_return_gap'])}。",
      'controls_and_qualification':f"直接父{row['parent_key'] or 'Base去机制'}实算：候选/父年化{pct(parent_pair['candidate']['annual_return'])}/{pct(parent_pair['control']['annual_return'])}，增量{pp(parent_pair['annual_return_gap'])}，波动增量{pp(parent_pair['volatility_increment'])}，回撤幅度增量{pp(parent_pair['drawdown_increment'])}。父费用{parent['total_cost_cny']:,.2f}元、平均现金{pct(parent['mean_cash_weight'])}，用于区分净配置价值与费用/暴露差。额外父角色单独核验，桥仅传原14角色/audits。相对反向/随机年化差为{pp(controls['reverse']['annual_return_gap'])}/{pp(controls['random']['annual_return_gap'])}。实际月度目标干预{result['interventions']}次，不是独立功效。实际调用原assess_native，失败经济项{'；'.join(LABELS[k] for k in failures)}；完整资格失败项{','.join(checkfail)}。bootstrap单侧p={result['inference'].get('one_sided_p')}仅描述，无新确认族Holm结论。统计功效未计算；family_confirmed=False不能当作数值功效失败。",
      'decision':decision,
    }
    lines=[f"# {item} {row['name']}",'',f"同 cohort：2017-01-03—2026-06-09，{len(a)}个交易日，1亿元空仓起账，{source['total_formations']}个月度formation。研究Base `fsta_nonbank_equal_weight_control_v1`，不是已部署或获准champion。原14角色、额外直接父角色及5个真实Base费用/延迟绑定齐全；Base是研究比较对象。",'']
    for title,key in [('假设与真实公式','hypothesis'),('盈亏来自哪里','pnl_drivers'),('风险与阶段','risk_and_regimes'),('费用与持仓','cost_and_exposure'),('控制与资格','controls_and_qualification'),('决策','decision')]:lines += ['## '+title,'',analysis[key],'']
    lines += ['## 组合价值、机制增量与执行期','',f"全部日历{period['full_sessions']}日；新规则信号{period['signal_start']}，首次T+1执行{period['first_execution']}，新规则持仓可执行期{period['new_rule_sessions']}日。新规则期仍沿用同一空仓起账账户，不是新cohort或样本外。其候选/Base年化差{pp(period['new_rule_period']['annual_return_gap'])}。",'',f"组合相对Base的价值与相对直接父的机制增量分列。实际候选仍为94名历史非银池的PIT截面、原子行业预算、无固定ETF载体；金融/银行对照按各自源池逐日核验。日收益对Base的事后beta={beta:.4f}，不能称独立alpha。平均现金接近不证明风险中性，容量与尾部回撤门另判。",'',f"历史判断：{history_judgment}。{row['history_application']} 未排除的解释包括个股权重/共同市场风险及已曝光窗口选择；贡献分解只是账表恒等式。{followup}",'', '财务来源若仅有供应商当前修订历史，则不能独立认证首发时点；ROE水平候选因此将point_in_time_certified保持False，其余来源延迟与旧原件边界一致。','']
    lines += ['## 来源与机制口径','',evidence['source']['basis'],'','实际15个非Base角色已按各自delay调用同一inspect_participation，重核frozen_targets和formation_receipt与收益前check哈希；5个真实Base沿原例外。无固定必需股票表示本式是PIT截面排序，实际持仓资产数和新规则成交仍由原账统计。','', '残差同业均值包含自身，与原父策略一致，不称leave-one-out。股息价格门仅把下跌名称的carry评分置零后再rank，不清仓、不移除持股；缺失值中性也不表示空仓。','']
    lines+=['## 原生各场景','', '| 场景 | 候选年化 | Base年化 | 差 | 候选波动 | 候选回撤 |','|---|---:|---:|---:|---:|---:|']
    for role,label in [('candidate_cost5','5bps/T+1'),('candidate_cost10','10bps/T+1'),('candidate','20bps/T+1'),('candidate_cost','50bps/T+1'),('candidate_delay','20bps/T+2')]:
        v=scenarios[role];lines.append(f"| {label} | {pct(v['candidate']['annual_return'])} | {pct(v['control']['annual_return'])} | {pp(v['annual_return_gap'])} | {pct(v['candidate']['annual_volatility'])} | {pct(v['candidate']['max_drawdown'])} |")
    lines+=['','执行边界：复权价格、连续份额、一次性订单的历史研究模型；不含真实股数整手与独立分红税部署验证。归因仅来自真实参与资产，不把未持有的零贡献当成收益来源。机制不是对真实资金流或投资者成本的测量。','']
    (folder/'review.md').write_text('\n'.join(lines),encoding='utf-8');write_json(folder/'analysis.json',analysis)
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('economic_review',item_id=item):
        rr=session.economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=ref(folder/'review.md'),analysis=analysis,
             evidence_refs=[ref(folder/'economic-details.json'),ref(folder/'participation-readback.json'),ref(ART/'source-timing-check.json'),ref(result_path),ref(ROOT/'tools/research/round5-onboarding/fsta_qualification.py')],output=folder/'economic-review.json')
        session.record_delivery(l,item_id=result['delivery_comparison_id']+':review',comparison_id=result['delivery_comparison_id'],classification=row['classification'],status='completed',result_ref=ref(result_path),economic_review_ref=rr)
    progress=session.task_progress(l);write_json(REPORT/'receipts'/f'progress-after-{item}.json',progress)
    print(json.dumps({'item':item,'primary':primary,'cost':cand['total_cost_cny'],'failures':failures,'review_ref':rr},ensure_ascii=False))

if __name__=='__main__':main(sys.argv[1])
