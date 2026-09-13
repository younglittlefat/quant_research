"""Fresh NAS source141 verification and offline replay, then commit acceptance."""
from copy import deepcopy
import json,subprocess,sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_price_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT
from aer_fund_div_query_review import project,git

OUT=ROOT/'artifacts/aer-fund-div-price-review-v1'
PROJECT=['tools/aer_fund_div_price_source.py','tools/aer_fund_div_price_check.py','tools/aer_fund_div_price_review.py','docs/adaptive-etf-fund-div-price-source.md','reports/aer-fund-div-price.json','reports/aer-fund-div-price-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-price-review.json'

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-price-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True});bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-price.json');oldstate=read_json(PREP/'lane-before.json')['state']
    assert before['sha256']==r['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists();OUT.mkdir();verified={};refs=[]
    def raw(ref):
        p=s.resolve(ref['sha256'])
        if 'byte_size' in ref:assert p.stat().st_size==ref['byte_size']
        verified[ref['sha256']]=p.stat().st_size;refs.append(ref);return p.read_bytes()
    sm=json.loads(raw(r['evidence_ref']))['files'];pm=json.loads(raw(r['preparation_ref']))['files']
    for name,ref in sm.items():assert (SOURCE/name).read_bytes()==raw(ref)
    for name,ref in pm.items():assert (PREP/name).read_bytes()==raw(ref)
    pf=read_json(PREP/'preflight.json');old_manifests={}
    for number,item in pf['sources'].items():old_manifests[number]=json.loads(raw(item['source_ref']))['files'];raw(item['review_ref'])
    for name,item in pf['selection'].items():assert item['ref']==old_manifests[item['source']][item['member']] and (SOURCE/'inputs'/name).read_bytes()==raw(item['ref'])
    followup=json.loads(raw(read_json(SOURCE/'valuation-followup-ref.json')))['files']
    for name,ref in followup.items():assert (SOURCE/'valuation-followup-code'/name).read_bytes()==raw(ref)
    vp=read_json(SOURCE/'valuation-followup-code/plan.json')
    for name,ref in vp['selection'].items():assert ref==old_manifests['131'][name] and (SOURCE/'valuation-evidence'/name.split('/')[-1]).read_bytes()==raw(ref)
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json') and not r['result']['source_ready_for_development']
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
        if name.startswith(('inputs/','provenance/','valuation-evidence/')) or name=='check_valuation_boundaries.py':
            dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(ref))
    for name,cmd in [('prices',[sys.executable,'-B',str(recheck/'provenance/aer_fund_div_price_check.py'),str(recheck)]),('valuation',[sys.executable,'-B',str(recheck/'check_valuation_boundaries.py'),str(recheck)])]:
        proc=subprocess.run(cmd,cwd=ROOT,capture_output=True);(OUT/f'{name}-stdout.txt').write_bytes(proc.stdout);(OUT/f'{name}-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    for name in ['source-coherence.json','old-new-source-differences.json','valuation-boundary-review.json']:assert read_json(recheck/name)==read_json(SOURCE/name)
    pd.testing.assert_frame_equal(pd.read_parquet(recheck/'daily-price-comparisons.parquet'),pd.read_parquet(SOURCE/'daily-price-comparisons.parquet'),check_exact=True)
    result=read_json(recheck/'source-coherence.json');valuation=read_json(recheck/'valuation-boundary-review.json');assert result['summary']==r['result']['metrics'] and valuation['summary']==r['result']['valuation_metrics']
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,'old_exposures_preserved':len(oldstate['exposures']),
     'exact_added_diagnostic_exposure':exposure,'budget_delta':delta,'usage':r['usage'],'metrics':result['summary'],'valuation_metrics':valuation['summary'],'history':pf['history'],'source_members_selected':len(pf['selection']),'supplemental_valuation_members':len(vp['selection']),
     'no_network_calls_during_audit':True,'source_ready_for_development':False,'full_candidate_return':None,'project_helper_sha256':file_hash(ROOT/'tools/aer_fund_div_query_review.py'),
     'policy':'Fresh NAS copies of selected actual price/event/calendar/target bytes, original code and planned valuation followup. Recompute source comparisons without legacy modules, provider or accounts. Original residuals and nontradeable valuations retained; no exhaustive event/vintage qualification.'}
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
