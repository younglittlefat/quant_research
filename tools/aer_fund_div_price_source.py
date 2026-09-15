"""Source141: frozen source coherence comparison, no provider or account replay."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];PREP=ROOT/'artifacts/aer-fund-div-price-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-price-v1'
TRIAL='AER-FUND-DIV-PRICE-141';DIRECTION='fund-dividend-actual-price-source-coherence'
BEFORE='0bc48762e41b45b4ca7a7beb19092ea8f3b51fc75532dce22fe67435339e21c0';PARENT='3a94c9da042f70b9f6ac57810450a95507777ec1'
CAP=160*1024**2;SECONDS=1800
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_price_check.py',ROOT/'docs/adaptive-etf-fund-div-price-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
LEGACY=Path('D:/git/backtesting/scripts/research/adaptive_etf_rotation')
LEGACY_NAMES=['adaptive_etf_rotation_ten_base_actions.py','adaptive_etf_rotation_ten_base_actions_full_scope.py','adaptive_etf_rotation_ten_base_actions_full_panel_check.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status()
    assert before['sha256']==BEFORE and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not PREP.exists() and not OUT.exists() and git('rev-parse','HEAD')==PARENT
    PREP.mkdir();write_json(PREP/'lane-before.json',before);hist=[]
    for i,query in enumerate(['price_identity','fund_div']):
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50'];p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (PREP/f'history-{i}.json').write_bytes(p.stdout);(PREP/f'history-{i}-stderr.txt').write_bytes(p.stderr);assert p.returncode==0
        body=json.loads(p.stdout.decode('utf-8'));hist.append({'query':query,'command':cmd,'returncode':p.returncode,'matches':len(body['legacy']['matches']),'truncated':body['legacy']['results_truncated']})
    write_json(PREP/'history-process.json',hist);sources={};selection={}
    for num,label in [(131,'energy-output-daily'),(138,'fund-div-daily'),(140,'fund-div-response')]:
        r=read_json(ROOT/f'reports/aer-{label}-review.json');m=read_json(s.resolve(r['source_ref']['sha256']))['files'];s.resolve(r['review_ref']['sha256']);sources[str(num)]={'source_ref':r['source_ref'],'review_ref':r['review_ref']}
        if num==131:
            names=['market-validation.json','market127/market/provider_sources/calendar_ref.json','market127/snapshot44/manifest.json']
            names += ['market127/snapshot44/'+n for n in ['base_quotes.parquet','etf_quotes.parquet','base_cash_events.json','actions_cash_events.json','base_share_actions.json','actions_share_actions.json','post_split_dividend_basis.json']]
            names += [n for n in m if n.endswith(('_base_actions_gate.json','_full_scope_identity_audit.json','frozen_targets.parquet'))]
            assert len([n for n in names if n.endswith('frozen_targets.parquet')])==1
        elif num==138:names=['diagnostic-event-groups.json','raw-observations.json','daily-verification.json','next-source-boundaries.json']
        else:names=['review.json','response-shape-review.json','next-source-boundaries.json']
        for name in names:selection[f'source{num}/{name}']={'source':str(num),'member':name,'ref':m[name]}
    old_refs={}
    for name in LEGACY_NAMES:
        p=LEGACY/name;old_refs[name]=ref(p);shutil.copyfile(p,PREP/name)
    write_json(PREP/'discovery.json',{'sources':sources,'selection':selection,'current_legacy_code_refs':old_refs,'history':hist,'notes':['A read-only rg used nonexistent aer_support.py and a literal Windows glob; failed with no source or state mutation. Corrected discovery used observed exact files.','No source coherence values computed before plan. Earlier 138 raw observations remain exposed. Current legacy file hashes are not assumed to match historical code; checker compares archived gate/audit identities.']})
    assert l.status()==before;print(json.dumps({'selected_members':len(selection),'selected_bytes':sum(v['ref']['byte_size'] for v in selection.values()),'history':hist},ensure_ascii=False),flush=True)

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state));discovery=read_json(PREP/'discovery.json')
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and not h['lease'] and not h['pending_trials'] and h['next_round']==211 and not OUT.exists()
    assert state['used']['trials']==old['budget']['trials']==140 and state['used']['attempts']==old['budget']['attempts']==139 and old['plan_allocation']=={'engineering':120,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and h['budget_remaining']['data_calls']==1 and git('rev-parse','HEAD')==PARENT
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    pf={**discovery,'git_parent':PARENT,'code_refs':{p.name:ref(p) for p in CODE},'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py')};write_json(PREP/'preflight.json',pf)
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Preserve old sparse and full-scope source diagnoses, declared splits, all138 raw conflicts and62materialgroups,140structured-empty limits, prior source/account failures and exposed windows. New comparison uses actual131 source precedence and quote bytes; no economic formula, inferred actions or account rerun.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Localize remaining declared dividend/reference-price discrepancies and exact old/new input differences for actual44carriers.',
     'falsifier':'Conflicting event variants, unexplained residuals, missing adjacency or unsupported concurrent share basis prevent source coherence qualification; agreement does not establish event completeness.',
     'diagnostic_question':'Which raw dividend observations and original account events agree with actual consumed reference-price transitions, and which old failures are explained by changed input availability or declared share actions?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[v['source_ref'] for v in pf['sources'].values()]+[prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':pf['code_refs'],'actual_carriers':44,'formation_dates':1222,'tolerance_cny_per_share':.001,'numeric_epsilon':1e-9,'network_calls':0,'candidate_designed':False,'new_accounts':0,
      'old_equation':'previous close - current pre_close - declared cash','declared_split_equation':'previous close / independently declared ratio - current pre_close - cash per new share; concurrent basis must be explicit',
      'precedence':'ActualDailyETF: base_quotes code columns precede etf_quotes raw fields; observed zero-volume rows retained; no forward fill.',
      'first_day':'44 first-date pairs are not checked without an in-window predecessor; explicit source boundary, not a pass.',
      'raw_variants':'Unique original ex-date/cash observations per diagnostic group, no Cartesian fabricated records or duplicate cash sum; primary-supported alternative is labeled separately.',
      'qualification':'No event-completeness, first-vintage, investor-credit or strategy qualification is implied by an equation match.'}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'140 closes response shape; one bounded zero-network engineering source coherence check with archived actual market and138 observations. Only +1engineeringplan/attempt; preserve time/request/storage ceilings and science.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'实际现金与已声明份额事件和原始参考价的一致性核验','difference':'Source-only comparison of actual input precedence and old sparse/full-scope diagnostics; no new strategy.',
     'scope':{'assets':old['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'available','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'price_identity; fund_div','memory_application':memory,'history_refs':plan['data_refs'],
     'reopening':{'reason':memory,'evidence_refs':[pf['sources']['131']['source_ref'],pf['sources']['138']['source_ref'],pf['sources']['140']['source_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore selected NAS source bytes, verify old code identities and compare exact actual price transitions; no accounts or network.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-price',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'selected_members':len(pf['selection']),'network_calls':0}),flush=True)

def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for name,item in pf['selection'].items():
        p=OUT/'inputs'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(item['ref']['sha256']).read_bytes());assert file_hash(p)==item['ref']['sha256']
    p=subprocess.run([sys.executable,'-B',str(CODE[1]),str(OUT)],cwd=ROOT,capture_output=True);(OUT/'checker-stdout.txt').write_bytes(p.stdout);(OUT/'checker-stderr.txt').write_bytes(p.stderr);write_json(OUT/'checker-process.json',{'returncode':p.returncode});assert p.returncode==0
    print(p.stdout.decode('utf-8'),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);r=read_json(OUT/'review.json');e=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and not r['source_ready_for_development']
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    l.heartbeat(e['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-price.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','run','finish']);a=p.parse_args();{'prepare':prepare,'start':start,'run':run,'finish':finish}[a.action]()
