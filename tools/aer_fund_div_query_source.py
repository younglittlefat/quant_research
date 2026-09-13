"""Source139: read-only provider query and persistence contracts, never execute legacy code."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];LEGACY=Path('D:/git/backtesting')
PREP=ROOT/'artifacts/aer-fund-div-query-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-query-v1'
TRIAL='AER-FUND-DIV-QUERY-139';DIRECTION='fund-dividend-query-and-persistence-contract'
BEFORE='cf38dde39080e2eaf502e98571a4271165fc4a292cb2cdf7506c7e52b6673783';PARENT='ee0c41adb1254c45ec251b65e32c5132f9cfcf18'
CAP=128*1024**2;SECONDS=1800
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-fund-div-query-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
LEGACY_NAMES=['scripts/research/adaptive_etf_rotation/adaptive_etf_rotation_ten_base_actions.py','scripts/research/adaptive_etf_rotation/broad194_ready.py','scripts/tushare_fetcher/fund_fetcher.py','scripts/tushare_fetcher/data_processor.py','common/mysql_manager_modular/fund_data.py','common/mysql_manager_modular/schema.py','scripts/data/fetch_tushare_data_v2.py']
RECEIPT=Path('D:/bt_shared_data/agent_reviews/aer194-broad/20260909/backtest_ready_v1/capture/carrier_actions/receipt.json')
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status()
    assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists() and not git('diff','--','src')
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','fund_div','--limit','50'];p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'history-stdout.json').write_bytes(p.stdout);(PREP/'history-stderr.txt').write_bytes(p.stderr);write_json(PREP/'history-process.json',{'command':cmd,'returncode':p.returncode,'query':'fund_div'});assert p.returncode==0;v=json.loads(p.stdout.decode('utf-8'))
    write_json(PREP/'operational-notes.json',{'previous_turn':'138 completed actual daily projection and demonstrated8DB-empty/provider-positive counterexamples; progress.',
     'read_only_locator_error':{'terminal':'458909','missing':'tools/aer_fund_div_fields_source.py','resolved':'tools/aer_fund_div_field_source.py','no_execution_or_source_request':True},
     'read_only_output_truncation':[{'terminal':'79f456','cause':'full CLI handoff emitted complete history; subsequent fresh read used compact=True and selected fields'},{'terminal':'753f6d','cause':'gate envelope retained nested by_code; no result inferred from truncated sections'}]})
    assert l.status()==before;print(json.dumps({'history_matches':len(v['legacy']['matches']),'truncated':v['legacy']['results_truncated']}),flush=True)

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==138 and state['used']['attempts']==old['budget']['attempts']==137 and old['plan_allocation']=={'engineering':118,'research':20}
    assert h['budget_remaining']['data_calls']==5 and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    sources={};selection={}
    for number,report in [(132,'fund-div-fields'),(134,'fund-div-inventory'),(135,'fund-div-recovery'),(138,'fund-div-daily')]:
        r=read_json(ROOT/f'reports/aer-{report}-review.json');m=read_json(s.resolve(r['source_ref']['sha256']))['files'];s.resolve(r['review_ref']['sha256']);sources[str(number)]={'source_ref':r['source_ref'],'review_ref':r['review_ref']}
        if number==132:names=['field-semantic-review.json','capture.json']+[n for n in m if n.startswith('raw/') and n.endswith(('response.body','inspection.json'))]
        elif number==134:
            names=['inputs/market127/market/ready/provider/receipt.json']+[n for n in m if n.startswith('inputs/') and n.endswith('_base_actions_gate.json')];assert len(names)==2
        elif number==135:
            idx=read_json(s.resolve(m['recovery-index.json']['sha256']));names=['recovery-index.json']+[x['file'] for x in idx['objects'] if x['origin']['phase']=='contracts'];assert len(names)==5
        else:
            names=['raw-observations.json','source-coverage-details.json','diagnostic-event-groups.json','next-source-boundaries.json','inputs/source134/raw-source-index.json','inputs/source135/recovery-index.json']
            names += [n for n in m if n.startswith('inputs/source134/inputs/') and '/snapshot44/base_cash_events.json' not in n and '/snapshot44/actions_cash_events.json' not in n]
            names += [n for n in m if n.startswith('inputs/source135/objects/')]
            codes=read_json(s.resolve(m['plan.json']['sha256']))['source_contract']['actual_codes']
        for name in names:selection[f'source{number}/{name}']={'source':str(number),'member':name,'ref':m[name]}
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE};write_json(PREP/'preflight.json',{'sources':sources,'selection':selection,'actual_codes':codes,'git_parent':PARENT,'code_refs':code_refs,
     'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),
     'legacy_initial_paths':[str(LEGACY/n) for n in LEGACY_NAMES],'receipt_path':str(RECEIPT),'historical_ten_base_script_sha256':'b595f7dae9c4663689669895f6b4af2cd37c53affe9a98b0a5778aeda9d80d25'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='138mapped44/1222day coverage and8oldDBempty/providerpositive counterexamples. Preserve26only-empty codes,61full-primary gaps,one actual ex-date conflict,old failed date comparison,132units,133negative profit,137same-day entitlement counterexample and all prior research failures. Check actual source scope rather than infer no-event from completed/empty labels.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Bind actual recorded provider query/receipt behavior and read-only producer/persistence source to determine which snapshot-completeness statements and gaps are supported.',
     'falsifier':'Unanchored code cannot prove historical execution; silent empty-on-error, undocumented truncation, filters or incomplete persistence prevent stronger source completeness. No amount of completed labels proves first-vintage/event universe.',
     'diagnostic_question':'Do current retained queries cover declared symbol histories, how are failures and empty responses handled, and did research backfills actually write the old database?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[v['source_ref'] for v in sources.values()]+[prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'actual_codes':codes,'max_current_file_bytes':2*1024**2,'max_current_total_bytes':8*1024**2,'max_linked_dependencies':4,
      'initial_legacy_files':LEGACY_NAMES,'current_receipt':str(RECEIPT),'legacy_root':str(LEGACY),'legacy_imports_or_execution':False,'network_calls':0,'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,
      'qualification_scope':'Actual query/envelope and recorded producer identity only; current persistence source is not proof it ran historically. Conditional snapshot coverage and event/first-vintage/credit completeness are separate.'}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'138established concrete DB-empty/provider-positive counterexamples; add1engineeringplan/attempt to audit actual query and persistence contracts withzero externalcalls. Existing ceilings,old use andscience retained.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'分红查询、缓存及数据库写入合同的证据核验','difference':'Source-only continuation of138 empty-result counterexamples; no economic mechanism or strategy formula.',
     'scope':{'assets':codes,'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'fund_div',
     'memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[sources['138']['source_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore selected raw envelopes and current producer source; compare declared query/error/cache/write semantics without executing legacy code.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-query',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'selected_members':len(selection),'network_calls':0}),flush=True)

def restore():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for name,item in pf['selection'].items():
        p=OUT/'inputs'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(item['ref']['sha256']).read_bytes());assert file_hash(p)==item['ref']['sha256']
    records=[]
    for path in [LEGACY/n for n in LEGACY_NAMES]+[RECEIPT]:
        assert path.stat().st_size<=2*1024**2;obj=s.stage_object(path);obj['sources']=['quant-research:source139-current-discovery:'+str(path)];s.register_objects([obj])
        name=path.relative_to(LEGACY).as_posix() if path.is_relative_to(LEGACY) else 'carrier_actions/receipt.json';p=OUT/'current'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(obj['sha256']).read_bytes())
        records.append({'path':str(path),'file':p.relative_to(OUT).as_posix(),'ref':obj,'historical_hash_matched':obj['sha256']==pf['historical_ten_base_script_sha256'],'identity':'current discovered bytes; historical identity requires exact independent hash match'})
    write_json(OUT/'current-discovery.json',{'records':records,'bytes':sum((OUT/x['file']).stat().st_size for x in records),'legacy_git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=LEGACY,text=True).strip(),'legacy_executed':False,'network_calls':0})
    print(json.dumps({'current_objects':len(records),'historical_ten_script_matched':records[0]['historical_hash_matched']}),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);r=read_json(OUT/'review.json');e=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and r['status']=='blocked_qualification' and not r['source_ready_for_development']
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    l.heartbeat(e['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-query.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','restore','finish']);a=p.parse_args();{'prepare':prepare,'start':start,'restore':restore,'finish':finish}[a.action]()
