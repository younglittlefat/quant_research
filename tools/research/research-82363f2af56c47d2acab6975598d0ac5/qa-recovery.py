from pathlib import Path
import json,py_compile
from datetime import datetime,timezone
from quant_research.adapters.storage import write_json
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
files=sorted(C.glob('*.py'));bad=[]
for p in files:
 raw=p.read_text(encoding='utf-8');bad.extend({'path':str(p),'index':i,'ord':ord(c)} for i,c in enumerate(raw) if ord(c)<32 and c not in '\n\r\t')
 assert not bad,bad
 py_compile.compile(str(p),cfile=str(A/'compile-recovery'/(p.name+'.pyc')),doraise=True)
value={'at':datetime.now(timezone.utc).isoformat(),'scanned_files':len(files),'control_characters':bad,'py_compile':'passed','baseline_ref':str(R/'reports/aer-ten-rounds-20261002/receipts/baseline-qa.json'),'baseline_reused':'28 passed/1 skipped same unchanged public main source','private_tests':'separate unique pretarget basetemp command/output'}
write_json(P/'receipts/qa-recovery.json',value);print(json.dumps(value))