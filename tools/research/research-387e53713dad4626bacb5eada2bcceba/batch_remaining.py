from common import *
import subprocess,sys
start=int(sys.argv[1]) if len(sys.argv)>1 else 2
for i in range(start,6):
 steps=[('eval','runner.py'),('audit','mechanism_audit_v2.py'),('analyze','analyze_v2.py'),('review','review.py')]
 for tag,script in steps:
  args=[sys.executable,'-B',str(CODE/'run_logged.py'),f'{tag}-{i:02d}',str(CODE/script),str(i),'active-designs.json'];r=subprocess.run(args,cwd=ROOT)
  if r.returncode:sys.exit(r.returncode)
 print(f'completed full economic review {i}; next distinct problem',flush=True)
