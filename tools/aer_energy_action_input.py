"""Bounded issuer action-record gate followed by the unchanged native44 workflow."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.source_requests import collect_sources
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
DISCOVERY=ROOT/'artifacts/aer-energy-action-discovery-v1'
PREP=ROOT/'artifacts/aer-energy-action-preparation-v1'
OUT=ROOT/'artifacts/aer-energy-action-input-v1'
TRIAL='AER-ENERGY-ACTION-INPUT-109'
DIRECTION='energy159930-explicit-action-records'
CAP=536870912
CODE=[Path(__file__), ROOT/'tools/aer_energy_input_market.py', ROOT/'docs/adaptive-etf-energy-action-input.md',
    ROOT/'src/quant_research/adapters/source_requests.py']


def start():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    discovery=read_json(DISCOVERY/'discovery.json'); reuse=read_json(DISCOVERY/'reuse-selection.json')
    assert before['sha256']==discovery['ledger_sha256'] and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==108 and state['used']['attempts']==old['budget']['attempts']==107
    assert state['used']['data_calls']==old['budget']['data_calls'] and old['plan_allocation']=={'engineering':90,'research':18}
    assert old['budget']['seconds']-state['used']['seconds']>=3600 and len(old['constraints']['assets'])==43
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert len(reuse['market'])==616 and sum(r['byte_size'] for r in reuse['market'].values())==197530582
    assert sum(r['byte_size'] for k,r in reuse['market'].items() if k.startswith('market/snapshot/'))==185153071
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'preflight.json',ledger.preflight())
    requests=read_json(DISCOVERY/'route-review.json')['requests']; assert len(requests)==2
    write_json(PREP/'requests.json',{'requests':requests,'max_calls':2,'max_seconds':60,'max_bytes':16777216})
    write_json(PREP/'reuse-selection.json',reuse)
    for path in CODE: shutil.copyfile(path,PREP/path.name)
    bundle=store.freeze_tree(DISCOVERY); contract=ref(CODE[2]); mandate=deepcopy(old)
    increment=max(0,CAP-(old['budget']['storage_bytes']-state['used']['storage_bytes']))
    for key,amount in [('trials',1),('attempts',1),('data_calls',2),('storage_bytes',increment)]: mandate['budget'][key]+=amount
    mandate['plan_allocation']={'engineering':91,'research':18}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Two newly observed actual sources can fill108issuer-action gaps. One engineering plan/attempt,2requests,3600seconds,512MiB; measuredmarket197530582 plus separate snapshot185153071 explain larger cap. Preserve all108old plans and scientific rules.'})
    after=ledger.status()
    for key in ['used','trials','directions','exposures','rounds','confirmations']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'revision-preservation.json',{'revision_sha256':revision['sha256'],'old_state_preserved':True,
        'storage_increment':increment,'source108_bytes':discovery['source108_bytes'],'market_bytes':197530582,
        'extra_snapshot_copy_bytes':185153071,'cap':CAP,'constraints_unchanged_before_all_gates':True})
    prep=store.freeze_tree(PREP); refs=[bundle,prep,contract,reuse['source108_ref'],reuse['market_ref']]
    memory=discovery['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'159930明确发行人行动记录与完整输入核验',
        'difference':'Complete108issuer-action window with newly observed explicit record tables and2023annual source, then native44Base; no economic candidate.',
        'scope':{'assets':old['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Ambiguous issuer empty table, missing2023statement, rights/raw conflict or any changed oldBase financial table.',
        'priority_reason':'Actual issuer action-record route fills an exact remaining prerequisite.',
        'memory_query':'159930','memory_application':memory,'history_refs':refs})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Verify explicit issuer records before completing native44input.',
        'next_action':'Capture2frozen sources, review actual action tables, and only after the rights gate run6Base accounts.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'base_reconciliation',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Explicit issuer zero-action records and2023annual fill retained-window rights gate; native44inputs preserve all oldBase accounts.',
        'falsifier':'Missing or ambiguous issuer coverage, source conflicts or any old43input/42native financial table change stops admission.',
        'resources':{'seconds':3600.,'data_calls':2,'storage_bytes':CAP},
        'diagnostic_question':'Do new explicit issuer action records complete108rights and allow unchanged43Base finances with44full inputs?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'requests':requests,'candidate_designed':False,'vendor_requests':0,
            'code_refs':{p.name:ref(p) for p in CODE},'resource_revision_sha256':revision['sha256']}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-energy-action',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json',plan); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    for path in CODE: shutil.copyfile(path,OUT/path.name)
    members={}
    for name,obj in reuse['source108'].items():
        target_name=name if name.startswith('source107/') or name=='prior-market-input-check.json' else 'source108/'+name
        target=OUT/target_name; assert target.resolve().is_relative_to(OUT) and not target.exists()
        target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(store.resolve(obj['sha256']),target)
        assert file_hash(target)==obj['sha256']; members[target_name]=obj
    write_json(OUT/'source-reuse.json',{'members':members,'source108_ref':reuse['source108_ref'],'new_requests':0})
    print(json.dumps({'trial':TRIAL,'source108_members':len(members),'storage_increment':increment}),flush=True)


def capture():
    spec=read_json(PREP/'requests.json'); assert not (OUT/'documents').exists()
    result=collect_sources(spec['requests'],OUT/'documents',max_calls=2,max_seconds=60,max_bytes=spec['max_bytes'])
    write_json(OUT/'capture.json',result); print(json.dumps(result,ensure_ascii=False),flush=True)


def market():
    from aer_energy_input_market import main
    main(root=ROOT,out=OUT,prep=PREP,trial=TRIAL)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json'); plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    for path in CODE: assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for d in [OUT,PREP,DISCOVERY] for p in d.rglob('*') if p.is_file())
    calls=read_json(OUT/'capture.json')['calls']; seconds=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    assert size<=CAP and calls<=2 and seconds<=3600
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':seconds,'data_calls':calls,'storage_bytes':size},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    if review['source_ready_for_development']:
        old=deepcopy(ledger.mandate(ledger.status()['state'])); mandate=deepcopy(old); new=read_json(OUT/'base-provider.json')
        assert review['native_tables_equal']==42 and review['carriers']==44
        mandate['constraints']['assets']=new['config']['execution_codes']; mandate['benchmarks']['deployed']=new
        mandate['qualification']['config']=deepcopy(new['config'])
        ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
            'reason':'109issuer explicit action tables,2023annual, complete raw44input and sixBase accounts/42tables passed. Add159930with zeroBase target; preserve strategy identity, science, prior failures and consumed budgets.',
            'evidence_refs':[bundle]})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),
        'discovery_ref':ref(DISCOVERY/'artifact_bundle.json'),
        'usage':{'seconds':seconds,'data_calls':calls,'storage_bytes':size},'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-energy-action-input.json'; write_json(path,report)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'evidence_ref':bundle,'usage':report['usage'],'handoff':report['handoff']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['start','capture','market','finish'])
    {'start':start,'capture':capture,'market':market,'finish':finish}[ap.parse_args().action]()
