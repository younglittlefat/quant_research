"""NAS and state acceptance for the explicitly conditional source142 contract."""
from copy import deepcopy
import json,subprocess,sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_schedule_source import ROOT,OUT as SOURCE,PREP,TRIAL,CODE,CAP,SECONDS,PARENT
from aer_fund_div_query_review import project,git

OUT=ROOT/'artifacts/aer-fund-div-schedule-review-v1'
PROJECT=['tools/aer_fund_div_schedule_source.py','tools/aer_fund_div_schedule.py','tools/aer_fund_div_schedule_review.py','docs/adaptive-etf-fund-div-schedule-source.md','reports/aer-fund-div-schedule.json','reports/aer-fund-div-schedule-review.md','docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-fund-div-schedule-review.json'

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        dest=ROOT/'artifacts/aer-fund-div-schedule-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True});bundle=s.freeze_tree(dest)
        for name,ref in read_json(s.resolve(bundle['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(ref['sha256']).read_bytes()
        print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')},ensure_ascii=False));return
    before=l.status();state=before['state'];r=read_json(ROOT/'reports/aer-fund-div-schedule.json');oldstate=read_json(PREP/'lane-before.json')['state']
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
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and trial['outcome']['finding']==r['result']==read_json(SOURCE/'review.json') and r['result']['source_ready_for_development']
    assert len(state['trials'])==len(oldstate['trials'])+1
    for k,v in oldstate['trials'].items():assert state['trials'][k]==v
    for k,v in oldstate['directions'].items():assert state['directions'][k]==v
    exposure={**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL};assert state['exposures']==oldstate['exposures']+[exposure]
    for k in ['rounds','confirmations']:assert state[k]==oldstate[k]
    assert state['versions'][:-1]==oldstate['versions'];expected=deepcopy(l.mandate(oldstate));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref'];assert l.mandate(state)==expected
    delta={k:state['used'][k]-oldstate['used'][k] for k in oldstate['used']}
    for k,v in {'trials':1,'attempts':1,**r['usage']}.items():assert abs(delta[k]-v)<1e-6
    assert r['usage']['data_calls']==0 and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert git('rev-parse','HEAD')==PARENT==pf['git_parent']
    for p in CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n)==sha for n,sha in pf['tracked_source_hashes'].items()) and not git('diff','--','src','tools/aer_development_evaluation.py')
    recheck=OUT/'recheck';recheck.mkdir()
    for name,ref in sm.items():
        if name.startswith(('inputs/','provenance/')) or name=='plan.json':
            dest=recheck/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw(ref))
    proc=subprocess.run([sys.executable,'-B',str(recheck/'provenance/aer_fund_div_schedule.py'),str(recheck)],cwd=ROOT,capture_output=True);(OUT/'recheck-stdout.txt').write_bytes(proc.stdout);(OUT/'recheck-stderr.txt').write_bytes(proc.stderr);assert proc.returncode==0
    for name in ['input-qualification.json','retained-schedules.json','raw-row-readback.json','date-adjudication.json','outside-scope-records.json','daily-source-differences.json','daily-verification.json']:assert read_json(recheck/name)==read_json(SOURCE/name)
    for name in ['daily-schedule-input.parquet','active-schedule-fields.parquet']:pd.testing.assert_frame_equal(pd.read_parquet(recheck/name),pd.read_parquet(SOURCE/name),check_exact=True)
    qualification=read_json(recheck/'input-qualification.json');assert qualification==r['result']['qualification'] and qualification['conditional_retained_implementation_schedule_ready']
    for k in ['event_history_complete','immutable_first_vintage_certified','historical_actual_visibility_certified','deployment_allowed','candidate_designed']:assert qualification[k] is False
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified),'old_trials_preserved':len(oldstate['trials']),'old_directions_preserved':True,'old_exposures_preserved':len(oldstate['exposures']),
     'exact_added_diagnostic_exposure':exposure,'budget_delta':delta,'usage':r['usage'],'qualification':qualification,'history':pf['history'],'source_members_selected':len(pf['selection']),'no_network_calls_during_audit':True,'full_candidate_return':None,'project_helper_sha256':file_hash(ROOT/'tools/aer_fund_div_query_review.py'),
     'policy':'Fresh NAS raw responses and immutable prior source reports; replay explicit conditional schedule reader and compare all outputs. Do not infer unobserved events or equate returned-row completeness with full event/vintage history. Preserve all old data and science.'}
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
