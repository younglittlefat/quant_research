from common import *
import json,shutil
p=REPORT/'README.md';old=ART/'summary-before-archive-wording.md';assert not old.exists();shutil.copyfile(p,old)
a='原生各bundle异目录逐member SHA/manifest/609日权益账回读；所有支持来源/旧失败/目标/计划/报告/QA另NAS异目录回读。活跃session/计时/support或close日志不提前当作不可变引用；结束后独立12文件快照回读。'
b='原生各bundle已异目录逐member SHA/manifest/609日权益账回读。支持包、结案与闭合日志快照的完成状态及实际文件数以本轮[支持包回执](receipts/support-archive.json)、[结案回执](receipts/closeout.json)、[闭合日志回读](receipts/completed-close-log-readback.json)和[最终归档完成回执](receipts/archive-completion.json)为准；本摘要生成时后三项尚待收口，不预报快照数量。活跃session/计时/support或close日志不提前当作不可变引用。'
t=p.read_text(encoding='utf8');assert t.count(a)==1;p.write_text(t.replace(a,b),encoding='utf8',newline='\n')
r={'reason':'Replace premature archive completion/12-file wording with actual receipt-bound completion; economics/accounts/reviews unchanged.','before_ref':ref(old),'after_ref':ref(p)};write_json(REPORT/'receipts/summary-archive-wording.json',r);print(json.dumps(r,ensure_ascii=False))
