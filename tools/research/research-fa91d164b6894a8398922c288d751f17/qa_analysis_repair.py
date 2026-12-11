from common import *
import json,py_compile,uuid,sys,subprocess
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('five_kind_actual_branch_regression_without_account_replay'):
 folder=ART/'qa-analysis-repair';folder.mkdir();refs=[]
 for n in ('analyze_v2.py','review_v2.py','test_decision_branches_v2.py'):
  p=CODE/n;s=p.read_text(encoding='utf-8-sig');assert not [(j,ord(c)) for j,c in enumerate(s) if ord(c)<32 and c not in '\r\n\t'];py_compile.compile(str(p),cfile=str(folder/(n+'.pyc')),doraise=True);refs.append(ref(p))
 b=ART/'pytest-temp'/('analysis-branches-'+uuid.uuid4().hex);assert not b.exists();argv=[sys.executable,'-B','-m','pytest','-q',str(CODE/'test_decision_branches_v2.py'),'--basetemp',str(b)];z=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,encoding='utf8');(folder/'stdout.txt').write_text(z.stdout,encoding='utf8');(folder/'stderr.txt').write_text(z.stderr,encoding='utf8');write_json(REPORT/'receipts/analysis-repair-qa.json',{'repair_input_ref':ref(ART/'analysis-repair-input.json'),'control_scan_compile_passed':True,'source_refs':refs,'pytest':{'argv':argv,'exit_code':z.returncode,'stdout_ref':ref(folder/'stdout.txt'),'stderr_ref':ref(folder/'stderr.txt')},'original_frozen_analysis_and_test_qa_preserved':True,'candidate_account_replay':0});print(z.stdout);assert z.returncode==0
