from common import *
import py_compile
p=CODE/'finalize.py';s=p.read_text(encoding='utf8');old="f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'));collect(read_json(f/'evaluation/accounts.json'))";new=old+"\n   if (f/'exact-original-parent-replay.json').exists():collect(read_json(f/'exact-original-parent-replay.json'))\n   if (f/'base-gold-zero-source.json').exists():collect(read_json(f/'base-gold-zero-source.json'))";s=s.replace(old,new);p.write_text(s,encoding='utf8',newline='\n');py_compile.compile(str(p),cfile=str(ART/'finalize.dependencies-ready.pyc'),doraise=True)
D=read_json(ART/'active-designs.json');lines=['# AER250 最终有效冻结计划索引','','原plan/v1/v2与原型SHA保留，02零账户资本失败的修订由父收益前实际审读批准；本索引指最终有效公式，不修改原冻结文件。','']
for d in D['definitions']:
 lines+=['## '+d['item_id']+' '+d['name'],'',d['formula'],'','假设：'+d['hypothesis'],'','历史边界：'+d['history'],'','角色配置原件：'+str(ART/'candidates'/d['item_id']/'providers-final.json'),'']
lines+=['12目标/有效事件、42活动、1pp80%功效/收益Sharpe风险门与PIT/容量/未来252均不变；额外controls解释经济机会成本，控制/情景/修复不增N。03/05 pending只补错过计划更新日，非更新日fallback不重选。实际行情/费用/风险/账户模型全沿公共合同。','', '03/05实际轮换、01真正预算pair、02最终一手、04原父目标重放、05实际条件分母均有独立原件；源状态/形成/目标事件/有效成交/主导切换不混为同一个数量。']
(REPORT/'plan-final-effective-v3.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n');print('final effective plan index saved and replay dependency included in source readback')
