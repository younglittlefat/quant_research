"""Source158: qualify actual original quarterly inputs on the complete real Base."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, re, shutil, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-external-input-source-v1'
PREP=ROOT/'artifacts/aer-external-input-preparation-v1'
TRIAL='AER-EXTERNAL-INPUT-SOURCE-158'
OLD_DIRECTION='safe-investment-income-original-quarter-source'
DIRECTION='safe-external-quarter-actual-daily-input'
PARENT='683e2db5c4ed33415b328389abb790784bbc6dd1'
BEFORE='497f2de784fb35189a9f778c845289fbe197a80411904ea45c74a06b1cb72653'
SECONDS=900
CAP=300*1024**2
QUARTERS=[f'{y}Q{q}' for y in range(2021,2027) for q in range(1,5) if (y,q)<=(2026,1)]
FIELDS=[f'{kind}_r{row:02}' for kind,count in [('bop',40),('iip',50)] for row in range(1,count+1)]
AMBIGUOUS=[f'iip_r{r:02}' for r in [5,8,11,32,35,38]]
QUALIFIED=[f for f in FIELDS if f not in AMBIGUOUS]
CODE=['tools/aer_external_input_source.py','tools/aer_external_input_prepare.py','docs/adaptive-etf-external-input-source.md',
      'tools/aer_safe_input_prepare.py','tools/aer_external_quarter_inspect.py','tools/aer_treasury_calendar_source.py']
def ref(p): return {'path':str(p),'sha256':file_hash(p)}
def ledger(): return MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def start():
    s=CentralStore(); l=ledger(); before=l.status(); state=before['state']; h=l.handoff(compact=True); old=deepcopy(l.mandate(state)); prior=read_json(ROOT/'reports/aer-external-quarter-review.json')
    assert before['sha256']==BEFORE==prior['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not PREP.exists() and not OUT.exists()
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    assert state['used']['trials']==old['budget']['trials']==157 and state['used']['attempts']==old['budget']['attempts']==156
    assert old['plan_allocation']=={'engineering':134,'research':23} and state['directions'][OLD_DIRECTION]['status']=='active'
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']+128*1024**2>=CAP
    post=read_json(s.resolve('02003af6934d141bb3f44a52c6ee639fde5e62f133996fc91ccc9fb13c274a0c'))['files']; pp=read_json(s.resolve(post['post-commit.json']['sha256']))
    assert pp['git_head']==PARENT and pp['ledger_sha256']==BEFORE and pp['git_clean']
    sources={k:state['trials'][t]['outcome']['evidence_refs'][0] for k,t in [('157','AER-EXTERNAL-QUARTER-SOURCE-157'),('150','AER-CREDIT-TAIL-SOURCE-150')]}
    manifests={k:read_json(s.resolve(v['sha256']))['files'] for k,v in sources.items()}
    market_selection={n:o for n,o in manifests['150'].items() if n.startswith('inputs/market148/')}
    assert len(market_selection)==565 and sum(o['byte_size'] for o in market_selection.values())==193932447
    market=read_json(s.resolve(manifests['150']['market-validation.json']['sha256']))
    articles=read_json(s.resolve(manifests['157']['original-articles.json']['sha256'])); tables=read_json(s.resolve(manifests['157']['original-tables.json']['sha256']))
    names=['original-articles.json','original-tables.json','original-accounting.json','original-quarter-ytd-comparison.json','current-version-comparison.json','inspection.json','review.json','network-calls.json','inspection-plan-v2.json']
    selected={n:manifests['157'][n] for n in names}; originals=[]; registry=[]
    calls=read_json(s.resolve(selected['network-calls.json']['sha256']))['calls']
    for a in articles:
        c=calls[a['index']]; assert c['url']==a['url'] and c['status']==200
        for tail in ['response.body','decoded.html','headers.txt']:
            name=f"raw/{a['index']:03}/{tail}"; selected[name]=manifests['157'][name]
        originals.append({'kind':a['kind'],'quarter':a['quarter'],'index':a['index'],'call':c})
    assert len(originals)==42 and sum(o['byte_size'] for o in selected.values())<32*1024**2
    for field in FIELDS:
        kind,row=field.split('_r'); row=int(row); labels={t['quarter']:t['rows'][row-1]['label'] for t in tables if t['kind']==kind and not t['cumulative']}
        assert sorted(labels)==QUARTERS; variants=sorted({re.sub(r'\s+','',v) for v in labels.values()})
        assert (len(variants)>1)==(field in AMBIGUOUS)
        registry.append({'field':field,'kind':kind,'row_number':row,'unit':'USD100million','period_kind':'single_quarter_flow' if kind=='bop' else 'quarter_end_position',
            'labels_by_quarter':labels,'normalized_labels':variants,'cross_period_semantics_qualified':field in QUALIFIED})
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'handoff-before.json',h); searches=[]
    for i,query in enumerate(['初次收入','国际投资头寸']):
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50']; p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (PREP/f'search-{i}-stdout.txt').write_bytes(p.stdout); (PREP/f'search-{i}-stderr.txt').write_bytes(p.stderr)
        write_json(PREP/f'search-{i}-process.json',{'command':cmd,'returncode':p.returncode,'previous_goal_turn':'Progress: SOURCE157 completed 42 original quarter pages and 6420 raw values, retained revision and schema failures, passed 777 NAS references and fresh-process post, commit683e2db. All processes terminal.'})
        assert p.returncode==0; search=json.loads(p.stdout.decode('utf-8-sig')); assert search['continuous']['ledger_sha256']==BEFORE
        write_json(PREP/f'search-{i}.json',search); searches.append({'query':query,'legacy':len(search['legacy']['matches']),'continuous':len(search['continuous']['matches']),'truncated':search['legacy']['results_truncated']})
    memory=state['trials']['AER-EXTERNAL-QUARTER-SOURCE-157']['outcome']['finding']['memory_application']+' Full actual input preparation only. Preserve all 90 raw USD fields but separately flag six renamed IIP debt rows; 84 stable-label fields are the potential conditional semantic scope. No investment-income relabeling, current-version or YTD replacement, extra lookback, formula or account.'
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1; mandate['budget']['storage_bytes']+=128*1024**2
    mandate['plan_allocation']['engineering']+=1; mandate['requirements_ref']=ref(ROOT/CODE[2])
    pf={'sources':sources,'review157_ref':prior['review_ref'],'market_selection':market_selection,'source157_selection':selected,'market':market,'originals':originals,
        'field_registry':registry,'memory_application':memory,'git_parent':PARENT,'before_sha256':BEFORE,'search_counts':searches,
        'code_refs':{n:ref(ROOT/n) for n in CODE},'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()}}
    write_json(PREP/'preflight.json',pf); write_json(PREP/'mandate.json',mandate)
    for name in CODE:
        dest=PREP/'code'/name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,dest)
    prep=s.freeze_tree(PREP)
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'SOURCE157 provides actual 42 originals. Add one engineering plan/attempt and 128MiB to restore all 193.9MB market inputs and qualify 90 raw / 84 stable-label fields with two clocks. No new request/time allowance, old refund or scientific change.'})
    revised=l.status()['state']; expected=deepcopy(state['directions']); expected[OLD_DIRECTION]['status']='prior_mandate'; assert revised['directions']==expected and revised['versions'][:-1]==state['versions']
    for k in ['used','trials','exposures','rounds','confirmations']: assert revised[k]==state[k]
    original=state['directions'][OLD_DIRECTION]; d={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','first_falsifier','memory_query']}
    d.update(direction_id=DIRECTION,difference='Same source mechanism reopened for full actual Base preparation and original quarterly field/clock views, preserving six renamed debt rows separately.',
        priority_reason='Complete actual data scope before economic design.',memory_application=memory,history_refs=[sources['157'],prior['review_ref'],prep],
        reopening={'reason':'Original quarter capture completed, but real daily inputs remain unprepared; budget revision marked the old source direction prior_mandate.','evidence_refs':[sources['157'],prior['review_ref'],prep]})
    l.direction(d)
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
        'resources':{'seconds':SECONDS,'data_calls':0,'storage_bytes':CAP},'expected':'All actual Base targets/masks and latest common quarter raw inputs can be prepared under explicitly separate page and capture clocks.',
        'falsifier':'A missing raw field, ambiguous semantic scope, future/stale source, or changed real Base/market dependency prevents claimed input qualification.',
        'diagnostic_question':'Which actual full daily input and semantic scopes are computable before any A214 design?',
        'diagnostic_code_ref':ref(__file__),'memory_application':memory,'data_refs':[*sources.values(),prep],
        'source_contract':{'quarters':QUARTERS,'raw_fields':FIELDS,'qualified_semantic_fields':QUALIFIED,'renamed_raw_only_fields':AMBIGUOUS,'currency':'USD100million',
            'page_clock':'max(each own RELEASETIME, same local date20:00 Asia/Shanghai); joint quarter clock=max(BOP,IIP).',
            'captured_version_clock':'max(each page clock, response finished_at, valid Last-Modified); joint=max(BOP,IIP).',
            'cutoff':'23:59 Asia/Shanghai, latest visible common report quarter; never capture order.',
            'max_publication_age_calendar_days':120,'missing':'Unavailable/NaN, no zero/future/stale fill. Semantic qualification separately flags six renamed IIP rows.',
            'scope':'Latest quarter only; no pre2021Q1 or complete lag/difference qualification. Original single-quarter flows and quarter-end stocks remain distinct.',
            'market_members':565,'carriers':44,'requests':0,'candidate_designed':False,'new_accounts':0,'first_vintage_certified':False,'deployment_allowed':False}}
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore all real Base inputs and validate original quarter fields, both clocks and daily dependencies.'})
    l.plan(plan); token=l.claim(TRIAL,owner='primary-agent-external-input',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()}); write_json(OUT/'plan.json',plan)
    shutil.copytree(PREP,OUT/'provenance/preparation'); write_json(OUT/'preparation-ref.json',prep)
    print(json.dumps({'trial':TRIAL,'preparation_ref':prep,'market_members':565,'source_members':len(selected),'raw_fields':90,'stable_label_fields':84,'search_counts':searches}),flush=True)

def finish():
    s=CentralStore(); l=ledger(); pf=read_json(PREP/'preflight.json'); e=read_json(OUT/'execution.json'); r=read_json(OUT/'review.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and r['new_accounts']==0
    for n in CODE: assert file_hash(ROOT/n)==pf['code_refs'][n]['sha256']
    for n,digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n)==digest
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.heartbeat(e['token'],lease_seconds=1800); bundle=s.freeze_tree(OUT)
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    dest=ROOT/'reports/aer-external-input-source.json'; write_json(dest,report); obj=s.stage_object(dest); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256'],'mode':report['handoff']['mode']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['start','finish']); {'start':start,'finish':finish}[p.parse_args().action]()
