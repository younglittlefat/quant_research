from common import *
import sys,json
P=provider();d=read_json(ART/'frozen-designs.json')['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');a=read_json(rp/'analysis.json');roles=list(read_json(f/'providers-final.json'));judgments={P.KINDS[0]:'旧A210全球销售代理普通/成本输Base及fixed，本次地区构成问题只改变同20%叠加袖选择，若当前精确matched优势仍输fixed/TEN，就只保留地区构成相对全球方向的局部线索，不能改写旧全球信息收益失败或升级替代。',P.KINDS[1]:'旧249-03对fixed普通微胜而压力输的不稳定判断保留。本次以共同20已知日自身基差均值为新增部分；对绝对基差的三景增量与同池单腿/固定机会成本分别决定是否削弱自身均值恢复实现，价格迟报与NAV口径未排除。',P.KINDS[2]:'旧资金期限利差/资金报价ADV不能解释本波动状态。当前报价std与净变化方向是不同统计量，只有胜matched并胜同两债/TEN才支持新增波动信息；静态债券本身较好不证明波动择时。',P.KINDS[3]:'旧CN坏日行业条件损失未证明可交易保护；AER240保债核黄金负协方差也不证明债坏日均值。当前c-u对同63日无条件u的增量决定条件信息判断，固定GOLD10/TEN90和TEN决定配置机会成本。c可为负，不把相对条件均值提升称获利保险。',P.KINDS[4]:'旧绝对正趋势商品篮子虽胜固定篮子仍输TEN。本次最弱相对20价格选择不沿用绝对正门，以momentum/固定三商品/TEN判反转的增量与配置价值；若输更简单参照，只关闭此10%最弱规则，不否定所有商品机制。'}
years=[]
for s in ('normal','cost','delay'):
 for r in roles:
  row=v['roles'][r+':'+s];years.append(s+'/'+r+':'+','.join(y+'='+f'{x*100:.4f}%' for y,x in row['annual_regimes'].items()))
periods=[]
for r in roles:
 for p in ('full_cohort','new_rule'):
  z=v['account_summary']['roles'][r+':normal']['periods'][p];contrib=z['asset_pnl_cny'];periods.append(r+'/'+p+':'+str(z['sessions'])+'日净贡献'+','.join(c+'='+f'{x:+.2f}元' for c,x in sorted(contrib.items(),key=lambda x:-abs(x[1]))[:6]))
a['pnl_drivers']+=' 全cohort与新规则各自原账净贡献（费用已包含、未重复扣）：'+'；'.join(periods)+'.'
a['risk_and_regimes']+=' 全cohort按实际日历年净复合收益（2021为07-01后的片段，各分母不独立确认）：'+'；'.join(years)+'.'
yg={y:v['roles']['information:normal']['annual_regimes'][y]-v['roles']['matched:normal']['annual_regimes'][y] for y in v['roles']['information:normal']['annual_regimes']};bestyear=max(yg,key=yg.get);worstyear=min(yg,key=yg.get);a['risk_and_regimes']+=' 普通候选对matched年度净复合收益差（各年不可相加成全cohort年化差）：'+','.join(y+'='+f'{z*100:+.3f}pp' for y,z in yg.items())+'；最大增量在'+bestyear+'、最差在'+worstyear+'，'+('各年均正但仍是曝光历史。' if all(x>0 for x in yg.values()) else '有负年/零年，不能称跨阶段稳健。')
gaps=[v['roles']['information:'+z]['metrics']['annual_return']-v['roles']['matched:'+z]['metrics']['annual_return'] for z in ('normal','cost','delay')]
actual='三景相对matched增量均正，增强本精确信号相对该简单竞争规则的局部线索' if all(x>0 for x in gaps) else '三景相对matched增量均负，削弱本精确信号的局部价值' if all(x<0 for x in gaps) else '三景相对matched增量变号或为零，保持本实现对压力不稳定的判断'
a['decision']=a['decision'].replace('负结果削弱本实现、方向变号维持不稳定',actual)
a['decision']+=' 具体历史判断：'+judgments[d['kind']]
if d['kind'] in (P.KINDS[0],P.KINDS[3]):
 checks=read_json(rp/'mechanism-audit.json')['predeclared_candidate_group_checks'];a['controls_and_qualification']+=' 单一可选资产组以raw状态和实际持仓有无转换作实施判断；主导资产标签切换0不表示inactive。'+ ';'.join(z+':raw'+str(x['raw_selection_switches'])+'/实际有无'+str(x['actual_group_presence_switches'])+'/买'+str(x['new_buy_orders'])+'/实持'+str(x['positive_holding_dates']) for z,x in checks.items())
a['cost_and_exposure']+=' TEN只指本kind共享源/风险回退的原账户角色，包含Base预热及中途回退，不能叫全cohort纯债或搬用其他候选TEN。'
p=f/'original-parent-replay.json'
if p.exists():
 x=read_json(p);a['controls_and_qualification']+=' 直接父重放：同共同ready原公式maxgap='+str(x['original_formula_under_shared_ready_max_target_gap'])+'，exact='+str(x['original_formula_under_shared_ready_exact_equal'])+'；完整原目标maxgap='+str(x['original_complete_target_max_gap'])+'、原/新ready='+str(x['original_ready_days'])+'/'+str(x['new_ready_days'])+'、ready差日'+str(x['changed_ready_days'])+'；完整provider身份同一='+str(x['full_provider_identity_equal'])+'，旧完整prepare未执行；原注册provider与新matched对象原件分列，不能将数值近似当完整部署等价。'
write_json(rp/'analysis-detailed.json',a);print(json.dumps({'item':d['item_id'],'detailed_ref':ref(rp/'analysis-detailed.json')},ensure_ascii=False))
