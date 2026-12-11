"""Keep registered trials, comparisons, physical accounts and delivery counts separate."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);state=l.status()['state'];body,_,_=session.load_session(l)
trials={k:v for k,v in state['trials'].items() if k.startswith('AER235-')}
comparisons=[x for x in body['comparisons'] if x['trial_id'] in trials]
full=('AER235-01','AER235-02-R2','AER235-03','AER235-04','AER235-05')
physical=[]
for item in (*full,'AER235-02'):
    path=ART/'candidates'/item/'evaluation/run/accounts'
    rows=list(path.glob('*/manifest.json')) if path.is_dir() else []
    expected=9 if item in full else 4
    assert len(rows)==expected,(item,len(rows))
    for manifest in rows:
        physical.append({'item_id':item,'account_id':manifest.parent.name})
zero=ART/'candidates/AER235-02-R1/evaluation'
assert not zero.exists()
progress=session.task_progress(l)
assert len(trials)==7 and sum(len(t['attempts']) for t in trials.values())==7
assert len(comparisons)==6 and len(physical)==49
assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,5,5,True)
receipt={'formal_trials':len(trials),'formal_attempts':sum(len(t['attempts']) for t in trials.values()),
    'registered_comparisons':len(comparisons),'comparisons_with_physical_accounts':6,
    'complete_nine_role_comparisons':5,'blocked_partial_comparisons':1,
    'zero_account_registered_trials_without_comparison':1,
    'completed_role_paths':45,'partial_role_paths':4,'all_physical_role_paths':49,
    'unique_account_ids':len({x['account_id'] for x in physical}),
    'trial_status':{k:v['status'] for k,v in trials.items()},
    'comparison_trial_ids':[x['trial_id'] for x in comparisons],
    'no_comparison_trial_id':'AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1',
    'public_progress':{k:progress[k] for k in ('N','M','R','ready','economic_review_rate')},
    'count_note':'Registered comparison accounts arrays are planned nine slots even when the original duration attempt physically generated only four. Count physical manifests, not planned slots; NAS restores and representative validation are not additional research executions.'}
write_json(REPORT/'receipts/consumption.json',receipt)
print(json.dumps({k:receipt[k] for k in ('formal_trials','formal_attempts','registered_comparisons','comparisons_with_physical_accounts','complete_nine_role_comparisons','blocked_partial_comparisons','zero_account_registered_trials_without_comparison','all_physical_role_paths','unique_account_ids','public_progress')},ensure_ascii=False))
