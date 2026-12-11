from common import *
import subprocess,sys,shutil
index=sys.argv[1];d=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];f=ART/'candidates'/d['item_id'];p=f/'plan-input.json';before=f/'plan-input-before-economic-language-note.json';assert not before.exists();shutil.copyfile(p,before);plan=read_json(p);plan['data_refs'] += [ref(CODE/'analyze_v3.py'),ref(CODE/'review_v2.py'),ref(before),ref(Path(__file__))];write_json(p,plan)
for phase,script in [('comparison','runner.py'),('mechanism','mechanism_audit.py'),('analysis','analyze_v3.py'),('review','review_v2.py')]:
 r=subprocess.run([sys.executable,'-B',str(CODE/'run_logged.py'),phase+'_'+index,str(CODE/script),index],cwd=ROOT)
 if r.returncode:sys.exit(r.returncode)
 print(phase+' '+index+' complete',flush=True)
