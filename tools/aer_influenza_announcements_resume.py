"""Recover source120 after invalid lease duration; never revise or plan again."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil

from aer_influenza_announcements import ROOT, OUT, PREP, TRIAL, CODE, CAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];trial=state['trials'][TRIAL]
    recovery=ROOT/'artifacts/aer-influenza-announcements-startup-recovery-v1'
    assert before['sha256']=='2d2822cf328f74bb03a54d7bb4516e0b76c0bee7abcc9377123e50d8f1e66431'
    assert not recovery.exists() and not OUT.exists() and state['lease'] is None and trial['status']=='planned' and trial['attempts']==[]
    assert state['used']['trials']==120 and state['used']['attempts']==118
    old=read_json(PREP/'lane-before.json')['state']
    assert state['used']['trials']==old['used']['trials']+1
    for k in ['attempts','seconds','data_calls','storage_bytes']:assert state['used'][k]==old['used'][k]
    for p in CODE:assert file_hash(p)==trial['source_contract']['code_refs'][p.name]['sha256']
    keys=['trial_id','direction_id','kind','stage','window','resources','expected','falsifier','diagnostic_question','memory_application','diagnostic_code_ref','data_refs','source_contract']
    plan={k:deepcopy(trial[k]) for k in keys};recovery.mkdir()
    write_json(recovery/'failure.json',{'stage':'start: after revise/direction/decide/plan, before successful claim',
        'failed_call':"l.claim(TRIAL,owner='primary-agent-influenza-announcements',lease_seconds=7200)",
        'exception':'quant_research.core.experiment.EvidenceError: continuity: invalid lease; {}',
        'kernel_requirement':'owner and number(lease_seconds, minimum=1) and lease_seconds <= 3600',
        'kernel_file_ref':ref(ROOT/'src/quant_research/continuity/ledger.py'),'failed_source_ref':ref(CODE[0]),
        'requests_performed':0,'new_attempts_before_recovery':0,'already_registered_plan':True,'already_revised_budget':True,
        'resolution':'Claim this exact alreadyregisteredplan once with3600seconds; preserve originalcontroller and do notrepeat revise/direction/plan.'})
    write_json(recovery/'before-resume.json',{'ledger_sha256':before['sha256'],'used':state['used'],'lease':state['lease'],
        'registered_trial':trial,'old_source_preparation_ref':ref(PREP/'artifact_bundle.json')})
    shutil.copyfile(__file__,recovery/Path(__file__).name);bundle=s.freeze_tree(recovery)
    assert l.status()==before
    token=l.claim(TRIAL,owner='primary-agent-influenza-announcements',lease_seconds=3600)['token'];after=l.status()['state']
    assert after['used']['attempts']==state['used']['attempts']+1 and after['used']['trials']==state['used']['trials']
    assert after['versions']==state['versions'] and after['directions']==state['directions']
    for k,v in state['trials'].items():
        if k!=TRIAL:assert after['trials'][k]==v
    for k,v in plan['resources'].items():assert abs(after['used'][k]-state['used'][k]-v)<1e-6
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),
        'startup_recovery_ref':bundle,'registered_plan_reused':True,'lease_seconds':3600})
    shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(recovery,OUT/'provenance/startup-recovery')
    print(json.dumps({'trial':TRIAL,'resumed_registered_plan':True,'lease_seconds':3600,'recovery_ref':bundle}),flush=True)


if __name__=='__main__':main()
