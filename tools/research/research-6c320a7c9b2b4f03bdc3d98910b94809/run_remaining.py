"""One candidate at a time, review before the next; no process pool."""
import os
import subprocess
import sys
from pathlib import Path
from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require
from quant_research.continuity.session import session_scope
from workflow import context, MODELS, trial_name

root=Path(__file__).resolve().parents[3]
_,out,report,ledger=context(root)
first=read_json(out/'candidates/downside_overlap/review-order.json')
require(first['N']==1 and first['M']==1 and first['R']==1,'first economic review required')
require(first['completed_candidate_trials_at_review']==[trial_name('downside_overlap')],'first candidate order invalid')
env={**os.environ,'PYTHONPATH':str(root/'src'),'PYTHONIOENCODING':'utf-8','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
logs=out/'driver-logs';logs.mkdir(exist_ok=True)
with session_scope(ledger):
    for model in list(MODELS)[1:]:
        commands=[['workflow.py','register'],['target_check.py'],['workflow.py','execute'],['review.py','--deliver']]
        for i,args in enumerate(commands):
            command=[sys.executable,str(Path(__file__).parent/args[0]),*args[1:],'--workspace',str(root),'--model',model]
            log=logs/f'{model}-{i}.log'
            require(not log.exists(),'do not overwrite prior execution log; inspect/resume original')
            with log.open('w',encoding='utf-8') as handle:
                proc=subprocess.run(command,cwd=root,env=env,stdout=handle,stderr=subprocess.STDOUT)
            require(proc.returncode==0,'candidate step failed; stop and preserve logs',model=model,step=i,log=str(log))
        print(model+' complete and economically reviewed',flush=True)
