"""Source135: exact original hashes and observed provider-contract routes."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];PREP=ROOT/'artifacts/aer-fund-div-recovery-preparation-v1';OUT=ROOT/'artifacts/aer-fund-div-recovery-v1'
TRIAL='AER-FUND-DIV-RECOVERY-135';DIRECTION='fund-dividend-original-response-recovery'
BEFORE='04df8fb2fe63d339e472f548b46ceb03aec5b798f43892f1c3d825abdcb6d85a';PARENT='b600d1798f3ed73612f41a106f265bab7a21fd58';SOURCE_SHA='8d8b223bd6a3b463b020dd794869ba5a92d98eac2b4a2e17698590d5e1c8d0f2'
CAP=96*1024**2;SECONDS=1200
CODE=[Path(__file__),ROOT/'tools/aer_fund_div_recover.py',ROOT/'docs/adaptive-etf-fund-div-recovery-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py',ROOT/'tools/migrate_storage.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def prepare():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before['sha256']==BEFORE and before['state']['lease'] is None and not PREP.exists() and not OUT.exists()
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','ten_base_actions','--limit','50'];p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'history-stdout.json').write_bytes(p.stdout);(PREP/'history-stderr.txt').write_bytes(p.stderr);write_json(PREP/'history-process.json',{'command':cmd,'returncode':p.returncode});assert p.returncode==0;history=json.loads(p.stdout.decode('utf-8'))
    manifest=read_json(s.resolve(SOURCE_SHA))['files'];names=['review.json','recovery-boundaries.json','embedded-supplement-v2/original-response-pointers.json','embedded-supplement-v2/embedded-rows.json','embedded-supplement-v2/gate-counts.json','inputs/market127/snapshot44/proofs/dcd5ee9b69a8bcec_base_actions_gate.json','inputs/market-validation.json']
    for name in names:
        p=PREP/'source134'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(manifest[name]['sha256']).read_bytes());assert file_hash(p)==manifest[name]['sha256']
    pointers=read_json(PREP/'source134/embedded-supplement-v2/original-response-pointers.json');assert len(pointers['objects'])==10
    pf={'source134_ref':{'path':str(ROOT/'artifacts/aer-fund-div-inventory-v1/artifact_bundle.json'),'sha256':SOURCE_SHA},'source_selection':{n:manifest[n] for n in names},'original_pointers':pointers,
      'git_parent':PARENT,'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),
      'history_summary':{'query':'ten_base_actions','matches':len(history['legacy']['matches']),'truncated':history['legacy']['results_truncated']},
      'previous_goal_turn':'Progress:134 zero-network census and83nested-row recovery changed authoritative state;857NAS refs/commitb600d17 verified, fullsource remains unqualified.'}
    write_json(PREP/'preflight.json',pf);assert l.status()==before;print(json.dumps({'original_hashes':10,'history':pf['history_summary']}),flush=True)
def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state));pf=read_json(PREP/'preflight.json')
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    assert state['used']['trials']==old['budget']['trials']==134 and state['used']['attempts']==old['budget']['attempts']==133 and old['plan_allocation']=={'engineering':114,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and h['budget_remaining']['data_calls']==9
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);write_json(PREP/'mandate.json',mandate)
    code_refs={p.name:ref(p) for p in CODE}
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory='Recover observed134original pointers, preserving193endpoint/83embedded projections, initialfalseabsence assertion, pointerclock KeyError, all132/133limits, oldI84/I112,P0-03,A197 and all budgets/scientific boundaries. No new economic formula.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
      'expected':'Recover exact prior response/database objects and observed19-code contract receipts, bind83embedded rows to original positions, and clarify8full-response gaps.',
      'falsifier':'Missing or differing frozen original bytes, uncertain contract versions, unmapped row indices or incomplete receipt scope remain qualification gaps; no market API or inferred replacement.',
      'diagnostic_question':'Can current NAS and exact observed paths recover the original field evidence and full request coverage behind134?',
      'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[pf['source134_ref'],prep,mandate['requirements_ref']],
      'source_contract':{'code_refs':code_refs,'initial_objects':pf['original_pointers']['objects'],'observed_contract':pf['original_pointers']['additional_observed_contract_paths'],
       'max_objects':40,'max_object_bytes':16*1024**2,'max_total_bytes':64*1024**2,'max_versions_per_contract_path':3,
       'recovery_policy':'Fresh NAS first. Only exact known hashes may be restored from already observed original paths. Current explicitly observed contract files without NAS version are newly discovered evidence, not historical-version proof. Only follow hashes/paths actually present in acquired contracts.',
       'candidate_designed':False,'new_accounts':0,'new_network_calls':0,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'134observed10exact originals and19-code contract routes; add1engineering plan/attempt for bounded zero-network recovery, retaining all other ceilings,9calls,oldwork and science.'})
    changed=l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[key]==state[key]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'既有分红原件哈希与19代码补录回执恢复','difference':'Explicit source-only continuation of134; no renamed economic idea or newreturn trial.',
      'scope':{'assets':read_json(PREP/'source134/inputs/market-validation.json')['actual_relocated_config']['execution_codes'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable',
      'first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'ten_base_actions','memory_application':memory,'history_refs':plan['data_refs'],'reopening':{'reason':memory,'evidence_refs':[pf['source134_ref']]}})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Resolve exact original hashes and observed contract paths; preserve source absence and current-version boundaries before any qualification.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-fund-div-recovery',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance');print(json.dumps({'trial':TRIAL,'network_calls':0}),flush=True)
def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');r=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and r['status']=='blocked_qualification' and not r['source_ready_for_development'] and not r['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':r['explanation'],'failure_boundary':r['failure_boundary'],'reopen_condition':r['reopen_condition'],'next_action':r['next_action']})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};p=ROOT/'reports/aer-fund-div-recovery.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report;print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','finish']);{'prepare':prepare,'start':start,'finish':finish}[p.parse_args().action]()
