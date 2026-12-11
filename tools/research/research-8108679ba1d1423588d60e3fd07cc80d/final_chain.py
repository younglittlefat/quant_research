from common import *
import subprocess,sys
steps=[('final-compile','scan_compile.py',['final-compile']),('summary','finalize.py',['summary']),('quality','final_quality.py',[]),('account-readback','finalize.py',['readback']),('support','finalize.py',['support']),('final-close','finalize.py',['close']),('completed-log-readback','completed_log_readback.py',[]),('archive-completion','archive_completion.py',[]),('final-receipts','final_receipts_readback.py',[])]
for label,name,args in steps:
 z=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),label,str(CODE/name),*args],cwd=ROOT)
 if z.returncode:sys.exit(z.returncode)
 print('finished '+label,flush=True)
