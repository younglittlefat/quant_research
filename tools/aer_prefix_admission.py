"""Preregister and run the bounded, real-deployment offline prefix diagnostic."""
from pathlib import Path
import json
import subprocess
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-cohorts-v1'
CAPTURE = ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment'


def ref(path):
    return {'path':str(path.resolve()),'sha256':file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state = ledger.status()['state']
    trial_id = 'AER-REALBASE-PREFIX-08'
    assert trial_id not in state['trials'], 'already registered; recover original trial'
    assert not OUT.exists(), 'existing evidence must not be overwritten'
    OUT.mkdir()
    history = dispatch(SimpleNamespace(action='search',lane='adaptive_etf_rotation',query='deployment',limit=3))
    write_json(OUT/'history-search.json',history)
    dates = ['2021-07-01','2022-01-04','2023-01-03','2024-01-02','2025-01-02','2026-01-05','2026-07-16','2026-09-10']
    write_json(OUT/'probe-dates.json',{'dates':dates})
    central = CentralStore()
    with central.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SELECT c.* FROM research_result_run_contract c JOIN research_artifact_run r ON c.run_id=r.run_id WHERE r.strategy_family=%s ORDER BY c.created_at,c.run_id',('adaptive_etf_rotation',))
        columns = [v[0] for v in cursor.description]
        contracts = [dict(zip(columns,row)) for row in cursor.fetchall()]
    # write_json requires JSON-native date fields; credentials are not queried.
    contracts = json.loads(json.dumps(contracts,default=str))
    write_json(OUT/'cohort-contracts.json',contracts)
    ledger.decide({'mode':'focused','direction_id':state['current_direction'],
        'reason':'User requested actual signal Base and each Cohort; daily physical prefixes can resolve current-rule identity without pretending historical vintages exist.',
        'next_action':'Run offline actual-function prefix parity and inventory all AER cohort contracts.'})
    ledger.plan({'trial_id':trial_id,'direction_id':state['current_direction'],'kind':'diagnostic',
        'window':{'start':dates[0],'end':dates[-1]},
        'expected':'Physical prefixes reproduce the capture at its own as-of date; historical dates yield exact current-rule decisions or explicit insufficient input.',
        'falsifier':'Any future input reaches function, capture-date decision differs, network is accessed, or missing predictions are filled silently.',
        'resources':{'seconds':180.,'data_calls':0,'storage_bytes':16777216},
        'memory_application':'Keep proxy and full-history label counterexample; exact daily prefix is a new identity diagnostic, not a new economic hypothesis or a claimed live history.',
        'diagnostic_question':'Can unchanged daily code be independently replayed on dated physical prefixes, and which registered Cohort contracts are complete?',
        'diagnostic_code_ref':ref(Path(__file__)),
        'data_refs':[ref(ROOT/'tools/aer_replay_daily_prefix.py'),ref(ROOT/'docs/adaptive-etf-cohort-reconstruction.md'),ref(OUT/'probe-dates.json'),ref(OUT/'cohort-contracts.json'),ref(CAPTURE/'dependencies.json'),ref(ROOT/'artifacts/aer-continuous-v1/legacy-environment-observed.json')]})
    token = ledger.claim(trial_id,owner='primary-agent',lease_seconds=300)['token']
    started = time.perf_counter()
    try:
        process = subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/aer_replay_daily_prefix.py'),
            '--capture',str(CAPTURE),'--environment',str(ROOT/'artifacts/aer-continuous-v1/legacy-environment-observed.json'),
            '--dates',str(OUT/'probe-dates.json'),'--out',str(OUT/'probe'),'--max-seconds','150'],
            cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf-8',timeout=170)
        (OUT/'probe-process.log').write_text(process.stdout+'\n'+process.stderr,encoding='utf-8')
        assert process.returncode == 0, 'offline worker failed; see registered local process log'
        rows = [json.loads(line) for line in (OUT/'probe/decisions.jsonl').read_text(encoding='utf-8').splitlines()]
        final = next((r.get('decision') for r in rows if r['as_of_date']==dates[-1]),None)
        exact = final == read_json(CAPTURE/'decision.json')
        result = {'capture_date_exact_decision_parity':exact,'worker':read_json(OUT/'probe/receipt.json'),
                  'contract_rows':len(contracts),'cohort_count':len({c['comparability_cohort_id'] for c in contracts}),
                  'candidate_returns_computed':False,'evidence_class':'current-rule historical reconstruction only',
                  'next_action':'Freeze all required daily prefixes and native-account cohorts if parity passes; retain vintage/execution qualification gaps.'}
        write_json(OUT/'probe-result.json',result)
        bundle = central.freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'Capture-date parity: {exact}; {result["cohort_count"]} cohort identities inventoried.',
                'explanation':'Unchanged function consumes physical daily prefixes. This separates current-rule identity from unavailable historical first vintages.',
                'next_action':result['next_action'],'memory_application':'Do not downgrade Base or remove old proxy/label limitations; old quotas and failures unchanged.'})
        print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
