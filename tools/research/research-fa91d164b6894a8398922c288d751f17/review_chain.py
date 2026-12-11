from common import *
import subprocess,sys
index=sys.argv[1]
for step,script in [('audit','mechanism_audit.py'),('analysis','analyze.py'),('review','review.py')]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),step+'-'+index,str(CODE/script),index],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 print(step+' complete for '+index,flush=True)
