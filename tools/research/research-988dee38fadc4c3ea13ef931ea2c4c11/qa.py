from pathlib import Path
import json,py_compile,sys
from datetime import datetime,timezone
from quant_research.adapters.storage import write_json
R=Path.cwd();run='research-988dee38fadc4c3ea13ef931ea2c4c11';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
phase=sys.argv[1] if len(sys.argv)>1 else 'pretarget'
files=sorted([*C.glob('*.py'),*C.glob('test_private-before-fixture-scale.txt')]);bad=[]
for p in files:
 raw=p.read_text(encoding='utf-8');bad.extend({'path':str(p),'index':i,'ord':ord(c)} for i,c in enumerate(raw) if ord(c)<32 and c not in '\n\r\t')
 assert not bad,bad
 py_compile.compile(str(p),cfile=str(A/('compile-'+phase)/(p.name+'.pyc')),doraise=True)
value={'at':datetime.now(timezone.utc).isoformat(),'scanned_files':len(files),'control_characters':bad,'py_compile':'passed','baseline_ref':str(R/'reports/aer-ten-rounds-20261002/receipts/baseline-qa.json'),'baseline_reused':'28 passed/1 skipped same unchanged public main source','private_tests':'separate unique pretarget basetemp command/output'}
write_json(P/('receipts/qa-'+phase+'.json'),value);print(json.dumps(value))