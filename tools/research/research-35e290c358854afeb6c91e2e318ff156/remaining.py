from common import *
import subprocess,sys
for index in ('2','3','4','5'):
 for name,script,args in [('probe_'+index,'probe.py',[index]),('complete_'+index,'one_item_v2.py',[index])]:
  cmd=[sys.executable,'-B',str(CODE/'run_logged.py'),name,str(CODE/script),*args];r=subprocess.run(cmd,cwd=ROOT)
  if r.returncode:sys.exit(r.returncode)
  print(name+' completed',flush=True)
