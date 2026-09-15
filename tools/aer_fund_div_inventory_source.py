"""Source134: zero-network inventory of actual44-carrier fund dividend evidence."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];PREP=ROOT/'artifacts/aer-fund-div-inventory-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-inventory-v1'
TRIAL='AER-FUND-DIV-INVENTORY-134';DIRECTION='fund-dividend-actual44-source-inventory'
BEFORE='dbee5ccd6c48812a2107be289669ba0c69678f25cf1b69993798c3ed829f41f4';PARENT='5f4346a0ea911138c8d9c6266ac7f7567f540c8d'
MARKET_SHA='1e952bec51f35979e9d525262dbda4c8bf77d3c49fbebd428108345ee64ea0b3';MARKET=ROOT/'artifacts/aer-energy-output-daily-v1'
CAP=96*1024**2;SECONDS=1200
EXTRA=['market-validation.json','market127/market/ready/provider/receipt.json','market127/market/ready/provider/03-fund_div.parquet','market127/source107/provider/02-fund_div.parquet']
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_inventory.py',ROOT/'docs/adaptive-etf-fund-div-inventory-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py',ROOT/'src/quant_research/lanes/etf.py',ROOT/'src/quant_research/markets/etf_account.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def prepare():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists()
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','fund_div','--limit','50'];proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'history-stdout.json').write_bytes(proc.stdout);(PREP/'history-stderr.txt').write_bytes(proc.stderr);write_json(PREP/'history-process.json',{'command':cmd,'returncode':proc.returncode});assert proc.returncode==0
    history=json.loads(proc.stdout.decode('utf-8'));write_json(PREP/'history-summary.json',{'query':'fund_div','matches':len(history['legacy']['matches']),'truncated':history['legacy']['results_truncated'],'scope':'Bounded lexical search; exact132/133 and old contract boundaries retained, no novelty claim.'})
    manifest=read_json(s.resolve(MARKET_SHA))['files'];selection={n:r for n,r in manifest.items() if (n.startswith('market127/snapshot44/') and n.endswith('.json')) or n in EXTRA}
    assert all(n in selection for n in EXTRA);cfg=read_json(s.resolve(manifest['market-validation.json']['sha256']))['actual_relocated_config'];assert len(cfg['execution_codes'])==44
    sizes=[r['byte_size'] for n,r in selection.items() if n.endswith('.json')];assert max(sizes)<=16*1024**2 and sum(sizes)<=128*1024**2
    pf={'source131_ref':{'path':str(MARKET/'artifact_bundle.json'),'sha256':MARKET_SHA},'source_selection':selection,'actual_config':cfg,'git_parent':PARENT,
      'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),
      'previous_goal_turn':'Progress:132/133 source and original-announcement checks completed in MySQL/NAS, commitscc93fb4/5f4346a; no full candidate.',
      'read_only_preflight_errors':['Windows literal tools/aer_real* rg path rejected; corrected with directory/glob search.','Manifest entries is a dict; a read-only list-style metadata display raised AttributeError; no source/mutation occurred.']}
    prior=read_json(ROOT/'reports/aer-fund-div-original-review.json');pf['source133_ref']=prior['source_ref'];pf['review133_ref']=prior['review_ref']
    old=read_json(s.resolve(prior['source_ref']['sha256']))['files']
    for name in ['review.json','original-semantic-review.json','version-clocks.json','provenance/source132/field-semantic-review.json']:
        p=PREP/'source133'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(old[name]['sha256']).read_bytes());assert file_hash(p)==old[name]['sha256']
    write_json(PREP/'preflight.json',pf);assert l.status()==before
    print(json.dumps({'source_members':len(selection),'source_JSON_bytes':sum(sizes),'actual_codes':44,'history_matches':len(history['legacy']['matches'])}),flush=True)
def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state));pf=read_json(PREP/'preflight.json')
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    assert state['used']['trials']==old['budget']['trials']==133 and state['used']['attempts']==old['budget']['attempts']==132 and old['plan_allocation']=={'engineering':113,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and h['budget_remaining']['data_calls']==9
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE}
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Keep132 documentedper-sharecash/ten-thousandbase-unit meanings and133one-original-event result, bothtext failures, unresolved providerduplicate/version identities, I84/I112 olddefinitions,P0-03 zeroevents andA197 zerosavings. Diagnostic groups do not deduplicate or establish novelty.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
      'expected':'Map the actual44-carrier raw dividend evidence, economic field/duplicate/conflict and time coverage, and precise original/version gaps before an economic formula.',
      'falsifier':'Missing raw endpoint evidence, missing/invalid material fields, conflicting candidate-event groups, or incomplete announcement/version clocks remain gaps; canonical events cannot prove raw source completeness.',
      'diagnostic_question':'What exact cash/date information and source gaps do already archived actual44-carrier records support?',
      'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[pf['source131_ref'],pf['source133_ref'],pf['review133_ref'],prep,mandate['requirements_ref']],
      'source_contract':{'code_refs':code_refs,'selection':pf['source_selection'],'actual_codes':pf['actual_config']['execution_codes'],'snapshot_identity':pf['actual_config']['snapshot_identity'],
        'max_JSON_bytes':16*1024**2,'max_total_JSON_bytes':128*1024**2,'economic_fields':['ann_date','imp_anndate','record_date','ex_date','pay_date','div_cash','div_proc'],
        'diagnostic_group_keys':[['ts_code','ann_date'],['ts_code','ex_date']],'candidate_designed':False,'new_accounts':0,'new_network_calls':0,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'After133 primary-event adjudication, exact131file metadata reveals35of44 per-code raw coverage and a159930 supplement. Add one engineering plan/attempt for a zero-network actualsource census; other ceilings,9unusedcalls and all old use/science remain.'})
    changed=l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[key]==state[key]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'真实44载体分红经济字段与原始来源覆盖盘点','difference':'Source-only continuation of132/133; no dividend selection, blackout, cleanliness or return formula.',
      'scope':{'assets':pf['actual_config']['execution_codes'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],
      'memory_query':'fund_div','memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[pf['source133_ref'],pf['review133_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read frozen existing source JSON and endpoint receipts; inventory all raw rows and diagnostic duplicate/conflict groups without creating a trade formula.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-inventory',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'network_calls':0,'members':len(pf['source_selection'])}),flush=True)
def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');r=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and r['status']=='blocked_qualification' and not r['source_ready_for_development'] and not r['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-inventory.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','finish']);{'prepare':prepare,'start':start,'finish':finish}[p.parse_args().action]()
