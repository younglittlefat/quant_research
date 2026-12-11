from common import *
import sys,json
D=read_json(ART/'active-designs.json')['definitions'][int(sys.argv[1])-1];folder=ART/'candidates'/D['item_id'];out=folder/'evaluation';report=REPORT/'candidates'/D['item_id'];review=read_json(out/'development-review.json');result=read_json(out/'result.json');audit=read_json(report/'mechanism-audit.json');judge=read_json(report/'current-judgment.json')
roles=review['roles'];summaries=review['account_summary']['roles'];scenarios=('normal','cost','delay');assert len(roles)==12 and len(read_json(out/'accounts.json'))==12

def pct(x):return f'{x*100:.3f}%'
def pp(x):return f'{x*100:+.3f}pp'
def metric(r,s='normal'):return roles[r+':'+s]['metrics']
def period(r,p='new_rule',s='normal'):return summaries[r+':'+s]['periods'][p]
def tops(x):return '、'.join(f'{c} {v:+.2f}元' for c,v in sorted(x.items(),key=lambda kv:-abs(kv[1]))[:8])
def participate(r,s):
 entries=result['required_sleeve_participation'][r+':'+s]['required_instruments'];return '、'.join(f"{c}新信号买{e['new_signal_buys']}次/持{e['holding_days']}日" for c,e in entries.items())
i=metric('information');native=audit['native_scenarios'];raw=audit['raw_formation'];controltexts=[];pnls=[];cash=[]
for r in ('deployed','matched','fixed'):
 vals=[]
 for s in scenarios:
  j=metric(r,s);ri=roles['information:'+s];rj=roles[r+':'+s];vals.append(f"{s}净年化差{pp(metric('information',s)['annual_return']-j['annual_return'])}，波动差{pp(metric('information',s)['annual_volatility']-j['annual_volatility'])}，回撤幅度差{pp(abs(metric('information',s)['max_drawdown'])-abs(j['max_drawdown']))}；参照年化/波动/回撤{pct(j['annual_return'])}/{pct(j['annual_volatility'])}/{pct(j['max_drawdown'])}，候选/参照成交{ri['filled_orders']}/{rj['filled_orders']}笔、费{ri['fees_cny']:.2f}/{rj['fees_cny']:.2f}元、现金{pct(ri['mean_cash_weight'])}/{pct(rj['mean_cash_weight'])}")
 controltexts.append(r+'：'+'；'.join(vals))
 for p in ('full_cohort','new_rule'):
  pi=period('information',p);pj=period(r,p);delta={c:pi['asset_pnl_cny'].get(c,0)-pj['asset_pnl_cny'].get(c,0) for c in set(pi['asset_pnl_cny'])|set(pj['asset_pnl_cny'])};pnls.append(r+'/'+p+'贡献差：'+tops(delta))
  cash.append(f"{r}/{p} {pj['start']}—{pj['end']}共{pj['sessions']}日，候选/控制现金{pct(pi['mean_cash_weight'])}/{pct(pj['mean_cash_weight'])}")
bad=review['bad_windows']['matched:normal'];power=[]
for key,gate in result['gates'].items():
 e=gate['evidence'];p=e['power_planning'];power.append(f"{key}目标{e['interventions']}、有效{e['effective_interventions']}、活动日{e['active_days']}、1pp功效{pct(p['power_for_1pp']) if p['power_for_1pp'] is not None else '不可估'}、MDE{pct(p['mde_at_80pct_power']) if p['mde_at_80pct_power'] is not None else '不可估'}、通过{gate['passed']}")
participation='；'.join(r+'/'+s+' '+participate(r,s) for r in ('information','matched','fixed') for s in scenarios)
analysis={
 'hypothesis':D['formula']+' 精确旧原文及known-family variant判断见冻结计划；当前具体判断：'+judge['mechanism'],
 'pnl_drivers':'普通候选净年化'+pct(i['annual_return'])+'；新规则段载体原生净损益：'+tops(period('information')['asset_pnl_cny'])+'。'+'；'.join(pnls)+'。收益差包含配置、现金、风险cap、整数手与费用，不能识别单一预测因果。',
 'risk_and_regimes':f"候选普通波动{pct(i['annual_volatility'])}、最大回撤{pct(i['max_drawdown'])}；相对主要控制最差20日{bad['start']}—{bad['end']}，主动日收益和{pct(bad['sum_daily_active_returns'])}；该阶段已曝光。"+judge['risk'],
 'cost_and_exposure':'；'.join(cash)+'。候选平均主要实仓：'+'、'.join(c+' '+pct(v) for c,v in sorted(period('information')['mean_asset_weights'].items(),key=lambda kv:-kv[1])[:8])+f"。全期普通成交{roles['information:normal']['filled_orders']}笔/原生总费用{roles['information:normal']['fees_cny']:.2f}元；费用已计最低佣金与不利滑点，不重复扣。"+judge['cost'],
 'controls_and_qualification':'；'.join(controltexts)+'。三研究角色必要参与：'+participation+'。原资格四比较：'+'；'.join(power)+'。fixed虽不进入原4门机器聚合，必须影响经济决策；普通同起点5万空仓609日，原科学门/PIT/开盘容量/未来252新日确认保持。',
 'decision':judge['decision']+' 内部形成状态'+'；'.join(r+' ready'+str(v['ready_days'])+'日/fallback'+str(v['fallback_days'])+'日/状态'+str(v['selected']) for r,v in raw['role_states'].items())+'；内部权重/RC及实际持仓明细见mechanism-audit.json'+'。全部12真实账户已审，描述性完整性='+str(result['descriptive_comparison_complete'])+'；旧定义不以收益后调窗/门限/配比再开，历史领先不构成部署批准。'
}
assert len(analysis)==6 and all(isinstance(v,str) and v.strip() for v in analysis.values());write_json(report/'analysis.json',analysis)
print(json.dumps({'item_id':D['item_id'],'judgment':judge,'metrics':{r:{s:metric(r,s) for s in scenarios} for r in ('information','matched','fixed','deployed')},'raw_states':raw['role_states']},ensure_ascii=False))