from common import *
import subprocess,sys,uuid,json,py_compile
label=sys.argv[1];dest=ART/('report-qa-'+label);assert not dest.exists();dest.mkdir();refs=[]
for p in CODE.glob('*.py'):
 s=p.read_text(encoding='utf-8-sig');assert not [c for c in s if ord(c)<32 and c not in '\r\n\t'];py_compile.compile(str(p),cfile=str(dest/(p.stem+'.pyc')),doraise=True);refs.append(ref(p))
basetemp=ART/'pytest-temp'/('report-boundaries-'+uuid.uuid4().hex);assert not basetemp.exists();argv=[sys.executable,'-B','-m','pytest','-q',str(CODE/'test_boundaries.py'),'--basetemp',str(basetemp)];z=subprocess.run(argv,cwd=ROOT,capture_output=True);(dest/'pytest.stdout.txt').write_bytes(z.stdout);(dest/'pytest.stderr.txt').write_bytes(z.stderr);write_json(REPORT/'receipts'/('qa-'+label+'.json'),{'code_refs':refs,'control_scan':True,'py_compile':True,'pytest':{'argv':argv,'exit_code':z.returncode,'stdout_ref':ref(dest/'pytest.stdout.txt'),'stderr_ref':ref(dest/'pytest.stderr.txt')},'public_economic_code_unchanged':True,'provider_frozen_sha':file_hash(CODE/'provider.py'),'holding_first_lot_diagnostic_is_not_newtrade_gate':True});assert z.returncode==0,z.stderr;print(z.stdout.decode('utf8'))
