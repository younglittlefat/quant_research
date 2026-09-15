"""Read back source113 originals and preserve prior research and budget history."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
from aer_fed_balance_review import project_check
from aer_semiconductor_history import CODE, OUT as SOURCE, PREP, OLD, TRIAL
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-semiconductor-originals-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-semiconductor-history.md','tools/aer_semiconductor_history.py',
    'tests/test_semiconductor_history.py','reports/aer-semiconductor-history.json',
    'reports/aer-semiconductor-originals-review.md','tools/aer_semiconductor_originals_review.py']


def audit():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); old=read_json(PREP/'lane-before.json')['state']; state=before['state']
    source=read_json(ROOT/'reports/aer-semiconductor-history.json'); trial=state['trials'][TRIAL]
    assert source['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert trial['outcome']['finding']==read_json(SOURCE/'review.json')
    for key,value in old['trials'].items(): assert state['trials'][key]==value
    for key in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:
        assert state[key]==old[key]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior_m=ledger.mandate(old); actual_m=ledger.mandate(state); restored=deepcopy(actual_m)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=prior_m[key]
    assert restored==prior_m
    for key,ceiling_delta,usage_delta in [('trials',1,1),('attempts',1,1),('data_calls',160,113)]:
        assert actual_m['budget'][key]-prior_m['budget'][key]==ceiling_delta
        assert state['used'][key]-old['used'][key]==usage_delta
    assert actual_m['plan_allocation']=={'engineering':94,'research':19}
    for key in ['seconds','storage_bytes']:
        assert actual_m['budget'][key]==prior_m['budget'][key]
        assert abs(state['used'][key]-old['used'][key]-source['usage'][key])<1e-6
    verified=[]
    for root in [OLD,PREP,SOURCE]:
        bundle=ref(root/'artifact_bundle.json'); manifest=read_json(store.resolve(bundle['sha256']))['files']
        for name,obj in manifest.items():
            nas=store.resolve(obj['sha256']).read_bytes()
            assert (root/name).read_bytes()==nas
            if root==OLD: assert (SOURCE/'source112'/name).read_bytes()==nas
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
    receipt=read_json(SOURCE/'capture.json'); previous=read_json(OLD/'capture.json')
    assert receipt['complete'] and not receipt['queue']
    assert receipt['calls']==113 and len({r['url'] for r in receipt['sources']})==113
    assert not {r['url'] for r in receipt['sources']} & {r['url'] for r in previous['sources']}
    assert sum(r['bytes'] for r in receipt['sources'])==17070709
    assert all(r['status']=='received' and r['http_status']==200 and r['returncode']==0 and r['redirects']==0 for r in receipt['sources'])
    tables=read_json(SOURCE/'history-read-coordinates.json'); findings=read_json(SOURCE/'history-inspection.json')
    assert len(tables['required_months'])==62 and not tables['missing_table_months'] and not tables['duplicate_table_months']
    assert len(tables['original_PDFs'])==65 and all(r['status']=='two_extractors_equal' for r in tables['original_PDFs'])
    assert sum(r['pages'] for r in tables['original_PDFs'])==131
    assert sum(r['beyond_printed_rounding'] for r in findings['adjacent_original_report_comparisons'])==106
    assert sum(r['beyond_printed_rounding'] for r in findings['current_WSTS_revision_comparisons'])==226
    assert not findings['source_ready_for_development'] and not findings['candidate_designed']
    semantics=read_json(SOURCE/'report-semantics.json')
    assert len(semantics['within_report_growth_checks'])==1170
    assert all(r['rounding_intervals_overlap'] for r in semantics['within_report_growth_checks'])
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    OUT.mkdir(); write_json(OUT/'lane-before-audit.json',before)
    proof={'bundle_readback':verified,'old_trials_preserved':len(old['trials']),
        'same_ledger_budget_ceiling_delta':{'trials':1,'attempts':1,'data_calls':160},'source_usage':source['usage'],
        'all_old_science_exposures_confirmations_and_rounds_preserved':True,
        'new_original_responses':113,'reused_prior_responses':32,'duplicate_requests':0,'raw_bytes':17070709,
        'monthly_original_tables':65,'required_months_complete':62,'reported_table_cells':3510,
        'original_PDF_text_pages':131,'new_original_pages_visually_checked':12,'all_pages_visually_checked':False,
        'within_report_growth_interval_checks':1170,'adjacent_version_differences':106,'adjacent_comparisons':366,
        'current_WSTS_revision_differences':226,'current_WSTS_comparisons':310,
        'preplanned_link_tests':'2 passed in0.32s; in-memory parsing/link boundary checks, no network or fixture',
        'planned_controller_and_contract_hashes_equal':True,'evaluator_unchanged':True,'new_market_calls_or_accounts':0,
        'missing_executable_and_reading_order_failures_preserved':True,'source_ready_for_development':False,
        'temporary_cleanup':'No disposable fixture or dependency junction created; owned source and analysis artifacts retained as archived evidence.'}
    write_json(OUT/'readback.json',proof); write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for name,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']); reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'))
    ledger.reflect(reflection); after=ledger.status()
    for key in state:
        if key!='trials': assert after['state'][key]==state[key]
    for key,value in state['trials'].items():
        if key!=TRIAL: assert after['state']['trials'][key]==value
        else:
            a=deepcopy(value); b=deepcopy(after['state']['trials'][key])
            for obj in [a,b]: obj.pop('reflection',None); obj.pop('reflections',None)
            assert a==b
    summary={'review_ref':bundle,'source_ref':source['evidence_ref'],'ledger_sha256':after['sha256'],
        'readback':proof,'handoff':ledger.handoff(compact=True),'full_candidate_return':None,'deployment_allowed':False}
    path=ROOT/'reports/aer-semiconductor-originals-review.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'verified_member_refs':sum(r['members'] for r in verified)},ensure_ascii=False))


def checks(postcommit=False):
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-semiconductor-originals-review.json')
    assert ledger.status()['sha256']==report['ledger_sha256']
    manifest=read_json(store.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks'; out=ROOT/'artifacts'/('aer-semiconductor-originals-'+kind+'-v1')
    assert not out.exists(); out.mkdir()
    files=project_check(out/'project',PROJECT+['reports/aer-semiconductor-originals-review.json'])
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    result={'project_checks':files,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip()
        assert parent=='d8a03b27e77f1a009c2c6358263d9c510f02aa3f'; result.update(parent=parent,git_clean=True)
    write_json(out/'validation.json',result); bundle=store.freeze_tree(out)
    for name,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert (out/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[ap.parse_args().action]()
