from common import *
import subprocess,sys
start=int(sys.argv[1]);stop=int(sys.argv[2]) if len(sys.argv)>2 else start
for index in range(start,stop+1):
 name=f'{index:02d}'
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),'probe-'+name,str(CODE/'probe.py'),str(index)],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 d=read_json(ART/'frozen-designs.json')['definitions'][index-1];f=ART/'candidates'/d['item_id']
 plan=read_json(f/'plan-input.json')
 plan['data_refs'] += [ref(CODE/n) for n in ('analyze_v2.py','review_v2.py','test_decision_branches_v2.py')]+[ref(REPORT/'receipts/analysis-repair-qa.json'),ref(ART/'analysis-repair-input.json')]
 write_json(f/'plan-input.json',plan)
 for label,script in [('account','runner.py'),('audit','mechanism_audit.py'),('analysis','analyze_v2.py'),('review','review_v2.py')]:
  z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label+'-'+name,str(CODE/script),str(index)],cwd=ROOT)
  if z.returncode:sys.exit(z.returncode)
  print(label+' complete '+name,flush=True)
 print('ITEM COMPLETE '+name,flush=True)