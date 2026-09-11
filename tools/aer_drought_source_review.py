"""NAS readback and preservation audit for USDM source85/86."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-drought-source-review-v1'
KEY='adaptive_etf_rotation/drought-input-source-v32'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-drought-source.md','docs/adaptive-etf-drought-input.md',
    'tools/aer_drought_source.py','tools/aer_drought_input.py','tools/aer_drought_capture_resume.py',
    'tools/aer_drought_pdf_fields.py','tools/aer_drought_daily_inputs.py','tools/aer_drought_source_review.py',
    'reports/aer-drought-source.json','reports/aer-drought-input.json','reports/aer-drought-source-review.md']

def main():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    assert before['sha256']==read_json(ROOT/'reports/aer-drought-input.json')['handoff']['ledger_sha256']
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials']
    assert not handoff['work_counts']['reflection_missing'] and handoff['next_round']==207
    assert handoff['new_trials']==86 and handoff['plan_allocation']=={'engineering':70,'research':16}
    assert handoff['budget_remaining']['trials']==handoff['budget_remaining']['attempts']==0
    with store.connection() as connection,connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s',('history_review',KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json',before)
    names=['aer-history-v32','aer-drought-source-preparation-v1','aer-drought-source-v1',
        'aer-drought-input-preparation-v1','aer-drought-input-preparation-recovery-v1',
        'aer-drought-input-lease-recovery-v1','aer-drought-input-v1']
    bundles=[]; manifests={}
    for name in names:
        directory=ROOT/'artifacts'/name; bundle_sha=file_hash(directory/'artifact_bundle.json')
        manifest=read_json(store.resolve(bundle_sha)); assert manifest==read_json(directory/'artifact_bundle.json')
        for rel,obj in manifest['files'].items():
            actual=store.resolve(obj['sha256'])
            assert actual.stat().st_size==obj['byte_size'] and actual.read_bytes()==(directory/rel).read_bytes()
        manifests[name]=manifest
        bundles.append({'bundle':name,'sha256':bundle_sha,'members_verified':len(manifest['files']),
            'bytes_verified':sum(obj['byte_size'] for obj in manifest['files'].values())})
        print(json.dumps({'nas_bundle_verified':name,'members':len(manifest['files'])}),flush=True)
    initial=read_json(ROOT/'artifacts/aer-drought-source-preparation-v1/lane-before.json')['state']
    current=before['state']; assert len(initial['trials'])==84
    for key,value in initial['trials'].items(): assert current['trials'][key]==value
    for key in ['rounds','confirmations']: assert current[key]==initial[key]
    assert current['exposures'][:len(initial['exposures'])]==initial['exposures']
    assert current['versions'][:-2]==initial['versions']
    for key in ['trials','attempts']: assert current['used'][key]-initial['used'][key]==2
    old=ledger.mandate(initial); new=deepcopy(ledger.mandate(current))
    for key in ['trials','attempts']: assert new['budget'][key]-old['budget'][key]==2
    assert new['budget']['data_calls']-old['budget']['data_calls']==1381
    for key in ['seconds','storage_bytes']: assert new['budget'][key]==old['budget'][key]
    for key in ['budget','plan_allocation','requirements_ref']: new[key]=old[key]
    assert new==old
    s85=ROOT/'artifacts/aer-drought-source-v1'; s86=ROOT/'artifacts/aer-drought-input-v1'
    review85=read_json(s85/'review.json'); review86=read_json(s86/'review.json')
    assert read_json(ROOT/'reports/aer-drought-source.json')['result']==review85
    assert read_json(ROOT/'reports/aer-drought-input.json')['result']==review86
    assert review85==current['trials']['AER-DROUGHT-SOURCE-85']['outcome']['finding']
    assert review86==current['trials']['AER-DROUGHT-INPUT-86']['outcome']['finding']
    assert review85['status']=='source_inspection_complete_input_not_qualified' and not review85['source_ready_for_development']
    assert review86['status'] in ['blocked_qualification','inconclusive','infrastructure_failure']
    for review in [review85,review86]:
        assert not review['candidate_designed'] and review['candidate_returns'] is None and not review['first_vintage_certified']
    for directory,code,trial in [(s85,'aer_drought_source.py','AER-DROUGHT-SOURCE-85'),(s86,'aer_drought_input.py','AER-DROUGHT-INPUT-86')]:
        assert file_hash(ROOT/'tools'/code)==file_hash(directory/code)==current['trials'][trial]['diagnostic_code_ref']['sha256']
        assert len(current['trials'][trial]['attempts'])==1 and current['trials'][trial]['status']=='completed'
    execution=read_json(s86/'execution.json')
    assert file_hash(ROOT/'tools/aer_drought_capture_resume.py')==file_hash(s86/'aer_drought_capture_resume.py')==execution['actual_capture_code_ref']['sha256']
    assert read_json(ROOT/'artifacts/aer-drought-input-lease-recovery-v1/lane-before-claim.json')['state']['trials']['AER-DROUGHT-INPUT-86']['attempts']==[]
    receipt85=read_json(s85/'capture-receipt.json'); receipt86=read_json(s86/'capture-receipt.json')
    assert receipt85['calls']==32 and receipt86['calls']<=1438
    assert sum(r['request_performed'] for r in receipt86['sources'])==receipt86['calls']
    assert current['used']['data_calls']-initial['used']['data_calls']==32+receipt86['calls']
    inspection=read_json(s86/'pdf-inspection.json')
    assert inspection['read_pdf_tables']==receipt86['successful_pdf_tables']
    for row in receipt86['sources']:
        if row['status'] not in ['received','nas_reused']: continue
        assert manifests['aer-drought-input-v1']['files'][row['file']]['sha256']==row['sha256']
    daily=read_json(s86/'daily-validation.json') if (s86/'daily-validation.json').exists() else None
    if review86['source_ready_for_development']:
        assert inspection['full_original_pdf_validation_passed'] and daily['full_daily_and_market_validation_passed']
        assert daily['daily_rows']==1222 and daily['original_fields']==24 and daily['daily_field_cells']==29328
        assert not review86['deployment_qualified']
    else:
        assert not inspection['full_original_pdf_validation_passed']
        assert daily is None and not (s86/'market').exists()
        for name in ['daily-original-fields.parquet','release-original-fields.parquet','market-reuse-mapping.json']:
            assert not (s86/name).exists()
    checks=project_check(OUT/'project',PROJECT)
    validation={'bundles':bundles,'old84_trials_exactly_preserved':True,
        'old_rounds_confirmations_exposure_prefix_and_scientific_rules_preserved':True,
        'budget_delta':{'engineering_plans':2,'attempts':2,'data_calls':1381,'seconds':0,'storage_bytes':0},
        'actual_new_requests':32+receipt86['calls'],'failed_startup_never_revised_or_charged_twice':True,
        'source85_original_status_error_and32request_use_preserved':True,
        'planned_controller_and_actual_capture_runner_hashes_explicit':True,'source86_inspection':inspection,'daily_validation':daily,
        'source_ready_for_development':review86['source_ready_for_development'],'candidate_or_account_execution':False,
        'project_files':checks,'new_temporary_fixture_directories':False}
    write_json(OUT/'validation.json',validation); assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    result={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_review','review_bundle':bundle,
        'source_bundles':bundles,'source85_observed':review85['observed'],'source86_observed':review86['observed'],
        'source_ready_for_development':review86['source_ready_for_development'],'candidate_designed':False,'candidate_returns':None,
        'new_economic_trials':0,'next_economic_round':207,'deployment_allowed':False,'prior_ledger_sha256':before['sha256'],
        'source_review_preserves_prior_failures_and_scientific_gates':True}
    revision=store.seed('history_review',KEY,result)
    ledger.decide({'mode':'broad_search','reason':review86['explanation'],'next_action':review86['next_action'],
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle]})
    after=ledger.status(); a=deepcopy(before['state']); b=deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']: a.pop(key,None); b.pop(key,None)
    assert a==b and store.get('history_review',KEY)==(result,revision)
    result.update(history_review_revision=revision,ledger_sha256=after['sha256'],handoff=ledger.handoff(compact=True),
        review_preserved_trials_budgets_versions_exposures_confirmations=True)
    path=ROOT/'reports/aer-drought-source-review.json'; write_json(path,result)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps({'review_bundle':bundle,'source_members_verified':sum(r['members_verified'] for r in bundles),
        'ledger_sha256':after['sha256'],'budget_remaining':result['handoff']['budget_remaining']},ensure_ascii=False))

def final_checks():
    destination=ROOT/'artifacts/aer-drought-final-checks-v1'; assert not destination.exists()
    names=PROJECT+['reports/aer-drought-source-review.json']
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(line[3:] for line in status.splitlines())==sorted(names)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-drought-source-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    destination.mkdir(); checks=project_check(destination/'project',names)
    write_json(destination/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,'new_temporary_fixture_directories':False})
    store=CentralStore(); bundle=store.freeze_tree(destination)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(destination/rel).read_bytes()
    print(json.dumps({'final_checks_bundle':bundle,'project_files':len(checks)}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
