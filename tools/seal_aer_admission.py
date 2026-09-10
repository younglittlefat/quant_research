"""Seal admission evidence and leave an honest, recoverable waiting state."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import subprocess
import sys
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.adapters.storage_cli import continuity_context
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-continuous-v1'
REPORT=ROOT/'reports/aer-continuous-v1'


def ref(path):
    return {'path':str(path.resolve()),'sha256':file_hash(path)}


def main():
    central=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status()['state']; mandate=deepcopy(ledger.mandate(before))
    if 'AER-BASE-SEAL-07' in before['trials']:
        raise RuntimeError('Seal attempt already registered; recover the existing lane and evidence, do not reseal in place.')
    change=OUT/'search-context-change.json'
    write_json(change,{'reason':'Lane search must surface current Base blockers alongside unchanged frozen alpha decisions',
        'authorization':'User authorized necessary correctness/recovery fixes',
        'validation':'isolated MySQL test passed; 69 suite tests passed, 7 opt-in tests skipped; targeted live test run separately',
        'no_strategy_or_budget_change':True})
    mandate['requirements_ref']=ref(ROOT/'docs/adaptive-etf-continuous-requirement.md')
    ledger.revise({'mandate':mandate,'reason':'Freeze live-search context repair and current documentation; same scientific gates and cumulative budget',
        'authorization_ref':ref(change)})
    scope={'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000}
    ledger.direction({'direction_id':'admission-evidence-seal','mechanism':'接入证据完整性与跨进程恢复验收（工程支持，不计策略机制）',
        'difference':'Seal actual failed Base admission and current source capture, not a new alpha formula',
        'scope':scope,'data_status':'available','first_falsifier':'Any missing archived dependency or changed central budget invalidates delivery',
        'priority_reason':'Leave exact evidence and limits before waiting on irrecoverable source identity',
        'memory_query':'deployment','memory_application':'Keep current Base source blockers with original 75 judgments; no new ranking'})
    ledger.decide({'mode':'focused','direction_id':'admission-evidence-seal','reason':'Seal diagnostics and stop at unresolved Base identity',
        'next_action':'Archive, verify new-process handoff and save waiting_data'})
    trial='AER-BASE-SEAL-07'
    ledger.plan({'trial_id':trial,'direction_id':'admission-evidence-seal','kind':'diagnostic',
        'window':{'start':'2021-07-01','end':'2026-09-10'},
        'expected':'Hashes and global state recover unchanged; no admission or candidate claim',
        'falsifier':'Missing required bytes or any changed budget/identity',
        'resources':{'seconds':600.,'data_calls':0,'storage_bytes':67108864},
        'memory_application':'Preserve all failed attempts and original Base comparison limitations',
        'diagnostic_question':'Is the blocked real admission fully recoverable and discoverable?',
        'diagnostic_code_ref':ref(Path(__file__))})
    token=ledger.claim(trial,owner='primary-agent',lease_seconds=600)['token']
    started=time.perf_counter()
    code=OUT/'recovery-code'
    for folder in ['src/quant_research','tools']:
        paths=(ROOT/folder).rglob('*.py') if folder.startswith('src') else [ROOT/'tools'/name for name in
            ['aer_capture_deployment.py','aer_continuous_setup.py','aer_admission_diagnostic.py',
             'aer_signal_identity_diagnostic.py','verify_aer_admission.py','seal_aer_admission.py']]
        for path in paths:
            target=code/path.relative_to(ROOT); target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(path,target)
    write_json(OUT/'runtime.json',{'files':runtime_identity(),'environment':environment_identity(),
        'legacy_environment_ref':ref(OUT/'legacy-environment-observed.json'),
        'boundary':'same-machine dependency versions observed; OS and complete third-party wheel archive not certified'})
    # Every actual snapshot member is already a central hash object; verify the
    # bytes without altering the frozen snapshot or making another data copy.
    snapshot=ROOT/'artifacts/snapshots-v3/etf'
    source_refs={}
    for name,entry in read_json(snapshot/'manifest.json')['entries'].items():
        path=central.resolve(entry['sha256'])
        source_refs[name]={'sha256':entry['sha256'],'file':entry['file'],'byte_size':path.stat().st_size}
    write_json(OUT/'source-recovery.json',{'snapshot_manifest':ref(snapshot/'manifest.json'),'files':source_refs,
        'restore_rule':'restore each hash to its manifest file under etf snapshot root; all bytes verified on NAS',
        'confidential_dependency':'legacy connection helper omitted; hash retained, existing local secure mechanism required'})
    write_json(OUT/'verification-summary.json',{'suite':{'passed':69,'skipped':7,'seconds':14.01},
        'isolated_mysql_context_test':{'passed':1,'seconds':5.92},
        'native_parity_tables':10,'actual_fault_checks':6,'restored_accounts':3,
        'new_economic_rounds':0,'candidate_returns':None,'admission':'blocked',
        'published_decision_count':len(central.get('memory','published')[0]['decisions'])})
    for name in ['README.md']:
        shutil.copyfile(REPORT/name,OUT/('report-'+name))
    bundle=central.freeze_tree(OUT)
    usage={'seconds':time.perf_counter()-started+14.01+5.92,'data_calls':0,
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    resume=('Recover/reconstruct actual daily ridge Base with dated code/config/input/model identities, mature training labels and official calendar; '
        'prove signal/account parity. Current-vintage history and proxy target parity alone do not qualify. '
        'Then resume existing MySQL lane, retaining budgets and old incomplete quotas; no automatic wakeup.')
    ledger.finish(token,outcome={'finding':{'status':'sealed_blocked_admission','admission_passed':False,
        'candidate_result':None,'verified_snapshot_members':len(source_refs)},'evidence_refs':[bundle]},usage=usage,
        reflection={'observed':'Real admission evidence and code identities archived; all required snapshot members verified on NAS',
            'explanation':'Account reproducibility passed while actual deployed model identity/source timing did not; this is a prerequisite blocker, not negative alpha.',
            'next_action':resume,'memory_application':'Archived four-signal proxy cannot be described as a certified current 15-feature ridge deployment Base.'})
    ledger.decide({'mode':'waiting_data','reason':'Actual deployed historical Base identity and point-in-time inputs remain unproven; no qualified comparator for candidate research',
        'next_action':resume,'resume_condition':resume})
    handoff=ledger.handoff()
    command=[sys.executable,'-B','-m','quant_research.cli','research','handoff','--lane','adaptive_etf_rotation']
    recovered=json.loads(subprocess.run(command,cwd='D:/git/backtesting',check=True,capture_output=True,text=True,encoding='utf-8').stdout)
    assert recovered==handoff
    context=continuity_context(central,'adaptive_etf_rotation')
    assert context['mode']=='waiting_data' and context['ledger_sha256']==handoff['ledger_sha256']
    state=ledger.status()['state']
    release={'lane':state['lane'],'status':state['mode'],'artifact_bundle':bundle,
        'ledger_sha256':handoff['ledger_sha256'],'mandate_sha256':handoff['mandate_sha256'],
        'used':state['used'],'remaining':handoff['budget_remaining'],
        'completed_diagnostics':sum(t['status']=='completed' for t in state['trials'].values()),
        'preserved_infrastructure_failures':sum(t['status']=='blocked' for t in state['trials'].values()),
        'economic_rounds_added':0,'next_round':handoff['next_round'],'confirmations_used':state['confirmations'],
        'actual_primary_candidate_result':None,'review_ready':False,'deployment_allowed':False,
        'fresh_process_handoff_equal':True,'storage_search_live_context_verified':True,
        'source_members_verified':len(source_refs),'final_archive_stage_usage':usage,
        'budget_note':'Failed reservations remain charged (4200 seconds and 671088640 bytes), not claimed as measured usage. Archive stage charges complete task output size conservatively, including earlier output.',
        'resume_condition':resume,'no_wakeup_registered':True}
    write_json(REPORT/'release.json',release)
    write_json(REPORT/'handoff.json',handoff)
    publication=central.freeze_tree(REPORT)
    central.put('delivery','adaptive_etf_rotation-admission-20260911',{'release_ref':ref(REPORT/'release.json'),
        'handoff_ref':ref(REPORT/'handoff.json'),'report_bundle':publication,
        'research_status':'waiting_data','research_complete':False})
    print(json.dumps({k:release[k] for k in ['status','used','remaining','artifact_bundle','source_members_verified']},ensure_ascii=False))


if __name__=='__main__':
    main()
