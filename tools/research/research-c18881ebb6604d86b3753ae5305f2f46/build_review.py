from pathlib import Path
root=Path(__file__).resolve().parents[3];run='research-c18881ebb6604d86b3753ae5305f2f46';old='research-a0c9e431f9484f8e84cace641dbb916e';code=root/'tools/research'/run
s=(root/'tools/research'/old/'review_v2.py').read_text(encoding='utf8').replace(old,run).replace('from workflow import','from workflow_v2 import').replace("'TREND60-'","'TREND61-'")
a=s.index('CAUSES={');b=s.index('\ndef fmt(',a)
s=s[:a]+"CAUSES={k:v[1] for k,v in MODELS.items()}\n\n"+s[b:]
s=s.replace("model in ('relief_downside','strength_diversity')","model in ('coloss_budget','path_jackknife')").replace("model=='breadth_gate'","model=='liquidity_recovery'").replace("model!='breadth_gate'","True").replace('第59轮','第60轮').replace('无广度开关全池控制','去金额绝对收益缓和控制').replace('无广度开关全池','去金额绝对收益缓和')
s=s.replace("if model=='liquidity_recovery':\n   explanations['controls_and_qualification']+=' 同目标gross去选择与候选数学等价，差异为零；真正去开关控制是无广度开关全池，不能把零差说成机制失败。'",'')
# Remove any old breadth-degeneracy clause; never carry old economics into this run.
lines=s.splitlines();lines=[line for line in lines if '同目标gross去选择与候选数学等价' not in line]
s='\n'.join(lines)+'\n'
s=s.replace("  if model=='liquidity_recovery':\n  if 'control:parent_corr'", "  if 'control:parent_corr'")
s=s.replace("model=='relief_downside'","model=='coloss_budget'")
s=s.replace("reference(out/'plan.json')","reference(out/('plan-repair1.json' if model=='coloss_budget' else 'plan.json'))")
s=s.replace('广度开关用无开关全池解释，其同目标gross去选择按定义退化为候选；其余用去方向控制解释。','第三项另用去成交额的绝对收益缓和控制，其余独立项用无选择同gross与反向控制解释。')
anchor="  c=next(row for row in rows if row['role']=='candidate:normal');b=next(row for row in rows if row['role']=='deployed:normal')"
s=s.replace(anchor,"  if not deliver:\n   print(json.dumps({'trial_id':trial_id,'metrics':rows,'comparisons':result['comparisons'],'pnl':a,'pnl_delta_vs_parent':deltas,'failed':failed,'power':result['qualification']['power']},ensure_ascii=False));return\n"+anchor)
s=s.replace("   'decision':read_json(root/'reports'/RUN/'economic-conclusions.json')[model]}","   'decision':(report/'decision.txt').read_text(encoding='utf-8').strip()}")
# A compact actual participation appendix independent of saved audit field names.
needle="  report_path=report/'review.md'"
insert="""  from quant_research.continuity.account_summary import summarize_account
  from quant_research.continuity.implementation import inspect_participation
  precheck=read_json(out/'target-precheck.json')['checks']; participation={}; summaries={}
  text+='\\n## 原账全期和新规则切片\\n\\n下表新规则期沿相同起账资金，以新信号延迟后的执行日起切片；不重置本金或持仓。无Base预热，新规则发生于首个形成日。Base/旧参考无新声明时，不替其补造经济起点。\\n\\n| 角色 | 期间 | 会话 | 平均实仓 | 严格现金 |\\n|---|---|---:|---:|---:|\\n'
  for role,t in tables.items():
   name=role.split(':')[1] if role.startswith('control:') else role.split(':')[0]
   check=precheck.get(name,{}).get('implementation')
   if check:
    part=inspect_participation(t,check,books[role]['identity']['delay_sessions'])
    require(part['status']=='passed','registered participation failed')
    participation[role]=part
   else:participation[role]={'status':'legacy_reference_no_declaration','book_read':True}
   start=check['declaration']['signal_start'] if check else None
   summaries[role]=summarize_account(t,books[role]['identity'],signal_start=start,version=2)
   if role.endswith(':normal'):
    for period,info in summaries[role]['periods'].items():
     text+='| '+role+' | '+period+' | '+str(info.get('sessions'))+' | '+str(info.get('mean_gross_exposure'))+' | '+str(info.get('mean_cash_fraction'))+' |\\n'
  write_json(out/'native-summaries.json',{'account_summary_version':2,'roles':summaries,'participation':participation})
  text+='\\n详细全角色/三路径原生摘要、必要声明参与及缺失分类见economic evidence引用；摘要缺失字段保持未知，收益/风险归因使用上述完整原账。\\n'
"""
assert needle in s;s=s.replace(needle,insert+needle)
s=s.replace("evidence_refs=[evidence['analysis_ref'],evidence['metrics_ref'],reference(review_code)]","evidence_refs=[evidence['analysis_ref'],evidence['metrics_ref'],reference(review_code),reference(out/'native-summaries.json')]")
s=s.replace("'plan_ref':reference(out/('plan-repair1.json' if model=='coloss_budget' else 'plan.json'))}","'plan_ref':reference(out/('plan-repair1.json' if model=='coloss_budget' else 'plan.json')),'native_summary_ref':reference(out/'native-summaries.json')}")
s=s.replace("'power':power,'effective':effective,'failed':failed,'pnl':a,'pnl_delta_vs_parent':deltas,'delivered':deliver","'power':power,'effective':effective,'failed':failed,'delivered':deliver")
p=code/'review.py';assert not p.exists();p.write_text(s,encoding='utf8');print(p)
