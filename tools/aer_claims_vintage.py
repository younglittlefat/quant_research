"""Source92 bounded source/market reuse and final qualification recording."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json
import shutil
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-vintage-v1'
PREP=ROOT/'artifacts/aer-claims-vintage-preparation-v1'
CHECK=ROOT/'artifacts/aer-claims-vintage-parser-check-v1'
TRIAL='AER-CLAIMS-VINTAGE-92'; DIRECTION='us-dol-claims-original-vintage-input'


def start():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    previous=read_json(ROOT/'reports/aer-claims-history.json')
    assert before['sha256']==previous['handoff']['ledger_sha256']=='d5ec490976d8bcd62cf6900778f1ae163090166d19b6d0872bc11b0b06a7a4bc'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==91 and state['used']['attempts']==old['budget']['attempts']==90
    assert state['used']['data_calls']==old['budget']['data_calls'] and old['plan_allocation']=={'engineering':74,'research':17}
    assert not OUT.exists() and not PREP.exists()
    check=read_json(CHECK/'result.json')
    assert check['parser_sha256']==file_hash(ROOT/'tools/aer_claims_vintage_fields.py')
    assert check['old19failed_numeric_revalidation_complete'] and check['actual_original_cases']==27 and not check['errors']
    assert check['current_prose_to_table_comparisons']==check['current_minus_prior_arithmetic_checks']==216
    source_manifest=read_json(store.resolve(previous['evidence_ref']['sha256']))
    receipt=read_json(store.resolve(source_manifest['files']['capture-receipt.json']['sha256']))
    assert receipt==read_json(ROOT/'artifacts/aer-claims-history-v1/capture-receipt.json') and len(receipt['sources'])==282
    market_ref=ref(ROOT/'artifacts/aer-drought-vintage-v1/artifact_bundle.json')
    market_manifest=read_json(store.resolve(market_ref['sha256']))
    market={k:v for k,v in market_manifest['files'].items() if k.startswith('market/')}
    assert len(market)==616 and sum(v['byte_size'] for v in market.values())==197530582
    assert sum(r['bytes'] for r in receipt['sources'])==175051849
    contract=ref(ROOT/'docs/adaptive-etf-claims-vintage.md')
    refs=[previous['evidence_ref'],previous['admin_review_ref'],market_ref,
        ref(ROOT/'artifacts/aer-claims-history-final-checks-v1/artifact_bundle.json'),ref(ROOT/'artifacts/aer-history-v34/artifact_bundle.json')]
    for item in refs: assert file_hash(store.resolve(item['sha256']))==item['sha256']
    check_ref=store.freeze_tree(CHECK); PREP.mkdir()
    write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    write_json(PREP/'parser-check-ref.json',check_ref)
    code=[Path(__file__),ROOT/'tools/aer_claims_vintage_fields.py',ROOT/'tools/aer_claims_vintage_daily.py',Path(contract['path'])]
    for path in code: shutil.copyfile(path,PREP/path.name)
    write_json(PREP/'resource-evidence.json',{'raw_original_bytes':175051849,'complete_market_bytes':197530582,
        'available_storage_before':old['budget']['storage_bytes']-state['used']['storage_bytes'],
        'storage_ceiling_increment':402653184,'new_plan_storage_cap':536870912,'new_plan_seconds_cap':3600,
        'reason':'Full original and market copies require372582431 bytes before new text/daily/QA evidence;do not truncate snapshot or erase old consumption.'})
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1
    mandate['budget']['storage_bytes']+=402653184; mandate['plan_allocation']={'engineering':75,'research':17}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['data_calls','seconds']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering reopening after19exact layout failures were diagnosed and27originals revalidated; preserve all original failure/usage, add1plan1attempt and384MiB measured full-source/market capacity, no new requests or science changes.'})
    after=ledger.status()
    for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'lane-after-revision.json',after)
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'old_used_trials_exposures_rounds_confirmations_and_science_preserved':True,
        'budget_delta':{'trials':1,'attempts':1,'storage_bytes':402653184},'new_http_allowance':0})
    prep=store.freeze_tree(PREP); memory=read_json(ROOT/'artifacts/aer-history-v34/history-application.json')['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国失业保险原周报、公布时点与季调修订来源核对',
        'difference':'Read retained original versions with repaired layout handling;verify all282originals and fullBase inputs, preserving source91 failures. No economic rule.',
        'scope':{'assets':['513100.SH','513500.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any altered old field, unexplained date or numeric difference, late metadata beyond conditional datebound, or missing fullBase market input prevents qualification.',
        'priority_reason':'All282raw originals are archived and19parser failures have exact layout evidence;new reader passes27real originals with216prose/table and216arithmetic checks.',
        'memory_query':'initial claims','memory_application':memory,'history_refs':refs+[prep,check_ref],
        'reopening':{'reason':'Documented parser/field source repair only; no economic retuning or reset.', 'evidence_refs':refs+[prep,check_ref]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Complete exact original-field and daily market qualification before candidate design.',
        'next_action':'Reuse282originals and all616market files fromNAS;check alloriginals,old263preservation and full1222day inputs.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Repaired layout reading may recover19failed reports without changing old263; known shutdown gives explicit source-unavailable dates under21day age rule.',
        'falsifier':'Any original-field/date ambiguity, unexplained old-value change, source-clock conflict, or missing required actual market observations; no synthetic publication or retuned economic formula.',
        'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':536870912},
        'diagnostic_question':'Are all24retained-vintage fields and explicit absence states reproducible on every realBase date fromcomplete NAS sources within8000point market permissions?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs+[prep,check_ref,contract],
        'source_contract':{'no_http_requests':True,'original_count':282,'market_file_count':616,
            'field_parser_ref':ref(ROOT/'tools/aer_claims_vintage_fields.py'),'daily_validator_ref':ref(ROOT/'tools/aer_claims_vintage_daily.py'),
            'conditional_availability':'Next calendar day00:00America/New_York after original page embargo date;China23:59cutoff,age<=21days.',
            'missing_policy':'Documented shutdown after21days marks allfields unavailable; any later candidate uses originalBase on missingdates.',
            'first_vintage_certified':False,'candidate_designed':False,'all_new_storage_roots':[str(OUT),str(PREP),str(CHECK)]}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-claims-vintage',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'parser_precheck_seconds':check['seconds']})
    write_json(OUT/'plan.json',plan)
    for path in code: shutil.copyfile(path,OUT/path.name)
    reused=[]; mapping=[]
    for i,source in enumerate(receipt['sources']):
        entry=source_manifest['files'][source['file']]; assert entry['sha256']==source['sha256']
        path=store.resolve(entry['sha256']); destination=OUT/'originals'/Path(source['file']).name
        destination.parent.mkdir(exist_ok=True); shutil.copyfile(path,destination); assert file_hash(destination)==entry['sha256']
        reused.append({**source,'destination':destination.relative_to(OUT).as_posix(),'source_bundle':previous['evidence_ref']['sha256'],'actual_nas_reused':True})
        if (i+1)%100==0: print(json.dumps({'originals_reused':i+1}),flush=True)
    for name,entry in market.items():
        path=store.resolve(entry['sha256']); destination=OUT/name; destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,destination); assert file_hash(destination)==entry['sha256']
        mapping.append({'destination':name,**entry,'source_bundle':market_ref['sha256'],'actual_nas_reused':True})
        if len(mapping)%100==0: print(json.dumps({'market_files_reused':len(mapping)}),flush=True)
    entry=market_manifest['files']['market-input-check.json']; path=store.resolve(entry['sha256'])
    shutil.copyfile(path,OUT/'prior-market-input-check.json'); assert file_hash(OUT/'prior-market-input-check.json')==entry['sha256']
    write_json(OUT/'source-reuse.json',{'originals':reused,'market':mapping,'new_http_requests':0,
        'prior_market_input_check_sha256':entry['sha256'],'original_bytes':175051849,'market_bytes':197530582})
    print(json.dumps({'originals_reused':len(reused),'market_files_reused':len(mapping),'new_http_requests':0,'source_ready_for_development':False}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['blocked_qualification','inconclusive'] and review['candidate_returns'] is None and not review['candidate_designed']
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for root in [OUT,PREP,CHECK] for p in root.rglob('*') if p.is_file())
    assert size<=536870912
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()+execution['parser_precheck_seconds']
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':0,'storage_bytes':size},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-claims-vintage.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['start','finish']); args=parser.parse_args()
    (start if args.action=='start' else finish)()
