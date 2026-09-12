"""Run the remaining already authorized fixed batches in ledger order."""
from pathlib import Path
import os
import subprocess
import time
from quant_research.adapters.storage import read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
FINAL_REPAIR=OUT/'input-finalization/framework47-decimal-repair/repair.json'
NATIVE='D:/miniconda3/envs/backtesting/python.exe'
QUANT='D:/git/quant-research/.venv/Scripts/python.exe'

def run(script,*args,python=NATIVE):
    suffix=args[args.index('--trial')+1] if '--trial' in args else 'review'
    log=OUT/('finish-'+script.removesuffix('.py')+'-'+suffix+'-20260913.log')
    require(not log.exists(),'Inspect prior pipeline command before retry',log=str(log))
    print('START',script,*args,flush=True)
    with log.open('w',encoding='utf-8') as stream:
        process=subprocess.run([python,'-B',str(ROOT/'tools'/script),*args],cwd=ROOT,
            stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    require(process.returncode==0,'Pipeline stopped at failed command',script=script,log=str(log))
    print('DONE',script,flush=True)

def converge(ledger,trial_id):
    state=ledger.status()['state'];trial=state['trials'][trial_id]
    require(state['lease'] is None and trial['status']=='completed' and not trial['reflection'].get('pending'),'Review before convergence')
    ledger.converge(dict(direction_id=trial['direction_id'],verdict='inconclusive',
        reason='The fixed historical subset is executed and reviewed; retain every numerical miss and evidence block.',
        failure_boundary=trial['reflection']['failure_boundary'],
        reopen_condition='Explicit new evidence and authorization; no retuning, independent-sample relabeling or omitted-control superiority.',
        next_action='Continue the remaining frozen678-definition coverage, then archive and pause after final retrieval verification.'))

def main():
    os.environ['PYTHONIOENCODING']='utf-8';os.environ['PYTHONWARNINGS']='ignore::FutureWarning'
    os.environ['PYTHONPATH']=';'.join([str(ROOT/'src'),str(ROOT/'tools'),'D:/git/backtesting/.worktrees/trend-capital-100k'])
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    early='TREND-HISTORY-EARLY-REPAIR-46F'
    while True:
        state=ledger.status()['state'];trial=state['trials'][early]
        if trial['status']=='completed':break
        require(trial['status']=='running' and state['lease'] and state['lease']['trial_id']==early,'Early repair needs attention before continuation')
        time.sleep(45)
    if trial['reflection'].get('pending'):
        run('trend_history_early_review.py','--trial',early);converge(ledger,early)
    else:
        require(read_json(OUT/'early-reviewed-latest.json')['trial_id']==early,'Reviewed early pointer differs')
        if state['directions'][trial['direction_id']]['status']=='active':converge(ledger,early)
    run('trend_history_framework_admission.py','--trial','TREND-HISTORY-FRAMEWORK-ADMISSION-47B',
        '--repair-ref',str(FINAL_REPAIR))
    framework='TREND-HISTORY-FRAMEWORK-BATCH-48'
    run('trend_history_framework_batch.py','--trial',framework,'--seconds','10800','--workers','8')
    run('trend_history_framework_review.py','--trial',framework);converge(ledger,framework)
    run('trend_history_remaining_admission.py','--trial','TREND-HISTORY-REMAINING-ADMISSION-49',python=QUANT)
    recent='TREND-HISTORY-RECENT-BATCH-50'
    run('trend_history_supplement_batch.py','--kind','recent','--trial',recent,'--seconds','7200','--workers','16',python=QUANT)
    run('trend_history_supplement_review.py','--kind','recent',python=QUANT);converge(ledger,recent)
    run('trend_history_special_admission.py','--trial','TREND-HISTORY-SPECIAL-ADMISSION-51')
    special='TREND-HISTORY-SPECIAL-BATCH-52'
    run('trend_history_special_batch.py','--trial',special,'--seconds','7200','--workers','16')
    run('trend_history_special_review.py');converge(ledger,special)
    run('trend_history_coverage_index.py','--out',str(OUT/'input-finalization/final-coverage'),'--final',python=QUANT)
    print('ALL_FIXED_BATCHES_REVIEWED_FINAL_ARCHIVAL_PENDING',flush=True)

if __name__=='__main__':main()
