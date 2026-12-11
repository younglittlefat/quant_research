from common import *
import subprocess,sys
mode=sys.argv[1]
steps={
 'preclose':[('zero-precision-03-05','zero_precision_v3.py','3','5'),('final-precision-register','final_precision_register.py'),('qa-economic-final','qa.py','economic-final'),('economic-summary','finalize.py','summary'),('account-readback','finalize.py','readback'),('support','finalize.py','support')],
 'close':[('final-close','finalize.py','close'),('completed-close-log-readback','completed_log_readback.py'),('qa-final-receipt-archive','qa.py','final-receipt-archive'),('final-receipts-readback','final_receipts_readback.py'),('qa-archive-final-preflight','qa.py','archive-final-preflight'),('archive-completion','archive_completion.py')]
}[mode]
for name,script,*args in steps:
 r=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),name,str(CODE/script),*args],cwd=ROOT)
 if r.returncode:sys.exit(r.returncode)
 print(name+' completed',flush=True)
