from common import *
import json,pandas as pd
l=MySQLResearchLedger(LANE,workspace=ROOT)
def sign(g):return '三景均正' if all(x>0 for x in g) else '三景均负' if all(x<0 for x in g) else '三景变号或为零'
def fmt(g):return '/'.join(f'{100*x:+.3f}pp' for x in g)
with session.session_scope(l) as timer,timer.stage('economic_judgment_addenda'):
 for index,d in enumerate(read_json(ART/'frozen-designs.json')['definitions'],1):
  f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json');j=read_json(rp/'current-judgment.json');audit=read_json(rp/'mechanism-audit.json');rr=pd.read_parquet(f/'target-receipt-information.parquet')
  def metrics(role,s):return v['roles'][role+':'+s]['metrics']
  def gaps(role):return [metrics('information',s)['annual_return']-metrics(role,s)['annual_return'] for s in ('normal','cost','delay')]
  role_list=list(read_json(f/'providers-final.json'));static=read_json(ART/'private-role-map.json')['static'][d['kind']]
  exception='；'.join(role+'差'+fmt(gaps(role)) for role in static)
  primary='相对真实Base'+sign(gaps('deployed'))+'('+fmt(gaps('deployed'))+')；相对直接matched'+sign(gaps('matched'))+'('+fmt(gaps('matched'))+')。'
  if index==1:
   statement='本20日正DOM构成平均没有补回压缩机会损失，反而三景输Base与compress；相对equal普通/成本负、T+2正保留。只平均内部构成，d_t预算未平滑，cap后非DOM及总仓可能缩小。普通232成交对157、多费81.48、现金16.034%对9.299%，高成本省1055.71仍少0.316pp。实际已实现的科技/宽基/债净贡献损伤见原附注；完整target等于旧压缩，ready身份不同。'
   final={**j,'decision':statement+' '+primary+' 最小重开仅独立未曝光Base决策与原定义/原门未来证据，不以历史改记忆窗。原PIT/容量/未来资格缺口保留，不部署。','original_judgment_ref':ref(rp/'current-judgment.json'),'calibrated_addendum_ref':ref(rp/'economic-addendum.md')}
   write_json(rp/'current-judgment-addendum.json',final)
   continue
  if index==2:
   component='PB/PE相对PE组成'+sign(gaps('matched'))+'('+fmt(gaps('matched'))+')、相对PB组成'+sign(gaps('pb_only'))+'('+fmt(gaps('pb_only'))+')。'
   mechanism='加入PB组成未改善相对PE变化配置；相对PB单组成局部胜出不足以支持比值，本项三景均输事前固定各半、两单腿及TEN。'+component+' 这仅更新本共同21日组成变化定义，不声称历史曾否定所有估值家族。PB/PE不是真实ROE，聚合分母、成分和大小盘结构未被因果隔离。'
   reopen='仅在独立未曝光、相同共同日期和正finite估值源的未来预登记窗口检验本组成差；若要解释盈利能力，须先取得同口径聚合分母证据，不改变历史21日或选高符号。'
  elif index==3:
   component='沪深金额构成相对净融资流'+sign(gaps('matched'))+'('+fmt(gaps('matched'))+')、相对融券分子'+sign(gaps('short_only'))+'('+fmt(gaps('short_only'))+')。'
   mechanism='本构成比实现三景胜净融资流，但三景输事前动态融券分子信号；未胜更简单的分子控制，不把该控制计新候选。对Base普通/成本改善、T+2变差，不能称三景全负或用局部正差推进每日替代。'+component+' 普通新段对short_only的CN/RED净贡献分别少1706.83/1667.63元，三景对netfin费用均更高；这仅说明本精确净配置结果，不推外生制度因果。TEN须用本项9个中途fallback实际账，不借其它项固定收益。普通information/short_only的2021片段、2022净收益逐值相同（-3.86282432%/-0.32677149%），2023为8.11572024%/15.15883525%；分子控制优势集中在已曝光2023，全cohort4.159%不能当跨阶段稳健证据。'
   reopen='仅独立未曝光沪深同定义余额与原双载体的未来确认检验同20日构成符号；不以历史收益反转CN/红利映射，也不把构成变化当政策证据。'
  elif index==4:
   component='PMI相邻月变化相对PMI水平'+sign(gaps('matched'))+'('+fmt(gaps('matched'))+')。'
   mechanism='改用PMI相邻首发月改善恶化，没有改善相同钢铁/医疗载体的PMI水平配置，三景相对水平全负。候选仍三景胜固定各半及两行业单腿，不能把本项概括为所有配置比较均失败；但三景输TEN，对Base仅成本改善、普通/T+2变差，尚不支持每日替代。'+component+' 普通相对水平新段医疗贡献少3702.07元、钢铁多1438.94元，节费89.67元不足补回；月变化不是二阶加速，医疗名称也不保证防御属性。本结果只约束该首发月差映射，不外推宏观择时普遍无效。可能滞后价格及利润周期只是收益前动机假设，当前账户没有检验企业利润同步性；原review“旧PMI水平与利润不同步”不能当已证事实。组合择时相对固定配置有正差，但不支持改用月变化优于水平。pmi_initial只是冻结来源名，整体首发PIT缺口仍按原合同保留。'
   reopen='仅独立未来首发版本、相邻月和原45天陈旧上限的未曝光更新窗口检验同改善恶化规则；不能扩大年龄上限、换产业或按历史改PMI方向救收益。'
  else:
   component='份额周转比相对原volume分子'+sign(gaps('matched'))+'('+fmt(gaps('matched'))+')、相对份额规模'+sign(gaps('size_only'))+'('+fmt(gaps('size_only'))+')。'
   mechanism='加入份额分母未稳定改善同指数载体净配置：对原volume普通/成本为负、T+2小幅为正，且三景费用均增加。'+component+' 本窗matched完整609×44目标等于CN、size_only等于BROAD，实际parquet字节SHA分别相同；这两个组成控制没有验证动态双腿。候选537ready形成日选CN473/BROAD64，两腿真实新买/持有及1次主导切换确有实施。原matched3目标/1有效/65活动，1pp设计功效虽100%仍事件门失败，不能拿1次持仓切换替代事件门或宣称证据充分。canonical单位和共同20底层日只使比率可比，本固定bps账不能证明价差或真实冲击下降。'
   reopen='仅独立未曝光同指数双载体、同20日期和原单位链确认本净配置差；若要提出执行滑点命题，另需实际价差/深度和事前成本测量，不能从本账户推断。'
  valid=r['descriptive_comparison_complete'];groups=audit['predeclared_candidate_group_checks'];implemented=all(z and z['passed'] for z in groups.values())
  closing='本精确定义的必要经济/活动功效门未齐，原PIT/开盘容量/部署历史与未来资格缺口仍在；关闭本次每日替代推进，不关闭全部经济家族。' if not j['all_necessary_economic_passed'] or not j['original_full_candidate_replay_allowed'] else '现有经济及活动线索已保存；原PIT/容量/部署历史/独立未来资格缺口未齐，不据历史窗口直接替代每日部署。'
  if not valid:closing+=' 私有动态角色未实现，全部原账复盘保留且不计有效N，须不同经济问题补足。'
  pi=v['account_summary']['roles']['information:normal']['periods']['new_rule'];pm=v['account_summary']['roles']['matched:normal']['periods']['new_rule'];delta={c:pi['asset_pnl_cny'].get(c,0)-pm['asset_pnl_cny'].get(c,0) for c in set(pi['asset_pnl_cny'])|set(pm['asset_pnl_cny'])};topdelta='、'.join(c+f' {z:+.2f}元' for c,z in sorted(delta.items(),key=lambda t:-abs(t[1]))[:3]);a=v['roles']['information:normal'];b=v['roles']['matched:normal'];driver=f" 普通新段相对直接父净贡献差：{topdelta}；原生总费差{a['fees_cny']-b['fees_cny']:+.2f}元，成交{a['filled_orders']}对{b['filled_orders']}，平均现金{100*a['mean_cash_weight']:.3f}%对{100*b['mean_cash_weight']:.3f}%。净贡献已含费，只描述实际选择/cap/现金/费用共同结果，不能另扣费或单归因一个信号。"
  statement=mechanism+' '+primary+driver+' 强静态控制：'+exception+'。'+closing+' 最小重开：'+reopen
  first=int(rr.risk_ready.to_numpy().argmax());fallback=rr.loc[rr.base_fallback];blocks=[]
  for pos,row in fallback.iterrows():
   day=str(pd.Timestamp(row.formation_date).date())
   if not blocks or int(pos)!=blocks[-1]['last_pos']+1:blocks.append({'start':day,'end':day,'sessions':1,'last_pos':int(pos)})
   else:blocks[-1].update(end=day,sessions=blocks[-1]['sessions']+1,last_pos=int(pos))
  for z in blocks:z.pop('last_pos')
  fees=[]
  for s in ('normal','cost','delay'):
   a=v['roles']['information:'+s];b=v['roles']['matched:'+s];fees.append({'scenario':s,'candidate_fees_cny':a['fees_cny'],'matched_fees_gap_cny':a['fees_cny']-b['fees_cny'],'candidate_filled_orders':a['filled_orders'],'matched_filled_order_gap':a['filled_orders']-b['filled_orders'],'candidate_mean_cash_weight':a['mean_cash_weight'],'matched_mean_cash_gap_pp':100*(a['mean_cash_weight']-b['mean_cash_weight'])})
  payload={'original_review_ref':ref(rp/'review.md'),'original_judgment_ref':ref(rp/'current-judgment.json'),'decision':statement,'fallback_blocks':blocks,'initial_fallback_sessions':first,'interim_fallback_sessions':int(rr.base_fallback.sum()-first),'source_ready_formation_days':int(rr.risk_ready.sum()),'adoption_count':int(rr.selection_updated.sum()),'control_gaps_annual_pp':{role:[100*z for z in gaps(role)] for role in role_list if role!='information'},'fees_order_cash_to_direct_parent':fees,'candidate_group_checks':groups,'candidate_group_implemented':implemented,'descriptive_complete':valid,'no_account_replay':True,'extra_control_economic_gates_scope':'Originalthreshold descriptive comparisons; no new public hard gates. Formalfour onlyBase/matched normal/cost activity/difference/power.'}
  write_json(rp/'economic-addendum.json',payload)
  lines=['# '+d['item_id']+' 数值判断附注','',statement,'','形成回退：'+'；'.join(z['start']+'—'+z['end']+' '+str(z['sessions'])+'会话' for z in blocks)+f'；源ready {payload["source_ready_formation_days"]}日、采用更新{payload["adoption_count"]}，两者均非独立干预数。','', '两腿真实新信号买入、持仓及主导切换已按预声明实际实现，失败不能归于没有轮换。原目标事件/有效成交/功效仍按四门分别核，实际主导切换不可替代它们。' if implemented else '动态组未实现，全部原账和复盘保留、不计有效N。', '', '原review和冻结源码保持，当前附注按新SHA绑定同一中央反思，未重算账户。完整贡献、费用、现金和参与原件见原review/mechanism-audit；额外控制economic-gates是既有阈值的描述映射，不是新增公共硬门。']
  (rp/'economic-addendum.md').write_text(chr(10).join(lines)+chr(10),encoding='utf8',newline=chr(10))
  final={**j,'decision':statement,'original_judgment_ref':ref(rp/'current-judgment.json'),'calibrated_addendum_ref':ref(rp/'economic-addendum.md')};write_json(rp/'current-judgment-addendum.json',final)
  original=l.status()['state']['trials'][d['trial_id']]['reflection'];refs=[ref(rp/'economic-addendum.md'),ref(rp/'economic-addendum.json')]
  reflection={**original,'trial_id':d['trial_id'],'explanation':statement,'failure_boundary':closing,'next_action':reopen,'learning_refs':original.get('learning_refs',[])+refs}
  l.reflect(reflection);write_json(rp/'addendum-central-reflection.json',{'trial_id':d['trial_id'],'learning_refs':refs,'reflection':reflection})
  print(json.dumps({'item':d['item_id'],'addendum_ref':ref(rp/'economic-addendum.md'),'group_implemented':implemented,'complete':valid},ensure_ascii=False),flush=True)
