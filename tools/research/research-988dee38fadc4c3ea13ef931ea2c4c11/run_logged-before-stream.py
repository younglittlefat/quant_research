from common import *
import subprocess,sys,json
from datetime import datetime,timezone
name=sys.argv[1];args=[sys.executable,'-B',*sys.argv[2:]]
start=datetime.now(timezone.utc).isoformat();result=subprocess.run(args,cwd=ROOT,capture_output=True,encoding='utf-8',errors='replace')
(ART/(name+'.stdout.txt')).write_text(result.stdout,encoding='utf-8');(ART/(name+'.stderr.txt')).write_text(result.stderr,encoding='utf-8')
value={'command':args,'cwd':str(ROOT),'start':start,'end':datetime.now(timezone.utc).isoformat(),'exit_code':result.returncode,'stdout_ref':ref(ART/(name+'.stdout.txt')),'stderr_ref':ref(ART/(name+'.stderr.txt'))};write_json(ART/(name+'.command.json'),value)
print(json.dumps({'name':name,'exit_code':result.returncode,'stdout':result.stdout[-5000:],'stderr':result.stderr[-2000:]},ensure_ascii=False));sys.exit(result.returncode)