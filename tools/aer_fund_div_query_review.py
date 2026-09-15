"""Fresh NAS readback of source139; no execution of any restored legacy module."""
from copy import deepcopy
from pathlib import Path
import ast,json,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_query_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT

OUT=ROOT/'artifacts/aer-fund-div-query-review-v1'
PROJECT=['tools/aer_fund_div_query_source.py','tools/aer_fund_div_query_review.py','docs/adaptive-etf-fund-div-query-source.md',
 'reports/aer-fund-div-query.json','reports/aer-fund-div-query-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-query-review.json'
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
        dest=ROOT/'artifacts/aer-fund-div-query-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True})
        bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-query.json');oldstate=read_json(PREP/'lane-before.json')['state']
    assert before['sha256']==r['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists();OUT.mkdir();verified={};refs=[]
    def raw(ref):
        p=s.resolve(ref['sha256'])
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[ref['sha256']]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    sm=json.loads(raw(r['evidence_ref']))['files']
    for name,ref in sm.items():assert (SOURCE/name).read_bytes()==raw(ref)
    pm=json.loads(raw(r['preparation_ref']))['files']
    for name,ref in pm.items():assert (PREP/name).read_bytes()==raw(ref)
    pf=read_json(PREP/'preflight.json');old_manifests={}
    for number,item in pf['sources'].items():old_manifests[number]=json.loads(raw(item['source_ref']))['files'];raw(item['review_ref'])
    for name,item in pf['selection'].items():assert item['ref']==old_manifests[item['source']][item['member']] and (SOURCE/'inputs'/name).read_bytes()==raw(item['ref'])
    current=read_json(SOURCE/'current-discovery.json');linked=read_json(SOURCE/'linked-discovery.json');assert len(current['records'])==8 and len(linked['records'])==3
    assert not current['legacy_executed'] and current['network_calls']==linked['network_calls']==0
    for rec in current['records']+linked['records']:assert (SOURCE/rec['file']).read_bytes()==raw(rec['ref'])
    assert current['records'][0]['ref']['sha256']==pf['historical_ten_base_script_sha256'] and current['records'][0]['historical_hash_matched']
    for rec in linked['records']:assert rec['literal_import'] in (SOURCE/rec['observed_in']).read_text(encoding='utf-8-sig') and not rec['historical_hash_matched'] and not rec['legacy_executed']
    assert sum((SOURCE/rec['file']).stat().st_size for rec in current['records']+linked['records'])<=8*1024**2
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json') and not r['result']['source_ready_for_development'] and not r['result']['candidate_designed']
    assert len(state['trials'])==len(oldstate['trials'])+1
    for k,v in oldstate['trials'].items():assert state['trials'][k]==v
    for k,v in oldstate['directions'].items():assert state['directions'][k]==v
    exposure={**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL};assert state['exposures']==oldstate['exposures']+[exposure]
    for k in ['rounds','confirmations']:assert state[k]==oldstate[k]
    assert state['versions'][:-1]==oldstate['versions']
    expected=deepcopy(l.mandate(oldstate));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref'];assert l.mandate(state)==expected
    delta={k:state['used'][k]-oldstate['used'][k] for k in oldstate['used']}
    for k,v in {'trials':1,'attempts':1,**r['usage']}.items():assert abs(delta[k]-v)<1e-6
    assert r['usage']['data_calls']==0 and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    recheck=OUT/'recheck';recheck.mkdir()
    for name,ref in sm.items():
        if name.startswith(('inputs/','current/')) or name in ['plan.json','check_queries.py']:
            dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(ref))
    proc=subprocess.run([sys.executable,'-B',str(recheck/'check_queries.py'),str(recheck)],cwd=ROOT,capture_output=True);(OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    for name in ['source-function-evidence.json','query-envelope-review.json','persistence-collision-review.json']:assert read_json(SOURCE/name)==read_json(recheck/name)
    metrics=read_json(recheck/'query-envelope-review.json')['summary'];assert metrics==r['result']['metrics'] and metrics['provider_JSON_responses']==61 and metrics['provider_JSON_raw_rows']==327
    assert metrics['coverage_status_counts']=={'structured_empty_dataframe_envelope':21,'nonempty_provider_rows':18,'parquet_receipt_requires_separate_original_clock_and_producer_check':1,'ambiguous_None_or_empty_dataframe':4}
    history=read_json(PREP/'history-stdout.json');assert read_json(PREP/'history-process.json')['returncode']==0
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,'old_exposures_preserved':len(oldstate['exposures']),
     'exact_added_diagnostic_exposure':exposure,'budget_delta':delta,'usage':r['usage'],'metrics':metrics,'current_objects':8,'linked_objects':3,'legacy_modules_executed':False,
     'current_source_not_historical_execution':True,'history':{'matches':len(history['legacy']['matches']),'truncated':history['legacy']['results_truncated']},'source_ready_for_development':False,'full_candidate_return':None,
     'policy':'Fresh NAS bytes and selected source manifests plus current discovery records; replay only new read-only AST/envelope inspector.61actualJSONresponses and61matchingreceipt/chunk records; currentunique-key collision evidence is not a historical database write test.'}
    write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':verified,'references':refs});write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);assert l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback={'path':str(OUT/'readback.json'),'sha256':file_hash(OUT/'readback.json')});l.reflect(reflection);after=l.status()
    for k in state:
        if k!='trials':assert state[k]==after['state'][k]
    for k,v in state['trials'].items():
        if k!=TRIAL:assert v==after['state']['trials'][k]
        else:
            a=deepcopy(v);b=deepcopy(after['state']['trials'][k])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)};write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'NAS_references_verified':len(refs)},ensure_ascii=False))
if __name__=='__main__':main()
