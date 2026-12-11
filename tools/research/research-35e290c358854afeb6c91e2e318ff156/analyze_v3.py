"""Current AER251 economic analysis from complete native books; no reused judgment."""
from common import *
import sys,json,pandas as pd
D=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'frozen-designs.json'))['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';rp=REPORT/'candidates'/D['item_id'];P=provider();roles=list(read_json(f/'providers-final.json'));mapping=read_json(ART/'private-role-map-v2.json');assert D['kind'] in mapping['roles']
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
 focus={P.KINDS[0]:'压缩实际Base五只内地权益选择层，matched逐元素等于真实Base；没有刷新识别混淆。风格/行业暴露及cap现金一同变化，不能从费用改善推出纯执行因果。red检验载体依赖，全CN/TEN检验机会成本。',P.KINDS[1]:'最大化预测分散率对精确同源ERC及逆波、固定20/60/20和单腿比较。预测分散率只是保留数据指标；只有实际selection_updated行的解被采用，fresh每日最优指标不能归给旧raw。',P.KINDS[2]:'原万份总份额分拆调整后增长与严格相邻ETF总收益区间对齐，前63拟合/后20评分。残差不识别外生需求或市场意外；raw份额/价格/各半/单腿分别检验共动与机会成本。',P.KINDS[3]:'LP优化63日最大组合单日损失，对同池价格GMV识别尾部目标；不同于波动分散率。只有真实更新采用的最坏约束和解可解释持有raw，旧极端样本并非前瞻保底。',P.KINDS[4]:'严格各ETF区间左右15:00可知因子差；拟合因子方差最小不等于整体风险最小、因果或预测。价格GMV/各半/黄金能化单腿检验残差与资产行情，所有控制共用本项因子warmup/fallback。'}[D['kind']]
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
 decision=('原development门允许后续阶段，仍未获得每日部署替代资格。' if allowed else '原development资格未过，不允许正式下一阶段或替代每日部署。')+actual+bestnote+'。只关闭本精确实现，不扩大到全家族；正式晋级仍需原目标/有效12事件、42活动、1pp80%功效、收益/Sharpe/风险及PIT/容量/未来确认，但不把晋级门当新假设探索前置。'
 economic_check={P.KINDS[0]:'原始预算、风格贡献与cap/cash须分开看，见首项父校准附注。',P.KINDS[1]:'最小经济区分检查是只在实际更新行比较所采用raw的预测分散率、同时净贡献/费用及44cap现金与精确ERC/逆波的差；fresh每日新最优指标不归因于旧raw。若新预登记独立窗口中更高预测分散率持续降低实际风险且没有收益/费用代价，则当前结论可削弱；若只是低收益腿集中或cap现金则增强失败解释。',P.KINDS[2]:'最小经济区分检查是核实际更新日残差、raw份额与price的选择分歧及两腿真实买持，检查净差是否只由规模风格行情/风险cap解释；没有分歧不声称残差信息。新独立可知原份额与行动数据若在相同区间产生可重复的残差增量，且对raw/price与固定配置净改善才改变当前判断。',P.KINDS[3]:'最小经济区分检查是按真实采用日固定其63训练活跃尾约束，检查随后20会话实际损失/费用及cap现金相对GMV是否改善；这是已曝光路径诊断，不是新确认。若新独立窗口尾损改善延续且风险收益机会成本合理则当前结论可削弱；若优化只是追随旧极端点或低收益腿，则增强本实现失败解释。',P.KINDS[4]:'最小经济区分检查是只在实际采用日核拟合因子风险、残差协方差与真实cap/cash，分清投影变小是否被残差和资产行情抵消；不以描述beta主张因果。若新独立双15点源在同定义下因子风险下降同时转成净整体改善并胜价格GMV/各半/单腿才改变判断；若残差占主导则增强本实现失败解释。'}[D['kind']]
 decision+=' '+economic_check
 native=audit['native_scenarios'];dyn=[(key,z['dynamic_group_check']) for key,z in native.items() if z['dynamic_group_check']['applicable']];candidate_dyn=[(key,z) for key,z in dyn if key.startswith('information:')];assert len(candidate_dyn)==3 and all(z['implemented'] for _,z in candidate_dyn),'candidate actual group implementation absent'
 
 if D['kind']==P.KINDS[2]:
  assert state['unordered_selection_changes_between_ready_dates']>0,'rotation did not occur'
  for scenario in ('normal','cost','delay'):
   z=native['information:'+scenario]
   assert all(z['sources'][c]['new_signal_buy_orders']>0 and z['sources'][c]['positive_holding_days']>0 for c in (P.CN,P.MID)),'both rotation legs need real newbuy andholding'
   assert z['source_ready_execution_mechanism_dominant']['switches_between_positive_dates']>0,'no actual dominant rotation'
 if D['kind'] in (P.KINDS[1],P.KINDS[3],P.KINDS[4]):assert all(z['multi_asset_actual_holding_dates']>0 and len(z['actual_distinct_group_assets'])>=2 for _,z in candidate_dyn),'optimization actual group absent'
 participation='；'.join(key+f"新信号买{z['new_signal_buys']}笔/映射持有{z['positive_holding_dates']}日" for key,z in candidate_dyn)
 zeros=read_json(rp/'zero-holding-summary.json')['rows'];zz=[z for z in zeros if z['role']=='information' and z['positive_target_zero_holding_days']>0];zeronote='；'.join(z['scenario']+'/'+z['instrument']+f"正目标零仓{z['positive_target_zero_holding_days']}日："+str(z['positive_target_reason_days']) for z in zz) or '候选必要源载体无正目标零仓日'
 bad=v['bad_windows'].get('matched:normal',{});badnote=(bad.get('start','未知')+'—'+bad.get('end','未知')+'，主动日收益和'+pct(bad.get('sum_daily_active_returns',0)))
 cash='；'.join(r+'/'+p+f" {per(r,p)['sessions']}日现金{pct(per(r,p)['mean_cash_weight'])}" for r in ('information','matched','ten') for p in ('full_cohort','new_rule'))
 analysis={'hypothesis':D['formula']+' '+focus+' 精确历史variant分类及SHA见冻结计划，不宣称历史检索完整。','pnl_drivers':f"初始共同Base回退{initial}日，之后中途回退{interim}日；形成回退不等影响实仓日，残留持仓与政策贡献也不全归于信号。候选普通净年化"+pct(metric('information')['annual_return'])+'、新段净损益 '+top(per('information')['asset_pnl_cny'])+'。'+'；'.join(pnl)+'。净贡献已含费用，现金/风险缩放/整手/配置均可解释差值，未识别单一信息因果。','risk_and_regimes':'候选三景波动'+'/'.join(pct(metric('information',s)['annual_volatility']) for s in ('normal','cost','delay'))+'，回撤'+'/'.join(pct(metric('information',s)['max_drawdown']) for s in ('normal','cost','delay'))+'；对matched最差20日'+badnote+'，这是已曝光描述切片，非样本外。'+bestnote,'cost_and_exposure':'；'.join(fees)+'。'+cash+'。'+zeronote+'。原始零仓证据保存actual_openNAV/raw_open/目标整手及订单reason、该载体最近3实际成交日期，不能由首个正整手推全路径持仓。','controls_and_qualification':'；'.join(controls)+'。'+focus+'；原四门：'+'；'.join(gate_notes)+'。T+2原未另算有效事件/功效，不宣称通过。'+participation+'；动态组新买、实持、无序篮子和主导切换分列，不混独立事件；holding/new_trade按冻结经济角色声明，extra控制不入四门但决定机会成本。','decision':decision+f" 全部{len(roles)*3}原路径完成，ready{state['ready_days']}/fallback{state['fallback_days']}形成日、更新{state['selection_update_days']}、无序状态变化{state['unordered_selection_changes_between_ready_dates']}均非独立事件。保持原609/50000空仓/44Cov63/整手费用延迟合同，来源留存修订及容量缺口不称认证。"}
 write_json(rp/'analysis.json',analysis);write_json(rp/'current-judgment.json',{'decision':decision,'complete':res['descriptive_comparison_complete'],'kind':D['kind'],'original_full_candidate_replay_allowed':allowed,'strongest_static_by_scenario':best});print(json.dumps({'item':D['item_id'],'decision':decision,'candidate':{s:metric('information',s) for s in ('normal','cost','delay')},'gates':gate_notes},ensure_ascii=False))
