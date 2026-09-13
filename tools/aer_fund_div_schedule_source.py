"""Source142: explicit retained-provider schedule scope before economic design."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];PREP=ROOT/'artifacts/aer-fund-div-schedule-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-schedule-v1'
TRIAL='AER-FUND-DIV-SCHEDULE-142';DIRECTION='fund-dividend-retained-implementation-schedule'
BEFORE='898f559823702edbf6a19af63d2bb6613055e5283e50441e6e21080295dd9d01';PARENT='8ac0a263b124b05fc4cdf70d54d25ac8751e4da3';CAP=128*1024**2;SECONDS=1200
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_schedule.py',ROOT/'docs/adaptive-etf-fund-div-schedule-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before['sha256']==BEFORE and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not PREP.exists() and not OUT.exists() and git('rev-parse','HEAD')==PARENT
    PREP.mkdir();write_json(PREP/'lane-before.json',before);hist=[]
    for i,query in enumerate(['fund_div','dividend']):
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50'];p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (PREP/f'history-{i}.json').write_bytes(p.stdout);(PREP/f'history-{i}-stderr.txt').write_bytes(p.stderr);assert p.returncode==0;body=json.loads(p.stdout.decode('utf-8'));hist.append({'query':query,'command':cmd,'returncode':p.returncode,'matches':len(body['legacy']['matches']),'truncated':body['legacy']['results_truncated']})
    write_json(PREP/'history-process.json',hist);sources={};selection={};physical={}
    for number,label in [(132,'fund-div-fields'),(136,'fund-div-dates'),(138,'fund-div-daily'),(139,'fund-div-query'),(140,'fund-div-response'),(141,'fund-div-price')]:
        r=read_json(ROOT/f'reports/aer-{label}-review.json');m=read_json(s.resolve(r['source_ref']['sha256']))['files'];s.resolve(r['review_ref']['sha256']);sources[str(number)]={'source_ref':r['source_ref'],'review_ref':r['review_ref']}
        if number==132:names=['capture.json','field-semantic-review.json','raw/001/response.body','linked-document/raw/000/response.body']
        elif number==136:names=['date-semantic-review.json','raw/000/response.body','raw/000/headers.txt','capture.json']
        elif number==138:
            names=['raw-observations.json','diagnostic-event-groups.json','daily-input.parquet','daily-verification.json','inputs/source131/targets.parquet'];index=read_json(s.resolve(m[names[0]]['sha256']))
            for item in index['responses']:
                sha=item['sha256']
                if sha in physical:continue
                name=next(n for n,v in m.items() if v['sha256']==sha);physical[sha]={'member':'source138/'+name,'ref':m[name]};names.append(name)
        elif number==139:names=['query-envelope-review.json','source-function-evidence.json','next-source-boundaries.json']
        elif number==140:names=['response-shape-review.json','original159930-proof.json','review.json','provider/receipt.json','provider/transport.json']+[n for n in m if n.startswith('provider/') and n.endswith('.json') and n not in ['provider/receipt.json','provider/transport.json']]
        else:names=['source-coherence.json','valuation-boundary-review.json','observed-flag-review.json','review.json','inputs/source131/market-validation.json']
        for name in names:selection[f'source{number}/{name}']={'source':str(number),'member':name,'ref':m[name]}
    write_json(PREP/'discovery.json',{'sources':sources,'selection':selection,'physical_response_objects':physical,'history':hist,'notes':['141 next_action text says20+4responseevidence; its actual metrics prove40old+4newcarrierstructureevidence. Retain original wording and use verified44actualcodes here.','Previous goal turn made source/evidence/central/Git progress; no repeated blocking condition. Current history is lexical and may be truncated; not proof of mechanism novelty.']})
    assert l.status()==before;print(json.dumps({'selected_members':len(selection),'physical_response_objects':len(physical),'history':hist},ensure_ascii=False),flush=True)

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state));d=read_json(PREP/'discovery.json')
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and not h['lease'] and not h['pending_trials'] and h['next_round']==211 and not OUT.exists()
    assert state['used']['trials']==old['budget']['trials']==141 and state['used']['attempts']==old['budget']['attempts']==140 and old['plan_allocation']=={'engineering':121,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and h['budget_remaining']['data_calls']==1 and git('rev-parse','HEAD')==PARENT
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    pf={**d,'git_parent':PARENT,'code_refs':{p.name:ref(p) for p in CODE},'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py')};write_json(PREP/'preflight.json',pf)
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Preserve138allrawandoutsidewindowconflicts,139query/persistence/caplimitations,140valid-emptystructureandfailedstartup,141priceandnontradeablevaluationboundaries. Conditionally read observed implementation schedules only; never relabel complete real events or first vintages. Future mechanism must fit actual qualified fields and original science.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Determine whether all actual carrier-days can consume coherent retained implementation schedules under explicit conditional clocks, with raw traceability and no arbitrary missing-event imputation.',
     'falsifier':'Missing response structure, missing required material fields, unresolved economic tuple/clock conflict, unavailable actual carrier/day, or untraceable row blocks conditional input qualification. No complete-event or first-vintage claims even if checks pass.',
     'diagnostic_question':'Are retained provider implementation schedules coherent and fully readable for the unchanged actual44/1222 source scope, and what exact fields remain outside that qualification?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[v['source_ref'] for v in pf['sources'].values()]+[prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':pf['code_refs'],'actual_carriers':44,'formation_dates':1222,'network_calls':0,'candidate_designed':False,'new_accounts':0,'maximum_tushare_points':8000,
      'qualified_field_candidates':['ts_code','ann_date','imp_anndate','div_proc','record_date','ex_date','pay_date','div_cash_cny_per_share','conditional_available_at','active_schedule_ids','record_date_flags','ex_date_flags','pay_date_flags'],
      'clock':'Asia/Shanghai implementation date +1calendar day00:00; actual formation23:59; ann_date must agree with implementation date in consumed rows.',
      'scope':'Provider-returned implementation schedules active inactualwindow. Empty lists mean no retained active schedule; neither complete real event history nor past first-vintage availability is certified.',
      'primary_date_adjudication':{'raw_id':'154fe7bb52ae0cfd0e36999fb04c5cd73354c3fbbe1d91dcff709e79ec2c412e:159919.SZ:2','from':'20210910','to':'20210913','field':'ex_date','primary_sha256':'9afce15d269e3d69aca138709cae75dd3f669c4395a7ece308ba4790b2943afc'},
      'no_qualification':['complete_or_absent_real_events','historical_immutable_first_vintage','withdrawal_revision_completeness','actual_investor_credit_time','tax','base_unit_division','past_nonmaterial_history_statistics','economic_or_deployment_qualification']}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'One bounded zero-network engineering input qualification after141 source coherence. Add1engineeringplan/attempt only; preserve time/request/storage totals, failures, samples and research rules.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'保留提供方实施公告日程的实际日度消费资格','difference':'Explicit source field and clock qualification after138-141, no economic design.',
     'scope':{'assets':old['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'available','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'fund_div; dividend','memory_application':memory,'history_refs':plan['data_refs'],
     'reopening':{'reason':memory,'evidence_refs':[pf['sources']['141']['source_ref'],pf['sources']['140']['source_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore raw references, apply only the frozen primary date adjudication in derived views, independently validate actual daily source consumption and qualify exact field scope.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-schedule',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance');print(json.dumps({'trial':TRIAL,'selected_members':len(pf['selection'])}),flush=True)

def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for name,item in pf['selection'].items():
        p=OUT/'inputs'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(item['ref']['sha256']).read_bytes());assert file_hash(p)==item['ref']['sha256']
    p=subprocess.run([sys.executable,'-B',str(CODE[1]),str(OUT)],cwd=ROOT,capture_output=True);(OUT/'checker-stdout.txt').write_bytes(p.stdout);(OUT/'checker-stderr.txt').write_bytes(p.stderr);write_json(OUT/'checker-process.json',{'returncode':p.returncode});assert p.returncode==0;print(p.stdout.decode('utf-8'),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);r=read_json(OUT/'review.json');e=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json');q=read_json(OUT/'input-qualification.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and r['source_ready_for_development']==q['source_ready_for_development']
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    l.heartbeat(e['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']});l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action'],'status':'inconclusive'})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-schedule.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report;print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','run','finish']);a=p.parse_args();{'prepare':prepare,'start':start,'run':run,'finish':finish}[a.action]()
