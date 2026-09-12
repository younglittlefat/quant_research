"""Independent archive, daily-input and unchanged-ledger audit for source114."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import numpy as np
import pandas as pd
from aer_fed_balance_review import project_check
from aer_semiconductor_daily_input import CODE, OUT as SOURCE, PREP, TRIAL, CAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-semiconductor-daily-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-semiconductor-daily-input.md','tools/aer_semiconductor_daily_input.py',
    'tools/aer_semiconductor_daily_fields.py','tests/test_semiconductor_daily_input.py',
    'reports/aer-semiconductor-daily-input.json','reports/aer-semiconductor-daily-review.md',
    'tools/aer_semiconductor_daily_review.py']


def audit():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-semiconductor-daily-input.json'); trial=state['trials'][TRIAL]
    assert report['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert trial['outcome']['finding']==read_json(SOURCE/'review.json')
    for key,value in old['trials'].items(): assert state['trials'][key]==value
    for key in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:
        assert state[key]==old[key]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior=ledger.mandate(old); mandate=ledger.mandate(state); restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=prior[key]
    assert restored==prior
    assert mandate['plan_allocation']=={'engineering':95,'research':19}
    for key,delta in [('trials',1),('attempts',1),('storage_bytes',CAP),('seconds',0),('data_calls',0)]:
        assert mandate['budget'][key]-prior['budget'][key]==delta
        used_delta=1 if key in ['trials','attempts'] else report['usage'][key]
        assert abs(state['used'][key]-old['used'][key]-used_delta)<1e-6
    assert mandate['benchmarks']['deployed']==prior['benchmarks']['deployed']
    verified=[]; manifests={}
    for label,root in [('preparation',PREP),('source',SOURCE)]:
        bundle=ref(root/'artifact_bundle.json'); manifest=read_json(store.resolve(bundle['sha256']))['files']; manifests[label]=manifest
        for name,obj in manifest.items(): assert (root/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
    selection=read_json(PREP/'selection.json'); mapped=0
    for group,key in [('source113','source'),('market110','market')]:
        original=read_json(store.resolve(selection[key+'_ref']['sha256']))['files']
        for name,obj in selection[key].items():
            assert obj==original[name]
            assert manifests['source'][group+'/'+name]['sha256']==obj['sha256']
            assert manifests['source'][group+'/'+name]['byte_size']==obj['byte_size']; mapped+=1
    assert mapped==1212 and read_json(SOURCE/'source-reuse.json')['new_source_requests']==0
    daily=read_json(SOURCE/'daily-validation.json'); market=read_json(SOURCE/'market-input-check.json')
    assert daily['full_daily_and_market_validation_passed'] and market['carriers']==44
    assert daily['daily_rows']==1222 and daily['daily_field_cells_checked']==7332
    assert market['base_target_cells_equal']==market['component_mask_cells_equal']==1222*44
    assert len(market['permission_receipts'])==9 and all(r['status']=='verified' and r['points']<=8000 for r in market['permission_receipts'])
    matrix=pd.read_parquet(SOURCE/'daily-reported-sales.parquet'); independent=pd.read_parquet(SOURCE/'independent-daily-selection.parquet')
    assert matrix.shape[0]==1222 and matrix.source_available.all() and matrix.period.is_monotonic_increasing
    assert matrix.period.tolist()==independent.period.tolist() and matrix.source_sha256.tolist()==independent.source_sha256.tolist()
    vintage=read_json(SOURCE/'reported-vintages.json'); values={r['period']:r for r in vintage['records']}
    names=vintage['eligible_fields']; checked=0
    for row in matrix.itertuples(index=False):
        record=values[row.period]
        assert row.source_sha256==record['source_sha256'] and pd.Timestamp(record['available_at'])<=row.cutoff
        for name in names: assert getattr(row,name)==float(record['values'][name]); checked+=1
    assert checked==7332 and np.isfinite(matrix[names].to_numpy()).all()
    assert read_json(SOURCE/'all-original-cells.json')['numeric_cells']==3510
    assert not daily['first_vintage_certified'] and not daily['deployment_qualified']
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    test=read_json(PREP/'clock-tests.json'); assert test['returncode']==0 and '2 passed' in test['stdout']
    OUT.mkdir(); write_json(OUT/'lane-before-audit.json',before)
    proof={'bundle_readback':verified,'original_cross_manifest_members_equal':mapped,'old_trials_preserved':len(old['trials']),
        'same_ledger_budget_ceiling_delta':{'trials':1,'attempts':1,'storage_bytes':CAP},'source_usage':report['usage'],
        'all_old_science_exposures_confirmations_and_rounds_preserved':True,'new_external_source_requests':0,
        'reported_original_cells_preserved':3510,'conditional_daily_cells_read_back':checked,'daily_validation':daily,
        'base_target_and_component_cells_equal':1222*44,'actual_market_permissions':9,
        'preplanned_tests':test,'controller_contract_evaluator_identity_preserved':True,
        'source_ready_for_conditional_development':True,'first_vintage_or_deployment_qualified':False,
        'temporary_cleanup':'No disposable fixture or dependency junction created; source, failure and input artifacts are archived formal evidence.'}
    write_json(OUT/'readback.json',proof); write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for name,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']); reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_input_readback=ref(OUT/'readback.json'))
    ledger.reflect(reflection); after=ledger.status()
    for key in state:
        if key!='trials': assert after['state'][key]==state[key]
    for key,value in state['trials'].items():
        if key!=TRIAL: assert after['state']['trials'][key]==value
        else:
            a=deepcopy(value); b=deepcopy(after['state']['trials'][key])
            for obj in [a,b]: obj.pop('reflection',None); obj.pop('reflections',None)
            assert a==b
    summary={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],
        'readback':proof,'handoff':ledger.handoff(compact=True),'full_candidate_return':None,'deployment_allowed':False}
    path=ROOT/'reports/aer-semiconductor-daily-review.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'verified_member_refs':sum(r['members'] for r in verified)},ensure_ascii=False),flush=True)


def checks(postcommit=False):
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-semiconductor-daily-review.json'); assert ledger.status()['sha256']==report['ledger_sha256']
    manifest=read_json(store.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks'; out=ROOT/'artifacts'/('aer-semiconductor-daily-'+kind+'-v1')
    assert not out.exists(); out.mkdir()
    files=project_check(out/'project',PROJECT+['reports/aer-semiconductor-daily-review.json'])
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    result={'project_checks':files,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip()
        assert parent=='189e06c92d7135a423237080988f93f474aca39c'; result.update(parent=parent,git_clean=True)
    write_json(out/'validation.json',result); bundle=store.freeze_tree(out)
    for name,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert (out/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[ap.parse_args().action]()
