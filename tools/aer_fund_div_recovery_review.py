"""Source135 exact-restoration, row/clock, invariant and commit readback."""
from copy import deepcopy
from pathlib import Path
import ast,json,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_recovery_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT,SOURCE_SHA
OUT=ROOT/'artifacts/aer-fund-div-recovery-review-v1'
PROJECT=['tools/aer_fund_div_recovery_source.py','tools/aer_fund_div_recover.py','tools/aer_fund_div_recovery_review.py','docs/adaptive-etf-fund-div-recovery-source.md',
 'reports/aer-fund-div-recovery.json','reports/aer-fund-div-recovery-review.md','docs/agent-handoff.md','docs/development-plan.md'];REPORT='reports/aer-fund-div-recovery-review.json'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def project(dest,names):
    result={}
    for name in names:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        if name.endswith('.json'):json.loads(text)
        p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);result[name]=file_hash(p)
    return result
def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-recovery-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True});bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-recovery.json');oldstate=read_json(PREP/'lane-before.json')['state'];assert before['sha256']==r['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists();OUT.mkdir()
    verified={};refs=[]
    def raw(ref):
        p=s.resolve(ref['sha256'])
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[ref['sha256']]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    source_manifest=json.loads(raw(r['evidence_ref']))['files']
    for name,ref in source_manifest.items():assert (SOURCE/name).read_bytes()==raw(ref)
    prep_manifest=json.loads(raw(r['preparation_ref']))['files']
    for name,ref in prep_manifest.items():assert (PREP/name).read_bytes()==raw(ref)
    pf=read_json(PREP/'preflight.json');ancestor=json.loads(raw(pf['source134_ref']))['files'];assert pf['source134_ref']['sha256']==SOURCE_SHA
    for name,ref in pf['source_selection'].items():assert ref==ancestor[name] and (PREP/'source134'/name).read_bytes()==raw(ref)
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json') and not r['result']['source_ready_for_development'] and not r['result']['candidate_designed']
    assert len(state['trials'])==len(oldstate['trials'])+1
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
    index=read_json(SOURCE/'recovery-index.json');assert len(index['objects'])==24 and index['network_calls']==0;initial={x['sha256'] for x in pf['original_pointers']['objects']};received={x['sha256']:x for x in index['objects']};assert len(initial)==10
    for row in index['objects']:
        body=raw({'sha256':row['sha256'],'byte_size':row['bytes']});assert body==(SOURCE/row['file']).read_bytes()
        if row['recovery_method']=='exact_observed_original_restored_to_NAS':
            assert 'object is not registered' in row['initial_NAS_error']['message'] and any(x.get('matches_expected') and x['sha256']==row['sha256'] and x['path'] in row['observed_paths'] for x in row['local_checks'])
            assert row['restored_object']['sha256']==row['sha256'] and body==raw(row['restored_object'])
            assert row['historical_hash_known']==(row['sha256'] in initial)
        else:assert row['recovery_method']=='new_current_contract_discovery' and not row['historical_hash_known'] and body==raw(row['current_discovery_object'])
    for route in index['routes']:
        if route['phase']=='linked':
            value=json.loads(raw(route['route_ref']));parent=received[value['observed_in_sha256']];chunks=read_json(SOURCE/parent['file']);assert any(x['raw_sha256']==value['sha256'] and x['raw_path']==value['path'] and x['source_rows']==value['expected_rows'] for x in chunks)
        elif route['phase']=='contracts':assert route['versions']==[] and route['migration_source_key']=='backtesting:'+str(Path(route['observed_path']))
    completion=read_json(SOURCE/'linked-completion.json');assert json.loads(raw(completion['plan_ref']))==read_json(SOURCE/'linked-plan.json') and file_hash(SOURCE/'follow_chunks.py')==read_json(SOURCE/'linked-plan.json')['code_sha256']
    earlier=read_json(SOURCE/'linked-initial-metadata.json');a=deepcopy(earlier);b=deepcopy(index)
    for document in [a,b]:
        for row in document['objects']:
            if row['origin']['phase']=='linked':
                for key in ['historical_hash_known','hash_observed_before_recovery','hash_anchor']:row.pop(key,None)
    assert a==b
    dest=OUT/'recheck';names=['check_recovery.py','recovery-index.json','plan.json']+[n for n in source_manifest if n.startswith('objects/') or n.startswith('provenance/source134/')]
    for name in names:
        target=dest/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw(source_manifest[name]))
    proc=subprocess.run([sys.executable,'-B',str(dest/'check_recovery.py')],cwd=ROOT,capture_output=True);(OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    semantic=read_json(SOURCE/'recovery-semantic-review.json');assert semantic==read_json(dest/'recovery-semantic-review.json') and semantic['full_original_rows_compared']==83 and semantic['field_values_compared']==1328 and semantic['combined_actual44_response_presence']==44
    assert [x['cache_miss_count'] for x in semantic['four_log_passes']]==[18,0,0,0]
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'restored_exact_objects':20,'new_current_contracts':4,'initial_NAS_errors_preserved':20,
      'full_rows_compared':83,'field_values_compared':1328,'response_presence_codes':44,'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,
      'budget_delta':delta,'usage':r['usage'],'source_semantics':semantic,'new_accounts':0,'source_ready_for_development':False,'full_candidate_return':None,'code_parent':PARENT,
      'policy':'Fresh NAS original/copy hashes, frozen134pointer lineage, exact current-contract path/hash pairs, explicit metadata correction, and83row/clock/4pass checker rerun on isolated NAS copies. No local-cache authority or immutable-publication inference.'}
    write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':verified,'references':refs});write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);assert l.status()==before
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
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)};write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final;print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'NAS_references_verified':len(refs)},ensure_ascii=False))
if __name__=='__main__':main()
