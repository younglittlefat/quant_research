"""Register and execute one bounded source-only weekly-field inventory."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,re,shutil,time
import aer_influenza_final_gaps as previous
from aer_influenza_final_gaps import ROOT,OUT as SOURCE123,HISTORY,ref
from aer_influenza_period_originals_review import Readback
from aer_influenza_weekly_fields_parse import parse_engine,compare_engines
from aer_influenza_announcements import Header
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-weekly-fields-v1';PREP=ROOT/'artifacts/aer-influenza-weekly-fields-preparation-v1';TEST=ROOT/'artifacts/aer-influenza-weekly-fields-tests-v1'
TRIAL='AER-INFLUENZA-WEEKLY-FIELDS-124';DIRECTION='original-influenza-surveillance-weekly-fields-reopening'
BEFORE='0e2c0efbb0f2de59ac7b4572e8aab4a24681968a3279d5c1aa7147b6984ce569';SECONDS=3600;CAP=256*1024**2;MAX_CALLS=0
CODE=[Path(__file__),ROOT/'tools/aer_influenza_weekly_fields_parse.py',ROOT/'docs/adaptive-etf-influenza-weekly-fields.md',ROOT/'tests/test_influenza_weekly_fields.py',*previous.CODE]


def input_paths(entry):
    original=entry['complete_original'];root=Path(original['source_root']);ordinal=Path(original['file']).parent.name
    prefix='supplemental/' if root.name=='aer-influenza-transport-v1' else ''
    return root,prefix+'pdf-read.json',{engine:prefix+f'text/{ordinal}/{engine}.txt' for engine in ['pypdf','pdfminer']}


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==123 and state['used']['attempts']==old['budget']['attempts']==122
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    rb=Readback(s);source=state['trials']['AER-INFLUENZA-FINAL-GAPS-123']['outcome']['evidence_refs'][0]
    assert source['sha256']==ref(SOURCE123/'artifact_bundle.json')['sha256'];inventory=read_json(rb.member(SOURCE123,'attachment-inventory.json'))
    assert len(inventory['records'])==265 and sum(r['complete_original'] is not None for r in inventory['records'])==264
    pf=read_json(rb.member(SOURCE123,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    import pandas as pd
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222 and market['carriers']==44 and market['tushare_points_ceiling']==8000
    for p in previous.CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for key in ['history_ref','source122_audit_ref']:s.resolve(pf[key]['sha256'])
    auditref=ref(ROOT/'artifacts/aer-influenza-final-gaps-review-v1/artifact_bundle.json');s.resolve(auditref['sha256'])
    preflight=[]
    for period in ['2021-W27','2023-W10','2024-W01','2023-W48']:
        entry=next(r for r in inventory['records'] if r['period']==period);root,reader,texts=input_paths(entry);rb.member(root,entry['complete_original']['file'])
        result={engine:parse_engine(rb.member(root,name).read_text(encoding='utf-8'),period) for engine,name in texts.items()};comparison=compare_engines(result)
        assert comparison['ILI_equal_and_bound']
        if period=='2021-W27':assert not comparison['complete_tables_both_engines']
        else:assert comparison['numeric_field_extraction_agrees']
        preflight.append({'period':period,'comparison':comparison})
    tests=read_json(TEST/'receipt.json');assert tests['returncode']==0 and tests['passed']==4
    for name,digest in tests['code_hashes'].items():assert file_hash(ROOT/name)==digest
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);write_json(PREP/'inventory.json',inventory)
    code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source123_ref':source,'source123_audit_ref':auditref,'actual_NAS_references':rb.references,'verified_NAS_objects':rb.verified,'market':market,
        'market_ref':pf['market_ref'],'target_ref':pf['target_ref'],'formation_dates':dates,'history_ref':pf['history_ref'],'code_refs':code_refs,'runtime_refs':pf['runtime_refs'],
        'known_sample_checks':preflight,'tests':tests,'previous_goal_turn':'Progress: source123 recovered2023W48 and archived264/265 originals; commit482e8015f4a2032de102dce126a993d4bb4db966.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'tests');preparation=s.freeze_tree(PREP);memory=state['trials']['AER-INFLUENZA-FINAL-GAPS-123']['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
        'expected':'Make a complete per-period extraction and defect inventory for the264 existing originalPDFs, without qualifying absent/version-ambiguous data.',
        'falsifier':'Missing original, image-only/ambiguous table, disagreement, invalid arithmetic, identity/definition/version/timing evidence prevents field qualification.',
        'diagnostic_question':'Which original weekly fields are explicitly extractable and cross-engine consistent, and which exact periods need source or visual resolution?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,auditref,preparation,pf['history_ref'],mandate['requirements_ref']],
        'source_contract':{'code_refs':code_refs,'periods':265,'existing_originals':264,'missing_period':'2021-W50','network_calls':0,'first_physical_pages':8,
            'fixed_visual_periods':['2022-W27','2023-W10','2024-W04'],'fixed_pages':[3,4],'max_additional_anomaly_pages':6,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Add1engineeringplan/attempt for zero-network full original field inventory; retain time/call/storage ceilings and all historical science.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source: first complete weekly field inventory across existing originals.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Verify original NAS objects and extract bounded source fields without economic design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-influenza-weekly-fields',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'originals':264,'network_calls':0}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'field-inventory.json').exists()
    for path in CODE:assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    rb=Readback(s);inventory=read_json(rb.member(SOURCE123,'attachment-inventory.json'))['records'];records=[];readers={};begun=time.perf_counter()
    for entry in inventory:
        period=entry['period'];original=entry['complete_original']
        if original is None:records.append({'period':period,'status':'missing_original','source_ready_for_development':False});continue
        root,readerfile,texts=input_paths(entry);pdf=rb.member(root,original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes']
        key=(str(root),readerfile)
        if key not in readers:readers[key]=read_json(rb.member(root,readerfile))['PDFs']
        matches=[r for r in readers[key] if r.get('source_sha256',r.get('source',{}).get('sha256'))==original['sha256']];assert len(matches)==1
        source_record=matches[0];meta=source_record.get('result',source_record);assert meta['pages']==original['pages']
        results={};textrefs={}
        for engine,name in texts.items():
            p=rb.member(root,name);results[engine]=parse_engine(p.read_text(encoding='utf-8'),period);textrefs[engine]=rb.manifest(root)[name];assert results[engine]['pages']==meta['pages']
        parentroot=Path(entry['notice_source_root']);parent=rb.member(parentroot,entry['notice_file']);assert file_hash(parent)==entry['notice_sha256']
        header=Header();header.feed(parent.read_text(encoding='utf-8-sig'));dates=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(header.headers['h5']))
        comparison=compare_engines(results);record={'period':period,'status':'extracted','original':original,'notice_ref':rb.manifest(parentroot)[entry['notice_file']],
            'notice_dates':dates,'notice_URL':entry['notice_url'],'PDF_URL':entry['PDF_URL'],'reader_ref':rb.manifest(root)[readerfile],'text_refs':textrefs,'metadata':meta.get('metadata',{}),
            'engines':results,'comparison':comparison,'source_ready_for_development':False,'all_page_visual_review':False}
        write_json(OUT/'periods'/f'{period}.json',record);records.append({'period':period,'status':'extracted','file':f'periods/{period}.json','sha256':file_hash(OUT/'periods'/f'{period}.json'),'comparison':comparison,
            'table_pages':{k:[t['physical_page'] for t in v['tables']] for k,v in results.items()},'metadata':meta.get('metadata',{}),'notice_dates':dates})
        if len(records)%25==0:print(json.dumps({'periods_processed':len(records),'seconds':time.perf_counter()-begun}),flush=True)
    extracted=[r for r in records if r['status']=='extracted'];metrics={'periods':len(records),'originals':len(extracted),'missing_originals':1,'network_calls':0,'pages_in_originals':sum(r['complete_original']['pages'] for r in inventory if r['complete_original']),
        **{key:sum(bool(r['comparison'][key]) for r in extracted) for key in ['complete_tables_both_engines','table_values_equal','table_arithmetic_pass','ILI_equal_and_bound','numeric_field_extraction_agrees']}}
    anomalies=[{'period':r['period'],'comparison':r.get('comparison'),'table_pages':r.get('table_pages'),'status':r['status']} for r in records if r['status']!='extracted' or not r['comparison']['numeric_field_extraction_agrees']]
    write_json(OUT/'field-inventory.json',{'records':records,'metrics':metrics,'anomalies':anomalies,'complete':True,'candidate_designed':False,'source_ready_for_development':False})
    write_json(OUT/'NAS-readback.json',{'objects':rb.verified,'references':rb.references,'fresh_full_NAS_hash_per_unique_digest':True,'network_calls':0})
    print(json.dumps(metrics),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    assert read_json(OUT/'field-inventory.json')['complete']
    for path in CODE:assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-weekly-fields.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
