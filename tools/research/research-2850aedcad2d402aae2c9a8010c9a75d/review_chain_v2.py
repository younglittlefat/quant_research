from common import *
import subprocess,sys
idx=sys.argv[1]
for label,name in [('mechanism','mechanism_audit.py'),('analyze','analyze.py'),('enhance','enhance_analysis_v2.py'),('review','review_detailed_v2.py')]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label+'-'+idx,str(CODE/name),idx],cwd=ROOT);assert z.returncode==0,(label,z.returncode)
