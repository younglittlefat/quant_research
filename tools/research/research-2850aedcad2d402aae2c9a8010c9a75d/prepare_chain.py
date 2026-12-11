from common import *
import subprocess
for label,script in [('history-supplement','history_supplement.py'),('base-carriers','base_carriers.py')]:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label,str(CODE/script)],cwd=ROOT);assert z.returncode==0,(label,z.returncode)