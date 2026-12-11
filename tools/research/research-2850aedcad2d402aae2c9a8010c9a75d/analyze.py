"""AER253 six-field economic review; kinds and controls checked before accounts."""
from common import *
import sys,json,pandas as pd
P=provider()
NOTES={P.KINDS[0]:'同报告China/worldwide名义3MMA销售份额相邻月变化；对全球增减原式与p=.5固定Base叠加/TEN。每T raw=.8Base+.2BaseGross袖整笔联合cap，地区销售不等公司收入/终端需求。',P.KINDS[1]:'同底层20已知NAV基差fraction与自身均值偏离；仅迟报历史相对定价，不称当前套利。原249公式与完整provider身份分列。',P.KINDS[2]:'64已知隔夜报价产生63差分，末21与前42不重叠sample std；对同21净变动和固定两债，报价sd不等真实融资不确定性。',P.KINDS[3]:'TEN<0条件GOLD63均值减无条件均值，两个条件各min8；u方向去条件控制与无条件10/90及TEN，绝不声称当前债坏日或未来保险已知。',P.KINDS[4]:'三期货ETF最低20总收益单腿10/TEN90，对最高20和固定篮子/TEN；相对价格弱势不是观测库存、carry或套利。'}
assert set(NOTES)==set(P.KINDS)
def judgment_change(kind,gaps,pp):
 return '本次对原历史判断的改变，以同kind精确matched三景差'+ '/'.join(pp(x) for x in gaps('matched'))+'及固定机会成本为证据；本项只检验收益前plan中的经济问题，负结果削弱本实现、方向变号维持不稳定，不据名字强化因果。'
def main(index):
 D=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';rp=REPORT/'candidates'/D['item_id'];roles=list(read_json(f/'providers-final.json'));mapping=read_json(ART/'private-role-map.json');assert set(mapping['analysis_kind_mapping'])==set(NOTES)
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_analysis'):
  v=read_json(out/'development-review.json');res=read_json(out/'result.json');audit=read_json(rp/'mechanism-audit.json');assert len(v['roles'])==len(roles)*3==len(read_json(out/'accounts.json'));rr=pd.read_parquet(f/'target-receipt-information.parquet');state=audit['raw_formation']['role_states']['information'];first=int(rr.risk_ready.to_numpy().argmax());interim=int(state['fallback_days']-first)
  def metric(r,s='normal'):return v['roles'][r+':'+s]['metrics']
  def per(r,p='new_rule',s='normal'):return v['account_summary']['roles'][r+':'+s]['periods'][p]
  def pct(x):return f'{100*x:.3f}%'
  def pp(x):return f'{100*x:+.3f}pp'
  def top(x):return '、'.join(c+f' {z:+.2f}元' for c,z in sorted(x.items(),key=lambda t:-abs(t[1]))[:4])
  def gaps(r):return [metric('information',s)['annual_return']-metric(r,s)['annual_return'] for s in ('normal','cost','delay')]
  controls=[];drivers=[]
  for r in roles:
   if r=='information':continue
   controls.append(r+'三景年化差'+'/'.join(pp(x) for x in gaps(r)));delta={c:per('information')['asset_pnl_cny'].get(c,0)-per(r)['asset_pnl_cny'].get(c,0) for c in set(per('information')['asset_pnl_cny'])|set(per(r)['asset_pnl_cny'])};drivers.append(r+'新段净贡献差'+top(delta))
  static=mapping['static'][D['kind']];best={s:max(static,key=lambda r:metric(r,s)['annual_return']) for s in ('normal','cost','delay')};bestnote='各景最强事前静态参照（事后只读排序）'+'；'.join(s+'/'+r+'收益'+pct(metric(r,s)['annual_return'])+'、候选差'+pp(metric('information',s)['annual_return']-metric(r,s)['annual_return']) for s,r in best.items())
  fees=[]
  for s in ('normal','cost','delay'):
   a=v['roles']['information:'+s];b=v['roles']['matched:'+s];fees.append(s+f"费用{a['fees_cny']:.2f}元、相对matched{a['fees_cny']-b['fees_cny']:+.2f}元；现金{pct(a['mean_cash_weight'])}、成交{a['filled_orders']}笔")
  gates=[]
  for key,g in res['gates'].items():
   e=g['evidence'];power=e['power_planning'];gates.append(key+f"目标{e['interventions']}/有效{e['effective_interventions']}/活动{e['active_days']}日、1pp功效"+(pct(power['power_for_1pp']) if power['power_for_1pp'] is not None else '不可估')+'、活动/差异/功效passed='+str(g['passed']))
  crit=read_json(ART/'contract.json')['criteria'];econ={}
  for r in roles:
   if r=='information':continue
   a=metric('information');b=metric(r);normal={'annual_return_plus1pp':a['annual_return']-b['annual_return']>=crit['min_annual_return_gap'],'sharpe_plus0p1':a['sharpe']-b['sharpe']>=crit['min_sharpe_gap'],'volatility_noninferior':a['annual_volatility']<=b['annual_volatility']+1e-12,'drawdown_noninferior':abs(a['max_drawdown'])<=abs(b['max_drawdown'])+1e-12};stress={s:{'positive_return_gap':metric('information',s)['annual_return']>metric(r,s)['annual_return'],'volatility_noninferior':metric('information',s)['annual_volatility']<=metric(r,s)['annual_volatility']+1e-12,'drawdown_noninferior':abs(metric('information',s)['max_drawdown'])<=abs(metric(r,s)['max_drawdown'])+1e-12} for s in ('cost','delay')};econ[r]={'normal':normal,'stress':stress,'all':all(normal.values()) and all(all(z.values()) for z in stress.values())}
  group=audit['predeclared_candidate_group_checks'];implemented=len(group)==3 and all(z and z['passed'] for z in group.values());g=gaps('matched');sign='三景均负' if all(x<0 for x in g) else '三景均正' if all(x>0 for x in g) else '三景变号或为零';economic_pass=all(z['all'] for z in econ.values());decision='新增精确机制对matched'+sign+'，'+bestnote+'。'+('私有动态组按收益前声明实际实现。' if implemented else '私有动态组未按收益前声明实现，保全部账户并复盘，不计有效候选；需要不同经济问题补足。')+'四组活动/差异/功效全部通过='+str(bool(res['full_candidate_replay_allowed']))+'；必要经济收益/Sharpe/风险门全部通过='+str(economic_pass)+'。历史PIT/开盘容量/未来确认未齐，每日部署替代资格=False。'
  decision+=' '+judgment_change(D['kind'],gaps,pp)+' 最小重开：'+D['falsifier']+' 不收益后换符号/窗口；完整负结果关闭本精确实现，不关闭全家族。'
  participation='；'.join(k+'买'+str(z['new_buy_orders'])+'笔/映射持有'+str(z['positive_holding_dates'])+'日/主导切换'+str(z['source_ready_dominant_switches'])+'次/组通过'+str(z['passed']) for k,z in group.items())
  zeros=read_json(rp/'zero-holding-summary.json')['rows'];zz=[z for z in zeros if z['role']=='information' and z['positive_target_zero_holding_days']>0];zeronote='；'.join(z['scenario']+'/'+z['instrument']+f"正目标零仓{z['positive_target_zero_holding_days']}日："+str(z['positive_target_reason_days']) for z in zz) or '候选源载体无正目标零仓日';bad=v['bad_windows'].get('matched:normal',{});cash='；'.join(r+'/'+p+f" {per(r,p)['sessions']}日现金{pct(per(r,p)['mean_cash_weight'])}" for r in ('information','matched','ten') for p in ('full_cohort','new_rule'))
  economicnote='；'.join(r+':普通'+str(z['normal'])+'、成本延迟'+str(z['stress']) for r,z in econ.items())
  analysis={'hypothesis':D['formula']+' '+NOTES[D['kind']]+' 精确历史与收益前父校准见plan/SHA；有界检索不证明全历史覆盖。','pnl_drivers':f"共同起始Base回退{first}日，中途回退{interim}日；形成回退与实际carry/退出不同。普通净年化"+pct(metric('information')['annual_return'])+'、新段资产净损益 '+top(per('information')['asset_pnl_cny'])+'；'+'；'.join(drivers)+'。净贡献已含费用，不能再加费用冒充零费反事实，风格/现金/cap/整手同时影响。','risk_and_regimes':'三景波动'+'/'.join(pct(metric('information',s)['annual_volatility']) for s in ('normal','cost','delay'))+'，回撤'+'/'.join(pct(metric('information',s)['max_drawdown']) for s in ('normal','cost','delay'))+'；对matched最差20日'+str(bad.get('start'))+'—'+str(bad.get('end'))+'主动日收益和'+pct(bad.get('sum_daily_active_returns',0))+'。已曝光阶段，非独立确认。'+bestnote,'cost_and_exposure':'；'.join(fees)+'；'+cash+'；'+zeronote+'。原生费用含最低费和不利滑点，3真实成交日期冷却/500小额/2000反转门保持；actual_openNAV/rawopen/整手零仓理由见原账。','controls_and_qualification':'；'.join(controls)+'。'+NOTES[D['kind']]+'。原四活动/差异/功效：'+'；'.join(gates)+'。return_gap是最大单日绝对差，不是年化1pp。独立经济门：'+economicnote+'。动态候选：'+participation+'。T2没有额外算有效事件/功效，源可用日/目标事件/成交/持仓切换分母分开，fixed holding按冻结声明。','decision':decision+f" 全部{len(roles)*3}角色路径，ready{state['ready_days']}/fallback{state['fallback_days']}形成日、采用更新{state['selection_update_days']}，均不冒充独立干预。"}
  write_json(rp/'analysis.json',analysis);write_json(rp/'economic-gates.json',{'criteria_ref':ref(ART/'contract.json'),'controls':econ,'original_four_activity_difference_power_allowed':res['full_candidate_replay_allowed'],'all_necessary_economic_passed':economic_pass,'candidate_group_implemented':implemented,'promotion_qualified':False,'scope':'Readonly originalcriteria descriptive mapping; does not replace formal qualification entry or source/future certificates.'});write_json(rp/'current-judgment.json',{'decision':decision,'complete':res['descriptive_comparison_complete'],'kind':D['kind'],'original_full_candidate_replay_allowed':res['full_candidate_replay_allowed'],'strongest_static_by_scenario':best,'all_necessary_economic_passed':economic_pass,'candidate_group_implemented':implemented});print(json.dumps({'item':D['item_id'],'candidate':{s:metric('information',s) for s in ('normal','cost','delay')},'decision':decision,'groups':group},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])
