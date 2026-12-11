"""Current AER250 economic analysis from complete native books; no reused judgment."""
from common import *
import sys,json,pandas as pd
D=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'frozen-designs.json'))['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';rp=REPORT/'candidates'/D['item_id'];P=provider();roles=list(read_json(f/'providers-final.json'));mapping=read_json(ART/'private-role-map.json');assert D['kind'] in mapping['roles']
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_analysis'):
 v=read_json(out/'development-review.json');res=read_json(out/'result.json');audit=read_json(rp/'mechanism-audit.json');assert len(v['roles'])==len(roles)*3==len(read_json(out/'accounts.json'))
 def metric(r,s='normal'):return v['roles'][r+':'+s]['metrics']
 def pct(x):return f'{100*x:.3f}%'
 def pp(x):return f'{100*x:+.3f}pp'
 def per(r,p='new_rule'):return v['account_summary']['roles'][r+':normal']['periods'][p]
 def top(x):return '、'.join(c+f' {z:+.2f}元' for c,z in sorted(x.items(),key=lambda t:-abs(t[1]))[:4])
 def gaps(r):return [metric('information',s)['annual_return']-metric(r,s)['annual_return'] for s in ('normal','cost','delay')]
 state=audit['raw_formation']['role_states']['information'];rr=pd.read_parquet(f/'target-receipt-information.parquet');initial=int(rr.risk_ready.to_numpy().argmax());interim=int(state['fallback_days']-initial)
 focus={P.KINDS[0]:'保留同身份原relative/vol/drawdown预算u，仅将外部硬门连续化。matched是同u每日threshold，midpoint是动态u去score；二者不是静态资产控制。与真实Base差异还包含每日刷新对原event-held节奏的影响。',P.KINDS[1]:'matched只将Base–gold cross置零，保留Base内部完整协方差；fixed的当日Base/gold各半是简单动态组合，gold/TEN是静态单腿。解析GMV不是新增算法，不能从历史协动推出未来分散保证。',P.KINDS[2]:'3m−ON正差映射地产，非正映射银行；报价只是短端相对期限结构代理，不是净息差或地产融资到账。reverse直接检验符号，固定各半和两个单腿检验是否仅行业偏向。',P.KINDS[3]:'只删除AER245-03 alpha/beta估计，其83日共同ready、每日70/30、F20正收益全保持；matched原provider重放核验另存。原负结果不能倒推出OLS是原因，fixed/单腿检验相对修复机会成本。',P.KINDS[4]:'只用逐T已知且已发生行动排除后的各腿有效日集，条件负gap均值对同集无条件h及总报价趋势。实际样本数只属源能力，不是目标事件/独立功效；全天账户不能声称捕捉日内h利润。'}[D['kind']]
 controls=[];pnl=[];fees=[]
 for r in roles:
  if r=='information':continue
  controls.append(r+'三景年化差'+'/'.join(pp(x) for x in gaps(r)))
  delta={c:per('information')['asset_pnl_cny'].get(c,0)-per(r)['asset_pnl_cny'].get(c,0) for c in set(per('information')['asset_pnl_cny'])|set(per(r)['asset_pnl_cny'])};pnl.append(r+'新段净贡献差：'+top(delta))
 for s in ('normal','cost','delay'):
  a=v['roles']['information:'+s];b=v['roles']['matched:'+s];fees.append(s+f"费用{a['fees_cny']:.2f}元，对matched变化{a['fees_cny']-b['fees_cny']:+.2f}元；现金{pct(a['mean_cash_weight'])}；成交{a['filled_orders']}笔")
 static=mapping['static'][D['kind']];best={s:max(static,key=lambda r:metric(r,s)['annual_return']) for s in ('normal','cost','delay')};bestnote='各景最强事前静态控制（描述排序）'+ '；'.join(s+'/'+r+'收益'+pct(metric(r,s)['annual_return'])+'、候选差'+pp(metric('information',s)['annual_return']-metric(r,s)['annual_return']) for s,r in best.items())
 gate_notes=[]
 for k,g in res['gates'].items():
  e=g['evidence'];power=e['power_planning'];gate_notes.append(k+f"目标{e['interventions']}/有效{e['effective_interventions']}/活动{e['active_days']}日，1pp功效"+(pct(power['power_for_1pp']) if power['power_for_1pp'] is not None else '不可估')+'，passed='+str(g['passed']))
 allowed=bool(res['full_candidate_replay_allowed']);g=gaps('matched');actual='对主matched三景均负，削弱本精确新增机制。' if all(x<0 for x in g) else '对主matched三景均正，仅保留有限描述性增量线索。' if all(x>0 for x in g) else '对主matched三景变号或为零，稳定增量未证。'
 decision=('原development门允许后续阶段，仍未获得每日部署替代资格。' if allowed else '原development资格未过，不允许正式下一阶段或替代每日部署。')+actual+bestnote+'。只关闭本精确实现，不扩大到全家族；最小重开须先满足原目标/有效12事件、42活动、1pp80%功效、收益+1pp/Sharpe+0.1/风险不增，再补首发PIT/开盘容量与未来预登记252新日；不能扫已曝光窗阈值。'
 native=audit['native_scenarios'];dyn=[(key,z['dynamic_group_check']) for key,z in native.items() if z['dynamic_group_check']['applicable']];candidate_dyn=[(key,z) for key,z in dyn if key.startswith('information:')];assert len(candidate_dyn)==3 and all(z['implemented'] for _,z in candidate_dyn),'candidate actual group implementation absent'
 
 if D['kind'] in (P.KINDS[2],P.KINDS[4]):assert state['unordered_selection_changes_between_ready_dates']>0,'rotation did not occur'
 participation='；'.join(key+f"新信号买{z['new_signal_buys']}笔/映射持有{z['positive_holding_dates']}日" for key,z in candidate_dyn)
 zeros=read_json(rp/'zero-holding-summary.json')['rows'];zz=[z for z in zeros if z['role']=='information' and z['positive_target_zero_holding_days']>0];zeronote='；'.join(z['scenario']+'/'+z['instrument']+f"正目标零仓{z['positive_target_zero_holding_days']}日："+str(z['reason_days']) for z in zz) or '候选必要源载体无正目标零仓日'
 bad=v['bad_windows'].get('matched:normal',{});badnote=(bad.get('start','未知')+'—'+bad.get('end','未知')+'，主动日收益和'+pct(bad.get('sum_daily_active_returns',0)))
 cash='；'.join(r+'/'+p+f" {per(r,p)['sessions']}日现金{pct(per(r,p)['mean_cash_weight'])}" for r in ('information','matched','ten') for p in ('full_cohort','new_rule'))
 analysis={'hypothesis':D['formula']+' '+focus+' 精确历史variant分类及SHA见冻结计划，不宣称历史检索完整。','pnl_drivers':f"初始共同Base回退{initial}日，之后中途回退{interim}日；形成回退不等影响实仓日，残留持仓与政策贡献也不全归于信号。候选普通净年化"+pct(metric('information')['annual_return'])+'、新段净损益 '+top(per('information')['asset_pnl_cny'])+'。'+'；'.join(pnl)+'。净贡献已含费用，现金/风险缩放/整手/配置均可解释差值，未识别单一信息因果。','risk_and_regimes':'候选三景波动'+'/'.join(pct(metric('information',s)['annual_volatility']) for s in ('normal','cost','delay'))+'，回撤'+'/'.join(pct(metric('information',s)['max_drawdown']) for s in ('normal','cost','delay'))+'；对matched最差20日'+badnote+'，这是已曝光描述切片，非样本外。'+bestnote,'cost_and_exposure':'；'.join(fees)+'。'+cash+'。'+zeronote+'。原始零仓证据保存actual_openNAV/raw_open/目标整手及订单reason、该载体最近3实际成交日期，不能由首个正整手推全路径持仓。','controls_and_qualification':'；'.join(controls)+'。'+focus+'；原四门：'+'；'.join(gate_notes)+'。T+2原未另算有效事件/功效，不宣称通过。'+participation+'；动态组新买、实持、无序篮子和主导切换分列，不混独立事件；holding/new_trade按冻结经济角色声明，extra控制不入四门但决定机会成本。','decision':decision+f" 全部{len(roles)*3}原路径完成，ready{state['ready_days']}/fallback{state['fallback_days']}形成日、更新{state['selection_update_days']}、无序状态变化{state['unordered_selection_changes_between_ready_dates']}均非独立事件。保持原609/50000空仓/44Cov63/整手费用延迟合同，来源留存修订及容量缺口不称认证。"}
 write_json(rp/'analysis.json',analysis);write_json(rp/'current-judgment.json',{'decision':decision,'complete':res['descriptive_comparison_complete'],'kind':D['kind'],'original_full_candidate_replay_allowed':allowed,'strongest_static_by_scenario':best});print(json.dumps({'item':D['item_id'],'decision':decision,'candidate':{s:metric('information',s) for s in ('normal','cost','delay')},'gates':gate_notes},ensure_ascii=False))
