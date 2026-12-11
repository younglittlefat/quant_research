"""Six focused review sections for every current mechanism/role."""
from common import *
import sys,json
D=read_json(ART/'frozen-designs.json')['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';rp=REPORT/'candidates'/D['item_id'];P=provider();assert D['kind'] in P.KINDS
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_analysis'):
 v=read_json(out/'development-review.json');res=read_json(out/'result.json');audit=read_json(rp/'mechanism-audit.json');roles=list(read_json(f/'providers-final.json'));assert len(v['roles'])==len(roles)*3==len(read_json(out/'accounts.json'))
 def pct(x):return f'{x*100:.3f}%'
 def pp(x):return f'{x*100:+.3f}pp'
 def metric(r,s='normal'):return v['roles'][r+':'+s]['metrics']
 def period(r,p='new_rule'):return v['account_summary']['roles'][r+':normal']['periods'][p]
 def top(x):return '、'.join(c+f' {z:+.2f}元' for c,z in sorted(x.items(),key=lambda t:-abs(t[1]))[:5])
 controls=[];pnl=[];cash=[]
 for r in roles:
  if r=='information':continue
  a=[]
  for s in ('normal','cost','delay'):
   i,j=metric('information',s),metric(r,s);a.append(s+'收益/波动/回撤幅度差'+pp(i['annual_return']-j['annual_return'])+'/'+pp(i['annual_volatility']-j['annual_volatility'])+'/'+pp(abs(i['max_drawdown'])-abs(j['max_drawdown'])))
  controls.append(r+'：'+'；'.join(a));i,j=period('information'),period(r);delta={c:i['asset_pnl_cny'].get(c,0)-j['asset_pnl_cny'].get(c,0) for c in set(i['asset_pnl_cny'])|set(j['asset_pnl_cny'])};pnl.append(r+'新段净贡献差 '+top(delta))
 for r in ('information','matched','ten'):
  for p in ('full_cohort','new_rule'):
   z=period(r,p);cash.append(r+'/'+p+f"共{z['sessions']}日、现金{pct(z['mean_cash_weight'])}")
 gates=[]
 for k,g in res['gates'].items():
  e=g['evidence'];p=e['power_planning'];gates.append(k+f"目标{e['interventions']}、有效{e['effective_interventions']}、活动{e['active_days']}日、1pp功效"+(pct(p['power_for_1pp']) if p['power_for_1pp'] is not None else '不可估')+'、passed='+str(g['passed']))
 formal_allowed=bool(res['full_candidate_replay_allowed']);decision='本式原development门允许下一阶段，但尚无每日部署替代资格。' if formal_allowed else '本式原development资格未过，不允许正式下一阶段或替代每日部署。'
 bad=v['bad_windows']['matched:normal'];ii=v['roles']['information:normal'];state=audit['raw_formation']['role_states']['information'];dynamic={k:z['dynamic_group_check'] for k,z in audit['native_scenarios'].items() if z['dynamic_group_check']['applicable']};zeros=read_json(rp/'zero-holding-summary.json')['rows'];tenzeros=[z for z in zeros if z['role']=='information' and z['instrument']==P.TEN]
 focus={P.KINDS[0]:'首样本权重固定只估一次，同日风险缩放仍变；matched是旧rollingERC，停止估计不自动使真实费用降低，需相对固定20/60/20与纯TEN及黄金机会成本判断。',P.KINDS[1]:'PE使用各自当时252观测含最新值，MID后的原生股数与总收益分拆处理保留；收益差不能证明未来盈利预测。',P.KINDS[2]:'迟报同日NAV相对基差选择，与159919和510300两个单腿以及各半比较，收益若仅因偏向单一更好载体则不是基差信号因果。',P.KINDS[3]:'21个不同底层日实际利率pp差分，负利率合法；判断黄金无息机会成本的小袖，相对无条件黄金10%与纯TEN，非中国CPI代理。',P.KINDS[4]:'CN/HK20真实经济收益同区间，两端FX各自当时cutoff/7天；CNH/USD异步币值代理残余仍在，相对raw、两单腿和各半才谈信号增量。'}[D['kind']]
 specific=[]
 for s in ('normal','cost','delay'):
  i,j=v['roles']['information:'+s],v['roles']['matched:'+s];ten=metric('ten',s);im=metric('information',s)
  specific.append(s+f"候选/最近机制费{i['fees_cny']:.2f}/{j['fees_cny']:.2f}元，实际费用变化{i['fees_cny']-j['fees_cny']:+.2f}元，净年化差{pp(im['annual_return']-j['metrics']['annual_return'])}；对TEN收益差{pp(im['annual_return']-ten['annual_return'])}、波动差{pp(im['annual_volatility']-ten['annual_volatility'])}、回撤幅度差{pp(abs(im['max_drawdown'])-abs(ten['max_drawdown']))}")
 oldjudgment={P.KINDS[0]:'本证据检验AER248动态估计尚无强静态机会成本优势的判断：仅停止滚动ERC，费用能否下降须由上述原账逐景验证；初始样本不估为长期稳定参数。当前TEN相对结果见上述实际差值，增量解释以实账为限；不因结构分散而升级旧边界，不能把初始权重持有当部署改进。',P.KINDS[1]:'对A19603跨指数rawPE不具可比性且净负的旧判断，本式以各自252已知历史校准重新测试；真实选择状态与控制结果决定有没有线索。当前与单MID/CN及固定各半实际结果见逐景差值；未经全部必要参照验证，不能将内地大小盘偏向解释为估值补偿，旧否定范围仍为各精确式。',P.KINDS[2]:'A19610已同日NAV配价、普通+0.96pp和正毛主动的旧线索未被称作旧错。当前同沪深300载体内选择的单腿/各半证据见逐景差值与真实无序篮子变化，是否存在选择增量以此原账为限；盈亏仍含原生跟踪差与费用，不能宣称套利。',P.KINDS[3]:'A19604跨中国实物族的美国breakeven迁移负结果，不能由本黄金实际利率通道倒推修复。当前对无条件10%黄金与TEN的实际结果见逐景差值，时点选择的机会成本判断据本式实账；负实际利率未被剔除，黄金仍非CPI代理。',P.KINDS[4]:'A19607地域FX映射失败与AER23805港股价量分歧失败，使新方向需同端点货币代理证据。当前对未减FX的raw、两固定单腿/各半结果见实际逐景差值，CNH代理能否改善选边必须受这些实账约束；不能把长期单侧押注或假期端点变化当独立信息。'}[D['kind']]
 strongest=max((r for r in roles if r not in ('deployed','information','matched')),key=lambda r:metric(r)['annual_return']);strong_evidence='普通最强事前静态控制为'+strongest+'，其普通/成本/延迟年化收益为'+'/'.join(pct(metric(strongest,s)['annual_return']) for s in ('normal','cost','delay'))+'，对应候选差为'+'/'.join(pp(metric('information',s)['annual_return']-metric(strongest,s)['annual_return']) for s in ('normal','cost','delay'))+'；该普通排序为描述，全部事前控制仍同时保留，不收益后选弱参照。'
 gaps=[metric('information',s)['annual_return']-metric('matched',s)['annual_return'] for s in ('normal','cost','delay')];ten_gaps=[metric('information',s)['annual_return']-metric('ten',s)['annual_return'] for s in ('normal','cost','delay')];fees=[v['roles']['information:'+s]['fees_cny']-v['roles']['matched:'+s]['fees_cny'] for s in ('normal','cost','delay')]
 actual=('相对最近控制三个净年化差全负，削弱本次新增实施/信息假设。' if all(x<0 for x in gaps) else '相对最近控制三个净年化差全正，增强本式有限描述性增量线索，旧精确定义失败未被倒推修复。' if all(x>0 for x in gaps) else '相对最近控制净年化差随情景变号或为零，削弱本式稳定增量假设。')+('相对TEN三个净年化差全负，增强既有简单国债机会成本必须保留、复杂分担/选时尚未形成稳定替代的判断。' if all(x<0 for x in ten_gaps) else '相对TEN仍须结合三景真实波动/回撤和全部单腿参照，不据单景领先扩大旧否定范围。')+('原生费用三景均下降，但不能把省费等同信息收益。' if all(x<0 for x in fees) else '原生费用并非三景全下降，不能预断言停止更新或调整来源降低实现费用。')
 decision += actual+' '+oldjudgment+' '+strong_evidence+' '+'；'.join(specific)+' 最小未决检查须先满足原development目标/有效活动/功效/收益风险与Sharpe条件，才有资格走正式下一阶段；补首发PIT/开盘容量及未来预先登记252新日确认均不能替代前置资格。保持精确公式，以真实订单核整手/冷却暴露，不重跑已曝光窗调阈值。'
 interim=state['fallback_days']-63;fallback_note=f'本式初始63个会话共同fallback以后，中途另有{interim}个形成日共同回退Base；新规则段的原生净贡献包含回退Base及后续残留持仓/冷却影响，不能全归于本式信息。形成回退日数不等于影响实仓/贡献日数。源ready新买单独按非fallback signal_date统计，全新段无序篮子/主导描述仍可含回退Base。'
 analysis={'hypothesis':D['formula']+' 精确历史引用与known-family variant边界见冻结计划。'+focus,'pnl_drivers':fallback_note+'候选普通净年化'+pct(metric('information')['annual_return'])+'；新规则实际净损益 '+top(period('information')['asset_pnl_cny'])+'。'+'；'.join(pnl)+'。原生净贡献已含费用，统一风险缩放/现金/整手/配置均可能解释差值，不识别单一信息因果。','risk_and_regimes':'普通波动/回撤'+pct(metric('information')['annual_volatility'])+'/'+pct(metric('information')['max_drawdown'])+'；对matched最差20日'+bad['start']+'—'+bad['end']+'主动日收益和'+pct(bad['sum_daily_active_returns'])+'，属于已曝光历史，非新独立验证。各控制风险见表及差值。','cost_and_exposure':'；'.join(cash)+f"。普通成交{ii['filled_orders']}笔、总费用{ii['fees_cny']:.2f}元，已含最低费和不利滑点。TEN逐情景正目标零持仓/原因："+json.dumps([{k:z[k] for k in ('scenario','positive_target_zero_holding_days','reason_days')} for z in tenzeros],ensure_ascii=False)+'；风险封顶后实际openNAV/rawprice整数手与最近3实际成交日期反向冷却原政策逐账核验，不把无仓自动归为现金拒单。','controls_and_qualification':'；'.join(controls)+'。原科学门：'+'；'.join(gates)+'。T+2原流程没有另算有效事件/功效。动态组实际新买/正持仓：'+json.dumps(dynamic,ensure_ascii=False)+'；静态holding与旧ERCmatched new_trade原声明保持。source发布/形成状态、目标事件、有效成交、无序篮子/主导变化分列于mechanism-audit与原nativev2摘要，extra控制不入四门聚合但决定经济机会成本。','decision':decision+f"候选ready{state['ready_days']}日/fallback{state['fallback_days']}日、内部选择更新{state['selection_update_days']}次、无序选择变化{state['unordered_selection_changes_between_ready_dates']}次，不等于独立事件或功效。全部{len(roles)*3}角色路径完成且审读，原5万元/full44Cov63/maxgross1/100整手/费用/收益风险/12事件42活动1pp80/PIT开盘容量/未来252新日确认保持。旧609日已曝光，留存修订版和部署历史等价性缺口不冒称修复；只以新事前独立且来源合格观察重开精确定义。"}
 write_json(rp/'analysis.json',analysis);write_json(rp/'current-judgment.json',{'decision':decision,'complete':res['descriptive_comparison_complete'],'kind':D['kind'],'original_full_candidate_replay_allowed':formal_allowed});print(json.dumps({'item':D['item_id'],'decision':decision,'candidate':{s:metric('information',s) for s in ('normal','cost','delay')},'gates':gates},ensure_ascii=False))
