from common import *
import sys,json
D=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'metadata-designs-v2.json'))['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';report=REPORT/'candidates'/D['item_id'];l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_analysis'):
 v=read_json(out/'development-review.json');res=read_json(out/'result.json');audit=read_json(report/'mechanism-audit.json');judge=read_json(report/'current-judgment.json');roles=list(read_json(f/'providers-final.json'));assert len(v['roles'])==len(roles)*3==len(read_json(out/'accounts.json'))
 def pct(x):return f'{x*100:.3f}%'
 def pp(x):return f'{x*100:+.3f}pp'
 def metric(r,s='normal'):return v['roles'][r+':'+s]['metrics']
 def period(r,p='new_rule'):return v['account_summary']['roles'][r+':normal']['periods'][p]
 def tops(x):return '、'.join(c+f' {z:+.2f}元' for c,z in sorted(x.items(),key=lambda t:-abs(t[1]))[:7])
 controls=[];pnl=[];cash=[]
 for r in roles:
  if r=='information':continue
  a=[]
  for s in ('normal','cost','delay'):
   i=metric('information',s);j=metric(r,s);ii=v['roles']['information:'+s];jj=v['roles'][r+':'+s];a.append(f"{s}净年化差{pp(i['annual_return']-j['annual_return'])}，波动差{pp(i['annual_volatility']-j['annual_volatility'])}，回撤幅度差{pp(abs(i['max_drawdown'])-abs(j['max_drawdown']))}；控制年化/波动/回撤{pct(j['annual_return'])}/{pct(j['annual_volatility'])}/{pct(j['max_drawdown'])}，候选/控制成交{ii['filled_orders']}/{jj['filled_orders']}笔，费{ii['fees_cny']:.2f}/{jj['fees_cny']:.2f}元，现金{pct(ii['mean_cash_weight'])}/{pct(jj['mean_cash_weight'])}")
  controls.append(r+'：'+'；'.join(a))
  for p in ('full_cohort','new_rule'):
   i=period('information',p);j=period(r,p);delta={c:i['asset_pnl_cny'].get(c,0)-j['asset_pnl_cny'].get(c,0) for c in set(i['asset_pnl_cny'])|set(j['asset_pnl_cny'])};pnl.append(r+'/'+p+'净贡献差：'+tops(delta));cash.append(f"{r}/{p} {j['start']}—{j['end']}共{j['sessions']}日，候选/控制平均现金{pct(i['mean_cash_weight'])}/{pct(j['mean_cash_weight'])}")
 powers=[]
 for k,g in res['gates'].items():
  e=g['evidence'];p=e['power_planning'];powers.append(k+f"目标{e['interventions']}、有效{e['effective_interventions']}、活动{e['active_days']}日、1pp功效"+(pct(p['power_for_1pp']) if p['power_for_1pp'] is not None else '不可估')+'、80%MDE'+(pct(p['mde_at_80pct_power']) if p['mde_at_80pct_power'] is not None else '不可估')+'、passed='+str(g['passed']))
 bad=v['bad_windows']['matched:normal'];ii=v['roles']['information:normal'];native=audit['native_scenarios'];state=audit['raw_formation']['role_states'];participation='；'.join(k+' '+json.dumps(x['sources'],ensure_ascii=False)+'，机制组'+json.dumps(x['dynamic_group_check'],ensure_ascii=False) for k,x in native.items() if not k.startswith('deployed:'))
 analysis={'hypothesis':D['formula']+' 精确历史SHA与variant边界见计划。'+judge['mechanism'],
 'pnl_drivers':'候选普通净年化'+pct(metric('information')['annual_return'])+'；新规则段实际资产净损益：'+tops(period('information')['asset_pnl_cny'])+'。'+'；'.join(pnl)+'。差值已经包含原生费用，不能再扣；风险封顶/现金/配置/整数手均参与差值，未识别单一信息因果。',
 'risk_and_regimes':f"普通候选年化波动{pct(metric('information')['annual_volatility'])}，最大回撤{pct(metric('information')['max_drawdown'])}。对主要控制最差20日{bad['start']}—{bad['end']}，主动日收益和{pct(bad['sum_daily_active_returns'])}，该历史阶段已曝光。"+judge['risk'],
 'cost_and_exposure':'；'.join(cash)+'。候选新规则平均实仓：'+'、'.join(c+' '+pct(z) for c,z in sorted(period('information')['mean_asset_weights'].items(),key=lambda t:-t[1])[:7])+f"；普通成交{ii['filled_orders']}笔，原生总费{ii['fees_cny']:.2f}元（最低费与不利滑点已含）。"+judge['cost'],
 'controls_and_qualification':'；'.join(controls)+'。原账参与：'+participation+'。原资格：'+'；'.join(powers)+'。extra controls不入四项机器聚合，但影响经济决策。真实5万空仓同609日，完整44Cov63/maxgross1以及真实波动/回撤/科学/PIT/容量/未来252新日确认原门保持。',
 'decision':judge['decision']+' 内部状态/目标事件原件：'+'；'.join(k+' ready'+str(z['ready_days'])+'日/fallback'+str(z['fallback_days'])+'日' for k,z in state.items())+'；详细状态/选择次数与原账参见mechanism-audit.json'+f"。全部{len(roles)*3}角色路径已审，描述性完整={res['descriptive_comparison_complete']}；有效成交事件不等于内部状态次数或目标差异日。不能由历史收益领先升级为替代批准。最小重开检查须新来源/PIT与独立新观察，旧定义不按收益后改窗/比例/费用门。"}
 assert len(analysis)==6 and all(isinstance(x,str) and x for x in analysis.values());write_json(report/'analysis.json',analysis)
 print(json.dumps({'item_id':D['item_id'],'decision':judge['decision'],'roles':{k:{'metrics':x['metrics'],'fees':x['fees_cny'],'fills':x['filled_orders'],'cash':x['mean_cash_weight']} for k,x in v['roles'].items()},'gates':powers},ensure_ascii=False))