"""Source132 NAS and field readback, with source-only budget and lineage checks."""
from copy import deepcopy
from pathlib import Path
import ast,json,re,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_field_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS

OUT=ROOT/'artifacts/aer-fund-div-fields-review-v1'
PROJECT=['tools/aer_fund_div_field_source.py','tools/aer_fund_div_field_review.py','docs/adaptive-etf-fund-div-field-source.md',
         'reports/aer-fund-div-fields.json','reports/aer-fund-div-fields-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-fields-review.json';PARENT='daaeb5527e873655be91b2e892d14a5242a32715'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def project(destination,names):
    result={}
    for name in names:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        if name.endswith('.json'):json.loads(text)
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);result[name]=file_hash(target)
    return result

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        report=read_json(ROOT/REPORT);assert l.status()['sha256']==report['ledger_sha256']
        manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-fields-post-v1';assert not dest.exists();dest.mkdir()
        checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':report['ledger_sha256'],'project_checks':checks,'git_clean':True})
        ref=s.freeze_tree(dest)
        for name,obj in read_json(s.resolve(ref['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        print(json.dumps({'post_ref':ref,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];report=read_json(ROOT/'reports/aer-fund-div-fields.json');prior=read_json(PREP/'lane-before.json');oldstate=prior['state']
    assert before['sha256']==report['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    if OUT.exists():
        assert (OUT/'initial-auditor.py').is_file() and (OUT/'initial-audit-error.json').is_file()
        assert not (OUT/'readback.json').exists() and not (OUT/'artifact_bundle.json').exists()
    else:OUT.mkdir()
    verified={};refs=[]
    def raw(ref):
        sha=ref['sha256'];p=s.resolve(sha)
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[sha]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    source_manifest=json.loads(raw(report['evidence_ref']))['files']
    for name,ref in source_manifest.items():assert (SOURCE/name).read_bytes()==raw(ref)
    prep_manifest=json.loads(raw(report['preparation_ref']))['files']
    for name,ref in prep_manifest.items():assert (PREP/name).read_bytes()==raw(ref)
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==report['result']==read_json(SOURCE/'review.json')
    assert not report['result']['source_ready_for_development'] and not report['result']['candidate_designed']
    assert len(state['trials'])==len(oldstate['trials'])+1
    for key,value in oldstate['trials'].items():assert state['trials'][key]==value
    for key,value in oldstate['directions'].items():assert state['directions'][key]==value
    exposure={**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}
    assert state['exposures']==oldstate['exposures']+[exposure]
    for key in ['rounds','confirmations']:assert state[key]==oldstate[key]
    assert state['versions'][:-1]==oldstate['versions']
    old=deepcopy(l.mandate(oldstate));expected=deepcopy(old);expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['budget']['data_calls']+=4;expected['plan_allocation']['engineering']+=1
    expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref'];assert l.mandate(state)==expected
    delta={k:state['used'][k]-oldstate['used'][k] for k in oldstate['used']}
    for k,v in {'trials':1,'attempts':1,**report['usage']}.items():assert abs(delta[k]-v)<1e-6
    assert report['usage']['data_calls']==4 and report['usage']['seconds']<=SECONDS and report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    pf=read_json(PREP/'preflight.json');assert git('rev-parse','HEAD')==pf['git_parent']==PARENT
    for p in CODE:assert file_hash(p)==read_json(SOURCE/'plan.json')['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    capture=read_json(SOURCE/'capture.json');assert capture['calls']==4 and capture['discovery_calls']==1 and len(capture['records'])==3
    discovery=json.dumps(read_json(SOURCE/'discovery-result.json'),ensure_ascii=False)
    first=read_json(SOURCE/'capture-first-batch.json');assert first['calls']==3 and len(first['records'])==2
    for row in first['records']:assert row['url'] in discovery
    linked=read_json(SOURCE/'linked-document-plan.json');assert linked['expected_total_calls']==4 and linked['code_sha256']==file_hash(SOURCE/'capture_link.py') and linked['existing_capture_sha256']==file_hash(SOURCE/'capture-first-batch.json')
    assert json.loads(raw(capture['linked_plan_ref']))==linked
    for ref in linked['observed_in']:assert file_hash(SOURCE/ref['file'])==ref['sha256'] and linked['url'] in (SOURCE/ref['file']).read_text(encoding='utf-8')
    transport=[]
    for row in capture['records']:
        body=SOURCE/row['file'];meta=read_json(body.parent/'curl-stdout.json');header=(body.parent/'headers.txt').read_text(encoding='latin-1')
        assert row['status']=='received' and row['returncode']==0 and meta['http_code']==200 and meta['num_redirects']==0 and meta['ssl_verify_result']==0
        assert file_hash(body)==row['sha256'] and body.stat().st_size==row['bytes']==int(re.findall(r'^Content-Length:\s*(\d+)',header,re.M|re.I)[-1])
        assert not re.search(r'^Last-Modified:',header,re.M|re.I)
        transport.append({'url':row['url'],'bytes':row['bytes'],'body_sha256':row['sha256'],'HTTP_Date':re.findall(r'^Date:\s*(.+)',header,re.M|re.I),'Etag':re.findall(r'^Etag:\s*(.+)',header,re.M|re.I),'Last_Modified_present':False})
    recheck=OUT/'recheck'
    names=['check_fields.py','linked-document/raw/000/response.body','raw/001/response.body','provenance/history/observed-512400-fund-div.json','capture.json']
    for name in names:
        dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(source_manifest[name]))
    proc=subprocess.run([sys.executable,'-B',str(recheck/'check_fields.py')],cwd=ROOT,capture_output=True)
    (OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    semantics=read_json(SOURCE/'field-semantic-review.json');assert semantics==read_json(recheck/'field-semantic-review.json')
    assert semantics['output_field_count']==16 and semantics['html_parser_and_regex_rows_equal'] and semantics['sample_differing_fields']=={'net_ex_date':[None,'20240918'],'base_unit':[420153.9,416703.9]}
    assert semantics['permission_document_conflict']['field_page_points']==400 and semantics['permission_document_conflict']['catalogue_points']==2000 and not semantics['same_event_rows_resolved']
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':131,'old_directions_preserved':True,
      'budget_delta':delta,'usage':report['usage'],'code_parent':PARENT,'transport':transport,'field_semantics':semantics,
      'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,'initial_audit_error_preserved':'initial-audit-error.json',
      'source_ready_for_development':False,'new_accounts':0,'full_candidate_return':None,'new_economic_formula':False,
      'readback_policy':'Fresh NAS catalog, length and SHA for source/preparation; linked URL traced to both actual source pages; the staged link plan preserves the first batch; exact field check rerun on NAS-copied inputs in a separate audit directory. No frozen source file changed.'}
    write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':verified,'references':refs})
    write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);assert l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback={'path':str(OUT/'readback.json'),'sha256':file_hash(OUT/'readback.json')})
    l.reflect(reflection);after=l.status()
    for key in state:
        if key!='trials':assert state[key]==after['state'][key]
    for key,value in state['trials'].items():
        if key!=TRIAL:assert value==after['state']['trials'][key]
        else:
            a=deepcopy(value);b=deepcopy(after['state']['trials'][key])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    final={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'NAS_references_verified':len(refs)},ensure_ascii=False))

if __name__=='__main__':main()
