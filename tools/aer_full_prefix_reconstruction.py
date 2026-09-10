"""Continue the original lane budget with an immutable full Base prefix batch."""
from pathlib import Path
import json
import subprocess
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-full-prefix-v1'
CAPTURE = ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment'


def ref(path):
    return {'path':str(path.resolve()),'sha256':file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state = ledger.status()['state']; trial_id = 'AER-REALBASE-FULL-09'
    assert trial_id not in state['trials'] and not OUT.exists(), 'recover the original trial; never overwrite or re-reserve'
    probe = ROOT/'artifacts/aer-cohorts-v1'
    assert read_json(probe/'probe-result.json')['capture_date_exact_decision_parity']
    rows = read_json(ROOT/'artifacts/aer-continuous-v1/official_calendar_raw.json')['rows']
    dates = sorted({r['cal_date'] for r in rows if r['is_open'] and '20210701' <= r['cal_date'] <= '20260910'})
    dates = [s[:4]+'-'+s[4:6]+'-'+s[6:] for s in dates]
    OUT.mkdir()
    write_json(OUT/'dates.json',{'dates':dates,'source':'official frozen SSE calendar','cutoff':'2026-09-10'})
    ledger.plan({'trial_id':trial_id,'direction_id':state['current_direction'],'kind':'diagnostic',
        'window':{'start':dates[0],'end':dates[-1]},
        'expected':'All official sessions produce unchanged actual-code decisions using physical prefixes; estimated 3,300 compute seconds from eight-date probe.',
        'falsifier':'Missing sessions, any future input, code/dependency drift, or cutoff-data parity failure invalidates the relevant Base span.',
        'resources':{'seconds':5500.,'data_calls':0,'storage_bytes':100663296},
        'memory_application':'Retain current-vintage limitation and old proxy as separate evidence; no new economic round or claimed independent sample.',
        'diagnostic_question':'What targets does the exact currently deployed algorithm generate on every historical daily input prefix for registered cohorts?',
        'diagnostic_code_ref':ref(Path(__file__)),
        'data_refs':[ref(ROOT/'tools/aer_replay_daily_prefix.py'),ref(OUT/'dates.json'),ref(probe/'artifact_bundle.json'),
            ref(CAPTURE/'dependencies.json'),ref(ROOT/'artifacts/aer-continuous-v1/artifact_bundle.json'),
            ref(ROOT/'docs/adaptive-etf-cohort-reconstruction.md')]})
    token = ledger.claim(trial_id,owner='primary-agent',lease_seconds=600)['token']
    started = heartbeat = time.perf_counter()
    try:
        with (OUT/'worker.log').open('x',encoding='utf-8') as log:
            process = subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/aer_replay_daily_prefix.py'),
                '--capture',str(CAPTURE),'--environment',str(ROOT/'artifacts/aer-continuous-v1/legacy-environment-observed.json'),
                '--dates',str(OUT/'dates.json'),'--out',str(OUT/'prefix'),'--max-seconds','5400'],
                cwd='D:/git/backtesting',stdout=log,stderr=subprocess.STDOUT)
            while process.poll() is None:
                time.sleep(2)
                if time.perf_counter()-heartbeat > 180:
                    ledger.heartbeat(token,lease_seconds=600); heartbeat=time.perf_counter()
                    print(json.dumps({'status':'running','seconds':heartbeat-started}),flush=True)
                if time.perf_counter()-started > 5470:
                    process.terminate(); process.wait(timeout=20)
                    raise RuntimeError('registered computation deadline reached; durable partial output retained')
        assert process.returncode == 0, 'offline batch failed; worker log retained'
        receipt = read_json(OUT/'prefix/receipt.json')
        result = {'complete':receipt['completed_dates']==len(dates) and not receipt['failures'],
            'worker':receipt,'evidence_class':'current-rule current-vintage daily-prefix Base',
            'candidate_returns_computed':False,'economic_round_advanced':False,
            'next_action':'Build native accounts for all supported historical Cohorts and qualified matched research; preserve live-vintage and capacity boundaries.'}
        write_json(OUT/'result.json',result)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f"{receipt['completed_dates']}/{len(dates)} physical prefixes completed; {len(receipt['failures'])} failures.",
                'explanation':'Replay uses unchanged live function with frozen data, no annual full-history shortcut, no network, and independent daily prefixes.',
                'next_action':result['next_action'],'memory_application':'No evidence is relabeled live historical or OOS; actual current-rule targets replace only the erroneous proxy comparison identity.'})
        print(json.dumps(result,ensure_ascii=False),flush=True)
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
