"""Source138 fresh NAS and actual-day readback with append-only ledger audit."""
from copy import deepcopy
from pathlib import Path
import ast,json,subprocess,sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_daily_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT

OUT=ROOT/'artifacts/aer-fund-div-daily-review-v1'
PROJECT=['tools/aer_fund_div_daily_source.py','tools/aer_fund_div_daily.py','tools/aer_fund_div_daily_review.py','docs/adaptive-etf-fund-div-daily-source.md',
 'reports/aer-fund-div-daily.json','reports/aer-fund-div-daily-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-daily-review.json'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def project(dest,names):
    refs={}
    for name in names:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        if name.endswith('.json'):json.loads(text)
        p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);refs[name]=file_hash(p)
    return refs

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-daily-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True})
        bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-daily.json');oldstate=read_json(PREP/'lane-before.json')['state']
    assert before['sha256']==r['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists();OUT.mkdir()
    verified={};refs=[]
    def raw(ref):
        p=s.resolve(ref['sha256'])
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[ref['sha256']]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    source_manifest=json.loads(raw(r['evidence_ref']))['files']
    for name,ref in source_manifest.items():assert (SOURCE/name).read_bytes()==raw(ref)
    prep_manifest=json.loads(raw(r['preparation_ref']))['files']
    for name,ref in prep_manifest.items():assert (PREP/name).read_bytes()==raw(ref)
    pf=read_json(PREP/'preflight.json');old_manifests={}
    for number,item in pf['sources'].items():
        old_manifests[number]=json.loads(raw(item['source_ref']))['files'];raw(item['review_ref'])
    for name,item in pf['selection'].items():assert item['ref']==old_manifests[item['source']][item['member']] and (SOURCE/'inputs'/name).read_bytes()==raw(item['ref'])
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json')
    assert not r['result']['source_ready_for_development'] and not r['result']['candidate_designed'] and len(state['trials'])==len(oldstate['trials'])+1
    for key,value in oldstate['trials'].items():assert state['trials'][key]==value
    for key,value in oldstate['directions'].items():assert state['directions'][key]==value
    exposure={**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL};assert state['exposures']==oldstate['exposures']+[exposure]
    for key in ['rounds','confirmations']:assert state[key]==oldstate[key]
    assert state['versions'][:-1]==oldstate['versions']
    expected=deepcopy(l.mandate(oldstate));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref'];assert l.mandate(state)==expected
    delta={k:state['used'][k]-oldstate['used'][k] for k in oldstate['used']}
    for key,value in {'trials':1,'attempts':1,**r['usage']}.items():assert abs(delta[key]-value)<1e-6
    assert r['usage']['data_calls']==0 and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==read_json(SOURCE/'plan.json')['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    recheck=OUT/'recheck';recheck.mkdir()
    for name,ref in source_manifest.items():
        if name.startswith('inputs/') or name in ['plan.json','provenance/preflight.json']:
            dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(ref))
    correction=read_json(SOURCE/'correction-code/correction-plan.json');original=raw(source_manifest['provenance/aer_fund_div_daily.py']).decode('utf-8')
    corrected=raw(source_manifest['correction-code/aer_fund_div_daily_v2.py']).decode('utf-8')
    assert corrected==original.replace(correction['old'],correction['new']) and original.count(correction['old'])==1
    cm=json.loads(raw(read_json(SOURCE/'correction-ref.json')))['files']
    assert cm['aer_fund_div_daily_v2.py']['sha256']==source_manifest['correction-code/aer_fund_div_daily_v2.py']['sha256']
    assert correction['same_trial'] and not correction['new_strategy_or_input_rule'] and read_json(SOURCE/'initial-projection-failure.json')['returncode']==1
    script=OUT/'aer_fund_div_daily_v2.py';script.write_text(corrected,encoding='utf-8',newline='\n')
    proc=subprocess.run([sys.executable,'-B',str(script),str(recheck)],cwd=ROOT,capture_output=True)
    (OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    for name in ['raw-observations.json','diagnostic-event-groups.json','canonical-comparison.json','material-source-gaps.json','daily-verification.json']:
        assert read_json(SOURCE/name)==read_json(recheck/name)
    pd.testing.assert_frame_equal(pd.read_parquet(SOURCE/'daily-input.parquet'),pd.read_parquet(recheck/'daily-input.parquet'),check_exact=True)
    metrics=read_json(recheck/'daily-verification.json')['metrics'];assert metrics==r['result']['metrics'] and metrics['daily_cells']==53768 and metrics['independent_daily_value_checks']==430144
    assert metrics['canonical_events_supported']==97 and metrics['embedded_rows_verified']==83 and metrics['embedded_fields_verified']==1328 and not metrics['source_ready_for_development']
    oldcanonical=read_json(recheck/'inputs/source134/embedded-supplement-v2/canonical-event-comparison.json');newcanonical=read_json(recheck/'canonical-comparison.json')['events']
    assert [(x['prefix'],x['event_index'],x['event']) for x in oldcanonical]==[(x['prefix'],x['event_index'],x['event']) for x in newcanonical]
    initial=read_json(SOURCE/'canonical-failure-diagnostic.json');assert initial['canonical_count']==97 and len(initial['unmatched'])==11
    details=read_json(SOURCE/'source-coverage-details.json');corpus=read_json(recheck/'raw-observations.json');codes=trial['source_contract']['actual_codes']
    assert details['codes_with_raw_rows']==len({x['code'] for x in corpus['rows']})==18
    assert details['codes_with_only_empty_responses']==[c for c in codes if not any(x['code']==c for x in corpus['rows'])]
    dbempty=[]
    for code in codes:
        db=[x for x in corpus['responses'] if x['code']==code and x['origin']=='source135_DB'];provider=[x for x in corpus['responses'] if x['code']==code and x['origin']!='source135_DB']
        if db and all(x['rows']==0 for x in db) and any(x['rows']>0 for x in provider):dbempty.append(code)
    assert details['database_empty_but_provider_positive_codes']==dbempty and len(dbempty)==8
    groups=read_json(recheck/'diagnostic-event-groups.json')['groups'];primary=next(x for x in groups if x['id']=='512400.SH:20240911')['current_original_support']
    priorvalues=read_json(recheck/'inputs/source133/original-semantic-review.json')['raw_supported_values']
    assert all(primary[k]==priorvalues[k] for k in ['record_date','ex_date','pay_date','div_cash']) and primary['kind']=='complete_current_primary_original'
    market=read_json(recheck/'inputs/source131/market-validation.json');assert market['snapshot_identity']==trial['source_contract']['snapshot_identity'] and market['carriers']==44 and market['formation_dates']==1222
    assert market['base_target_cells_equal']==53768 and all(x['status']=='verified' and x['points']<=8000 for x in market['permission_receipts'])
    history=read_json(PREP/'history-stdout.json');assert read_json(PREP/'history-process.json')['returncode']==0
    semantics137=read_json(recheck/'inputs/source137/announcement-semantic-review.json');assert semantics137['native_scope_counterexample']['same_day_document_supported'] and not semantics137['native_scope_counterexample']['event_in_actual_2021_2026_scope']
    assert not semantics137['native_guard_changed'] and not semantics137['raw_rows_changed'] and file_hash(recheck/'inputs/source137/native/etf_account.py')==pf['tracked_source_hashes']['src/quant_research/markets/etf_account.py']
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,
     'budget_delta':delta,'usage':r['usage'],'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,'code_parent':PARENT,
     'metrics':metrics,'source_coverage_details':details,'initial_failure_preserved':True,'canonical_date_representation_only_correction':correction,'new_accounts':0,'source_ready_for_development':False,'full_candidate_return':None,'history':{'matches':len(history['legacy']['matches']),'truncated':history['legacy']['results_truncated']},
     'policy':'Fresh NAS bytes and hashes for selected originals, complete new source/preparation trees, and frozen diagnostic replay. Loop/matrix430144value checks; canonical97andembedded1328field checks. Preserve raw identities, same-day convention and full-universe/version/credit gaps. No market or account rerun.'}
    write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':verified,'references':refs});write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);assert l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback={'path':str(OUT/'readback.json'),'sha256':file_hash(OUT/'readback.json')});l.reflect(reflection);after=l.status()
    for key in state:
        if key!='trials':assert state[key]==after['state'][key]
    for key,value in state['trials'].items():
        if key!=TRIAL:assert value==after['state']['trials'][key]
        else:
            a=deepcopy(value);b=deepcopy(after['state']['trials'][key])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'NAS_references_verified':len(refs)},ensure_ascii=False))

if __name__=='__main__':main()
