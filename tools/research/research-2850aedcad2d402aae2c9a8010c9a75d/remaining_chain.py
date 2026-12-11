from common import *
import subprocess,sys
for idx in ('2','3','4','5'):
 for label,name in [('probe','probe.py'),('runner','runner.py')]:
  z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label+'-'+idx,str(CODE/name),idx],cwd=ROOT)
  if z.returncode:sys.exit(z.returncode)
 z=subprocess.run([sys.executable,'-B',str(CODE/'review_chain_v2.py'),idx],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 print('completed allaccount/economicreview candidate '+idx,flush=True)
