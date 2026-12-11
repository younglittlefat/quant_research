"""Close an active direction left by a rejected duplicate supplementary plan."""
from pathlib import Path
import json
import sys
import time
ROOT=Path.cwd().resolve();RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ref=session.reference
folder=ART/'strong-controls'/'registration-rejection'
folder.mkdir(parents=True,exist_ok=True)
report=REPORT/'strong-controls'/'registration-rejection.md'
ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
state=ledger.status()['state']
failed_id='AER236-CORRELATION_BOND_REFUGE-DEVELOPMENT-STATIC5Y'
direction_id='aer236-static5-strong-reference'
assert state['mode']=='focused' and state['current_direction']==direction_id
assert state['directions'][direction_id]['status']=='active'
assert failed_id not in state['trials'] and state['lease'] is None
assert not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values())
rejection={'kind':'duplicate supplementary development plan rejected before plan registration and before new account execution',
 'error':'continuity: duplicate strategy/sample; use retry or explain a new mechanism',
 'reason':'Original candidate provider and 609-day window are identical; historical_validation cannot change control and requires completed fixed replay parent.',
 'failed_trial_id':failed_id,'registered':False,'account_count':0,
 'active_direction':direction_id,'script_ref':ref(CODE/'strong_control_comparison.py'),
 'plan_ref':ref(ART/'strong-controls'/'AER236-01'/'plan.json'),
 'resolution':'Do not alter central duplicate rule, original trial/control or candidate identity. Complete two separately frozen fixed native reference appendices, then settle direction as inconclusive engineering recovery.'}
write_json(folder/'rejection.json',rejection)
report.write_text('# 固定参照关联试验登记拒绝与恢复\n\n'
 '同窗口相同候选增加固定五年债匹配控制的关联development计划，在中央plan阶段被现有重复策略/样本约束拒绝；没有注册该trial或comparison，也没有产生该路径账户。'
 '它不构成经济失败或第六个候选。保留原始计划和代码原件作为失败证据，改用另行收益后冻结、NAS归档的两项固定参照原生附录，原五项比较与资格不变。'
 '为释放失败尝试留下的active方向，本诊断只核状态与附录完成，随后以inconclusive收束方向。\n',
 encoding='utf-8',newline='\n')
trial_id='AER236-STATIC5-REGISTRATION-RECOVERY'
plan={'trial_id':trial_id,'direction_id':direction_id,'round_key':'task:'+RUN,
 'kind':'diagnostic','stage':'recovery_acceptance',
 'window':{'start':'2021-07-01','end':'2023-12-29'},
 'expected':'Verify duplicate-plan rejection left no trial, lease, or account; retain separate static-reference appendices.',
 'falsifier':'Any registered duplicate trial, live lease, absent fixed-reference native books or changed original comparison.',
 'resources':{'seconds':120.,'data_calls':0,'storage_bytes':1048576},
 'memory_application':'Duplicate same-candidate same-window plan cannot add a control under current public ledger; avoid formula or identity games.',
 'feasibility':state['directions'][direction_id]['feasibility'],
 'diagnostic_code_ref':ref(Path(__file__)),
 'diagnostic_question':'Is the rejected supplementary-plan state clean and are fixed references separately documented?',
 'data_refs':[ref(folder/'rejection.json'),ref(report)]}
write_json(folder/'plan.json',plan)
started=time.perf_counter()
with session.session_scope(ledger) as timer,timer.stage('recovery_acceptance'):
    ledger.preflight()
    ledger.plan(plan)
    token=ledger.claim(trial_id,owner='primary-agent-aer-recovery',lease_seconds=120)['token']
    for item in ('AER236-01','AER236-02'):
        append=ART/'strong-controls'/item
        result=read_json(append/'native-evaluation'/'result.json')
        assert result['accounts_computed']==3 and result['original_accounts_reused']==6
        assert (append/'bundle-ref.json').exists()
    assert read_json(ART/'strong-controls'/'nas-readback.json').keys()=={'AER236-01','AER236-02'}
    finding={'status':'inconclusive','issue':'duplicate same-candidate/same-window supplementary plan rejected before registration',
             'registered_duplicate_trial':False,'new_accounts_from_rejected_plan':0,
             'separate_fixed_references':2,'new_static_native_accounts':6,
             'original_candidate_or_base_accounts_reused':12,
             'economic_candidate_credit':0,'original_qualification_changed':False}
    write_json(folder/'result.json',{'trial_id':trial_id,'finding':finding,
        'rejection_ref':ref(folder/'rejection.json'),
        'native_readback_ref':ref(ART/'strong-controls'/'nas-readback.json')})
    evidence=[ref(folder/'result.json'),ref(folder/'rejection.json'),
              ref(ART/'strong-controls'/'nas-readback.json'),ref(report)]
    ledger.finish(token,outcome={'finding':finding,'evidence_refs':evidence},
        usage={'seconds':time.perf_counter()-started,'data_calls':0,
               'storage_bytes':sum(p.stat().st_size for p in folder.glob('*.json'))},
        reflection={'observed':'Public duplicate-plan guard rejected a repeated candidate/window; no duplicate trial or account was registered.',
                    'explanation':'Use separately frozen native fixed-reference appendices. No sixth economic candidate or changed qualification.',
                    'memory_application':plan['memory_application'],
                    'next_action':'Converge this engineering direction inconclusive and preserve original five economic comparisons.'})
    session.record_delivery(ledger,item_id='AER236-static5-registration-recovery',
        trial_id=trial_id,classification='duplicate',status='completed',
        result_ref=ref(folder/'result.json'))
    ledger.converge({'direction_id':direction_id,'verdict':'inconclusive',
        'reason':'Public duplicate guard operated as designed; supplementary native references are separate and the original candidate remains unchanged.',
        'failure_boundary':'No registered comparison may be added to the same candidate/window with altered control under this protocol.',
        'reopen_condition':'A separately authorized protocol change or a genuinely new mechanism/cohort, not a formula-key rename.',
        'next_action':'Close the completed five-candidate round with two descriptive fixed-reference appendices.'})
    current=ledger.status()['state']
    assert current['mode']=='broad_search' and current['directions'][direction_id]['status']=='converged_inconclusive'
    assert current['lease'] is None and not any(t['status'] in ('planned','retryable','running') for t in current['trials'].values())
    progress=session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,5,5,True)
    write_json(folder/'recovery-receipt.json',{'trial_id':trial_id,'direction_status':'converged_inconclusive',
        'mode':'broad_search','progress':{k:progress[k] for k in ('N','M','R','ready')},
        'result_ref':ref(folder/'result.json'),'report_ref':ref(report)})
print(json.dumps({'trial_id':trial_id,'finding':'inconclusive','accounts':0,
                  'mode':'broad_search','N':5,'M':5,'R':5},ensure_ascii=False))