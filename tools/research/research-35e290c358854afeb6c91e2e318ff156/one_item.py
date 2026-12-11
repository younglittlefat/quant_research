from common import *
import subprocess,sys
index=sys.argv[1]
for phase,script in [('comparison','runner.py'),('mechanism','mechanism_audit.py'),('analysis','analyze_v2.py'),('review','review.py')]:
 r=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),phase+'_'+index,str(CODE/script),index],cwd=ROOT)
 if r.returncode:sys.exit(r.returncode)
 print(phase+' '+index+' complete',flush=True)
