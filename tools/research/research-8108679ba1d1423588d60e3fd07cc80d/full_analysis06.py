from common06 import *
import sys,json
P=provider();d=read_json(ART/'frozen-designs06.json')['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');a=read_json(rp/'analysis.json');roles=list(read_json(f/'providers-final.json'))
periods=[];years=[]
for role in roles:
 for period in ('full_cohort','new_rule'):
  z=v['account_summary']['roles'][role+':normal']['periods'][period]
  periods.append(role+'/'+period+':'+str(z['sessions'])+'日，'+z['start']+'—'+z['end']+'，净贡献'+','.join(c+'='+f'{x:+.2f}元' for c,x in sorted(z['asset_pnl_cny'].items(),key=lambda t:-abs(t[1]))[:6])+f"；现金{z['mean_cash_weight']*100:.3f}%/原费用{z['native_flow_totals'].get('commission_cny',0):.2f}元")
 for sc in ('normal','cost','delay'):
  years.append(sc+'/'+role+':'+','.join(y+'='+f'{x*100:.4f}%' for y,x in v['roles'][role+':'+sc]['annual_regimes'].items()))
a['pnl_drivers']+=' 全609与延迟后新规则切片各自原账净贡献、现金、费用（同一账户、已扣费，不重新起账）：'+'；'.join(periods)+'。'
a['risk_and_regimes']+=' 三景各角色日历年累计净收益（2021为07-01后片段，不能相加成全期年化）：'+'；'.join(years)+'。'
a['cost_and_exposure']+=' TEN是本候选shared-ready角色，仍包括Base预热/中途回退，非全期纯债；不得跨候选搬收益。'
p=f/'original-parent-replay.json'
if p.exists():
 x=read_json(p);a['controls_and_qualification']+=' 直接父原式核验：控制角色'+x['control_role']+'；同共同ready最大目标差'+str(x['original_formula_under_shared_ready_max_target_gap'])+'、exact='+str(x['original_formula_under_shared_ready_exact_equal'])+'、allclose1e-12='+str(x['original_formula_under_shared_ready_allclose_1e12'])+'；原完整目标最大差'+str(x['original_complete_target_max_gap'])+'、完整exact='+str(x['original_complete_target_exact_equal'])+'、原/新ready='+str(x['original_ready_days'])+'/'+str(x['new_ready_days'])+'、完整provider身份相等='+str(x['full_provider_identity_equal'])+'；没有历史账户重执行，数值同一与身份同一分开。'
a['controls_and_qualification']+=' 来源/观察/采用/目标事件/有效成交/新买笔数/实持/切换分别在target receipt和机制原账列，不将overlap windows或609日当独立发布。'
write_json(rp/'analysis-full.json',a)
print(json.dumps({'item':d['item_id'],'ref':ref(rp/'analysis-full.json')},ensure_ascii=False))
