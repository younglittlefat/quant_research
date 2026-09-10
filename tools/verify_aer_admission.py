"""Real admission failure checks, current capture and independent recovery."""
from copy import deepcopy
import argparse
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare, provider_call
from quant_research.core.experiment import EvidenceError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-continuous-v1'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--trial',default='AER-BASE-RECOVERY-05')
    parser.add_argument('--reuse-current',type=Path)
    args=parser.parse_args()
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    trial_id = args.trial
    state = ledger.status()['state']
    assert state['trials'][trial_id]['diagnostic_code_ref']['sha256'] == file_hash(Path(__file__))
    token = ledger.claim(trial_id,owner='primary-agent',lease_seconds=600)['token']
    output = OUT/trial_id
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    central = CentralStore()
    try:
        capture = args.reuse_current or output/'current-deployment'
        if args.reuse_current is None:
            subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/aer_capture_deployment.py'),
                '--out',str(capture),'--as-of','2026-09-10'],cwd='D:/git/backtesting',check=True)
        # Check copied code for actual active secret values without printing them.
        secrets = [os.environ.get(k,'') for k in ['MYSQL_PASSWORD','TUSHARE_TOKEN']]
        for path in list(capture.rglob('*.py'))+list((OUT/'deployment-capture/code').rglob('*.py')):
            body = path.read_text(encoding='utf-8-sig')
            assert not any(value and len(value)>5 and value in body for value in secrets), 'active secret found in captured code'
        m = ledger.mandate(state); provider = m['benchmarks']['deployed']
        request = {'lane':state['lane'],'window':{'start':'2021-07-01','end':'2026-07-16'},
            'execution':m['execution'],'constraints':m['constraints'],'data_refs':[],'experiment':{}}
        p = prepare(provider,request,ROOT)
        ref = read_json(OUT/'AER-BASE-ADMISSION-03/accounts.json')['normal']
        tables,_ = RunStore(OUT/'AER-BASE-ADMISSION-03').load_account(ref['account_id'],ref['identity'],required=True)
        tests = []
        def rejects(name, function):
            try: function()
            except EvidenceError as exc: tests.append({'check':name,'status':'passed','rejected':str(exc)})
            else: raise AssertionError(name+' was not rejected')
        bad = deepcopy(provider); bad['config']['snapshot_identity']='0'*64
        rejects('changed_snapshot_identity',lambda:prepare(bad,request,ROOT))
        bad_request=deepcopy(request); bad_request['execution']['initial_cash']=100000.
        rejects('changed_capital',lambda:prepare(provider,bad_request,ROOT))
        rejects('wrong_cost_identity',lambda:p['adapter'].audit(tables,p['targets'],cost=4.))
        corrupted={**tables,'order_ledger':tables['order_ledger'].copy()}
        orders=corrupted['order_ledger']; i=orders.index[orders.filled_shares.ne(0)][0]
        orders.loc[i,'execution_price']*=1.01
        rejects('wrong_execution_price',lambda:p['adapter'].audit(corrupted,p['targets'],cost=1.))
        calendar=read_json(OUT/'calendar.json'); calendar['sessions']=calendar['sessions'][:-1]
        write_json(output/'missing-session-calendar.json',calendar)
        bad_calendar=deepcopy(provider); bad_calendar['config']['calendar_ref']={'path':str(output/'missing-session-calendar.json'),
            'sha256':file_hash(output/'missing-session-calendar.json')}
        rejects('missing_official_session',lambda:prepare(bad_calendar,request,ROOT))
        qualification=provider_call(m['qualification'],request,ROOT)
        assert not any(qualification['checks'].values())
        tests.append({'check':'no_false_real_qualification','status':'passed'})
        # Restore the NAS attempt bundle to a disposable, bounded directory and
        # verify every account file from the recovered identities in a new process.
        bundle=state['trials']['AER-BASE-ADMISSION-03']['outcome']['evidence_refs'][0]
        scratch=OUT/'recovery-scratch'
        restored=central.restore_tree(bundle['sha256'],scratch)
        code = ('from pathlib import Path; from quant_research.adapters.storage import read_json,RunStore; '
                'p=Path(__import__("sys").argv[1]); refs=read_json(p/"accounts.json"); '
                '[(RunStore(p).load_account(r["account_id"],r["identity"],required=True)) for r in refs.values()]; '
                'print("three restored accounts verified")')
        completed=subprocess.run([sys.executable,'-B','-c',code,str(scratch)],cwd='D:/git/backtesting',
            check=True,capture_output=True,text=True,encoding='utf-8')
        other=MySQLResearchLedger('adaptive_etf_rotation',workspace='D:/git/backtesting').handoff()
        current=ledger.handoff()
        assert current==other
        write_json(output/'recovery.json',{'restoration':restored,'account_readback':completed.stdout.strip(),
            'cross_workspace_handoff_equal':True,'same_ledger_sha256':current['ledger_sha256'],
            'same_budget_remaining':current['budget_remaining'],'next_round':current['next_round']})
        # Only the explicitly restored task scratch is removed, after verifying
        # the resolved path is inside this task output root.
        resolved=scratch.resolve(); assert resolved.parent==OUT.resolve() and resolved.name=='recovery-scratch'
        members=sum(1 for f in resolved.rglob('*') if f.is_file())
        shutil.rmtree(resolved)
        write_json(output/'cleanup.json',{'removed_path':str(resolved),'files':members,
            'scope':'new NAS restore copy only; formal evidence and original data retained'})
        write_json(output/'checks.json',tests)
        result={'status':'verified_diagnostic_recovery_not_admission','checks':len(tests),
            'actual_current_decision':read_json(capture/'decision.json'),
            'limitations':['No first-vintage full-history model/input records in the checked daily run manifests.',
                'Formal 62-date record span is shorter than 252-session confirmation; all existing dates were exposed.',
                'Historical source revisions cannot be reconstructed by another current-vintage API request.'],
            'no_wakeup_registered':True,'candidate_returns_computed':False}
        write_json(output/'result.json',result)
        bundle=central.freeze_tree(output)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,
                'storage_bytes':sum(p.stat().st_size for p in output.rglob('*') if p.is_file())},
            reflection={'observed':'Six real-source/account failure checks and NAS restore/new-process account readback passed; current signal inputs captured.',
                'explanation':'Research plumbing is recoverable, but exact deployed historical Base identity and information sets remain unproven. Diagnostic recovery does not make the lane admitted.',
                'next_action':'Save waiting_data with precise Base reconstruction conditions; retain original proxy results and blocked causal-label evidence.',
                'memory_application':'Preserve legacy judgments; prevent target-account parity and same threshold label from being reused as deployment qualification.'})
        print({'checks':len(tests),'recovery':'passed','seconds':time.perf_counter()-started})
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
