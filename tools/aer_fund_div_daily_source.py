"""Source138 bounded lifecycle projection; no economic formula or account execution."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'artifacts/aer-fund-div-daily-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-daily-v1'
TRIAL='AER-FUND-DIV-DAILY-138';DIRECTION='fund-dividend-actual44-daily-input'
BEFORE='f298bd147d635a349e525db33729190e0340fa49adc4eebd19b181bf2430d95e'
PARENT='92de52437190be038c80a95e5c642b9ac601de8e'
CAP=128*1024**2;SECONDS=1800
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_daily.py',ROOT/'docs/adaptive-etf-fund-div-daily-source.md',
 ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def prepare():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status()
    assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists() and not git('diff','--','src')
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','fund_div','--limit','50']
    proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'history-stdout.json').write_bytes(proc.stdout);(PREP/'history-stderr.txt').write_bytes(proc.stderr)
    write_json(PREP/'history-process.json',{'command':cmd,'returncode':proc.returncode,'query':'fund_div'})
    assert proc.returncode==0;result=json.loads(proc.stdout.decode('utf-8'))
    write_json(PREP/'operational-notes.json',{'read_only_locator_error':{'terminal':'19af68','missing_path':'tools/aer_energy_output_daily_source.py','actual_path':'tools/aer_energy_output_daily.py','effect':'Get-Content failed; no file executed, source requests, results or ledger change.'}})
    assert l.status()==before
    print(json.dumps({'history_matches':len(result['legacy']['matches']),'truncated':result['legacy']['results_truncated']}),flush=True)

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==137 and state['used']['attempts']==old['budget']['attempts']==136 and old['plan_allocation']=={'engineering':117,'research':20}
    assert h['budget_remaining']['data_calls']==5 and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    sources={};selection={}
    for number,report in [(131,'energy-output-daily'),(133,'fund-div-original'),(134,'fund-div-inventory'),(135,'fund-div-recovery'),(136,'fund-div-dates'),(137,'fund-div-announcements')]:
        r=read_json(ROOT/f'reports/aer-{report}-review.json');source=r['source_ref'];m=read_json(s.resolve(source['sha256']))['files'];s.resolve(r['review_ref']['sha256'])
        sources[str(number)]={'source_ref':source,'review_ref':r['review_ref']}
        if number==131:
            pf=read_json(s.resolve(m['provenance/preparation/preflight.json']['sha256']));target=pf['target_ref'];dates=pf['formation_dates']
            matches=[n for n,o in m.items() if n.startswith('market127/') and o['sha256']==target['sha256']];assert len(matches)==1
            selection['source131/targets.parquet']={'source':str(number),'member':matches[0],'ref':m[matches[0]]}
            names=['market-validation.json']
        elif number==134:
            idx=read_json(s.resolve(m['raw-source-index.json']['sha256']));oldplan=read_json(s.resolve(m['plan.json']['sha256']));codes=oldplan['source_contract']['actual_codes']
            names=['raw-source-index.json','embedded-supplement-v2/embedded-rows.json','embedded-supplement-v2/canonical-event-comparison.json','inputs/market127/snapshot44/base_cash_events.json','inputs/market127/snapshot44/actions_cash_events.json']+[x['file'] for x in idx['sources']]
        elif number==135:
            idx=read_json(s.resolve(m['recovery-index.json']['sha256']));names=['recovery-index.json','next-source-boundaries.json']+[x['file'] for x in idx['objects'] if x['origin']['phase']!='contracts'];assert len(names)==22
        elif number==133:names=['original-semantic-review.json','version-clocks.json','raw/000/response.body','raw/001/response.body']
        elif number==136:names=['date-semantic-review.json','raw/000/response.body']
        else:names=['announcement-semantic-review.json','next-source-boundaries.json','raw/002/response.body','raw/003/response.body','raw/004/response.body','raw/005/response.body','native/etf_account.py']
        for name in names:selection[f'source{number}/{name}']={'source':str(number),'member':name,'ref':m[name]}
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'sources':sources,'selection':selection,'target_ref':target,'formation_dates':dates,'actual_codes':codes,'git_parent':PARENT,'code_refs':code_refs,
      'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py')})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Continue134-137 event/time boundaries; preserve44response evidence,83embedded exact pointers,38/59canonical matches,193raw census and all old failures. 159920 same-day rights counterexample is outside actual scope and is not a date error. Keep132unit semantics,133negative profit, I84/I112/P0-03 and A197 failure history. No row choice, cash summation, candidate design or readiness from empty responses.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Produce all53768actualcarrier/date source checks, exact canonical support and material original/clock gaps from retained NAS objects without requests or accounts.',
     'falsifier':'Missing event/cancellation/revision/no-event coverage, conflicting required fields, unclear rights or investor-credit clocks prevent full-input qualification even where retained conditional rows are readable.',
     'diagnostic_question':'Which observed cash-event lifecycle inputs and original/clock evidence are available for every actual44/1222day cell, and what exact gaps remain?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[v['source_ref'] for v in sources.values()]+[prep,mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'actual_codes':codes,'formation_dates':dates,'formation_cutoff':'23:59 Asia/Shanghai','date_only_bound':'following00:00 Asia/Shanghai',
      'diagnostic_group_key':['ts_code','ann_date'],'raw_observation_key':['object_sha256','ts_code','row_index'],'required_fields':['ann_date','imp_anndate','div_proc','record_date','ex_date','pay_date','div_cash'],
      'canonical_base_identity':'d8a99723a7fb9af8f04b33736e03414e5dc736f2bfae9bc1430385572c615c71','snapshot_identity':'07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb',
      'cash_unit':'CNY per share; no base_unit division or duplicate sum','field_scope':'Observed lifecycle fields only; complete historical event universe, first vintage, revision/cancellation and investor-credit time remain separately unproven.',
      'new_network_calls':0,'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'137supplied a concrete entitlement counterexample and complete exact announcements; add1engineeringplan/attempt for actual44/1222day input mapping,zero requests. Existing ceilings,used budgets and science unchanged.'})
    changed=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[k]==state[k]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'实际44载体1222日已观察分红输入及公告时钟缺口','difference':'Source-only continuation of134-137; diagnostic lifecycle projection before any economic formula.',
     'scope':{'assets':codes,'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],
     'memory_query':'fund_div','memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[sources['137']['source_ref'],sources['135']['source_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Restore selected NAS originals, preserve each raw observation and verify actual daily lifecycle counts and exact source gaps.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-daily',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance')
    print(json.dumps({'trial':TRIAL,'selected_members':len(selection),'network_calls':0,'new_accounts':0}),flush=True)

def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for name,item in pf['selection'].items():
        p=OUT/'inputs'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(item['ref']['sha256']).read_bytes());assert file_hash(p)==item['ref']['sha256']
    from aer_fund_div_daily import analyze
    print(json.dumps(analyze(OUT),ensure_ascii=False),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not review['source_ready_for_development'] and not review['candidate_designed'] and review['status']=='blocked_qualification'
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==v for n,v in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    assert review['metrics']==read_json(OUT/'daily-verification.json')['metrics']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-daily.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','run','finish']);a=p.parse_args();{'prepare':prepare,'start':start,'run':run,'finish':finish}[a.action]()
