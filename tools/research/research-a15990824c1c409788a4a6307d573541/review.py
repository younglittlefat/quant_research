"""Read native books and deliver one candidate's review before the next replay."""
import argparse
import numpy as np
import pandas as pd
from common import *
from study_v3 import CANDIDATES
from quant_research.adapters.storage import Snapshot
from quant_research.core.evaluation import paired_metrics, block_evidence

def daily(t):return t['daily_equity'].set_index('trade_date').daily_return

def exposure(t,features):
    p=t['positions'].query('position_after > 0').copy();nav=t['daily_equity'].set_index('trade_date').nav_cny
    p['w']=p.market_value/p.trade_date.map(nav)
    g=pd.merge_asof(p.sort_values('trade_date'),features.sort_values('formation_date'),left_on='trade_date',right_on='formation_date',by='ts_code',direction='backward',allow_exact_matches=False)
    if g[['industry','beta120','circ_mv']].isna().any().any():raise RuntimeError('actual exposure input missing')
    rows=[]
    for d,a in g.groupby('trade_date'):
        rows.append({'trade_date':d,'beta':float((a.w*a.beta120).sum()),'logcap':float((a.w*np.log(a.circ_mv)).sum()/a.w.sum()),'industry':float(a.groupby('industry').w.sum().max()),'single':float(a.w.max()),'gross':float(a.w.sum()),'names':len(a)})
    return pd.DataFrame(rows).set_index('trade_date')

def costs(t):
    o=t['orders'];f=o[o.fill_quantity.ne(0)];notional=f.fill_quantity.abs()*f.execution_price
    commission=float(np.maximum(notional*.001,5).sum());stamp=float((notional.where(f.fill_quantity.lt(0),0)*.0005).sum());transfer=float((notional*.00001).sum())
    trade=float(o.fee_cny.sum());tax=float(o.dividend_tax_cny.sum())
    if not np.isclose(trade,commission+stamp+transfer,atol=1e-6):raise RuntimeError('normal trade fees decomposition differs')
    return {'commission_cny':commission,'stamp_cny':stamp,'transfer_cny':transfer,'trade_fee_cny':trade,'dividend_tax_cny':tax,'total_cost_cny':trade+tax,'filled_orders':len(f),'cash_weight_mean':float((t['daily_equity'].cash_cny/t['daily_equity'].nav_cny).mean()),'max_adv_fraction':float((notional/f.adv20_cny).max())}

def main(index):
    row=CANDIDATES[index-1];item=row['item_id'];folder=REPORT/'candidates'/item
    assert not (folder/'economic-review.json').exists(),'Review frozen; new correction path required'
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('economic_review',item_id=item):
        cache=RunStore(OUT/'campaign_repair1/_accounts');result_path=OUT/'campaign_repair1'/LANE/'items'/item/'result.json';result=read_json(result_path)
        refs={**result['accounts'],**result['base_accounts']};accounts={role:cache.load_account(r['account_id'],r['identity'],required=True)[0] for role,r in refs.items()}
        # The native runner historically embeds implementation only in candidate identities.
        # Apply the same public functions to each necessary control's actual frozen inputs.
        from quant_research.continuity.implementation import prepare_check,inspect_participation
        from quant_research.runner import frame_identity
        a=base()['adapter'];mandate=read_json(OUT/'mandate.json')
        ta=read_json(REPORT/'receipts/target-only-v3.json')
        declared={v['role']:v for v in ta['rows'] if v['item_id']==item}
        implementation={}
        for role,_,_,_,_ in read_json(OUT/'campaign_repair1'/LANE/'plan.json')['account_jobs']:
            source_role='candidate' if role.startswith('candidate') else 'control' if role.startswith('control') else role
            t=accounts[role];identity=refs[role]['identity'];frozen=t['frozen_targets']
            assert frame_identity(frozen)==declared[source_role]['target_hash']==identity['targets']
            details={'receipt':t['formation_receipt'],'decisions':pd.DatetimeIndex(identity['decision_dates']),'implementation':declared[source_role]['implementation_declaration']}
            check=prepare_check(a,frozen,details,a.evaluation_sessions,mandate['constraints'])
            assert check['receipt_sha256']==identity['formation_receipt']
            if 'implementation_check' in identity:assert check==identity['implementation_check']
            observed=inspect_participation(t,check,identity['delay'])
            assert observed['status']=='passed'
            filled=t['orders'][t['orders'].fill_quantity.ne(0)]
            implementation[role]={'preparation':check,'participation':observed,'actual_filled_signal_dates':sorted(str(pd.Timestamp(d).date()) for d in pd.to_datetime(filled.formation).unique()),'native_audit_embedded':'implementation_check' in identity,'additional_read_only_control_audit':True}
        c=accounts['candidate'];b=accounts['base:candidate'];p=accounts['parent'];primary=paired_metrics(daily(c),daily(b));parent=paired_metrics(daily(c),daily(p))
        cand=primary['candidate'];bm=primary['control'];scenarios={role:paired_metrics(daily(accounts[role]),daily(accounts['base:'+role])) for role in ('candidate_cost','candidate_delay')}
        infer=block_evidence(daily(c)-daily(b),block=20,draws=2000,seed=731);bonf=min(1.,infer['one_sided_p']*5)
        financial=Snapshot(read_json(OUT/'mandate.json')['benchmarks']['research_base']['config']['snapshot_root']+'/stocks').table('formation_features')
        feature=financial[['formation_date','ts_code','industry','beta120','circ_mv']].copy();feature.formation_date=pd.to_datetime(feature.formation_date)
        ce=exposure(c,feature);me=exposure(accounts['control'],feature);pe=exposure(p,feature);j=ce.join(me,lsuffix='_c',rsuffix='_m')
        assert not j.isna().any().any(),'exposure calendars differ'
        ex={'max_industry':float(ce.industry.max()),'max_single':float(ce.single.max()),'max_gross':float(ce.gross.max()),'mean_names_including_zero_days':float(ce.names.sum()/len(daily(c))),
            'max_beta_gap':float((j.beta_c-j.beta_m).abs().max()),'max_logcap_gap':float((j.logcap_c-j.logcap_m).abs().max()),'parent_max_industry':float(pe.industry.max())}
        cost={name:costs(t) for name,t in [('candidate',c),('base',b),('parent',p),('matched',accounts['control'])]}
        years=[{'year':int(y),**paired_metrics(daily(c)[daily(c).index.year==y],daily(b)[daily(b).index.year==y])} for y in sorted(daily(c).index.year.unique())]
        pnl=c['positions'].groupby('ts_code').pnl_contribution_cny.sum().sort_values();bp=b['positions'].groupby('ts_code').pnl_contribution_cny.sum();pp=p['positions'].groupby('ts_code').pnl_contribution_cny.sum()
        held=set(c['positions'].loc[c['positions'].position_after.gt(0),'ts_code'])
        active=(pnl-bp.reindex(pnl.index,fill_value=0)).loc[lambda x:x.index.isin(held)].sort_values()
        active_parent=(pnl-pp.reindex(pnl.index,fill_value=0)).loc[lambda x:x.index.isin(held)].sort_values()
        reconciliation={}
        for role,t in accounts.items():
            net=float(t['positions'].pnl_contribution_cny.sum());profit=float(t['daily_equity'].nav_cny.iloc[-1]-1000000)
            assert abs(net-profit)<1e-5,(role,net,profit)
            reconciliation[role]={'net_contribution_cny':net,'final_nav_profit_cny':profit,'residual_cny':net-profit}
        target=c['frozen_targets'];pt=p['frozen_targets']
        tw=target.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0);pw=pt.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
        changes=int(tw.sub(pw,fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
        failures=[]
        for bad,msg in [(primary['annual_return_gap']<.01,'相对真实Base年化不足+1个百分点'),(cand['sharpe']-bm['sharpe']<.1,'Sharpe改善不足0.1'),(primary['volatility_increment']>0,'波动高于Base'),(primary['drawdown_increment']>0,'回撤幅度大于Base'),(scenarios['candidate_cost']['annual_return_gap']<=0,'双交易费后未胜Base'),(scenarios['candidate_delay']['annual_return_gap']<=0,'T+2未胜Base'),(result['comparison']['annual_return_gap']<=0 or result['reverse_comparison']['annual_return_gap']<=0,'未同时胜匹配及反向控制'),(ex['max_industry']>.15,'实际行业权重超过15%'),(ex['max_beta_gap']>.1,'实际匹配beta差超过0.1'),(ex['max_logcap_gap']>.5,'实际条件对数市值差超过0.5'),(cost['candidate']['max_adv_fraction']>.010001,'ADV容量越限'),(bonf>.05,'五项Bonferroni显著性未通过')]:
            if bad:failures.append(msg)
        failures.append('旧窗已曝光，无独立未来确认；保留来源版本不能冒充首发；统计功效未计算，未重新认证EMN52全套资格')
        update='削弱' if parent['annual_return_gap']<=0 else '增加局部支持'
        decision=f'完成描述性比较与复盘；相对必要父/去机制控制的证据{update}本实现。保留EMN42-B1，不替代、不部署；旧精确机制关闭结论不自动撤销。'
        cc=cost['candidate'];bc=cost['base'];pc=cost['parent'];worst=min(years,key=lambda y:y['annual_return_gap'])
        interpretations={
          'EMN56-01':'扣除全部购建支出可减少投资现金负担虚高的现金估值，但也把增长性投资视为负担；即使胜父，也不能证明维持性现金流被准确测得。',
          'EMN56-02':'该差异同时包含盈利现金池筛选及筛选后横截面残差改变；不存在只改无形资产信号而暴露固定的因果识别。',
          'EMN56-03':'路径同向日比例改变端点动量排序，端点相同不表示实际选股相同；价格信息均为过去观察，不是独立财报增量。',
          'EMN56-04':'承接条件改变可投资池；收益前行业配对修正又改变所有角色的合法池及残差排序，原158只仅是失败实现中的最小池；隔夜/日内历史分解不模拟开盘后观察再当日成交，所有操作仍次日。',
          'EMN56-05':'客户预付与客户欠款的净额反映客户侧营运融资，未测应付账款或真实收款速度；预收增长也可能来自无法交付而非需求健康。'}
        reasoning=interpretations[item]+(' 候选未胜必要控制，当前不足以支持预设经济增量。' if parent['annual_return_gap']<=0 else ' 候选胜必要控制形成局部历史线索，但仍需核对真实Base、风险和独立确认。')
        if cc['total_cost_cny']<bc['total_cost_cny'] and primary['annual_return_gap']<0:reasoning+=' 虽比Base省费仍落后，费用不是落后的充分解释。'
        unexcluded='Base全板块与本候选主板的资产池差、现金/持仓持续性、行业漂移及共同市场暴露未排除。'
        minimum='若另获新窗口授权，先按同公式预注册、相同父控制检验风险收益；当前原账已足以判定本轮不晋级，追加事后参数无助于改变决定。'
        d={'item_id':item,'name':row['name'],'classification':row['classification'],'selection_slot':row['slot'],'formula':row['formula'],'parent_formula':row['parent_formula'],'parent':row['parent'],'delta':row['delta'],
           'cohort':{**WINDOW,'sessions':len(daily(c)),'initial_cash':1000000,'formations':len(tw),'historically_exposed':True},'primary':primary,'parent_comparison':parent,'scenarios':scenarios,'matched_control':result['comparison'],'reverse':result['reverse_comparison'],
           'base_inference':infer,'bonferroni_p':bonf,'statistics_note':'Significance, not power. Final Holm separate; no independent confirmation.','costs':cost,'exposure':ex,'year_windows':years,
           'top_net_pnl_cny':pnl.tail(3).to_dict(),'worst_net_pnl_cny':pnl.head(3).to_dict(),'top_active_net_cny_vs_base_held_only':active.tail(3).to_dict(),'worst_active_net_cny_vs_base_held_only':active.head(3).to_dict(),'top_active_net_cny_vs_parent_held_only':active_parent.tail(3).to_dict(),
           'implementation_all_native_roles':implementation,'implementation_base_exception':'Base audited under its original native identity; no implementation declaration invented','net_attribution_reconciliation':reconciliation,'target_interventions_vs_parent':changes,'target_interventions_vs_matched':result['interventions'],
           'qualification':{'passed':False,'failures':failures,'deployment_allowed':False},'decision':decision,'reasoning':reasoning,'history_judgment_change':update,'unexcluded_explanations':unexcluded,'minimum_next_check':minimum,
           'account_refs':{role:{'account_id':ref['account_id'],'manifest_ref':session.reference(cache.root/'accounts'/ref['account_id']/'manifest.json')} for role,ref in refs.items()},
           'mechanism_audit':{'frozen_design_matches':result['design']['formula']==row['formula'],'provider_ref':session.reference(Path(__file__).with_name('study_v3.py')),'target_feature_examples':target[['formation_date','ts_code','feature','available_at']].head(5).to_dict('records'),'never_actual_shorting':True,'attribution_already_net_of_fees_and_realized_dividend_tax':True}}
        freeze(folder/'economic-details.json',d)
        pct=lambda x:f'{x:.4%}';gap=lambda x:f'{100*x:+.4f}个百分点'
        source='同财政年来源取保留版本，最大公告日后下一交易日可用，0—550日有效；全部派生字段排序前掩码。' if row['source_kind']=='annual' else '信号来自形成日及此前原始价比的固定完整窗口；open/pre_close与close/open分解，不补缺失。动量100会话止于t-20，隔夜项20会话止于t；pre_close按源除权昨收定义，信号链不冒充含税账户总收益。'
        table='\n'.join(f"| {role} | {paired_metrics(daily(t),daily(t))['candidate']['annual_return']:.4%} | {paired_metrics(daily(t),daily(t))['candidate']['annual_volatility']:.4%} | {paired_metrics(daily(t),daily(t))['candidate']['max_drawdown']:.4%} |" for role,t in accounts.items())
        text=f'''# {item} · {row['name']}

{decision}

{row['hypothesis']} 本轮名额为{row['slot']}，历史分类{row['classification']}，不宣称独立首创。公式 `{row['formula']}`；必要父/去机制控制 `{row['parent_formula']}`。{row['delta']}

所有账户2024-03-26—2026-04-21，501交易会话、25形成日，各100万元独立空仓起账。真实研究Base为EMN42-B1原1250行/500股全板块目标，候选及控制主板50名额、2%单股目标、每行业最多7股，实际为只做多残差选股，未真实融券做空。{source} 没有指定单只必须持有的股票，因假设针对横截面；已冻结空required_instruments与实际目标/持仓检查。全部8个候选/必要控制角色均以相同公共prepare_check和inspect_participation函数对实际冻结目标、收据、延迟与账户核验；原生审计是否内嵌声明逐角色记录，Base保持原例外。

候选、匹配控制和真实Base均完成普通原始开盘T+1、双交易费及T+2三个情景；直接父/去机制控制与反向控制只执行普通情景。每笔10bps佣金最低5元、印花/过户另计，FIFO分红补税独列。双交易费不翻倍股息税。停牌、涨跌停、整手、50名额、现金和ADV20的1%上限保留。

| 原生角色 | 年化收益 | 年化波动 | 最大回撤 |
|---|---:|---:|---:|
{table}

相对真实Base：年化收益{gap(primary['annual_return_gap'])}，波动{gap(primary['volatility_increment'])}，回撤幅度{gap(primary['drawdown_increment'])}，Sharpe差{cand['sharpe']-bm['sharpe']:+.4f}。对必要父/去机制控制年化{gap(parent['annual_return_gap'])}；对匹配{gap(result['comparison']['annual_return_gap'])}、反向{gap(result['reverse_comparison']['annual_return_gap'])}。双费对Base{gap(scenarios['candidate_cost']['annual_return_gap'])}，T+2对Base{gap(scenarios['candidate_delay']['annual_return_gap'])}。

{reasoning} {unexcluded}

持仓净损益前三{d['top_net_pnl_cny']}元，拖累前三{d['worst_net_pnl_cny']}元；这些字段已含权益、交易费与已实现分红税，不能再扣费。仅在候选实际持有资产中对Base净贡献差最好三项{d['top_active_net_cny_vs_base_held_only']}元、最差三项{d['worst_active_net_cny_vs_base_held_only']}元；若差均为负仅代表负差最小，不能叫改善。全部11角色净贡献与期末净利润对账最大残差{max(abs(v['residual_cny']) for v in reconciliation.values()):.3g}元。

最差相对年度切片{worst['year']}，年化差{gap(worst['annual_return_gap'])}；年度切片不独立起账。候选平均现金{pct(cc['cash_weight_mean'])}、Base {pct(bc['cash_weight_mean'])}、父/去机制控制{pct(pc['cash_weight_mean'])}。全501日平均持仓数{ex['mean_names_including_zero_days']:.2f}，最大单股{pct(ex['max_single'])}，最大行业{pct(ex['max_industry'])}；目标行业14%不能证明实际15%风险限制通过。最大匹配beta差{ex['max_beta_gap']:.4f}，对数市值差{ex['max_logcap_gap']:.4f}。

候选成交{cc['filled_orders']}笔，交易费{cc['trade_fee_cny']:,.2f}元（佣金{cc['commission_cny']:,.2f}、印花{cc['stamp_cny']:,.2f}、过户{cc['transfer_cny']:,.2f}），分红税另{cc['dividend_tax_cny']:,.2f}元。相对Base总成本差{cc['total_cost_cny']-bc['total_cost_cny']:+,.2f}元、相对必要父控制总成本差{cc['total_cost_cny']-pc['total_cost_cny']:+,.2f}元；最大单笔成交/ADV {pct(cc['max_adv_fraction'])}。成本、换手或收益差不独立证明因果。

候选与父控制在{changes}/25形成日改变目标；与匹配控制{result['interventions']}次目标差异。来源公司/年报发布或价格路径观察、目标干预、成交干预、独立功效均不同。按冻结20日区块/2000次bootstrap，单侧p={infer['one_sided_p']:.5f}，五项Bonferroni p={bonf:.5f}；最终另报Holm。统计功效未算，不以p值替代，不称EMN52全面重认证。

未通过或未取得资格：{'；'.join(failures)}。

历史判断{update}，失败边界为本次冻结实现。{row['falsifier']} {minimum} 全期与新规则执行期由中央v2摘要分别绑定；无共同Base预热，不重置账户或声称新样本外。
'''
        path=folder/'review.md';assert not path.exists();path.write_text(text,encoding='utf8')
        analysis={'hypothesis':row['hypothesis']+' '+row['delta'],'pnl_drivers':f"相对Base年化{gap(primary['annual_return_gap'])}，相对必要控制{gap(parent['annual_return_gap'])}；持仓净贡献已含费用/权益/股息税并逐角色对账。"+reasoning,
            'risk_and_regimes':f"波动差{gap(primary['volatility_increment'])}，回撤幅度差{gap(primary['drawdown_increment'])}；最差相对年度{worst['year']}，实际最大行业{pct(ex['max_industry'])}，单股{pct(ex['max_single'])}。",
            'cost_and_exposure':f"交易费{cc['trade_fee_cny']:.2f}元、股息税{cc['dividend_tax_cny']:.2f}元，现金{pct(cc['cash_weight_mean'])}/Base{pct(bc['cash_weight_mean'])}；"+unexcluded,
            'controls_and_qualification':'候选/匹配/真Base普通、双费、延迟完成；直接父和反向仅普通情景；'+'；'.join(failures),'decision':decision+' '+minimum}
        ref=session.economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=session.reference(path),analysis=analysis,evidence_refs=[session.reference(folder/'economic-details.json'),session.reference(result_path)],output=folder/'economic-review.json')
        session.record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review',comparison_id=result['delivery_comparison_id'],classification=row['classification'],status='completed',result_ref=session.reference(result_path),economic_review_ref=ref)
        progress=session.task_progress(l);freeze(REPORT/'receipts'/f'progress-after-{item}.json',progress)
        timer.event('efficiency_review',reason='Economic interpretation and native net attribution validated before next candidate',item_id=item,N=progress['N'],M=progress['M'],R=progress['R'])
        print({'item':item,'review':ref,'N':progress['N'],'M':progress['M'],'R':progress['R'],'primary':primary,'parent':parent,'costs':cost,'failures':failures})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('index',type=int);main(parser.parse_args().index)
