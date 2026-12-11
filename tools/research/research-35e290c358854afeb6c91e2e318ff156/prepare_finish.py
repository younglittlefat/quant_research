from common import *
p=CODE/'finalize.py';s=p.read_text(encoding='utf8').replace("else 'current-judgment.json'))", "else 'current-judgment-adopted.json' if (rp/'current-judgment-adopted.json').exists() else 'current-judgment.json'))")
s=s.replace("else '')+'、[机制原账审计]", "else '')+('、[采用估计附注]('+entry+'adopted-objective-addendum.md)' if (REPORT/entry/'adopted-objective-addendum.md').exists() else '')+'、[机制原账审计]")
s=s.replace('8项关键边界测试通过','8项核心边界和2项共同端点/角色映射测试通过')
s=s.replace('bootstrap原record层级错误保留、v2核前驱中央completed5/5/5和0lease/pending。','bootstrap原record层级错误源与v2纠正回执保留、v2核前驱中央completed5/5/5和0lease/pending；首次未单独保存原CLI日志，工具输出与未知精确阶段时长不冒称原SHA磁盘日志。')
s=s.replace('所有来源、冻结字节、失败、账户/复盘与QA NAS异目录完整核。','所有既有来源、冻结字节、失败原件、账户/复盘与QA NAS异目录完整核。03聊天总94误称起始已更正；正式原文始终按receipt为85起始+9中途。')
p.write_text(s,encoding='utf8',newline='\n')
