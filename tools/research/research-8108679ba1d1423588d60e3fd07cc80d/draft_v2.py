from common import *
import json, shutil
from decimal import Decimal
import pandas as pd
from quant_research.adapters.central import CentralStore
v=read_json(ART/'draft-definitions-v1.json')
D=v['definitions']
D[0]['formula']=D[0]['formula'].replace('不是负部平方、中心化Cov','平方同时惩罚正负偏离，并非只惩罚损失；不是负部平方、中心化Cov')
D[1]['history']='精确AER253-05原反转与momentum保留，原负结果不改判未实施。AER248-02在同一个63窗内带截距行业对CN回归，选其窗内最后20残差总和/63残差标准差；不是前63训练后20误差。AER245-05才是非重叠前63训练、后20残差累计的MID/RED对CN配置。本项借用已知分段投影族，改为三商品共同代理及负偏离修复方向，known price-projection family variant，不以换载体证明首创。A196-11实物商品与生产企业的利润传导是商品与生产企业敞口映射，不能证明本项残差为利润意外。'
D[2]['formula']=D[2]['formula'].replace('s=y10-y5（pp）；information s_last-s_first<0','原有限报价小数位仅1或2位，y5/y10使用Decimal(str(value))保留原报价十进制精确算术，不额外舍入或加容忍带。s=y10-y5（pp）；information s_last-s_first<0').replace('matched y10_last-y10_first<0=>同10/90，否则TEN','matched名义10y也用同一Decimal差分口径，y10_last-y10_first<0=>同10/90，否则TEN；真实相同坡度/零变化选TEN，平行移位不会被四次浮点相减伪触发')
D[3]['formula']=D[3]['formula'].replace('每20采用','information/AR matched/price在每个共同ready的T收盘均采用最新统计，静态参照保持固定').replace('这只是上市ETF滞后投影，可含FX/NAV迟报','这是T收盘预测下一会话close-to-close相对收益的排序代理；T+1开盘无法取得其中已经发生的隔夜部分，T+2是原额外执行延迟压力，不能称捕获全部预测价差。只是上市ETF滞后投影，可含FX/NAV迟报')
D[3]['history']='A196-11原文标题为“实物商品与生产企业的利润传导”，A196-12为“下跌共振变化后的分散化价值”（63窗相关性分散化）；两者均不是跨境休市、拥挤或本项滞后信息模型的精确先例，撤回v1对应误读。AER247-02两地GMV与AER249-05 FX调整趋势属于不同统计量的跨市场配置既有族。本项问题为单会话滞后响应在下一会话执行下的相对排序，以相对价差自身AR及raw相对趋势作直接竞争统计量；known cross-market pricing family variant，非全历史新颖认证。'
D[4]['formula']=D[4]['formula'].replace('该为不同净流竞争统计量，不宣称删除机制纯控','该为不同净流竞争统计量，不宣称删除机制纯控，也不是A196-06完整资产映射及配置的精确复刻')
v['shared']=v['shared'].replace('首次共同ready为t0，每t0+20k采用raw，更新日失格置pending、下个ready采用当时统计、原相位不改','01/02/03/05首次共同ready为t0，每t0+20k采用raw，更新日失格置pending、下个ready采用当时统计、原相位不改；04动态information/AR matched/price在共同ready时每日采用最新信号，失败仍共同Base回退，静态角色始终固定预算')
store=CentralStore(); history=[]
reasons={
 'reports/research-e87a2cf51dde4757a8f79d6aca273019/candidates/AER248-02/plan.md':'同63内回归及最后20残差/std；纠正v1时段误读',
 'reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-05/plan.md':'非重叠前63回归、后20残差累计；02分段投影族近邻',
 'reports/second-pass-v1/items/A196-11.md':'实物商品与生产企业利润传导；撤回跨境休市误读',
 'reports/second-pass-v1/items/A196-12.md':'下跌共振变化后分散化；撤回跨境拥挤误读',
 'reports/second-pass-v1/items/A196-06.md':'原融资净流精确映射；本项matched只竞争净流统计量'
}
for name, relevance in reasons.items():
 p=ROOT/name; sha=file_hash(p); dst=ART/'history-corrections-v2'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(sha),dst);assert file_hash(dst)==sha
 body=dst.read_text(encoding='utf8');history.append({'original_ref':ref(p),'restored_ref':ref(dst),'characters_read':len(body),'relevance':relevance})
write_json(ART/'history-corrections-v2.json',{'originals':history,'candidate_targets_or_returns_computed':False})
m=read_json(ART/'margin-clock-age10.json');rows=m['rows'];cohort=[r for r in rows if '2021-07-01'<=r['date']<='2023-12-29'];assert len(rows)==1222 and m['valid_days']==1207 and len(cohort)==609 and sum(r['source_ready83_age10'] for r in cohort)==600
tr=pd.read_parquet(ART/'restored-originals/treasury.parquet');ma=pd.read_parquet(ART/'restored-originals/margin.parquet')
precision={col:sorted({max(0,-Decimal(str(x)).as_tuple().exponent) for x in tr[col].dropna()}) for col in ['y5_nominal','y10_nominal']}
assert all(x==[1,2] for x in precision.values())
audit={'margin':{'table_records':len(ma),'all_decision_sessions':len(rows),'all_ready_age10':m['valid_days'],'cohort_decision_sessions':len(cohort),'cohort_ready_age10':sum(r['source_ready83_age10'] for r in cohort),'basis':'83 distinct known underlying source dates, original two-mainland-session clock and age10; age7 v1 retained, superseded for draft readiness'},'treasury':{'table_records':len(tr),'finite_nominal_decimal_precision':precision,'numeric_rule':'Decimal(str(value)); exact slope change, no tolerance, zero TEN'},'original_margin_ref':ref(ART/'margin-clock-age10.json'),'v1_ref':ref(ART/'draft-source-audit.json'),'candidate_targets_or_returns_computed':False}
write_json(ART/'draft-source-audit-v2.json',audit)
v['source_refs']+=[ref(ART/'draft-source-audit-v2.json'),ref(ART/'history-corrections-v2.json'),ref(ART/'broad-history-summary.json')]
v['version']=2;v['parent_feedback']='04 daily; correct A19611/12,24802/24505; Decimal03; margin1222/1207 and609/600; v1 immutable'
write_json(ART/'draft-definitions-v2.json',v)
lines=['# AER254 五项完整方向草案v2（目标/收益前待审）','',v['shared'],'']
for i,d in enumerate(D,1):
 lines+=['## %02d. %s'%(i,d['name']),'','配置分类：'+d['allocation'],'','公式/时点/角色/参与及回退：'+d['formula'],'','经济问题：'+d['hypothesis'],'','历史与分类：'+d['history'],'','失败与最小重开证据：'+d['falsifier'],'']
lines+=['来源实际审计：融资原表2840行、Treasury原表3422行，原表行数不当独立发布或判定会话。融资10日原口径全1222判定会话/1207 ready，同本轮609形成会话/600 source-ready；v1额外7日599保留但不采用。44收益列/42报价码/36准入交集分列，9直接载体609观测0收益缺失，能化/豆粕原准入547/588日，其余609；63/64/83源前缀547/546/527日和最终risk-ready及采用/目标事件分列。US nominal原报价1/2位小数，Decimal精确符号不加阈值。TEN一手最大12450.20元，riskcap后资本整手按冻结new_trade和holding不同语义核；最终原账必须真实参与。','', '必要历史原文（NAS异目录回读校验完整）：']
for x in history:lines+=['- '+x['relevance']+'；'+json.dumps(x['restored_ref'],ensure_ascii=False)]
lines+=['','全部来源及有界中央检索回执：'+json.dumps(v['source_refs'],ensure_ascii=False),'','当前仍0候选目标/收益，v1保留，v2待父统一审读授权。']
(REPORT/'plan-draft-v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'draft':ref(REPORT/'plan-draft-v2.md'),'definitions':ref(ART/'draft-definitions-v2.json'),'source_audit':ref(ART/'draft-source-audit-v2.json'),'history_corrections':ref(ART/'history-corrections-v2.json')},ensure_ascii=False))
