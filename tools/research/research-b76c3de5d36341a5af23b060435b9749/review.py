"""Evidence-bound economic review and durable task delivery of each completed trial."""
from pathlib import Path
from types import ModuleType
import argparse
import json
import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref
from quant_research.continuity.session import reference,session_scope,economic_review,record_delivery,task_progress
from quant_research.core.evaluation import metrics,paired_metrics

RUN='research-b76c3de5d36341a5af23b060435b9749'
NAMES={'tail_budget':'尾部损失预算趋势','ulcer_budget':'水下风险预算趋势','liquidity_budget':'成交承载倾斜趋势','breadth_budget':'宏观趋势广度预算','turnover_band':'目标变动缓冲趋势'}
CAUSES={
 'tail_budget':'用最近63日最差7个日收益的负均值之倒数分配正趋势资产，尺度为零时不配置；保留原63日完整协方差4.5%事前风险上限。它不是资格评价中的ES95，也不同于Round5对全部负收益取均方根。',
 'ulcer_budget':'用最近63个价格在该窗口内相对累计最高价回撤的均方根之倒数分配正趋势资产；尺度为零不配置。它反映窗口内下跌深度及持续性，不使用未来回升或未来MAE，最终仍受原协方差风险上限。',
 'liquidity_budget':'原逆波动得分乘最近63日实际ETF人民币成交金额中位数的平方根，再归一化；这是成交水平的相对配置，不是活跃度变化确认或开盘容量认证。',
 'breadth_budget':'先取得已经通过原风险上限的父策略目标，再按符合正趋势且历史完整的资产数除以7缩减总仓位；这是整体留现金的参与度规则，不改变已入选资产的相对比例。',
 'turnover_band':'原20日形成时点先清零旧目标中不再合格的资产，并按当前协方差风险上限缩减；新目标与安全旧目标的全资产L1总差小于5个百分点就保留安全旧目标，否则更新。只有目标完全不变才跳过该次订单，退出及风险缩减仍可触发交易。5个百分点不是单资产阈值，也不保证实际费用一定下降。'}


def fmt(v,percent=True):
 return 'N/A' if v is None else (f'{v*100:.3f}%' if percent else f'{v:.3f}')

def fmtpp(value):
 return 'N/A' if value is None else f'{value*100:.3f}pp'


def main(workspace,model,deliver=False):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN/'candidates'/model;report=root/'reports'/RUN/'candidates'/model
 report.mkdir(parents=True,exist_ok=True)
 ledger=MySQLResearchLedger('trend_following',workspace=root);state=ledger.status()['state'];trial_id='TREND-R8-'+model.upper().replace('_','-');trial=state['trials'][trial_id]
 require(trial['status']=='completed' and trial.get('evaluation_ref'),'need actual completed fixed evaluation')
 with session_scope(ledger):
  path=verify_ref(trial['evaluation_ref'],root);result=read_json(path);books=read_json(path.parent/'accounts.json')['accounts'];store=RunStore(path.parent)
  tables={role:store.load_account(row['account_id'],row['identity'],required=True)[0] for role,row in books.items()}
  daily={role:t['daily_equity'].set_index('trade_date').daily_return for role,t in tables.items()}
  module=ModuleType('_trend_existing_attribution');review_code=root/'tools/trend_review.py';module.__file__=str(review_code);exec(compile(review_code.read_bytes(),str(review_code),'exec'),module.__dict__)
  attrs={};pnl={}
  for role in ('candidate:normal','deployed:normal','control:parent7:normal','control:no_trend:normal'):
   attrs[role],pnl[role]=module.attribute(tables[role])
  if 'control:daily_parent:normal' in tables:
   attrs['control:daily_parent:normal'],pnl['control:daily_parent:normal']=module.attribute(tables['control:daily_parent:normal'])
  rows=[]
  for role,t in tables.items():
   variant=role.rsplit(':',1)[1];pair=paired_metrics(daily[role],daily['deployed:'+variant]);nav=t['daily_account'].set_index('trade_date').reported_nav
   gross=t['positions'].groupby('trade_date').market_value.sum().reindex(nav.index,fill_value=0).div(nav)
   rows.append({'role':role,**metrics(daily[role]),'base_annual_return_gap':pair['annual_return_gap'],
    'base_volatility_increment':pair['volatility_increment'],'base_drawdown_increment':pair['drawdown_increment'],
    'fees_cny':float(t['fills'].cost.sum()),'slippage_cny':float(t['fills'].slippage_cost.sum()),'orders':len(t['fills']),
    'filled_orders':int(t['fills'].status.eq('filled').sum()),'average_gross':float(gross.mean()),
    'average_cash_fraction':float(1-gross.mean()),'initial_cash':float(t['execution_contract'].iloc[0].initial_cash)})
  years=[];dates=pd.to_datetime(daily['candidate:normal'].index)
  for year in sorted(set(dates.year)):
   mask=dates.year==year
   years.append({'year':int(year),'sessions':int(mask.sum()),'base':paired_metrics(daily['candidate:normal'][mask],daily['deployed:normal'][mask]),
    'parent':paired_metrics(daily['candidate:normal'][mask],daily['control:parent7:normal'][mask]),
    'pnl_by_asset_cny':pnl['candidate:normal'][mask].sum().to_dict()})
  windows=[]
  for i in range(0,len(dates)-125,20):
   section=slice(i,i+126);windows.append({'start':str(dates[i].date()),'end':str(dates[i+125].date()),
    **paired_metrics(daily['candidate:normal'].iloc[section],daily['deployed:normal'].iloc[section])})
  worst=sorted(windows,key=lambda x:x['annual_return_gap'])[:5]
  a=attrs['candidate:normal'];parent=attrs['control:parent7:normal']
  real_symbols=[s for s in trial['candidate']['config']['symbols'] if a['average_nav_weight'].get(s,0)>0 or parent['average_nav_weight'].get(s,0)>0]
  deltas={s:a['pnl_cny'].get(s,0.)-parent['pnl_cny'].get(s,0.) for s in real_symbols}
  target_left=tables['candidate:normal']['targets'].copy();target_right=tables['control:parent7:normal']['targets'].copy()
  target_pair=target_left.merge(target_right,on=['formation_date','ts_code'],suffixes=('_candidate','_parent'))
  target_pair['weight_delta']=target_pair.target_weight_candidate-target_pair.target_weight_parent
  changed=target_pair[target_pair.weight_delta.abs()>1e-12]
  target_trace={'changed_coordinates_vs_parent':len(changed),'changed_formation_days_vs_parent':int(changed.formation_date.nunique()),
   'largest_absolute_target_changes':changed.iloc[changed.weight_delta.abs().argsort()[-5:]].to_dict(orient='records')}
  failed=[k for k,v in result['checks'].items() if not v]
  review={'trial_id':trial_id,'parent_mechanism':trial['direction_id'],'name':NAMES[model],'classification':'variant',
   'plan_hash':trial['plan_hash'],'evaluation_ref':trial['evaluation_ref'],'artifact_manifest_ref':trial['artifact_manifest_ref'],
   'cohort':{'start':str(dates[0].date()),'end':str(dates[-1].date()),'sessions':len(dates),'initial_cash':100000.,'initial_positions':{}},
   'fixed_status':result['status'],'metrics':rows,'comparisons':result['comparisons'],'failed_checks':failed,'qualification':result['qualification'],
   'attribution':attrs,'mechanism_target_check':target_trace,'pnl_delta_vs_parent_cny':deltas,'years':years,'worst_relative_126_sessions':worst,
   'attribution_code_ref':reference(review_code),'boundary':'Historical current-vintage whole-start accounts; year/rolling slices descriptive only, no new OOS/cohort or deployment permission.'}
  write_json(out/'economic-analysis.json',review);pd.DataFrame(rows).to_csv(report/'metrics.csv',index=False,encoding='utf-8')
  c=next(row for row in rows if row['role']=='candidate:normal');b=next(row for row in rows if row['role']=='deployed:normal')
  leaders=sorted(((s,a['pnl_cny'].get(s,0.)) for s in real_symbols),key=lambda kv:kv[1],reverse=True);best_delta=max(deltas,key=deltas.get);bad_delta=min(deltas,key=deltas.get)
  best_label='负差最小的实际资产' if deltas[best_delta]<0 else ('正差最大的实际资产' if deltas[best_delta]>0 else '差值最高的实际资产')
  lower=[str(y['year']) for y in years if y['base']['annual_return_gap']<0]
  controls=result['comparisons'];power=result['qualification']['power'];effective=result['qualification']['effective_intervention_blocks']
  explanations={
   'hypothesis':CAUSES[model]+f" 实际目标核对：相对直接父策略有{target_trace['changed_coordinates_vs_parent']}个资产/目标日坐标发生变化，覆盖{target_trace['changed_formation_days_vs_parent']}日；这里包含持有期间逐日记录的目标，不是实际调仓次数，也不是资格的有效干预区块数。"+' 本轮为已知跨资产趋势的实质变体，数据先准入；未把旧机制或子情景算成独立新机制。',
   'pnl_drivers':f"候选净损益{a['total_pnl_cny']:.2f}元。主要贡献为"+'、'.join(f'{s} {v:.2f}元' for s,v in leaders[:3])+f"；相对父策略{best_label}是{best_delta} {deltas[best_delta]:+.2f}元，最弱是{bad_delta} {deltas[bad_delta]:+.2f}元。分配变化和实际成交共同产生差异，不能把全部差额归因于信号预测。",
   'risk_and_regimes':f"普通年化波动{fmt(c['annual_volatility'])}、最大回撤幅度{fmt(abs(c['max_drawdown']))}；部署Base分别{fmt(b['annual_volatility'])}和{fmt(abs(b['max_drawdown']))}。年度切片相对Base落后的年份为{','.join(lower) or '无'}。最差相对126会话片段{worst[0]['start']}至{worst[0]['end']}年化差{fmt(worst[0]['annual_return_gap'])}；这不是另行起账或新样本外。",
   'cost_and_exposure':f"普通候选平均投资比例{fmt(c['average_gross'])}、平均未投资比例{fmt(c['average_cash_fraction'])}，{c['filled_orders']}笔成交，显式佣金{c['fees_cny']:.2f}元；父策略佣金{sum(parent['fees_cny'].values()):.2f}元。实际滑点金额{c['slippage_cny']:.2f}元已包含成交价格，未计入佣金栏；冻结ETF引擎没有另计股票印花税或股息补税，不能与FIRE税款合并解释。现金稀释与敞口变化需要和真实控制一起解释，不能只看低波动。",
   'controls_and_qualification':f"普通对Base年化差{fmt(controls['deployed']['normal']['annual_return_gap'])}，对父策略{fmt(controls['control:parent7']['normal']['annual_return_gap'])}，对去趋势{fmt(controls['control:no_trend']['normal']['annual_return_gap'])}。相对部署Base的实际有效干预区块{effective}（不等于该增量机制相对父策略的干预数）；预冻结1个百分点效应功效{fmt(power['power'])}，所需MDE{fmt(power['mde_annual'])}。固定评价{result['status']}，所有失败项保留："+', '.join(failed)+"。",
   'decision':'保留真实部署Base。已完成的历史描述性比较计入交付，但没有正式替代或未来确认资格；不按本次收益调参、删掉控制或重命名失败。完成该候选复盘后继续本轮其余候选，最终由公共计数及归档检查决定本轮交付。'}
  if 'control:daily_parent' in controls:
   d=next(row for row in rows if row['role']=='control:daily_parent:normal')
   explanations['cost_and_exposure']+=f" 同频每日父策略平均投资比例{fmt(d['average_gross'])}，{d['filled_orders']}笔成交、显式佣金{d['fees_cny']:.2f}元；因此交错平滑与仅提高交易频率分开比较。"
   explanations['controls_and_qualification']+=' 对每日父策略各路径年化差：'+'、'.join(f"{path} {fmt(pair['annual_return_gap'])}" for path,pair in controls['control:daily_parent'].items())+'。'
  text=f"# {NAMES[model]}：完整历史比较与经济复盘\n\n正式trial `{trial_id}`；分类variant，固定评价 `{result['status']}`。\n\n## Cohort与比较条件\n\n{dates[0].date()}至{dates[-1].date()}，{len(dates)}个实际会话；每个角色100000元、空仓独立起账。普通T+1、双倍滑点、T+2（双倍仅指滑点，不是全部费用）；100股整手、500元最低调仓单、3bps佣金且最低5元、普通5bps滑点。Base为真实每日部署规则，原父策略和去趋势仅为必要控制。历史保留版本已暴露，无新样本外资格。\n\n| 角色/路径 | 净年化收益 | 年化波动 | 最大回撤幅度 | Sharpe | 相对同路径Base年化差pp | 波动差pp | 回撤幅度差pp |\n|---|---:|---:|---:|---:|---:|---:|---:|\n"
  for row in rows:text+='| '+row['role']+' | '+' | '.join([fmt(row['annual_return']),fmt(row['annual_volatility']),fmt(abs(row['max_drawdown'])),fmt(row['sharpe'],False),fmtpp(row['base_annual_return_gap']),fmtpp(row['base_volatility_increment']),fmtpp(row['base_drawdown_increment'])])+' |\n'
  for label,key in [('机制与历史','hypothesis'),('收益从哪里来','pnl_drivers'),('风险和坏阶段','risk_and_regimes'),('交易成本与资本占用','cost_and_exposure'),('控制与资格','controls_and_qualification'),('结论与下一步','decision')]:text+='\n## '+label+'\n\n'+explanations[key]+'\n'
  text+='\n## 逐年描述\n\n| 年份 | 会话 | 候选年化 | 对Base年化差 | 对父策略年化差 |\n|---|---:|---:|---:|---:|\n'
  for y in years:text+=f"| {y['year']} | {y['sessions']} | {fmt(y['base']['candidate']['annual_return'])} | {fmt(y['base']['annual_return_gap'])} | {fmt(y['parent']['annual_return_gap'])} |\n"
  text+=f"\n实际账户/评价、归因与原资格见 evidence.json 的哈希引用；逐日损益与NAV变化最大误差{a['max_daily_nav_attribution_error']:.3g}元。收益差是百分点，Sharpe无量纲，最大回撤不年化。\n"
  report_path=report/'review.md'
  if report_path.exists():require(report_path.read_text(encoding='utf-8')==text,'preserve frozen human report; use linked correction')
  else:report_path.write_text(text,encoding='utf-8')
  evidence={'trial_id':trial_id,'evaluation_ref':trial['evaluation_ref'],'analysis_ref':reference(out/'economic-analysis.json'),'metrics_ref':reference(report/'metrics.csv'),'artifact_manifest_ref':trial['artifact_manifest_ref'],'plan_ref':reference(out/'plan.json')}
  write_json(report/'evidence.json',evidence)
  if deliver:
   binding=economic_review(ledger,trial_id=trial_id,report_ref=reference(report_path),analysis=explanations,
    evidence_refs=[evidence['analysis_ref'],evidence['metrics_ref'],reference(review_code)],output=out/'economic-review.json')
   reflection={'trial_id':trial_id,'observed':explanations['controls_and_qualification'],'explanation':explanations['pnl_drivers'],
    'next_action':'Continue the remaining fixed, economically distinct candidates in this round; retain deployed Base.',
    'memory_application':explanations['hypothesis'],'failure_boundary':review['boundary'],
    'asset_attribution':{'ref':evidence['analysis_ref'],'section':'attribution'},'regime_attribution':{'ref':evidence['analysis_ref'],'section':'years'},
    'bad_windows':{'ref':evidence['analysis_ref'],'section':'worst_relative_126_sessions'},'concentration':{'ref':evidence['analysis_ref'],'section':'qualification'},
    'information_clock':'T close to next raw open, preserved current-revision sources; no first-vintage certification.',
    'control_findings':{'ref':evidence['analysis_ref'],'section':'comparisons'}}
   ledger.reflect(reflection)
   record_delivery(ledger,item_id=trial_id,classification='variant',status='completed',trial_id=trial_id,
    result_ref=evidence['analysis_ref'],economic_review_ref=binding)
   ledger.converge({'direction_id':trial['direction_id'],'verdict':'inconclusive' if result['status']=='blocked_qualification' else 'negative',
    'reason':explanations['controls_and_qualification'],'failure_boundary':review['boundary'],
    'reopen_condition':'Material independent new evidence or a newly preregistered economic difference; no neighboring parameter search or time-passage promotion.',
    'next_action':'Continue the remaining fixed allocation questions; completion needs5 comparisons and100% review.'})
   progress=task_progress(ledger);write_json(out/'progress-after.json',progress)
   write_json(out/'review-order.json',{'trial_id':trial_id,'review_completed_before_next_candidate':True,'completed_candidate_trials_at_review':[t['trial_id'] for t in ledger.status()['state']['trials'].values() if t['trial_id'].startswith('TREND-R8-') and t['status']=='completed'],'N':progress['N'],'M':progress['M'],'R':progress['R'],'first_candidate_gate_applied':model=='tail_budget'})
  print(json.dumps({'trial_id':trial_id,'metrics':[{k:r[k] for k in ('role','annual_return','annual_volatility','max_drawdown','sharpe','fees_cny','average_gross')} for r in rows],
   'power':power,'effective':effective,'failed':failed,'pnl':a,'pnl_delta_vs_parent':deltas,'delivered':deliver},ensure_ascii=False))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(NAMES),required=True);p.add_argument('--deliver',action='store_true');a=p.parse_args();main(a.workspace,a.model,a.deliver)
