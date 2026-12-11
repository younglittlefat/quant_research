from common import *
import json,shutil,py_compile
p=CODE/'zero_precision_v3.py';shutil.copyfile(p,ART/'zero_precision_template_before_header_v3.py');s=p.read_text(encoding='utf8').replace('精度附注v2','精度附注v3');p.write_text(s,encoding='utf8',newline='\n')
p=CODE/'finalize.py';s=p.read_text(encoding='utf8');needle="'每项先完整复盘再下一账户"
addition="'03在546个ready形成日中地产正目标506日、银行40日，28次计划更新仅4次真实选择变化；14原目标事件还包含风险缩放，不等14次SHIBOR择时。reverse普通0.907%/成本-1.196%虽高于Base，T2-1.388%仍低；相对bank仅+0.331/+0.253/-0.072pp且三景费用均高，保留为反向控制，不收益后转新候选或稳定信号。TEN新段-25.78元是退出净费用，不称新规则持仓利润。', '', "
s=s.replace(needle,addition+needle).replace('所有账户原件、源码/来源/失败/QA/计划/复盘按NAS异目录实际SHA核验。','02精度附注首次record_delivery与主batch同session写入竞争，publication head changed日志/已build原件保留；主串行经济比较结束后刷新head复用原review登记，账户不重建，最终reflection/delivery核指精确附注。零仓所有日与正目标子集明确分母；最近3实际成交日期按全native历史补核，旧按新信号期的日期字段另留。所有账户原件、源码/来源/失败/QA/计划/复盘按NAS异目录实际SHA核验。')
p.write_text(s,encoding='utf8',newline='\n')
for p in [CODE/'zero_precision_v3.py',CODE/'finalize.py',CODE/'final_precision_register.py']:py_compile.compile(str(p),cfile=str(ART/(p.stem+'.finish-chain-ready.pyc')),doraise=True)
print('serialized finish templates ready, no central operation')
