"""Source140: recover exact old response evidence, then bounded shape-aware queries."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];PREP=ROOT/'artifacts/aer-fund-div-response-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-response-v1'
TRIAL='AER-FUND-DIV-RESPONSE-140';DIRECTION='fund-dividend-empty-response-shape-qualification'
BEFORE='a9dd40981a0221071213f7e5a3988d3ad5e4a4f11917369a215f8844bea9c3a1';PARENT='3613b3cc45eda7c5c7301431e994053b239060a1'
CAP=128*1024**2;SECONDS=1800;MAX_CALLS=4;CODES=['512010.SH','513100.SH','515000.SH','588000.SH'];RUNTIME=Path('D:/miniconda3/envs/backtesting/python.exe')
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_response_worker.py',ROOT/'docs/adaptive-etf-fund-div-response-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
RUNTIME_CODE={'sdk_client':Path('D:/miniconda3/envs/backtesting/lib/site-packages/tushare/pro/client.py'),'requests_api':Path('D:/miniconda3/envs/backtesting/lib/site-packages/requests/api.py'),'requests_adapters':Path('D:/miniconda3/envs/backtesting/lib/site-packages/requests/adapters.py')}
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists() and not git('diff','--','src')
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','fund_div','--limit','50'];p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'history-stdout.json').write_bytes(p.stdout);(PREP/'history-stderr.txt').write_bytes(p.stderr);write_json(PREP/'history-process.json',{'command':cmd,'returncode':p.returncode,'query':'fund_div'});assert p.returncode==0;v=json.loads(p.stdout.decode('utf-8'))
    cmd=[str(RUNTIME),'-B','-c','import sys,importlib.metadata,json;print(json.dumps({"python":sys.version,"executable":sys.executable,"versions":{n:importlib.metadata.version(n) for n in ["tushare","requests","pandas"]}}))'];p=subprocess.run(cmd,capture_output=True,check=True)
    write_json(PREP/'runtime.json',json.loads(p.stdout));assert read_json(PREP/'runtime.json')['versions']=={'tushare':'1.4.24','requests':'2.32.5','pandas':'2.3.3'}
    write_json(PREP/'operational-notes.json',{'previous_turn':'139 resolved read-only source semantics and named4ambiguousemptycodes plus159930receipt; progress.',
     'runtime_locator_checks':'quant-research venv lacks tushare/requests; D:/git/backtesting/.venv does not exist; PATH Python310 has no relevant modules. Existing recorded probe launcher points to D:/miniconda3/envs/backtesting/python.exe, verified installed versions. No installs or provider calls during location.'})
    assert l.status()==before;print(json.dumps({'history_matches':len(v['legacy']['matches']),'truncated':v['legacy']['results_truncated'],'runtime_verified':True}),flush=True)

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==139 and state['used']['attempts']==old['budget']['attempts']==138 and old['plan_allocation']=={'engineering':119,'research':20}
    assert h['budget_remaining']['data_calls']==5 and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    sources={};selection={};pointers={}
    for number,report,auditkey in [(107,'energy-carrier','audit_ref'),(139,'fund-div-query','review_ref')]:
        r=read_json(ROOT/f'reports/aer-{report}-review.json');m=read_json(s.resolve(r['source_ref']['sha256']))['files'];s.resolve(r[auditkey]['sha256']);sources[str(number)]={'source_ref':r['source_ref'],'review_ref':r[auditkey]}
        if number==107:names=['plan.json','execution.json','aer_data_source_probe.py','provider/receipt.json','provider/02-fund_div.parquet']
        else:
            names=['query-envelope-review.json','source-function-evidence.json','next-source-boundaries.json','inputs/source138/inputs/source134/raw-source-index.json','inputs/source138/inputs/source135/recovery-index.json','current/scripts/research/adaptive_etf_rotation/adaptive_etf_rotation_ten_base_actions.py']
            idx=read_json(s.resolve(m[names[4]]['sha256']))
            for o in idx['objects']:
                if o['origin']['phase']=='contracts':continue
                name='inputs/source138/inputs/source135/'+o['file'];body=read_json(s.resolve(m[name]['sha256']))
                code=body.get('params',{}).get('ts_code')
                if code in CODES:pointers[code]={'original_ref':m[name],'paths':o['observed_paths'],'member':name};names.append(name)
            assert set(pointers)==set(CODES)
            codes=read_json(s.resolve(m['plan.json']['sha256']))['source_contract']['actual_codes']
        for name in names:selection[f'source{number}/{name}']={'source':str(number),'member':name,'ref':m[name]}
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE};runtime_refs={k:ref(p) for k,p in RUNTIME_CODE.items()}
    write_json(PREP/'preflight.json',{'sources':sources,'selection':selection,'old_pointers':pointers,'actual_codes':codes,'git_parent':PARENT,'code_refs':code_refs,'runtime_code_refs':runtime_refs,
     'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),'runtime_ref':ref(RUNTIME)})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    for key,p in RUNTIME_CODE.items():shutil.copyfile(p,PREP/(key+'.py'))
    prep=s.freeze_tree(PREP);memory='139named4None-or-empty ambiguity codes and159930original-first proof. Preserve39existingstructured/nonemptycodes,all8DBcounterexamples,currentupsert-vintage limits,old scripts/currentdependency identities,138datefailure/ex-dateconflict,61primaryoriginalgaps and all economic failures. No raw replacement or full completeness from valid empty responses.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
     'expected':'Recover159930originalshapeproof; resolve four oldreturn-type ambiguities from exact NAS versions or atmost4newverifiedstructuredresponses.',
     'falsifier':'No exact structured evidence, permission/error/None/missing columns, code mismatch or local cap leaves response qualification unresolved. Newpositive-versus-oldempty requires a source-difference review before any strategy.',
     'diagnostic_question':'Do the four ambiguous zero-row envelopes represent valid structured provider responses, and can159930be established fromits archivedproducerandreceipt withouta newrequest?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[v['source_ref'] for v in sources.values()]+[prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'runtime_code_refs':runtime_refs,'runtime_ref':ref(RUNTIME),'actual_codes':codes,'query_candidates':CODES,'max_calls':MAX_CALLS,'max_versions_per_path':10,
      'fixed_provider_url':'http://api.waditu.com/dataapi/fund_div','transport':'Existing SDK service; onePOST pereligiblecode, noautomaticretryorredirect; auditmetadata only, never persist auth or vendor error text.',
      'minimum_points_declared':2000,'points_ceiling':8000,'row_limit':2000,'credential_mechanism':'Reuse existing local-defaults profile and existing read_token helper as established source probe; no credentials in outputs.',
      'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'139localized4ambiguouszeroenvelopesand159930originalproof; add1engineeringplan/attempt anduse<=4of5existingcalls. Noincreaseinrequest/time/storageceilings;allolduseandsciencepreserved.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'四个分红零行响应的真实返回结构及159930原回执核验','difference':'Source-only evidence gap closure from139, no strategy or economic formula.',
     'scope':{'assets':codes,'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'fund_div',
     'memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[sources['139']['source_ref'],sources['107']['source_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore old response andproducer hashes; check exactsourceversions; query onlyremainingfourcodeambiguities withrecorded shape/transport.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-response',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'selected_members':len(selection),'max_new_calls':MAX_CALLS}),flush=True)

def restore():
    import pandas as pd
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for name,item in pf['selection'].items():
        p=OUT/'inputs'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(item['ref']['sha256']).read_bytes());assert file_hash(p)==item['ref']['sha256']
    oldplan=read_json(OUT/'inputs/source107/plan.json');probe=OUT/'inputs/source107/aer_data_source_probe.py';assert file_hash(probe)==oldplan['source_contract']['code_refs']['aer_data_source_probe.py']['sha256']
    receipt=next(r for r in read_json(OUT/'inputs/source107/provider/receipt.json')['requests'] if r['endpoint']=='fund_div');p=OUT/'inputs/source107/provider/02-fund_div.parquet';frame=pd.read_parquet(p)
    assert receipt['status']=='empty_response' and receipt['rows']==0 and receipt['parameters']=={'ts_code':'159930.SZ'} and receipt['sha256']==file_hash(p) and frame.empty and set(receipt['required_fields'])<=set(frame.columns)
    text=probe.read_text(encoding='utf-8');assert 'assert len(frame) <' in text and "assert set(spec['required_fields']) <= set(frame.columns)" in text and "status='received' if len(frame) else 'empty_response'" in text
    index=read_json(OUT/'inputs/source139/inputs/source138/inputs/source134/raw-source-index.json')['sources'];prior=next(x for x in index if x['code']=='159930.SZ');assert prior['sha256']==file_hash(p)
    write_json(OUT/'original159930-proof.json',{'receipt':receipt,'columns':list(frame.columns),'rows':len(frame),'original_parquet_sha256':file_hash(p),'original_producer_sha256':file_hash(probe),'historical_plan_code_matches':True,'not_None_or_missing_columns_at_original_capture':True,
     'original_execution_started_at':read_json(OUT/'inputs/source107/execution.json')['started_at'],'exact_original_retrieved_at_unavailable':True,'new_calls':0})
    routes=[];eligible=[]
    for code,ptr in pf['old_pointers'].items():
        original=read_json(OUT/'inputs/source139'/ptr['member']);assert original['params']=={'ts_code':code} and original['status']=='completed' and original['rows']==[]
        records=[];qualified=[]
        for path in ptr['paths']:
            key='backtesting:'+str(Path(path));versions=s.source_versions(key);assert len(versions)<=10
            for v in versions:
                p=s.resolve(v['sha256']);dest=OUT/'old-versions'/v['sha256'];dest.parent.mkdir(exist_ok=True);dest.write_bytes(p.read_bytes());body=read_json(dest)
                strong=body.get('params')=={'ts_code':code} and body.get('endpoint')=='fund_div' and isinstance(body.get('fields'),list) and len(body['fields'])==16 and isinstance(body.get('rows'),list)
                if strong:qualified.append(v)
            records.append({'source_key':key,'versions':versions})
        if not qualified:eligible.append(code)
        routes.append({'code':code,'original_ref':ptr['original_ref'],'exact_path_searches':records,'strong_return_structure_versions':qualified,'new_query_needed':not bool(qualified)})
    write_json(OUT/'request-eligibility.json',{'records':routes,'query_codes':eligible,'max_calls':4,'scope':'Exact previously observed originalpath source_versions only; no claim of exhaustive NAS search. Old collapsed return envelopes remain preserved.'})
    print(json.dumps({'159930_original_shape_verified':True,'query_codes':eligible,'source_version_counts':[sum(len(x['versions']) for x in r['exact_path_searches']) for r in routes]}),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);r=read_json(OUT/'review.json');e=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json');receipt=read_json(OUT/'provider/receipt.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and not r['source_ready_for_development'] and r['status']=='blocked_qualification'
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    calls=receipt['calls'];assert calls<=MAX_CALLS and calls==sum(x['calls'] for x in receipt['requests'])
    l.heartbeat(e['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':calls,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-response.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','restore','finish']);a=p.parse_args();{'prepare':prepare,'start':start,'restore':restore,'finish':finish}[a.action]()
