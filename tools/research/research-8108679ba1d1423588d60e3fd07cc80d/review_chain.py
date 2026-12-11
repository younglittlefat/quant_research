from common import *
import subprocess,sys
for label,name in [('mechanism','mechanism_audit.py'),('analyze','analyze.py'),('full-analysis','full_analysis.py'),('review','review_full.py')]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label+'-'+sys.argv[1],str(CODE/name),sys.argv[1]],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
