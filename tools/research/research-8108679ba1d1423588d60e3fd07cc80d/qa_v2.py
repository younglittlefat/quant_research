from common import *
import json,py_compile,uuid,subprocess,sys
P=provider();l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('private_controlchar_compile_and_boundary_tests_before_accounts'):
 bad=[];compiled=[];qa=ART/'qa-before-first-account-v2';qa.mkdir(exist_ok=True)
 for p in CODE.glob('*.py'):
  s=p.read_text(encoding='utf-8-sig');bad.extend({'path':str(p),'position':j,'ord':ord(c)} for j,c in enumerate(s) if ord(c)<32 and c not in '\r\n\t');py_compile.compile(str(p),cfile=str(qa/(p.stem+'.pyc')),doraise=True);compiled.append(ref(p))
 assert not bad,bad
 spec=load('aer254_analysis_check',CODE/'analyze.py');assert set(spec.NOTES)==set(P.KINDS);m=read_json(ART/'private-role-map.json');assert all(tuple(m['roles'][k])==P.ROLES[k] and set(m['per_role_empty_or_holding_reasons'][k])==set(P.ROLES[k]) for k in P.KINDS)
 basetemp=ART/'pytest-temp'/('boundaries-'+uuid.uuid4().hex);assert not basetemp.exists();argv=[sys.executable,'-B','-m','pytest','-q',str(CODE/'test_boundaries.py'),'--basetemp',str(basetemp)];z=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,encoding='utf8');(qa/'pytest.stdout.txt').write_text(z.stdout,encoding='utf8');(qa/'pytest.stderr.txt').write_text(z.stderr,encoding='utf8');r={'control_character_violations':bad,'compiled':compiled,'analysis_kind_maps_complete':True,'per_role_reasons_complete':True,'pytest':{'argv':argv,'exit_code':z.returncode,'stdout_ref':ref(qa/'pytest.stdout.txt'),'stderr_ref':ref(qa/'pytest.stderr.txt')},'public_economic_code_changed':False,'inherited_baseline':'main470ba83cf226b07cdd92bb43a9f7545a9fa3f514 public28passed/1skipped, no unnecessary rerun','candidate_accounts':0};write_json(REPORT/'receipts/qa-before-first-account-v2.json',r);print(z.stdout);assert z.returncode==0,z.stderr
