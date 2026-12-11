from common import *
import json,sys,py_compile,subprocess
from datetime import datetime,timezone
label=sys.argv[1];folder=ART/('compile-'+label);assert not folder.exists();folder.mkdir();files=list(CODE.glob('*.py'));rows=[]
for p in files:
 text=p.read_text(encoding='utf8');bad=[(i,ord(c)) for i,c in enumerate(text) if ord(c)<32 and c not in '\n\r\t'];assert not bad,(p,bad);py_compile.compile(str(p),cfile=str(folder/(p.stem+'.pyc')),doraise=True);rows.append(ref(p))
write_json(REPORT/'receipts'/('qa-'+label+'.json'),{'utc':datetime.now(timezone.utc).isoformat(),'control_scan_passed':True,'py_compile_passed':True,'source_refs':rows,'compile_dir':str(folder),'public_tests_reused':'unchanged public economic version base4083ac767fc50d8f22d9c63ea3c16024df2f5bc4 inherits28passed/1skipped; unchanged public','tests_separate_command':True});print(json.dumps({'files':len(rows),'scan_compile':'passed'}))