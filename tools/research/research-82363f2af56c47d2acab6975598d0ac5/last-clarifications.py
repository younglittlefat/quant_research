from pathlib import Path
from datetime import datetime,timezone
import json,py_compile
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;C=R/'tools/research'/run
p=P/'candidates/AER245-05/interpretive-addendum.md';text=p.read_text(encoding='utf-8-sig');l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);tid='AER245-STYLE_ESTIMATED_CONTINUATION-DEVELOPMENT';old=l.status()['state']['trials'][tid]['reflection'];l.reflect({**old,'trial_id':tid,'explanation':text,'failure_boundary':text,'memory_application':old['memory_application']+' '+text,'learning_refs':old.get('learning_refs',[])+[session.reference(p)]})
q=P/'mechanism-summary.md';original=q.read_bytes();(P/'mechanism-summary-initial.md').write_bytes(original);updated=q.read_text(encoding='utf-8-sig').replace('实际首信号买入/首正持有','首成交买单的信号日/新规则段首正持有日').replace('实际信号买入和实际正持有','首成交买单的信号日和新规则段正持有');updated+='\n首次支持归档前日期标签澄清：first_buy_signal_date为首成交买单的信号日期，不是实际成交日期；first_positive_holding_date仅为新规则描述段的首正持有日，TEN可能延续先前旧仓，不能称首次买入。原初稿另存mechanism-summary-initial.md；原native audit保持，不重算。\n';q.write_text(updated,encoding='utf-8')
with (P/'README.md').open('a',encoding='utf-8') as f:f.write('\n收口工程错误追加：05解释附录中央关联首次尝试用conda run传多行-c参数，被conda在Python执行前拒绝（Support for scripts where arguments contain newlines not implemented）；0账户且未影响既有trial/复盘。原stdout/stderr05-interpretive-addendum保留，改用本脚本文件执行关联。机制摘要日期表头已在首次支持归档前澄清为“首成交买单的信号日/新规则段首正持有日”，旧初稿保留，TEN延续旧仓不等首次买入。最后代码扫描编译见qa-final-v2.json，先前53文件qa-final.json仍保存。\n')
files=sorted(C.glob('*.py'));bad=[];dest=A/'compile-final-v2';assert not dest.exists()
for x in files:
 raw=x.read_text(encoding='utf-8-sig');bad += [{'path':str(x),'index':i,'ord':ord(c)} for i,c in enumerate(raw) if ord(c)<32 and c not in '\n\r\t'];assert not bad;py_compile.compile(str(x),cfile=str(dest/(x.name+'.pyc')),doraise=True)
oldqa=read_json(P/'receipts/qa-final.json');write_json(P/'receipts/qa-final-v2.json',{**oldqa,'at':datetime.now(timezone.utc).isoformat(),'scanned_files':len(files),'control_characters':bad,'compile_dir':str(dest),'source_sha256':{x.name:file_hash(x) for x in files},'previous_qa_ref':session.reference(P/'receipts/qa-final.json'),'scope':'Final new prose/reflection script scan+compile before support archive; original passing3+4 tests read and reused, no retest or account rerun.'});print(json.dumps({'code_files':len(files),'scan_compile':'passed','private_tests_reused_passed':7,'05_appendix_reflection':'recorded','mechanism_dates':'clarified_before_first_support_freeze'}))
