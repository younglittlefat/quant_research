from common import *
import subprocess,sys,json
from datetime import datetime,timezone
name=sys.argv[1];args=[sys.executable,'-B',*sys.argv[2:]];start=datetime.now(timezone.utc).isoformat();stdout=ART/(name+'.stdout.txt');stderr=ART/(name+'.stderr.txt');write_json(ART/(name+'.started.json'),{'command':args,'cwd':str(ROOT),'start':start,'stdout_path':str(stdout),'stderr_path':str(stderr)})
with stdout.open('w',encoding='utf-8') as fo,stderr.open('w',encoding='utf-8') as fe:result=subprocess.run(args,cwd=ROOT,stdout=fo,stderr=fe)
value={'command':args,'cwd':str(ROOT),'start':start,'end':datetime.now(timezone.utc).isoformat(),'exit_code':result.returncode,'stdout_ref':ref(stdout),'stderr_ref':ref(stderr)};write_json(ART/(name+'.command.json'),value);print(json.dumps({'name':name,'exit_code':result.returncode,'stdout':stdout.read_text(encoding='utf-8',errors='replace')[-1200:],'stderr':stderr.read_text(encoding='utf-8',errors='replace')[-1200:]},ensure_ascii=False));sys.exit(result.returncode)
