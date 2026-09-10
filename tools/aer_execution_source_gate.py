"""Existing-permission and temporal evidence gate, separate from returns."""
from pathlib import Path
import json,subprocess,time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-execution-source-gate-v1'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-EXECUTION-SOURCE-15'
    assert s['lease'] is None and trial not in s['trials'] and not OUT.exists()
    assert read_json(ROOT/'artifacts/aer-repaired-accounts-v1/result.json')['early_account_table_parity']
    OUT.mkdir()
    design={'question':'Does the existing account have the requiredETFminute permission and do available records establish actual historical opening execution?',
        'requests':'At mosttwoetf_minsqueries: firstBaseexecution513500/2021-07-02 and observed511260/2026-09-10,09:29..09:31. Stopafterpermissiondenial; never purchase.',
        'interpretation':'A successful probe establishes permission and specific returned rows only; no full-history opening-depth certificate. A failed permission probe is an access blocker, not a negative return.',
        'historical_publication':'Missingfirst-vintage macro/input records cannot be recreated by requesting current revisions.',
        'remaining_watch_diagnostics':'A01/A02developmentgates use unchanged original formulas with common risk and no return claims before12/42/80%/1ppgate.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2021-07-01','end':'2026-09-10'},
        'expected':'8000pointsalone do not establish separateETFminutepermission; source first-vintage and prospective evidence remain independent requirements.',
        'falsifier':'Treating an empty response, permission failure or one successful point as complete tradability; replaying current revisions as original releases.',
        'resources':{'seconds':150.,'data_calls':2,'storage_bytes':16777216},
        'diagnostic_question':design['question'],'memory_application':'Openingcapacity not dailyADV. Broadcostdeduplicationhaszeroactualfilledordersandzerofees toavoid; no candidate return replay justified by that mechanism.',
        'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),ref(ROOT/'tools/aer_execution_permission_probe.py'),ref(ROOT/'artifacts/aer-repaired-accounts-v1/artifact_bundle.json')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=400)['token'];started=time.perf_counter()
    try:
        p=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_execution_permission_probe.py'),str(OUT/'provider')],cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf-8',timeout=80)
        (OUT/'provider-process.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf-8');assert p.returncode==0,'permission worker did not produce a complete receipt'
        receipt=read_json(OUT/'provider/receipt.json')
        result={'status':'blocked_qualification','permission_probe':receipt,
            'original_current_rule_cohorts':'30nativeaccounts alreadyaudited; observedproductioncapture remainsoriginalBase',
            'source_repaired_cohorts':'30supplementaryaccounts independentlyaudited; no weakerBase substitution',
            'missing_evidence':['Complete historical opening-tradability evidence at the frozen fills/capital.','Historical first-publication macro and originally consumed input versions.','A qualified candidate with sufficient power, unused future confirmation, shadow, switching and rollback.'],
            'candidate_returns':None,'economic_round_advanced':False,'goal_achieved':False,
            'next_action':'If permission works, plan bounded full execution coverage before any promotion; otherwise retain access boundary. Complete remainingA01/A02matched-risk development falsifiers without claiming deployability.'}
        write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
        l.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':'ETFminuteprobe statuses: '+','.join(r['status'] for r in receipt['requests']),
                'explanation':'Existing access is tested; absent historical opening/publication evidence cannot become negative alpha or a passed source gate.',
                'memory_application':'Retain original/repaired Base, broad source triage and exact zero-effect deduplication conclusion.',
                'next_action':result['next_action']})
        print(json.dumps(result))
    except Exception as exc:
        l.fail(token,kind='data',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
