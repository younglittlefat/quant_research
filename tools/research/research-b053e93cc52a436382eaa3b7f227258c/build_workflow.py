from pathlib import Path
root = Path('D:/git/quant-research-worktrees/round11-trend59')
old = root / 'tools/research/research-e1380638514a4835b577481bf542d387/workflow.py'
new = root / 'tools/research/research-b053e93cc52a436382eaa3b7f227258c/workflow.py'
s = old.read_text(encoding='utf-8')
s = s.replace('research-e1380638514a4835b577481bf542d387', 'research-b053e93cc52a436382eaa3b7f227258c')
a = s.index('MODELS=')
b = s.index('\ndef trial_name', a)
s = s[:a] + '''MODELS={
 'relief_direction':('波动缓和与正向确认','Keep R58 nonoverlapping volatility relief and require positive adjusted63 total return; test whether low-volatility downtrends caused the parent drawdown.'),
 'range_consensus':('区间位置多数确认','Keep R58 turnover-weighted positive63 close location and require median63 daily close location positive; test whether many sessions support a few high-turnover days.'),
 'return_skew':('收益右尾非对称','Select positive63 sample skew of adjusted daily returns, inverse-vol holdings; risk of a few exceptional days tested against negative skew and neutral budget.'),
 'relative_strength':('横截面相对强势','Select63 total return above same-day median of seven macro ETF carriers; unlike R57 bottom3 risk-adjusted relative reversal, no absolute positive gate.'),
 'serial_persistence':('短期收益序列持续','Select positive63 correlation between adjusted daily return and lag1 return; compare negative correlation and neutral budget, not overnight mean or time-of-day correlation.')}
SLOTS={'relief_direction':'existing_improvement','range_consensus':'existing_improvement','return_skew':'independent_exploration','relative_strength':'independent_exploration','serial_persistence':'flexible'}
HISTORY='Central previous_completed_task R58 original trial result/economic reviews restored by SHA. R58 relief beats simple pool but slightly worsens strong-parent drawdown; R58 range turnover signal has Japan-concentrated incremental gains and higher risk. R57 bottom3 relative reversal and R56 overnight/intraday, R58 session relation are not repeated. Exact lexical searches volatility/range/downside/relative/serial/skew and scoped local reports consulted; old legacy cards missing, novelty not proven. Two direct improvements test fixed parent failure; two independent selection mechanisms and one flexible serial mechanism. All seven macro ETF carriers optional, required_instruments=[] because no individual instrument is indispensable; first signal2020-08-13.'
''' + s[b:]
s = s.replace("return 'TREND58-'+model.upper().replace('_','-')+('-REPAIR1' if model=='volume_corr' else '')", "return 'TREND59-'+model.upper().replace('_','-')")
s = s.replace("round_scope='One round58:2 volume-family improvements,2 independent risk-state/session-relation explorations,1 close-location flexible exploration. Exact formulas/history boundaries/strong controls in plan.md frozen before targets and returns.100000CNY full1473-session exposed cohort. At least5 distinct full comparisons,all backtested reviewed; historical mechanism evidence only,not fresh OOS. No neighboring parameter grids. Finish after complete frozen questions even without replacement.'", "round_scope='Round59 five fixed distinct candidates, two R58 improvements, two independent and one flexible. See plan.md. All100000CNY same1473-session cohort, five complete comparisons and all reviews, no production switch or new OOS.'")
s = s.replace("task['round_number']==58", "task['round_number']==59").replace("'round_number':58", "'round_number':59")
a = s.index(" if model=='range_location':")
b = s.index(' trial_id=trial_name(model)', a)
s = s[:a] + s[b:]
s = s.replace("direction='trend58-'", "direction='trend59-'")
a = s.index(" if model=='session_absorption':")
b = s.index('\n\n bridge=', a)
s = s[:a] + s[b:]
s = s.replace("provider_v2.py", "provider.py")
a = s.index(" if model in ('volume_corr','volume_magnitude','range_location'):")
b = s.index(' falsifier=', a)
s = s[:a] + ''' if model in ('relief_direction','range_consensus'):
  parent_id={'relief_direction':'TREND58-VOLATILITY-RELIEF','range_consensus':'TREND58-RANGE-LOCATION'}[model]
  controls['direct_parent']=deepcopy(state['trials'][parent_id]['candidate'])
 if model=='range_consensus':
  controls['simple']=deepcopy(provider);controls['simple']['config']['arm']='simple'
 if model in ('return_skew','serial_persistence'):
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 if model=='relative_strength':
  controls['relative_reversal']=deepcopy(state['trials']['TREND57-RELATIVE-REVERSAL']['candidate'])
''' + s[b:]
s = s.replace("'memory_query':{'volume_corr':'volume','volume_magnitude':'volume','volatility_relief':'compression','session_absorption':'overnight','range_location':'close location'}[model]", "'memory_query':{'relief_direction':'volatility','range_consensus':'range','return_skew':'skew','relative_strength':'relative','serial_persistence':'serial'}[model]")
s = s.replace("'formula_key':'trend:58:'", "'formula_key':'trend:59:'")
a = s.index(" if model=='volume_corr':p.update")
b = s.index(" print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns'", a)
s = s[:a] + " target=out/'candidates'/model/'plan.json';write_json(target,p);ledger.plan(p)\n write_json(out/'candidates'/model/'registered.json',{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})\n" + s[b:]
s = s.replace("owner='fresh-trend58'", "owner='fresh-trend59'")
s = s.replace("('execution-receipt-repair1.json' if model=='volume_corr' else 'execution-receipt.json')", "'execution-receipt.json'")
s = s.replace("'True deployed Base and controls '+str(list(controls))+'; parent7 and parent_corr strong history references; volume_parent is direct parent for the two existing improvements. Independent controls remove selection at same target gross then lawful caps; disclose realized exposure. All3 paths same100000CNY/cohort.'", "'True deployed Base and controls '+str(list(controls))+'; parent7 and parent_corr strong history references; direct_parent is exact R58 parent for two improvements. Independent controls remove selection at same target gross then lawful caps; disclose realized exposure. All3 paths same100000CNY/cohort.'")
s = s.replace("'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.'", "'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.'")
new.write_text(s, encoding='utf-8')
