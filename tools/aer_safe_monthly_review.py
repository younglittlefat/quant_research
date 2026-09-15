"""Audit source153 preservation, exact NAS bytes, publication scope and Git projection."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import subprocess

from aer_safe_monthly_source import ROOT, OUT as SOURCE, PREP, TRIAL, PARENT, CODE, CAP, SECONDS, MONTHS, QUERIES, ledger, ref
from aer_safe_monthly_recovery import RECOVERY, NEW_DIRECTION
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

AUDIT=ROOT/'artifacts/aer-safe-monthly-review-v1'
POST=ROOT/'artifacts/aer-safe-monthly-post-v1'
REPORT='reports/aer-safe-monthly-review.json'
PROJECT=['tools/aer_safe_monthly_source.py','tools/aer_safe_monthly_recovery.py','tools/aer_safe_monthly_inspect.py',
         'tools/aer_safe_monthly_verify.py','tools/aer_safe_monthly_review.py','docs/adaptive-etf-safe-monthly-source.md',
         'docs/agent-handoff.md','docs/development-plan.md','reports/aer-safe-monthly-source.json','reports/aer-safe-monthly-review.md']


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def audit():
    s=CentralStore();l=ledger();before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    pf=read_json(PREP/'preflight.json');r=read_json(ROOT/'reports/aer-safe-monthly-source.json');h=l.handoff(compact=True)
    assert before['sha256']==r['handoff']['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not AUDIT.exists()
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    t=state['trials'][TRIAL];assert t['status']=='completed' and len(t['attempts'])==1 and t['attempts'][0]['status']=='completed'
    assert t['direction_id']==NEW_DIRECTION and t['outcome']['finding']==r['result'] and t['outcome']['evidence_refs'][0]==r['evidence_ref']
    assert len(state['trials'])==len(old['trials'])+1
    for key,value in old['trials'].items():assert state['trials'][key]==value
    expected=deepcopy(old['directions']);expected['safe-bank-conversion-cross-border-actual-source']['status']='prior_mandate'
    assert {k:v for k,v in state['directions'].items() if k!=NEW_DIRECTION}==expected
    nd=state['directions'][NEW_DIRECTION];assert nd['status']=='active' and nd['reopening']['evidence_refs']
    assert nd['mechanism']==old['directions']['safe-bank-conversion-cross-border-actual-source']['mechanism']
    for key in ['rounds','last_round','confirmations','external_trials','legacy_decisions','history_complete','history_note']:assert state[key]==old[key]
    assert state['versions'][:-1]==old['versions'] and state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    old_m=l.mandate(old);new_m=l.mandate(state);restored=deepcopy(new_m)
    for key in ['budget','plan_allocation','requirements_ref']:restored[key]=old_m[key]
    assert restored==old_m and new_m['plan_allocation']=={'engineering':130,'research':23}
    for key,value in {'trials':1,'attempts':1,'data_calls':43,'seconds':0,'storage_bytes':0}.items():assert new_m['budget'][key]-old_m['budget'][key]==value
    assert state['used']['trials']-old['used']['trials']==state['used']['attempts']-old['used']['attempts']==1
    assert r['usage']==t['attempts'][0]['settled_usage'] and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']<=CAP
    for key in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][key]-old['used'][key]-r['usage'][key])<1e-6
    AUDIT.mkdir();write_json(AUDIT/'lane-before.json',before)
    verified={};references=[]
    def check(path,obj):
        assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj:assert path.stat().st_size==obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes()==path.read_bytes();verified[obj['sha256']]=path.stat().st_size
        references.append(obj['sha256'])
    for folder in [SOURCE,PREP,RECOVERY]:
        manifest=read_json(s.resolve(file_hash(folder/'artifact_bundle.json')))['files']
        for name,obj in manifest.items():check(folder/name,obj)
    source152=read_json(s.resolve(pf['source152_ref']['sha256']))['files']
    for name,obj in pf['source152_selection'].items():
        assert source152[name]==obj;check(SOURCE/'inputs/source152'/name,obj)
    for name in CODE:assert file_hash(ROOT/name)==pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    calls=read_json(SOURCE/'network-calls.json')['calls'];assert len(calls)==43
    searches=[c for c in calls if c['kind']=='search'];gets=[c for c in calls if c['kind']=='GET']
    assert len(searches)==19 and sorted(c['query_index'] for c in searches)==list(range(19))
    for c in searches:
        assert c['query']==QUERIES[c['query_index']] and c['month']==MONTHS[c['query_index']] and c['status']=='returned'
        check(Path(c['response_ref']['path']),c['response_ref'])
    assert len(gets)==24 and len({c['url'] for c in gets})==24 and sum(c['byte_size'] for c in gets)==599642
    for c in gets:
        assert c['status']==200 and c['url']==c['final_url']
        for key in ['body_ref','headers_ref','observed_ref']:check(Path(c[key]['path']),c[key])
        observed=read_json(Path(c['observed_ref']['path']))
        assert c['url'] in ({x['url'] for x in observed['links']} if isinstance(observed,dict) else observed)
    inventory=read_json(SOURCE/'monthly-release-inventory.json');articles=inventory['articles'];proof=read_json(SOURCE/'independent-readback.json')
    assert sorted(a['month'] for a in articles)==MONTHS and len(articles)==19 and proof['source_values_verified']==380
    assert all(a['monthly_available_at'] is None and not a['first_vintage_certified'] for a in articles)
    assert sum(a['source_scope']=='national' for a in articles)==15
    assert next(a for a in articles if a['month']=='2026-06')['release_time_field']=='2026-07-17 10:00:00'
    assert next(a for a in articles if a['month']=='2021-06')['release_time_field']=='2021-08-25 17:05:40'
    assert all(a['domestic_nonresident_receipts_included_in_definition'] for a in articles)
    for n in ['aer_safe_monthly_inspect.py','aer_safe_monthly_verify.py']:assert file_hash(ROOT/'tools'/n)==file_hash(SOURCE/n)
    assert file_hash(ROOT/'tools/aer_safe_monthly_recovery.py')==file_hash(RECOVERY/'recovery-driver.py')
    failure=read_json(RECOVERY/'failure.json');assert failure['budget_revisions']==1 and failure['new_trials_before_recovery']==failure['provider_calls_before_recovery']==0
    for name in PROJECT:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        dest=AUDIT/'project'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    report={'source_ref':r['evidence_ref'],'preparation_ref':r['preparation_ref'],'start_recovery_ref':ref(RECOVERY/'artifact_bundle.json'),
        'member_refs_verified':len(references),'unique_objects':len(verified),'verified_bytes':sum(verified.values()),
        'original_monthly_pages':19,'selected_values_verified':380,'source152_selected_members_verified':len(source152.keys() & pf['source152_selection'].keys()),
        'all_previous_trials_preserved':True,'one_budget_revision_and_attempt':True,'same_source_mechanism_explicitly_reopened':True,
        'old_direction_only_administrative_status_changed':True,'all_science_exposure_confirmation_preserved':True,
        'complete_historical_input_qualified':False,'new_accounts':0,'temporary_cleanup':'No temporary/test directory created; original, preparation and recovery records are formal NAS evidence.'}
    write_json(AUDIT/'readback.json',report);bundle=s.freeze_tree(AUDIT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():check(AUDIT/name,obj)
    assert l.status()==before
    l.reflect({'trial_id':TRIAL,'observed':'Source153 audit verified 19 original monthly pages, 380 printed values, all request records and the single settled attempt; historical publication/version limitations remain.',
        'explanation':r['result']['explanation'],'memory_application':r['result']['memory_application'],
        'failure_boundary':r['result']['failure_boundary'],'next_action':r['result']['next_action'],'learning_refs':[bundle,report['start_recovery_ref']]})
    after=l.status();a,b=deepcopy(before['state']),deepcopy(after['state'])
    for body in [a,b]:body['trials'][TRIAL].pop('reflection',None);body['trials'][TRIAL].pop('reflections',None)
    assert a==b
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':report,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':report},ensure_ascii=False))


def post():
    s=CentralStore();l=ledger();r=read_json(ROOT/REPORT)
    assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines();assert set(changed)==set(PROJECT+[REPORT])
    manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    assert not POST.exists();POST.mkdir();obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==r
    h=l.handoff(compact=True);assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    proof={'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':r['ledger_sha256'],
        'report_ref':obj,'git_clean':True,'project_hashes_match':True,'handoff':h}
    write_json(POST/'post-commit.json',proof);bundle=s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256']))==proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':r['ledger_sha256']}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','post']);{'audit':audit,'post':post}[p.parse_args().action]()
