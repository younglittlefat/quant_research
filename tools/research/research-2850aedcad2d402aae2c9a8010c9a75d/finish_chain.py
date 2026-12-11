from common import *
import sys,subprocess
mode=sys.argv[1]
steps={'preclose':[('economic-summary','finalize.py','summary'),('qa-economic-final','scan_compile.py','economic-final'),('final-quality-inventory','final_notes.py'),('account-readback','finalize.py','readback'),('support','finalize.py','support')],'close':[('final-close','finalize.py','close'),('completed-close-log-readback','completed_log_readback.py'),('qa-final-receipt-archive','scan_compile.py','final-receipt-archive'),('final-receipts-readback','final_receipts_readback.py'),('qa-archive-final-preflight','scan_compile.py','archive-final-preflight'),('archive-completion','archive_completion.py')]}[mode]
for label,script,*args in steps:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label,str(CODE/script),*args],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 print(label+' completed',flush=True)
