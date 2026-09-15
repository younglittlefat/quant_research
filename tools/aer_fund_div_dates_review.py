"""Source136 fresh NAS, primary HTML date, failures, budget and commit readback."""
from copy import deepcopy
from pathlib import Path
import ast,json,re,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_dates_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,MAX_CALLS,PARENT
OUT=ROOT/'artifacts/aer-fund-div-dates-review-v1'
PROJECT=['tools/aer_fund_div_dates_source.py','tools/aer_fund_div_dates_review.py','docs/adaptive-etf-fund-div-dates-source.md',
 'reports/aer-fund-div-dates.json','reports/aer-fund-div-dates-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-dates-review.json'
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
        dest=ROOT/'artifacts/aer-fund-div-dates-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True})
        bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-dates.json');prior=read_json(PREP/'lane-before.json');oldstate=prior['state']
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
    pf=read_json(PREP/'preflight.json');raw(pf['source135_review_ref']);oldsource=json.loads(raw(pf['source135_ref']))['files']
    for name,ref in pf['source135_members'].items():assert ref==oldsource[name] and (PREP/'source135'/name).read_bytes()==raw(ref)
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
    assert r['usage']['data_calls']==9 and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==read_json(SOURCE/'plan.json')['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    capture=read_json(SOURCE/'capture.json');discovery=read_json(SOURCE/'discovery-summary.json')
    assert capture['gets']==6 and discovery['calls']==3
    for search in discovery['searches']:assert file_hash(SOURCE/search['result_file'])==search['sha256']
    transport=[]
    for i,row in enumerate(capture['records']):
        assert row['url'] in (SOURCE/row['observed_in']).read_text(encoding='utf-8')
        route=json.loads(raw(row['route_ref']));assert all(row[k]==v for k,v in route.items())
        body=SOURCE/row['file'];meta=read_json(body.parent/'curl-stdout.json');header=(body.parent/'headers.txt').read_text(encoding='latin-1')
        assert meta['num_redirects']==0 and meta['ssl_verify_result']==0 and file_hash(body)==row['sha256'] and body.stat().st_size==row['bytes']==meta['size_download']
        assert row['returncode']==0 and meta['http_code']==(403 if i==1 else 200)
        if i in [2,3]:assert row['status']=='unavailable' and row['error_type']=='UnicodeDecodeError'
        elif i==1:assert row['status']=='unavailable' and row['error_type']=='AssertionError'
        else:assert row['status']=='received'
        size=re.findall(r'^Content-Length:\s*(\d+)',header,re.M|re.I)
        if size:assert int(size[-1])==row['bytes']
        else:assert re.search(r'^Transfer-Encoding:\s*chunked',header,re.M|re.I)
        transport.append({'source':i,'bytes':row['bytes'],'sha256':row['sha256'],'http_status':meta['http_code'],'normal_TLS':True,'initial_status':row['status'],'Last_Modified':re.findall(r'^Last-Modified:\s*(.+)',header,re.M|re.I)})
    assert sum(x['bytes'] for x in transport)==523578
    routed=read_json(SOURCE/'observed-routes.json')['routes'][0]
    from urllib.parse import urljoin
    assert routed['url']==urljoin(routed['base'],routed['raw_href'])==capture['records'][5]['url']
    assert routed['raw_href'] in (SOURCE/routed['source_file']).read_text(encoding='utf-8') and file_hash(SOURCE/routed['source_file'])==routed['source_sha256']
    recheck=OUT/'recheck'
    names=['check_dates.py','capture.json','provenance/source135/next-source-boundaries.json','raw/000/inspection.json','raw/000/headers.txt','raw/002/inspection-gbk.json','raw/003/inspection-gbk.json']+[x['file'] for x in capture['records']]
    for name in names:
        dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(source_manifest[name]))
    proc=subprocess.run([sys.executable,'-B',str(recheck/'check_dates.py')],cwd=ROOT,capture_output=True)
    (OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    semantics=read_json(SOURCE/'date-semantic-review.json');assert semantics==read_json(recheck/'date-semantic-review.json')
    assert semantics['primary_labeled_checks']==8 and semantics['raw_date_checks']==6 and semantics['raw_date_agreements']==5 and semantics['raw_ex_contradictions']==1
    assert not semantics['raw_rows_changed'] and not semantics['full_fund_announcement_obtained'] and not semantics['strict_native_chronology_adjudicated']
    assert semantics['route_policy_deviation']['source']=='005' and read_json(SOURCE/'operational-notes.json')['route_policy_deviation']==semantics['route_policy_deviation']
    history=[]
    for i,q in enumerate(['159919','512700']):
        process=read_json(PREP/f'history-{i}-process.json');result=read_json(PREP/f'history-{i}-stdout.json');assert process['returncode']==0 and process['query']==q and result['legacy']['results_truncated'] is False
        history.append({'query':q,'legacy_matches':len(result['legacy']['matches']),'truncated':False})
    assert [x['legacy_matches'] for x in history]==[27,3]
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,
     'budget_delta':delta,'usage':r['usage'],'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,
     'code_parent':PARENT,'transport':transport,'field_semantics':semantics,'visual_pages':0,'new_accounts':0,'source_ready_for_development':False,'full_candidate_return':None,
     'history':history,'initial_failures_preserved':True,'strict_route_policy_conformance':False,
     'policy':'Fresh NAS bytes/SHA for all source and preparation members plus135 context; portable checker replay on fresh NAS copies. Explicitly retain403, twoUTF8 failures and secondary-anchor route-policy deviation. No primary-source or economic qualification based on secondary005.'}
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
