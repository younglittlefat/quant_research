"""Source132: primary field documentation and one observed fund-dividend record."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,shutil,subprocess,time
from aer_energy_output_source import OriginalHTML
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];HISTORY=ROOT/'artifacts/aer-history-v51'
PREP=ROOT/'artifacts/aer-fund-div-fields-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-fields-v1'
TRIAL='AER-FUND-DIV-FIELDS-132';DIRECTION='fund-dividend-field-semantics-and-announcement-source'
BEFORE='bebb3fa0e5898be343559d660089e5a650f913c03b44b022c3f5ad396be676b9'
CAP=96*1024**2;SECONDS=1200;MAX_CALLS=4;RESPONSE_CAP=4*1024**2
CURL=Path('C:/Windows/System32/curl.exe')
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-fund-div-field-source.md',ROOT/'tools/aer_energy_output_source.py',
      ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
def ref(path):return {'path':str(path),'sha256':file_hash(path)}

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==131 and state['used']['attempts']==old['budget']['attempts']==130
    assert old['plan_allocation']=={'engineering':111,'research':20} and h['budget_remaining']['data_calls']==0
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    assert not PREP.exists() and not OUT.exists()
    history=ref(HISTORY/'artifact_bundle.json');assert history['sha256']=='2611b6159abd23c53915f9c5599d5526cd5b17f5af1f70b0fbc597fb3ea8b53c'
    for name,obj in read_json(s.resolve(history['sha256']))['files'].items():assert file_hash(HISTORY/name)==obj['sha256'] and s.resolve(obj['sha256']).stat().st_size==obj['byte_size']
    source=state['trials']['AER-ENERGY-OUTPUT-DAILY-131']['outcome']['evidence_refs'][0];s.resolve(source['sha256'])
    boundary=read_json(HISTORY/'exact-source-boundaries.json');assert not boundary['new_formula']
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=MAX_CALLS;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE};tracked=subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()
    write_json(PREP/'preflight.json',{'source131_ref':source,'history_ref':history,'observed_boundaries':boundary,'code_refs':code_refs,
      'tracked_source_hashes':{n:file_hash(ROOT/n) for n in tracked},'git_parent':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
      'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),'previous_goal_turn':'Progress:31 history queries and exact A197 native-account closure registered in MySQL; commit daaeb55; no new candidate.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Keep I84/I112 dividend cleanliness and blackout definitions, the P0-03 zero-event readiness limitation, A197 zero intervention, and all old failures. No novelty claim from absent lexical hits; sample field validation is not full announcement qualification.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
     'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
     'expected':'Resolve primary meanings of fund_div cash, base_unit and announcement/event dates, and identify the observed same-event row differences before any full input qualification.',
     'falsifier':'Unclear units or announcement roles, unexplained duplicate rows, or unavailable primary documentation block that field interpretation. One example cannot prove full historical readiness.',
     'diagnostic_question':'Do primary field definitions justify a per-share cash amount and dated event interpretation for the observed 512400 record, and what remains unresolved?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,history,prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'curl_ref':ref(CURL),'max_calls':MAX_CALLS,'discovery_calls':1,'max_distinct_document_gets':3,
      'discovery_query':'site:tushare.pro fund_div div_cash base_unit 基金分红',
      'allowed_hosts':['tushare.pro','www.tushare.pro'],'response_cap':RESPONSE_CAP,
      'observed_source':boundary['observed_current_source'],'observed_example':{'ts_code':'512400.SH','ann_date':'20240911'},
      'source_ready_for_development':False,'candidate_designed':False,'new_market_api_calls':0,'new_accounts':0}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'history51 found exact dividend-cleanliness contracts and a concrete unit/same-event ambiguity in already archived 512400 rows; add one engineering plan/attempt and four documentation calls, retaining all other ceilings and scientific conditions.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'ETF分红原字段单位、公告时点与同事件记录的来源语义核验','difference':'Source-only reopening of observed raw field semantics, not a new dividend-return or timing formula.',
      'scope':{'assets':['512400.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable',
      'first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'ex-dividend','memory_application':memory,'history_refs':plan['data_refs']})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read primary fund_div documentation and the frozen example; preserve all raw records and keep full event/candidate readiness false.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-fields',lease_seconds=3600)['token'];OUT.mkdir()
    write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(HISTORY,OUT/'provenance/history')
    print(json.dumps({'trial':TRIAL,'max_source_calls':MAX_CALLS,'new_accounts':0}),flush=True)

def capture():
    plan=read_json(OUT/'plan.json');routes=read_json(OUT/'discovered-documents.json');l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert routes['discovery_calls']==1 and 1<=len(routes['documents'])<=3 and len({r['url'] for r in routes['documents']})==len(routes['documents'])
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert file_hash(CURL)==plan['source_contract']['curl_ref']['sha256'];records=[]
    for i,route in enumerate(routes['documents']):
        url=route['url'];parts=urlsplit(url);assert parts.scheme=='https' and parts.hostname in plan['source_contract']['allowed_hosts'] and not parts.username and not parts.password and parts.port in [None,443]
        d=OUT/'raw'/f'{i:03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';started=time.perf_counter();row={**route,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',url]
        try:
            proc=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(proc.stdout);(d/'curl-stderr.txt').write_bytes(proc.stderr);meta=json.loads(proc.stdout.decode('utf-8'))
            row.update(returncode=proc.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'])
            assert proc.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            parser=OriginalHTML();parser.feed(body.read_bytes().decode('utf-8-sig'));parser.close()
            write_json(d/'inspection.json',{'visible_text':parser.text,'metadata':parser.meta,'links':parser.links,'candidate_designed':False})
            row['status']='received'
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        row['seconds']=time.perf_counter()-started;records.append(row)
        write_json(OUT/'capture.json',{'records':records,'discovery_calls':1,'calls':1+len(records),'complete':len(records)==len(routes['documents'])})
        print(json.dumps({k:row.get(k) for k in ['status','http_status','bytes','error_type']}),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');capture=read_json(OUT/'capture.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and capture['complete'] and not review['source_ready_for_development'] and not review['candidate_designed'] and review['status']=='blocked_qualification'
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    pf=read_json(PREP/'preflight.json');assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items())
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':capture['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['data_calls']<=MAX_CALLS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-fund-div-fields.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','finish']);{'start':start,'capture':capture,'finish':finish}[p.parse_args().action]()
