"""Source133 fresh NAS, actual-PDF field, budget and commit readback."""
from copy import deepcopy
from pathlib import Path
import ast,json,re,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_original_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,MAX_CALLS,PARENT
OUT=ROOT/'artifacts/aer-fund-div-original-review-v1'
PROJECT=['tools/aer_fund_div_original_source.py','tools/aer_fund_div_original_review.py','docs/adaptive-etf-fund-div-original-source.md',
 'reports/aer-fund-div-original.json','reports/aer-fund-div-original-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-original-review.json'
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
        dest=ROOT/'artifacts/aer-fund-div-original-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True})
        bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-original.json');prior=read_json(PREP/'lane-before.json');oldstate=prior['state']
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
    pf=read_json(PREP/'preflight.json');raw(pf['source132_review_ref']);oldsource=json.loads(raw(pf['source132_ref']))['files']
    for name,ref in pf['source132_members'].items():assert ref==oldsource[name] and (PREP/'source132'/name).read_bytes()==raw(ref)
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json')
    assert not r['result']['source_ready_for_development'] and not r['result']['candidate_designed'] and len(state['trials'])==len(oldstate['trials'])+1
    for key,value in oldstate['trials'].items():assert state['trials'][key]==value
    for key,value in oldstate['directions'].items():assert state['directions'][key]==value
    exposure={**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL};assert state['exposures']==oldstate['exposures']+[exposure]
    for key in ['rounds','confirmations']:assert state[key]==oldstate[key]
    assert state['versions'][:-1]==oldstate['versions']
    expected=deepcopy(l.mandate(oldstate));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['budget']['data_calls']+=MAX_CALLS;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref'];assert l.mandate(state)==expected
    delta={k:state['used'][k]-oldstate['used'][k] for k in oldstate['used']}
    for key,value in {'trials':1,'attempts':1,**r['usage']}.items():assert abs(delta[key]-value)<1e-6
    assert r['usage']['data_calls']==3 and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==read_json(SOURCE/'plan.json')['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    capture=read_json(SOURCE/'capture.json');discovery=read_json(SOURCE/'discovery-summary.json');pdf=read_json(SOURCE/'pdf-readback.json');visual=read_json(SOURCE/'visual-review.json')
    assert capture['gets']==2 and discovery['calls']==1 and pdf['total_rendered_pages']==len(visual['pages'])==6 and visual['all_six_full_pages_viewed']
    assert file_hash(SOURCE/discovery['searches'][0]['result_file'])==discovery['searches'][0]['sha256']
    transport=[]
    for i,row in enumerate(capture['records']):
        assert row['url'] in (SOURCE/row['observed_in']).read_text(encoding='utf-8');route=json.loads(raw(row['route_ref']));assert all(row[k]==v for k,v in route.items())
        body=SOURCE/row['file'];meta=read_json(body.parent/'curl-stdout.json');header=(body.parent/'headers.txt').read_text(encoding='latin-1')
        assert row['status']=='received' and row['returncode']==0 and meta['http_code']==200 and meta['num_redirects']==0 and meta['ssl_verify_result']==0 and file_hash(body)==row['sha256'] and body.stat().st_size==row['bytes']==meta['size_download']
        size=re.findall(r'^Content-Length:\s*(\d+)',header,re.M|re.I)
        if size:assert int(size[-1])==row['bytes']
        else:assert re.search(r'^Transfer-Encoding:\s*chunked',header,re.M|re.I)
        doc=pdf['originals'][i];assert doc['reader_result']['pages']==doc['reader_result']['pdfplumber_pages']==len(doc['images'])==3 and not doc['reader_result']['page_errors'] and doc['source_ref']['sha256']==row['sha256']
        for img in doc['images']:assert file_hash(Path(img['path']))==img['sha256']
        transport.append({'source':i,'bytes':row['bytes'],'sha256':row['sha256'],'normal_TLS':True,'Last_Modified':re.findall(r'^Last-Modified:\s*(.+)',header,re.M|re.I)})
    assert sum(x['bytes'] for x in transport)==335418 and transport[0]['sha256']!=transport[1]['sha256']
    helper=raw(pdf['helper_ref']);assert helper==(SOURCE/'read_originals.py').read_bytes();ast.parse(helper.decode('utf-8'))
    recheck=OUT/'recheck'
    names=['check_originals_v2.py','provenance/source132/provenance/history/observed-512400-fund-div.json']+[f'raw/{i}/read/{engine}.txt' for i in ['000','001'] for engine in ['pypdf','pdfminer']]
    for name in names:
        dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(source_manifest[name]))
    proc=subprocess.run([sys.executable,'-B',str(recheck/'check_originals_v2.py')],cwd=ROOT,capture_output=True)
    (OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    semantics=read_json(SOURCE/'original-semantic-review.json');assert semantics==read_json(recheck/'original-semantic-review.json')
    assert semantics['labeled_field_comparisons']==36 and semantics['raw_field_comparisons']==16 and semantics['negative_profit_primary_confirmed'] and not semantics['same_event_rows_resolved'] and not semantics['raw_rows_changed']
    history=read_json(PREP/'history-summary.json');assert [x['legacy_matches'] for x in history]==[6,31] and all(x['truncated'] is False for x in history)
    for i in range(2):
        process=read_json(PREP/f'history-{i}-process.json');result=read_json(PREP/f'history-{i}-stdout.json');assert process['returncode']==0 and len(result['legacy']['matches'])==history[i]['legacy_matches'] and result['legacy']['results_truncated'] is False
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,
     'budget_delta':delta,'usage':r['usage'],'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,
     'code_parent':PARENT,'transport':transport,'field_semantics':semantics,'visual_pages':6,'new_accounts':0,'source_ready_for_development':False,'full_candidate_return':None,
     'history':history,'initial_checker_failure_preserved':True,'policy':'Fresh NAS byte/SHA checks for all source/preparation members and prior132 context. Replay the portable semantic checker only on NAS-copied inputs in this audit directory; preserve all frozen originals and first checker failure.'}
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
