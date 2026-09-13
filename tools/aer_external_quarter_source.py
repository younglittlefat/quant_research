"""Source157: acquire actual quarterly originals behind already observed SAFE catalogs."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, re, shutil, subprocess, sys
import aer_external_income_source as capture_helper
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-external-quarter-source-v1'
PREP=ROOT/'artifacts/aer-external-quarter-preparation-v1'
TRIAL='AER-EXTERNAL-QUARTER-SOURCE-157'
OLD_DIRECTION='safe-investment-income-external-position-source'
DIRECTION='safe-investment-income-original-quarter-source'
PARENT='c0eeb1a38fff4e42b6cf82a08e7db26ebf87c47f'
BEFORE='6cb13e63513289a0b1f244a07c69599557018b3df0b47e216261c1d987daf32b'
SECONDS=1800
CAP=192*1024**2
MAX_CALLS=90
QUARTERS=[f'{y}Q{q}' for y in range(2021,2027) for q in range(1,5) if (y,q)<=(2026,1)]
CODE=['tools/aer_external_quarter_source.py','docs/adaptive-etf-external-quarter-source.md',
      'tools/aer_external_income_source.py','tools/aer_safe_conversion_source.py','tools/aer_treasury_calendar_source.py']

def now(): return datetime.now(timezone.utc).isoformat()
def ref(p): return {'path':str(p),'sha256':file_hash(p)}
def ledger(): return MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def classify(text):
    if not text.startswith('国家外汇管理局公布') or '初步数' in text: return None
    year=re.search(r'(20\d{2})年',text)
    if not year: return None
    if '国际收支平衡表' in text:
        quarter=re.search(r'年([一二三四])季度',text)
        if not quarter: return None
        kind='bop'; q='一二三四'.index(quarter[1])+1
    elif '国际投资头寸表' in text:
        kind='iip'; month=re.search(r'年(3|6|9)月末',text)
        q=int(month[1])//3 if month else 4 if '年末' in text else None
        if q is None: return None
    else: return None
    period=f'{year[1]}Q{q}'
    return (kind,period) if period in QUARTERS else None

def start():
    s=CentralStore(); l=ledger(); before=l.status(); state=before['state']; h=l.handoff(compact=True); old=deepcopy(l.mandate(state))
    previous=read_json(ROOT/'reports/aer-external-income-review.json')
    assert before['sha256']==BEFORE==previous['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not git('status','--porcelain','src')
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    assert state['used']['trials']==old['budget']['trials']==156 and state['used']['attempts']==old['budget']['attempts']==155
    assert old['plan_allocation']=={'engineering':133,'research':23} and h['budget_remaining']['data_calls']==0 and state['directions'][OLD_DIRECTION]['status']=='active'
    assert not PREP.exists() and not OUT.exists(); PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'handoff-before.json',h)
    searches=[]
    for i,query in enumerate(['投资收益','国际投资头寸']):
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50']
        p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (PREP/f'search-{i}-stdout.txt').write_bytes(p.stdout); (PREP/f'search-{i}-stderr.txt').write_bytes(p.stderr)
        write_json(PREP/f'search-{i}-process.json',{'command':cmd,'returncode':p.returncode,'previous_goal_turn':'Progress: SOURCE156 and H63 produced new actual subcomponent/vintage gaps; 184 NAS references and fresh-process post passed, commit c0eeb1a. All source executions terminal.'})
        assert p.returncode==0; result=json.loads(p.stdout.decode('utf-8-sig')); assert result['continuous']['ledger_sha256']==BEFORE
        write_json(PREP/f'search-{i}.json',result); searches.append({'query':query,'legacy':len(result['legacy']['matches']),'continuous':len(result['continuous']['matches']),'truncated':result['legacy']['results_truncated']})
    sources={'154':state['trials']['AER-SAFE-HISTORY-SOURCE-154']['outcome']['evidence_refs'][0],
             '156':state['trials']['AER-EXTERNAL-INCOME-SOURCE-156']['outcome']['evidence_refs'][0]}
    manifests={k:read_json(s.resolve(obj['sha256']))['files'] for k,obj in sources.items()}; selections={'154':{},'156':{}}; parents=[]; oldurls=set(); links={}
    for prefix in ['', 'inputs/source153/', 'inputs/source153/inputs/source152/']:
        name=prefix+'network-calls.json'; obj=manifests['154'][name]; selections['154'][name]=obj; calls=read_json(s.resolve(obj['sha256']))['calls']
        oldurls.update(c['url'] for c in calls if c.get('status')==200)
        if prefix.endswith('source152/'): continue
        for c in calls:
            if c.get('status')!=200 or not c.get('html_projection') or not re.search(r'/index(?:_\d+)?\.html$',c['url']): continue
            projection=prefix+c['html_projection']; folder=projection.rsplit('/',1)[0]+'/'
            selections['154'].update({n:o for n,o in manifests['154'].items() if n.startswith(folder)})
            parent={'url':c['url'],'projection':'inputs/source154/'+projection,'projection_ref':manifests['154'][projection]}; parents.append(parent)
            for row in read_json(s.resolve(parent['projection_ref']['sha256']))['links']:
                key=classify(row['text'])
                if key:
                    value={'kind':key[0],'quarter':key[1],'url':row['url'],'parent':c['url'],'title':row['text'],'reason':'Observed official non-preliminary quarterly original in previously captured catalog.'}
                    if key in links: assert links[key]['url']==value['url']
                    else: links[key]=value
    for n,o in manifests['156'].items():
        if n.startswith('raw/') or n in ['network-calls.json','review.json','inspection.json','quarterly-panels.json']: selections['156'][n]=o
    oldurls.update(c['url'] for c in read_json(s.resolve(selections['156']['network-calls.json']['sha256']))['calls'] if c.get('status')==200)
    assert len(links)==40 and {p for k,p in links}==set(QUARTERS[:-1])
    assert not any(v['url'] in oldurls for v in links.values())
    memory=state['trials']['AER-EXTERNAL-INCOME-SOURCE-156']['outcome']['finding']['memory_application']+' SOURCE156 raw XML confirms six income subcomponents only in 2026Q1; total income and IIP stocks have longer revised histories. Same source mechanism, original quarter acquisition only. H63 exact company-income mismatch and ten external gaps retained; no A214 formula or economic result.'
    mandate=deepcopy(old)
    for k,v in {'trials':1,'attempts':1,'seconds':1800,'data_calls':90,'storage_bytes':CAP}.items(): mandate['budget'][k]+=v
    mandate['plan_allocation']['engineering']+=1; mandate['requirements_ref']=ref(ROOT/CODE[1])
    pf={'source_refs':sources,'source_selections':selections,'parent_projections':parents,'original_selection':sorted(links.values(),key=lambda r:(r['quarter'],r['kind'])),
        'previous_successful_SAFE_urls':sorted(oldurls),'history63_ref':previous['history_ref'],'review156_ref':previous['review_ref'],
        'before_sha256':BEFORE,'git_parent':PARENT,'search_counts':searches,'memory_application':memory,
        'code_refs':{n:ref(ROOT/n) for n in CODE},'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()}}
    write_json(PREP/'preflight.json',pf); write_json(PREP/'mandate.json',mandate)
    for name in CODE:
        dest=PREP/'code'/name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,dest)
    prep=s.freeze_tree(PREP)
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'SOURCE156 qualified no original quarter versions; 40 exact official original links now observed in retained catalogs. Add one engineering plan/attempt, 1800 seconds, 90 GETs and 192MiB; preserve all prior usage, failures, exposures and science.'})
    revised=l.status()['state']; expected=deepcopy(state['directions']); expected[OLD_DIRECTION]['status']='prior_mandate'; assert revised['directions']==expected
    for k in ['used','trials','exposures','rounds','confirmations']: assert revised[k]==state[k]
    assert revised['versions'][:-1]==state['versions']
    olddir=state['directions'][OLD_DIRECTION]; direction={k:deepcopy(olddir[k]) for k in ['mechanism','scope','data_status','first_falsifier','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source mechanism reopened to acquire 21 quarters of BOP/IIP original releases, including 40 exact already observed links.',
        priority_reason='Actual original field/vintage evidence before full input preparation or economic design.',memory_application=memory,history_refs=[sources['156'],previous['review_ref'],prep],
        reopening={'reason':'Mandate revision marked the old source direction prior_mandate. Continue original-quarter qualification with its current-table gaps and all charges intact.','evidence_refs':[sources['156'],previous['review_ref'],prep]})
    l.direction(direction)
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
        'resources':{'seconds':SECONDS,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Original quarterly formal BOP/IIP releases may retain contemporaneous fields and distinct own publication clocks.',
        'falsifier':'Missing original rows, ambiguous periods/signs/units, later changing attachments or publication/version gaps prevent complete input admission.',
        'diagnostic_question':'Can actual original quarterly BOP and IIP values be recovered for the fixed 21-quarter source window, and which versions and clocks do they support?',
        'diagnostic_code_ref':ref(__file__),'memory_application':memory,'data_refs':[prep,sources['156'],previous['review_ref']],
        'source_contract':{'quarters':QUARTERS,'max_GETs':MAX_CALLS,'max_catalog_GETs':4,'max_original_GETs':42,'max_searches':0,'max_response_bytes':8*1024**2,
            'max_raw_bytes':32*1024**2,'timeout_seconds':30,'automatic_retries':0,'automatic_redirects':False,'candidate_designed':False,'new_accounts':0,'full_Base_prepare_required_before_design':True}}
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Acquire observed quarterly originals and linked tables; resolve actual field/clock/version coverage.'})
    l.plan(plan); token=l.claim(TRIAL,owner='primary-agent-external-quarter',lease_seconds=2400)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':now()}); write_json(OUT/'plan.json',plan); write_json(OUT/'network-calls.json',{'calls':[]})
    shutil.copytree(PREP,OUT/'provenance/preparation'); write_json(OUT/'preparation-ref.json',prep); proofs=[]
    for key,members in selections.items():
        for n,obj in members.items():
            dest=OUT/f'inputs/source{key}'/n; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(s.resolve(obj['sha256']),dest); assert file_hash(dest)==obj['sha256']
            proofs.append({'source':key,'member':n,'ref':obj,'destination':dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json',{'references':proofs})
    write_json(OUT/'request-selection-000.json',{'trial_id':TRIAL,'requests':pf['original_selection']})
    print(json.dumps({'preparation_ref':prep,'initial_originals':len(links),'restored_members':len(proofs),'search_counts':searches}),flush=True)

def parent_proof(url,parent):
    calls=read_json(OUT/'network-calls.json')['calls']; current=next((c for c in calls if c['url']==parent and c.get('html_projection') and c.get('status')==200),None)
    if current: path=OUT/current['html_projection']
    else: path=OUT/next(p for p in read_json(PREP/'preflight.json')['parent_projections'] if p['url']==parent)['projection']
    assert url in {r['url'] for r in read_json(path)['links']}; return ref(path)

def capture(path):
    selected=read_json(path); old=read_json(OUT/'network-calls.json')['calls']; combined=old+selected['requests']
    assert sum(c['kind']=='catalog' for c in combined)<=4 and sum(c['kind'] in ['bop','iip'] for c in combined)<=42
    assert all(r['kind'] in ['catalog','bop','iip','attachment'] for r in selected['requests'])
    for name,value in {'OUT':OUT,'PREP':PREP,'TRIAL':TRIAL,'MAX_CALLS':MAX_CALLS,'SEEDS':[],'parent_proof':parent_proof}.items(): setattr(capture_helper,name,value)
    capture_helper.capture(path)

def finish():
    s=CentralStore(); l=ledger(); r=read_json(OUT/'review.json'); e=read_json(OUT/'execution.json'); pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and not r['source_ready_for_new_design']
    for n in CODE: assert file_hash(ROOT/n)==pf['code_refs'][n]['sha256']
    for n,digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n)==digest
    calls=read_json(OUT/'network-calls.json')['calls']; assert len(calls)<=MAX_CALLS and all(c.get('finished_at') for c in calls)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':len(calls),'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.heartbeat(e['token'],lease_seconds=2400); bundle=s.freeze_tree(OUT)
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':r['explanation'],'next_action':r['next_action'],'resume_condition':r['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'history_ref':pf['history63_ref'],'usage':usage,'handoff':l.handoff(compact=True)}
    dest=ROOT/'reports/aer-external-quarter-source.json'; write_json(dest,report); obj=s.stage_object(dest); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['start','capture','finish']); p.add_argument('--selection'); a=p.parse_args()
    {'start':start,'capture':lambda:capture(Path(a.selection)),'finish':finish}[a.action]()
