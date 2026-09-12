"""Verify source87 output, preserve the central history and publish its handoff."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'artifacts/aer-drought-vintage-v1'
OUT=ROOT/'artifacts/aer-drought-vintage-review-v1'
KEY='adaptive_etf_rotation/drought-vintage-input-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-drought-vintage.md','tools/aer_drought_vintage.py','tools/aer_drought_vintage_daily.py',
    'tools/aer_drought_vintage_review.py','reports/aer-drought-vintage.json','reports/aer-drought-vintage-review.md']

def main():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    assert before['sha256']==read_json(ROOT/'reports/aer-drought-vintage.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert not OUT.exists() and handoff['next_round']==207 and handoff['new_trials']==87
    initial=read_json(ROOT/'artifacts/aer-drought-vintage-preparation-v1/lane-before.json')['state']
    current=before['state']; assert len(initial['trials'])==86
    for k,v in initial['trials'].items(): assert current['trials'][k]==v
    for k in ['rounds','confirmations']: assert current[k]==initial[k]
    assert current['exposures'][:len(initial['exposures'])]==initial['exposures']
    assert current['versions'][:-1]==initial['versions']
    for k in ['trials','attempts']: assert current['used'][k]-initial['used'][k]==1
    assert current['used']['data_calls']==initial['used']['data_calls']
    old=ledger.mandate(initial); new=deepcopy(ledger.mandate(current))
    for k in ['trials','attempts']: assert new['budget'][k]-old['budget'][k]==1
    for k in ['seconds','data_calls','storage_bytes']: assert new['budget'][k]==old['budget'][k]
    for k in ['budget','plan_allocation','requirements_ref']: new[k]=old[k]
    assert new==old
    trial=current['trials']['AER-DROUGHT-VINTAGE-87']; source_ref=trial['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(source_ref['sha256']))
    assert manifest==read_json(SOURCE/'artifact_bundle.json') and len(trial['attempts'])==1
    oldref=current['trials']['AER-DROUGHT-INPUT-86']['outcome']['evidence_refs'][0]
    oldmanifest=read_json(store.resolve(oldref['sha256']))
    reused=set(); original_mapping=read_json(SOURCE/'nas-source-reuse.json')
    assert len(original_mapping)==2671
    for r in original_mapping:
        assert r['bundle_sha256']==oldref['sha256']
        assert oldmanifest['files'][r['member']]['sha256']==r['sha256']
        assert manifest['files'][r['destination']]['sha256']==r['sha256']
        assert file_hash(SOURCE/r['destination'])==r['sha256']
        reused.add(r['destination'])
    market_mapping=read_json(SOURCE/'market-reuse-mapping.json'); assert len(market_mapping)==615
    for r in market_mapping:
        assert manifest['files'][r['destination']]['sha256']==r['sha256']
        assert file_hash(SOURCE/r['destination'])==r['sha256']
        reused.add(r['destination'])
    # Reused inputs were actually read from NAS and hashed during this execution.
    # Verify their archive identities, then read every newly generated output
    # byte from NAS; do not repeat the complete unchanged raw download corpus.
    new_members=[]
    for rel,obj in manifest['files'].items():
        if rel in reused: continue
        actual=store.resolve(obj['sha256']); assert actual.read_bytes()==(SOURCE/rel).read_bytes()
        new_members.append({'member':rel,'sha256':obj['sha256'],'bytes':obj['byte_size']})
    def frozen(name): return store.resolve(manifest['files'][name]['sha256'])
    review=read_json(frozen('review.json')); validation=read_json(frozen('daily-validation.json'))
    assert review==trial['outcome']['finding'] and review['source_ready_for_development']
    assert review==read_json(ROOT/'reports/aer-drought-vintage.json')['result']
    assert not review['candidate_designed'] and review['candidate_returns'] is None and not review['deployment_qualified']
    assert file_hash(ROOT/'tools/aer_drought_vintage.py')==trial['diagnostic_code_ref']['sha256']==manifest['files']['aer_drought_vintage.py']['sha256']
    assert file_hash(ROOT/'tools/aer_drought_vintage_daily.py')==validation['actual_validator_ref']['sha256']==manifest['files']['aer_drought_vintage_daily.py']['sha256']
    daily=pd.read_parquet(frozen('daily-original-fields.parquet')); releases=pd.read_parquet(frozen('release-original-fields.parquet'))
    fields=[r['field'] for r in read_json(frozen('field-catalogue.json'))]
    assert len(daily)==1222 and len(releases)==289 and len(fields)==24
    independent=pd.read_parquet(frozen('independent-daily-selection.parquet'))
    assert pd.DatetimeIndex(daily.trade_date).equals(pd.DatetimeIndex(independent.trade_date))
    assert (daily.source_sha256==independent.source_sha256).all() and (daily.age_days==independent.age_days).all()
    for r in daily.itertuples():
        selected=releases.loc[releases.available_at<=r.cutoff].iloc[-1]
        assert selected.source_sha256==r.source_sha256 and r.available_at<=r.cutoff and 0<=r.age_days<=21
        for f in fields: assert getattr(r,f)==selected[f]
    assert daily.source_available.all() and validation['boundary_clock_checks']==867
    assert read_json(frozen('vintage-inspection.json'))['only_three_preregistered_vintage_differences']
    assert not read_json(frozen('source86/review.json'))['source_ready_for_development']
    with store.connection() as connection,connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s',('history_review',KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json',before)
    supporting=[]
    for name in ['aer-drought-vintage-preparation-v1','aer-drought-vintage-discovery-v1']:
        directory=ROOT/'artifacts'/name
        bundle=(read_json(directory/'artifact_bundle.json') if (directory/'artifact_bundle.json').exists() else None)
        if bundle is None: store.freeze_tree(directory)
        digest=file_hash(directory/'artifact_bundle.json'); m=read_json(store.resolve(digest))
        for rel,obj in m['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(directory/rel).read_bytes()
        supporting.append({'name':name,'sha256':digest,'members':len(m['files'])})
    checks=project_check(OUT/'project',PROJECT)
    audit={'source_bundle':source_ref,'source_bundle_members':len(manifest['files']),
        'source_reused_members':len(original_mapping),'market_reused_members':len(market_mapping),
        'reuse_scope':'All3286inputs were actually read and hashed from NAS in87; this audit binds their hashes to the frozen output and rehashes local copies.',
        'new_output_members_all_read_back_from_nas':new_members,'supporting_bundles':supporting,
        'all_old86_trials_exactly_preserved':True,'old_rounds_confirmations_versions_prefix_exposures_prefix_and_scientific_rules_preserved':True,
        'budget_delta':{'engineering_plans':1,'attempts':1,'data_calls':0,'seconds':0,'storage_bytes':0},
        'actual_new_source_http_calls':0,'daily_cells_rechecked_from_nas':1222*24,
        'source_ready_for_conditional_development':True,'first_vintage_certified':False,'deployment_qualified':False,
        'project_files':checks,'new_temporary_fixture_directories':False}
    write_json(OUT/'validation.json',audit); assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    result={'lane':'adaptive_etf_rotation','category':'administrative_source_review','review_bundle':bundle,
        'source_bundle':source_ref,'source_ready_for_development':True,'conditional_historical_replay_only':True,
        'source87_observed':review['observed'],'failure_boundary':review['failure_boundary'],
        'candidate_designed':False,'candidate_returns':None,'first_vintage_certified':False,'deployment_allowed':False,
        'next_economic_round':207,'prior_ledger_sha256':before['sha256'],'prior_failures_and_scientific_gates_preserved':True}
    revision=store.seed('history_review',KEY,result)
    ledger.decide({'mode':'broad_search','reason':review['explanation'],'next_action':review['next_action'],
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle]})
    after=ledger.status(); a=deepcopy(before['state']); b=deepcopy(after['state'])
    for k in ['mode','next_reason','next_action','resume_condition','notifications']: a.pop(k,None); b.pop(k,None)
    assert a==b and store.get('history_review',KEY)==(result,revision)
    result.update(history_review_revision=revision,ledger_sha256=after['sha256'],handoff=ledger.handoff(compact=True))
    path=ROOT/'reports/aer-drought-vintage-review.json'; write_json(path,result)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps({'review_bundle':bundle,'source_members':len(manifest['files']),'new_members_read_back':len(new_members),
        'ledger_sha256':after['sha256'],'budget_remaining':result['handoff']['budget_remaining']},ensure_ascii=False),flush=True)

def final_checks():
    out=ROOT/'artifacts/aer-drought-vintage-final-checks-v1'; assert not out.exists()
    names=PROJECT+['reports/aer-drought-vintage-review.json']
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(s[3:] for s in status.splitlines())==sorted(names)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-drought-vintage-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    out.mkdir(); checks=project_check(out/'project',names)
    write_json(out/'validation.json',{'project':checks,'handoff':handoff,'git_diff_check':'passed','new_temporary_fixture_directories':False})
    store=CentralStore(); bundle=store.freeze_tree(out)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(out/rel).read_bytes()
    print(json.dumps({'final_checks_bundle':bundle,'files':len(names)}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
