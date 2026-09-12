"""Source134 NAS inventory, embedded-source and invariant readback."""
from copy import deepcopy
from pathlib import Path
from collections import Counter
import ast,json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_inventory_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT,MARKET_SHA
from aer_fund_div_inventory import analyze
OUT=ROOT/'artifacts/aer-fund-div-inventory-review-v1'
PROJECT=['tools/aer_fund_div_inventory_source.py','tools/aer_fund_div_inventory.py','tools/aer_fund_div_inventory_review.py','docs/adaptive-etf-fund-div-inventory-source.md',
 'reports/aer-fund-div-inventory.json','reports/aer-fund-div-inventory-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-inventory-review.json'
ANALYZED=['all-raw-rows.json','row-checks.json','diagnostic-groups.json','carrier-coverage.json','canonical-event-comparison.json','inventory-summary.json']
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def project(dest,names):
    result={}
    for name in names:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        if name.endswith('.json'):json.loads(text)
        p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);result[name]=file_hash(p)
    return result
def matches(value):
    if isinstance(value,dict):
        if 'ts_code' in value and ('div_cash' in value or 'cash_per_share' in value):yield 'raw' if 'div_cash' in value else 'normalized'
        for v in value.values():
            if isinstance(v,(list,dict)):yield from matches(v)
    elif isinstance(value,list):
        for v in value:
            if isinstance(v,(list,dict)):yield from matches(v)
def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-inventory-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True});bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-inventory.json');oldstate=read_json(PREP/'lane-before.json')['state'];assert before['sha256']==r['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists();OUT.mkdir()
    verified={};refs=[]
    def raw(ref):
        p=s.resolve(ref['sha256'])
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[ref['sha256']]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    source_manifest=json.loads(raw(r['evidence_ref']))['files']
    for name,ref in source_manifest.items():assert (SOURCE/name).read_bytes()==raw(ref)
    prep_manifest=json.loads(raw(r['preparation_ref']))['files']
    for name,ref in prep_manifest.items():assert (PREP/name).read_bytes()==raw(ref)
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json') and not r['result']['candidate_designed'] and not r['result']['source_ready_for_development']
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
    pf=read_json(PREP/'preflight.json');assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==read_json(SOURCE/'plan.json')['source_contract']['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    market=json.loads(raw(pf['source131_ref']))['files'];assert pf['source131_ref']['sha256']==MARKET_SHA
    scan=read_json(SOURCE/'source-scan.json');assert len(scan['objects'])==len(pf['source_selection'])==444;endpoints=Counter();hidden=Counter();unknown=0;bytes_=0
    for item in scan['objects']:
        name=item['name'];ref=pf['source_selection'][name];assert ref==market[name];body=raw(ref);bytes_+=len(body)
        if item['format']=='json':
            d=json.loads(body);endpoint=d.get('endpoint') if isinstance(d,dict) else None;assert endpoint==item.get('endpoint');endpoints[endpoint or '(none)']+=1
            if endpoint is None:hidden.update(matches(d));unknown+=1
        if 'copied_file' in item:assert (SOURCE/item['copied_file']).read_bytes()==body
    assert bytes_==107593938 and endpoints['fund_div']==42 and unknown==125 and dict(hidden)=={'normalized':308,'raw':83}
    for label,relative in [('initial',''),('embedded','embedded-supplement-v2/')]:
        dest=OUT/'recheck'/label;dest.mkdir(parents=True)
        names=[relative+x for x in ['plan.json','source-scan.json','raw-source-index.json']]+[n for n in source_manifest if n.startswith(relative+'inputs/')]
        for name in names:
            target=dest/name[len(relative):];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw(source_manifest[name]))
        result=analyze(dest)
        for name in ANALYZED:assert read_json(dest/name)==json.loads(raw(source_manifest[relative+name]))
    embedded=read_json(SOURCE/'embedded-supplement-v2/embedded-rows.json');assert len(embedded)==83
    gate=read_json(SOURCE/'inputs/market127/snapshot44/proofs/dcd5ee9b69a8bcec_base_actions_gate.json')
    for x in embedded:
        mapping=gate['by_code'][x['code']]['event_source_map'][x['event_id']];assert x['row']==mapping['source_rows'][x['index']] and x['original_pointer']==mapping['source_pointers'][x['index']]
    clocks=Counter('fetched_at' if 'fetched_at' in x['original_pointer'] else 'queried_at' for x in embedded);assert dict(clocks)=={'fetched_at':72,'queried_at':11}
    delta_doc=read_json(SOURCE/'supplement-delta.json');assert json.loads(raw(delta_doc['plan_ref']))==read_json(SOURCE/'embedded-supplement-plan-v2.json')
    for name in ['embedded-supplement-plan.json','embedded-supplement-plan-v2.json']:
        plan=read_json(SOURCE/name);code='supplement_embedded_v2.py' if '-v2.' in name else 'supplement_embedded.py';assert file_hash(SOURCE/code)==plan['code_sha256']
    assert result['canonical_counts']=={'base':{'events':38,'raw_values_unmatched':0},'actions':{'events':59,'raw_values_unmatched':0}} and result['raw_rows_actual44']==276
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'source_objects_verified':444,'source_bytes_verified':bytes_,'recursive_unknown_JSON_checked':125,'embedded_raw_rows':83,'nested_normalized_rows':308,
      'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,'old_exposures_preserved':len(oldstate['exposures']),'exact_added_diagnostic_exposure':exposure,'budget_delta':delta,'usage':r['usage'],
      'both_inventory_projections_replayed':True,'canonical_economic_values_supported':{'base':38,'actions':59},'pointer_clock_roles':dict(clocks),'old_failures_and_partial_phases_preserved':True,
      'source_ready_for_development':False,'new_accounts':0,'full_candidate_return':None,'code_parent':PARENT,'policy':'Fresh NAS whole-object catalog/length/hash readback. Independently traverse125unlabeled JSON objects, bind83rows to exact gate paths, and replay both inventory projections in isolated audit copies; original endpoint gaps and full-history limits remain.'}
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
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)};write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'NAS_references_verified':len(refs)},ensure_ascii=False))
if __name__=='__main__':main()
