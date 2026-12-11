"""Render human economic review from native AER books and register public economic-review."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-8108679ba1d1423588d60e3fd07cc80d';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
def pct(x):return f'{x*100:.3f}%'
def pp(x):return f'{x*100:+.3f}'
def main(index):
 d=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'frozen-designs06.json'))['definitions'][int(index)-1]
 folder=ART/'candidates'/d['item_id'];out=folder/'evaluation';report=REPORT/'candidates'/d['item_id']
 review=read_json(out/'development-review.json');result=read_json(out/'result.json')
 analysis=read_json(report/'analysis-full.json');summary=review['account_summary']
 labels={'hypothesis':'假设与历史判断','pnl_drivers':'盈亏来源','risk_and_regimes':'风险与阶段',
   'cost_and_exposure':'费用与两段暴露','controls_and_qualification':'控制、参与和资格','decision':'研究决策'}
 assert all(isinstance(analysis.get(k),str) and analysis[k].strip() for k in labels)
 lines=['# '+d['name']+'：经济复盘','',analysis['decision'],'',
  '正式同cohort：2021-07-01—2023-12-29，609个交易日，5万元空仓起账，历史窗口已暴露。真实每日部署Base与候选、事前必要控制均按原生账户同起点、100股整手、最低5元佣金执行。普通5bps/T+1，成本20bps/T+1，延迟5bps/T+2；收益与波动是年化百分数，回撤是负百分数，Sharpe无单位。','',
  '|情景/角色|年化收益|累计收益|年化波动|最大回撤|Sharpe|原生总费用CNY|平均现金|成交笔数|',
  '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 for variant in ('normal','cost','delay'):
  for role in read_json(folder/'providers-final.json'):
   row=review['roles'][role+':'+variant];m=row['metrics']
   lines.append(f"|{variant}/{role}|{pct(m['annual_return'])}|{pct(m['total_return'])}|{pct(m['annual_volatility'])}|{pct(m['max_drawdown'])}|{m['sharpe']:.3f}|{row['fees_cny']:.2f}|{pct(row['mean_cash_weight'])}|{row['filled_orders']}|")
 lines+=['','|候选相对参照|年化收益差pp|波动差pp|最大回撤幅度差pp|',
   '|---|---:|---:|---:|']
 for key,pair in review['comparisons'].items():
  lines.append(f"|{key}|{pp(pair['annual_return_gap'])}|{pp(pair['volatility_increment'])}|{pp(pair['drawdown_increment'])}|")
 lines+=['','两段原生摘要（普通情景；新规则段只是同一账户的执行后描述切片，未重新起账，也非样本外）：','',
   '|角色/切片|起止与会话分母|现金均重|载体平均权重|费用CNY|绝对净贡献最大占比|',
   '|---|---|---:|---|---:|---:|']
 for role in read_json(folder/'providers-final.json'):
  a=summary['roles'][role+':normal']
  for period in ('full_cohort','new_rule'):
   s=a['periods'][period]
   weights='；'.join(f'{code} {pct(v)}' for code,v in sorted(s['mean_asset_weights'].items(),key=lambda item:-item[1])[:5])
   lines.append(f"|{role}/{period}|{s['start']}—{s['end']}，{s['sessions']}日|{pct(s['mean_cash_weight'])}|{weights}|{s['native_flow_totals'].get('commission_cny',0):.2f}|{pct(s['largest_absolute_contribution_share']) if s['largest_absolute_contribution_share'] is not None else '缺失'}|")
 lines+=['','贡献占比的分母为各资产原生净损益绝对值之和，绝不是组合净利润；候选与控制贡献差占比的分母是各资产净贡献差绝对值之和。公共asset class缺失时维持unknown；下文仅按冻结计划已声明的载体经济角色解释。原生commission_cny已包含最低费和不利滑点，未重复扣除。','',
  '|原四比较|目标事件|有效成交事件|活动收益日|1pp设计功效|80%功效所需年化MDE|活动/差异/功效门|',
  '|---|---:|---:|---:|---:|---:|---|']
 for key,gate in result['gates'].items():
  e=gate['evidence'];power=e['power_planning']
  lines.append(f"|{key}|{e['interventions']}|{e['effective_interventions']}|{e['active_days']}|{pct(power['power_for_1pp']) if power['power_for_1pp'] is not None else '不可估'}|{pct(power['mde_at_80pct_power']) if power['mde_at_80pct_power'] is not None else '不可估'}|{gate['passed']}|")
 lines+=['','目标事件按中央event_blocks_v2；实际成交以signal_date对应，功效仍用原函数。目标数、有效成交数、活动日及独立统计功效不可互换。上表passed仅活动/实际差异/功效；return_gap为最大单日绝对差门，不是年化+1pp收益门，经济收益/Sharpe/风险门另见资格分析。']
 for key,label in labels.items():lines+=['',label+'：'+analysis[key]]
 lines+=['','历史PIT/首发版本、精确开盘容量及未来确认缺口保留；合法描述性账户不自动获得正式替代资格。原研究卡、中央结果与账户bundle按SHA追溯。']
 (report/'review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_review'):
  refs=[session.reference(out/name) for name in ('development-review.json','result.json','comparisons.json','required-sleeve-participation.json')]
  plan_name = d.get('human_plan','plan.md')
  refs += [session.reference(folder/'target-probe.json'),session.reference(report/plan_name)]
  if (report/'mechanism-audit.json').exists():refs.append(session.reference(report/'mechanism-audit.json'))
  if (report/'sector-fill-summary.json').exists():refs.append(session.reference(report/'sector-fill-summary.json'))
  refs.append(session.reference(Path(__file__)));refs.append(session.reference(report/'analysis-full.json'));refs.append(session.reference(ROOT/'tools/research'/RUN/'full_analysis06.py'));refs.append(session.reference(folder/'target-probe.json'));refs.append(session.reference(ROOT/'tools/research'/RUN/'analyze06.py'))
  if (REPORT/'receipts/strong-reference-summary.json').exists() and d['item_id'] in ('AER254-01','AER254-02','AER254-05'):
   refs.append(session.reference(REPORT/'receipts/strong-reference-summary.json'))
  review_ref=session.economic_review(l,trial_id=d['trial_id'],report_ref=session.reference(report/'review.md'),
    analysis=analysis,evidence_refs=refs,output=report/'economic-review.json')
  session.record_delivery(l,item_id=d['item_id']+'-review',trial_id=d['trial_id'],classification=d['classification'],
    status='completed' if result['descriptive_comparison_complete'] else 'blocked',result_ref=refs[1],economic_review_ref=review_ref)
  original=l.status()['state']['trials'][d['trial_id']]['reflection']
  history=d['history']
  reflection={**original,'trial_id':d['trial_id'],'observed':analysis['controls_and_qualification'],
    'explanation':analysis['decision'],'memory_application':history+' Current evidence: '+analysis['decision'],
    'next_action':'Preserve frozen result; only a new prespecified independent source-qualified observation meeting original gates can reopen this exact definition.',
    'failure_boundary':analysis['decision'],'learning_refs':[review_ref,session.reference(report/'review.md')]}
  l.reflect(reflection)
  write_json(report/'result-reference.json',read_json(folder/'evaluation-receipt.json'))
  progress=session.task_progress(l);write_json(ART/'progress.json',progress)
  print(json.dumps({k:progress[k] for k in ['N','M','R','ready','economic_review_rate']},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])


