from common import *
import subprocess,sys
for label,script in [('analysis-1-v2','analyze_v2.py'),('review-1-v2','review_v2.py')]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label,str(CODE/script),'1'],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
