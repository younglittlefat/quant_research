"""Source133: bounded original-announcement check for one observed fund event."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,shutil,subprocess,time
from aer_energy_output_source import OriginalHTML
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'artifacts/aer-fund-div-original-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-original-v1'
TRIAL='AER-FUND-DIV-ORIGINAL-133';DIRECTION='fund-dividend-observed-original-announcement'
BEFORE='f229c6cc5e3725472cc33eb8a46698723d27339ee1e292375182ddaf4b98b40a'
PARENT='cc93fb48869a13590f1f9d9608b961baf5aa6e46'
CAP=96*1024**2;SECONDS=1200;MAX_CALLS=12;RESPONSE_CAP=8*1024**2
CURL=Path('C:/Windows/System32/curl.exe')
RUNTIME=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe')
POPLER=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin')
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-fund-div-original-source.md',ROOT/'tools/aer_energy_output_source.py',ROOT/'tools/aer_influenza_period_originals_read.py',
      ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    import sys
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status()
    assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists() and not git('diff','--','src')
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    for i,q in enumerate(['512400','fund_dividend']):
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',q,'--limit','50']
        proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (PREP/f'history-{i}-stdout.json').write_bytes(proc.stdout);(PREP/f'history-{i}-stderr.txt').write_bytes(proc.stderr)
        write_json(PREP/f'history-{i}-process.json',{'command':cmd,'returncode':proc.returncode,'query':q})
        assert proc.returncode==0;json.loads(proc.stdout.decode('utf-8'))
        print(json.dumps({'history_query':q,'saved_bytes':len(proc.stdout)}),flush=True)
    proc=subprocess.run([str(RUNTIME),'-B','-c','import pypdf,pdfplumber,sys,json;print(json.dumps({"python":sys.version,"pypdf":pypdf.__version__,"pdfplumber":pdfplumber.__version__}))'],capture_output=True,check=True)
    write_json(PREP/'runtime.json',{'bundled':json.loads(proc.stdout),'prior_project_interpreter_probe':'ModuleNotFoundError: pypdf; read-only probe before trial, resolved by existing bundled interpreter. No install or source request.'})
    assert l.status()==before

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==132 and state['used']['attempts']==old['budget']['attempts']==131
    assert old['plan_allocation']=={'engineering':112,'research':20} and h['budget_remaining']['data_calls']==0 and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    assert git('rev-parse','HEAD')==PARENT and not OUT.exists()
    oldreport=read_json(ROOT/'reports/aer-fund-div-fields-review.json');source=oldreport['source_ref'];manifest=read_json(s.resolve(source['sha256']))['files'];s.resolve(oldreport['review_ref']['sha256'])
    for name in ['review.json','field-semantic-review.json','provenance/history/exact-source-boundaries.json','provenance/history/observed-512400-fund-div.json']:
        p=PREP/'source132'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(manifest[name]['sha256']).read_bytes());assert file_hash(p)==manifest[name]['sha256']
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=MAX_CALLS;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE};tracked=git('ls-files','src').splitlines()
    write_json(PREP/'preflight.json',{'source132_ref':source,'source132_review_ref':oldreport['review_ref'],'source132_members':{n:r for n,r in manifest.items() if (PREP/'source132'/n).exists()},'code_refs':code_refs,
      'git_parent':PARENT,'tracked_source_hashes':{n:file_hash(ROOT/n) for n in tracked},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py')})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Reopen the observed 512400 20240911 unit/event ambiguity only. Preserve I84/I112 cleanliness and blackout formulas, P0-03 zero-event readiness, history51 raw gaps, A197 zero savings, source132 two-row and permission conflicts. No full event readiness or new return formula.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
      'expected':'Adjudicate the observed 512400 20240911 cash, fund units, key dates and distribution rules from actual manager/exchange originals.',
      'falsifier':'Absent or conflicting primary original/version evidence leaves corresponding fields or row identity unresolved. One event never proves full historical source readiness.',
      'diagnostic_question':'Which existing raw values and event identity claims does the primary announcement actually support?',
      'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,oldreport['review_ref'],prep,mandate['requirements_ref']],
      'source_contract':{'code_refs':code_refs,'curl_ref':ref(CURL),'runtime_ref':ref(RUNTIME),'pdftoppm_ref':ref(POPLER/'pdftoppm.exe'),'pdfinfo_ref':ref(POPLER/'pdfinfo.exe'),
        'max_calls':MAX_CALLS,'max_discovery_calls':2,'max_distinct_gets':10,'response_cap':RESPONSE_CAP,'max_pdf_pages':40,'max_visual_pages':8,
        'initial_query':'512400 2024-09-11 分红 公告','followup_query_scope':'Only this observed event, original announcement and stated distribution rules.',
        'route_policy':'Only HTTPS URLs actually observed in saved search output or captured primary originals; primary manager/exchange preferred; no guessed path, no retry, no automatic redirect. Secondary hosts retain their identity.',
        'candidate_designed':False,'new_market_api_calls':0,'new_accounts':0,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Source132 established cash and unit meanings but left concrete 512400 same-event differences unexplained; one bounded primary-announcement check adds one engineering plan/attempt and twelve calls, retaining all old resource use and science.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'512400已观察分红事件的管理人／交易所原公告裁决','difference':'Explicit source-only continuation of132 unit/event ambiguity; not a new economic dividend mechanism.',
      'scope':{'assets':['512400.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],
      'memory_query':'fund_dividend','memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[source,oldreport['review_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Search the observed fund code/date, capture actual primary original links, compare fields and rules, and retain all unresolved version/full-input boundaries.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-original',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'max_calls':MAX_CALLS,'candidate_designed':False}),flush=True)

def capture(route_path):
    plan=read_json(OUT/'plan.json');route=read_json(route_path);l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status']=='running'
    existing=read_json(OUT/'capture.json') if (OUT/'capture.json').exists() else {'records':[]}
    records=existing['records'];assert len(records)<10 and route['url'] not in [r['url'] for r in records]
    evidence=OUT/route['observed_in'];assert route['url'] in evidence.read_text(encoding='utf-8')
    parts=urlsplit(route['url']);assert parts.scheme=='https' and parts.hostname and not parts.username and not parts.password and parts.port in [None,443]
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert file_hash(CURL)==plan['source_contract']['curl_ref']['sha256']
    s=CentralStore();obj=s.stage_object(route_path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==route
    d=OUT/'raw'/f'{len(records):03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';started=time.perf_counter();row={**route,'route_ref':obj,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
    cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',route['url']]
    try:
        p=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(p.stdout);(d/'curl-stderr.txt').write_bytes(p.stderr);meta=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'])
        assert p.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and meta['ssl_verify_result']==0 and 0<body.stat().st_size<=RESPONSE_CAP
        row['kind']='pdf' if body.read_bytes().startswith(b'%PDF-') else 'html'
        if row['kind']=='html':
            parser=OriginalHTML();parser.feed(body.read_bytes().decode('utf-8-sig'));parser.close();write_json(d/'inspection.json',{'visible_text':parser.text,'metadata':parser.meta,'links':parser.links})
        row['status']='received'
    except Exception as exc:
        if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
        row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
    if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
    row['seconds']=time.perf_counter()-started;records.append(row);write_json(OUT/'capture.json',{'records':records,'gets':len(records)});print(json.dumps({k:row.get(k) for k in ['url','status','kind','bytes','error_type']}),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');capture=read_json(OUT/'capture.json');execution=read_json(OUT/'execution.json');discovery=read_json(OUT/'discovery-summary.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not review['source_ready_for_development'] and not review['candidate_designed'] and review['status']=='blocked_qualification'
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    pf=read_json(PREP/'preflight.json');assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    calls=capture['gets']+discovery['calls'];assert 1<=discovery['calls']<=2 and len(discovery['searches'])==discovery['calls'] and calls<=MAX_CALLS
    for row in discovery['searches']:assert file_hash(OUT/row['result_file'])==row['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':calls,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-original.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','capture','finish']);p.add_argument('--route');a=p.parse_args()
    if a.action=='capture':capture(Path(a.route))
    else:{'prepare':prepare,'start':start,'finish':finish}[a.action]()
