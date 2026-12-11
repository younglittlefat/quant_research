from common import *
import json
parts=[]
for item in ('AER248-04','AER248-05'):
 a=read_json(REPORT/'candidates'/item/'required-leg-zero-holding-summary.json');rows=[x for x in a['rows'] if x['instrument']=='511260.SH'];text=[]
 for role in ('information','matched'):
  rr=[x for x in rows if x['role']==role];text.append(role+' TEN按普通/成本/延迟零持仓'+'/'.join(str(x['zero_holding_days']) for x in rr)+'日，零持仓日中的正目标日'+'/'.join(str(x['zero_holding_days_with_positive_target']) for x in rr)+'日，全部经真实开盘NAV/原价整手取零，无unresolved')
 cn=[x for x in a['rows'] if x['instrument']=='159919.SZ'];assert all(x['zero_holding_days']==0 for x in cn);parts.append(item+'：'+'；'.join(text)+'；CN两角色在新规则545/545/544日全程实持。见[必要腿附注](candidates/'+item+'/required-leg-zero-holding-addendum.md)与[原账汇总](candidates/'+item+'/required-leg-zero-holding-summary.json)。')
parts += ['QA覆盖明确分列：[原provider的6个数值/状态边界测试，与v3修订的真实目标/整手/417前缀/原生三情景](receipts/qa-provider-coverage.json)。没有声称6项测试覆盖v3全代码。工程准备时点见[原始缺口](receipts/analysis-preparation-timing.json)：私有复盘/机制角色映射在01账户之后适配，扫描编译后才执行；经济provider与原生评价器在01账户之前冻结。']
p=REPORT/'README.md';s=p.read_text(encoding='utf8');assert 'QA覆盖明确分列' not in s;p.write_text(s+'\n\n'+'\n\n'.join(parts)+'\n',encoding='utf8');write_json(REPORT/'receipts/summary-precision-applied.json',{'readme_ref':ref(p),'ERC_real_RC':True,'ordered_vs_unordered_selection':True,'native_basket_vs_dominant_vs_events':True,'industry_gap_reasons_native':True,'required_leg_gap_floor_native':True,'zero_holding_subset_denominator_clear':True,'private_provider_vs_v3_coverage_clear':True,'original_preparation_gap_preserved':True});print(json.dumps({'precision_applied':True,'readme_ref':ref(p)}))
