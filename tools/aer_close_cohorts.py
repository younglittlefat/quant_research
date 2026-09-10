"""Repair a result-publication failure by verifying its immutable accounts."""
from pathlib import Path
import json
import subprocess
import time
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from closeout import account_pnl

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-cohort-closeout-v1'
SOURCE=ROOT/'artifacts/aer-base-accounts-v2'

def ref(p): return {'path':str(p.resolve()),'sha256':file_hash(p)}

def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); s=l.status()['state']
    trial='AER-REALBASE-COHORTS-10R2'; prior='AER-REALBASE-COHORTS-10R1'
    assert s['trials'][prior]['status']=='blocked' and trial not in s['trials'] and not OUT.exists()
    l.decide({'mode':'focused','direction_id':s['current_direction'],'reason':'All 30 accounts and imported portfolio passed; publication failed on a Timestamp in an in-memory lifecycle. Read the already serialized immutable result, verify NAS recovery, preserve failed reservation.',
        'next_action':'Repair publication with fresh account readback; no change to Base, returns or budget.'})
    OUT.mkdir()
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2021-07-01','end':'2026-09-10'},
        'expected':'NAS account hashes and fixed recomputed metrics match the completed source archive; JSON-normalized finding commits.',
        'falsifier':'Any missing archive, table mismatch or independent attribution error.',
        'resources':{'seconds':240.,'data_calls':0,'storage_bytes':67108864},
        'memory_application':'Original failed claim and failed publication retain attempts and budget; only serialization repaired, no candidate rerun or economic round.',
        'diagnostic_question':'Can another process recover and verify the exact Cohort accounts before the finding is officially accepted?',
        'repair_of':prior,'repair_reason':'Normalize the archived result through read_json before event hashing; no numeric changes.',
        'repair_refs':[ref(SOURCE/'artifact_bundle.json'),ref(ROOT/'tools/aer_cohort_accounts.py')],
        'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(SOURCE/'artifact_bundle.json')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token']; started=time.perf_counter()
    try:
        central=CentralStore(); recovery=central.restore_tree(file_hash(SOURCE/'artifact_bundle.json'),OUT/'restored')
        restored=OUT/'restored'; store=RunStore(restored/'run'); statistics=read_json(restored/'statistics.json'); verified=[]
        for key,r in read_json(restored/'accounts.json').items():
            tables,manifest=store.load_account(r['account_id'],required=True)
            actual=metrics(tables['daily_equity'].daily_return)
            assert all(actual[k]==statistics[key][k] for k in actual)
            pnl=account_pnl(tables)
            assert abs(pnl.pnl_contribution_cny.sum()-statistics[key]['net_pnl_cny'])<1e-7
            verified.append({'account':key,'account_id':r['account_id'],'tables':len(manifest['tables']),'metric_parity':True,'pnl_parity':True})
        before=l.status()
        code="from pathlib import Path; import json; from quant_research.continuity.central_ledger import MySQLResearchLedger; l=MySQLResearchLedger('adaptive_etf_rotation',workspace=Path('D:/git/backtesting')); s=l.status(); print(json.dumps({'head':s['sha256'],'used':s['state']['used'],'trial':s['state']['lease']['trial_id']}))"
        child=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-X','utf8','-B','-c',code],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
        child=json.loads(child.stdout); assert child['head']==before['sha256'] and child['used']==before['state']['used'] and child['trial']==trial
        result={'status':'cohort_accounts_accepted_after_publication_repair','recovery':recovery,'verified':verified,'fresh_process_cross_workspace':child,
            'cohorts':read_json(restored/'result.json'),'prior_failure':'Timestamp serialization at finish, after all accounts and NAS seal. Original failure and full 900-second reservation retained.',
            'next_action':'Deep Base attribution then frozen A12 information/risk effectiveness gate; no automatic deployment.'}
        write_json(OUT/'result.json',result); bundle=central.freeze_tree(OUT)
        l.finish(token,outcome={'finding':read_json(OUT/'result.json'),'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'{len(verified)} accounts / {sum(r["tables"] for r in verified)} native tables restored from NAS with matching metrics and asset PnL; a fresh process under the other workspace reads the same task, lease, budget and hash.',
                'explanation':'The source calculation succeeded; only in-memory timestamp publication failed. Recovery reads canonical serialized evidence rather than recomputing or altering results.',
                'next_action':result['next_action'],'memory_application':'Both prior failure records retained. Current-vintage and opening-depth boundaries remain; no economic quota filled.'})
        print(json.dumps({'status':result['status'],'accounts':len(verified),'seconds':time.perf_counter()-started}))
    except Exception as exc:
        l.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc)); raise

if __name__=='__main__': main()
