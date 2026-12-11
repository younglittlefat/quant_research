from common import *
import subprocess,sys
for idx in ('3','4','5'):
 for label,name in [('probe','probe.py'),('runner','runner.py')]:
  z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label+'-'+idx,str(CODE/name),idx],cwd=ROOT)
  if z.returncode:sys.exit(z.returncode)
 z=subprocess.run([sys.executable,'-B',str(CODE/'review_chain.py'),idx],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 print('completed all accounts and review '+idx,flush=True)
for label,name,args in [('freeze06','freeze06.py',[]),('probe06','probe06.py',['1']),('runner06','runner06.py',['1']),('mechanism06','mechanism_audit06.py',['1']),('analyze06','analyze06.py',['1']),('full-analysis06','full_analysis06.py',['1']),('review06','review_full06.py',['1'])]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label,str(CODE/name),*args],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
print('completed03/04/05/06 strictly serial including full reviews',flush=True)
