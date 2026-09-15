"""Source93: finish daily qualification with unchanged market no-trade semantics."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-input-v1'; PREP=ROOT/'artifacts/aer-claims-input-preparation-v1'
TRIAL='AER-CLAIMS-INPUT-93'; DIRECTION='us-dol-claims-daily-input-completion'


def start():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    previous=read_json(ROOT/'reports/aer-claims-vintage.json')
    assert before['sha256']==previous['handoff']['ledger_sha256']=='6d97a46e289b4ed376605541a9ef3dcaec5cfc6e07740b3803c53f33e8ab43e7'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==92 and state['used']['attempts']==old['budget']['attempts']==91
    assert state['used']['data_calls']==old['budget']['data_calls'] and old['plan_allocation']=={'engineering':75,'research':17}
    assert not OUT.exists() and not PREP.exists()
    manifest=read_json(store.resolve(previous['evidence_ref']['sha256']))
    extra={'original-vintages.json','field-review.json','prior-market-input-check.json','market-mask-diagnosis.json'}
    selected={k:v for k,v in manifest['files'].items() if k.startswith(('market/','text/')) or k in extra}
    assert len(selected)==902 and sum(v['byte_size'] for v in selected.values())==200110188
    fields=read_json(store.resolve(selected['field-review.json']['sha256']))
    assert fields['all_original_fields_valid'] and fields['old263_originals_preserved']
    assert not fields['parse_errors'] and not fields['old_differences'] and not fields['metadata_after_conditional_bound']
    assert previous['audit']['actual_nas_members_verified']==1208 and previous['audit']['source92_failure_unchanged']
    contract=ref(ROOT/'docs/adaptive-etf-claims-input.md')
    refs=[previous['evidence_ref'],previous['admin_review_ref'],
        ref(ROOT/'artifacts/aer-claims-vintage-final-checks-v1/artifact_bundle.json'),ref(ROOT/'artifacts/aer-history-v34/artifact_bundle.json')]
    for item in refs: assert file_hash(store.resolve(item['sha256']))==item['sha256']
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    code=[Path(__file__),ROOT/'tools/aer_claims_input_daily.py',Path(contract['path'])]
    for path in code: shutil.copyfile(path,PREP/path.name)
    write_json(PREP/'source-selection.json',{'source_bundle':previous['evidence_ref'],'files':selected,
        'reuse_count':902,'reuse_bytes':200110188,'raw_pdfs_reparsed_in_this_plan':False})
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1
    mandate['budget']['storage_bytes']+=134217728; mandate['plan_allocation']={'engineering':76,'research':17}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','data_calls']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering completion after full source92field checks and exact known-market-mask diagnosis;1plan1attempt128MiB additional measured copy capacity,zero HTTP,all old failure/usage/science retained.'})
    after=ledger.status()
    for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'lane-after-revision.json',after)
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'old_used_trials_exposures_rounds_confirmations_and_science_preserved':True,
        'budget_delta':{'trials':1,'attempts':1,'storage_bytes':134217728},'new_http_allowance':0})
    prep=store.freeze_tree(PREP); memory=read_json(ROOT/'artifacts/aer-history-v34/history-application.json')['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国失业保险原周报、公布时点与季调修订来源核对',
        'difference':'Complete daily source qualification with source31first-return/no-trade semantics; no field or economic-rule changes.',
        'scope':{'assets':['513100.SH','513500.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any unknown component mask, missing fullBase input, source-state inconsistency or changed original field prevents qualification.',
        'priority_reason':'All282originals and263old invariants verified;source92stopped on three documented component exceptions, not missing original market records.',
        'memory_query':'initial claims','memory_application':memory,'history_refs':refs+[prep],
        'reopening':{'reason':'Exact market-mask-contract correction after92diagnosis;preserve no-trade,oldfirstreturn and92failure.', 'evidence_refs':refs+[prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Finish full daily inputs before any claims economic study.',
        'next_action':'Copy902NASmembers, run unchanged field/clock logic plus fully audited original component masks on1222Base dates.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Source-unavailable days follow only known7week cancellation; component-unavailable states equal old initialreturn/zero-volume records. Full original values and Base targets remain unchanged.',
        'falsifier':'Any unaccounted missing or no-trade state, identity difference, source lookahead or altered old numeric field.',
        'resources':{'seconds':1800.,'data_calls':0,'storage_bytes':268435456},
        'diagnostic_question':'Does the complete Base input replay preserve original fields, conditional clocks and explicit unavailable/no-trade states under actual8000point permissions?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs+[prep,contract],
        'source_contract':{'selected_files':selected,'source_bundle':previous['evidence_ref'],'new_http_requests':0,
            'daily_validator_ref':ref(ROOT/'tools/aer_claims_input_daily.py'),'source92failure_retained':True,
            'conditional_availability':'Original page date+1day00:00America/New_York;China23:59cutoff;age<=21days.',
            'missing_policy':'Keep macroabsence/firstreturn/zero-volume ineligible;no synthetic fills;later candidate must use unchangedBase on unavailable inputs.',
            'first_vintage_certified':False,'candidate_designed':False,'all_new_storage_roots':[str(OUT),str(PREP)]}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-claims-input',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan)
    for path in code: shutil.copyfile(path,OUT/path.name)
    reused=[]
    for name,entry in selected.items():
        path=store.resolve(entry['sha256']); destination=OUT/name; destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,destination); assert file_hash(destination)==entry['sha256']
        reused.append({'destination':name,**entry,'source_bundle':previous['evidence_ref']['sha256'],'actual_nas_reused':True})
        if len(reused)%200==0: print(json.dumps({'actual_nas_files_reused':len(reused)}),flush=True)
    write_json(OUT/'source-reuse.json',{'members':reused,'count':len(reused),'bytes':200110188,'new_http_requests':0})
    print(json.dumps({'actual_nas_files_reused':len(reused),'source_ready_for_development':False}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['blocked_qualification','inconclusive'] and review['candidate_returns'] is None and not review['candidate_designed']
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for root in [OUT,PREP] for p in root.rglob('*') if p.is_file()); assert size<=268435456
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':size},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-claims-input.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['start','finish']); args=parser.parse_args()
    (start if args.action=='start' else finish)()
