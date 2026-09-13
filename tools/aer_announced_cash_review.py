"""Independent NAS input/target readback for A211's original target-gate stop."""
from copy import deepcopy
from pathlib import Path
import argparse, json, subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_announced_cash_development import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CODE, CAP, git
from aer_development_evaluation import ref
from aer_fund_div_query_review import project

OUT = ROOT/'artifacts/aer-announced-cash-review-v1'
REPORT = 'reports/aer-announced-cash-review.json'
PROJECT = ['tools/aer_cash_demand_history.py','tools/aer_announced_cash_provider.py','tools/aer_announced_cash_development.py',
    'tools/aer_announced_cash_resume.py','tools/aer_announced_cash_review.py','tests/test_aer_announced_cash.py',
    'docs/adaptive-etf-announced-cash-development.md','reports/aer-announced-cash-development.json',
    'reports/aer-announced-cash-review.md','docs/agent-handoff.md','docs/development-plan.md']


def audit():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); before=l.status()
    report=read_json(ROOT/'reports/aer-announced-cash-development.json'); state=before['state']
    assert before['sha256']==report['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse','HEAD')==PARENT
    if OUT.exists():
        assert {p.name for p in OUT.iterdir()}=={'review-before-path-fix.py','path-key-failure.json'}
        assert read_json(OUT/'path-key-failure.json')['before_code_sha256']==file_hash(OUT/'review-before-path-fix.py')
    else: OUT.mkdir()
    refs=[]; objects={}; manifests={}
    def raw(item):
        p=s.resolve(item['sha256'])
        if 'byte_size' in item: assert p.stat().st_size==item['byte_size']
        refs.append(item); objects[item['sha256']]=p.stat().st_size; return p.read_bytes()
    bundles=[(SOURCE,report['evidence_ref']),(PREP,report['preparation_ref']),(HISTORY,report['history_ref']),
        (ROOT/'artifacts/aer-announced-cash-startup-failure-v1',report['startup_failure_ref']),
        (ROOT/'artifacts/aer-announced-cash-recovery-v1',report['recovery_ref'])]
    for folder,bundle in bundles:
        m=json.loads(raw(bundle))['files']; manifests[folder.name]=m
        for name,item in m.items(): assert (folder/name).read_bytes()==raw(item)
    sm=manifests[SOURCE.name]; pf=read_json(PREP/'preflight.json'); inputs=read_json(PREP/'input-proofs.json')
    parent_m={k:json.loads(raw(v))['files'] for k,v in inputs['sources'].items()}
    assert len(inputs['selections']['market131'])==565
    for row in inputs['references']:
        assert parent_m[row['source']][row['member']]==row['ref']
        assert sm[Path(row['destination']).as_posix()]['sha256']==row['ref']['sha256']
    for name,item in pf['code_refs'].items(): assert file_hash(ROOT/name)==item['sha256']
    for name,sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name)==sha
    original_code=(ROOT/'tools/aer_announced_cash_development.py').read_text(encoding='utf-8')
    resume_code=(ROOT/'tools/aer_announced_cash_resume.py').read_text(encoding='utf-8')
    expr=lambda text:text[text.index('    e = Experiment('):text.index('    selection = {')]
    assert expr(original_code)==expr(resume_code)
    assert file_hash(ROOT/'tools/aer_announced_cash_resume.py')==manifests['aer-announced-cash-recovery-v1']['aer_announced_cash_resume.py']['sha256']
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    base=frame('targets-deployed.parquet').set_index('trade_date')
    targets={r:frame('targets-'+r+'.parquet').set_index('trade_date') for r in ['information','equal_announced']}
    receipts={r:frame('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    assert base.shape==(609,44)
    old_target=[r for n,r in parent_m['market131'].items() if n.startswith('market127/') and r['sha256']=='ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225']
    assert len(old_target)==1
    original=pd.read_parquet(s.resolve(old_target[0]['sha256'])).set_index('formation_date'); original.index=pd.to_datetime(original.index)
    pd.testing.assert_frame_equal(base,original.reindex(index=base.index,columns=base.columns),check_names=False,check_exact=True)
    risk=frame('inputs/market131/market127/return-library44.parquet').set_index('trade_date')[base.columns]
    seen=frame('inputs/market131/market127/observed-components44.parquet').set_index('trade_date')[base.columns]
    active=frame('inputs/source144/active-share-unit-input.parquet'); active.formation_date=pd.to_datetime(active.formation_date)
    schedules=read_json(SOURCE/'inputs/source144/source143/inputs/source142/retained-schedules.json')['schedules']
    by_id={x['schedule_id']:x for x in schedules}; assert len(by_id)==62 and len(active)==437
    calendar_ref=pf['providers']['deployed']['config']['calendar_ref']
    rows=read_json(s.resolve(calendar_ref['sha256']))['rows']
    calendar=pd.DatetimeIndex(sorted({pd.Timestamp(x['cal_date']) for x in rows if x['is_open']}))
    next_date=dict(zip(calendar[:-1],calendar[1:]))
    daily=[]; max_error=0.; required=set()
    for date in base.index:
        cutoff=(date+pd.Timedelta(hours=23,minutes=59)).tz_localize('Asia/Shanghai'); entry=next_date.get(date)
        chosen=[]
        for row in active.loc[active.formation_date.eq(date)].itertuples():
            schedule=by_id[row.schedule_id]
            if pd.Timestamp(schedule['conditional_available_at'])>cutoff: continue
            assert row.share_unit_and_clock_ready and row.observed_quote and row.cash_to_raw_close>0
            assert all(pd.Timestamp(c['conditional_available_at'])<=cutoff for c in json.loads(row.basis_clocks))
            if entry is not None and entry<=pd.Timestamp(schedule['record_date']) and entry<pd.Timestamp(schedule['ex_date']): chosen.append(row)
        codes=sorted({r.code for r in chosen}); required.update(codes)
        history=risk.loc[:date].iloc[-63:]; observed=seen.loc[:date].iloc[-63:]
        ready=bool(len(history)==63 and np.isfinite(history.to_numpy()).all() and observed.index.equals(history.index) and codes
            and not observed[codes].isna().any().any() and observed[codes].all().all())
        b=base.loc[date].to_numpy(float)
        if ready:
            amounts={c:sum(r.cash_to_raw_close for r in chosen if r.code==c) for c in codes}
            cov=np.cov(history.to_numpy(),rowvar=False,ddof=1); base_var=float(b@cov@b)
        for role in targets:
            receipt=receipts[role].loc[date]
            assert json.loads(receipt.eligible_codes)==codes and json.loads(receipt.eligible_schedule_ids)==sorted(r.schedule_id for r in chosen)
            assert receipt.eligible_count==len(codes) and bool(receipt.risk_ready)==ready and bool(receipt.base_fallback)==(not ready)
            if not ready: expected=b
            else:
                assert json.loads(receipt.declared_cash_ratios)==amounts
                p=np.zeros(len(b))
                for code in codes: p[base.columns.get_loc(code)]=amounts[code]/sum(amounts.values()) if role=='information' else 1./len(codes)
                expected=.8*b+.2*b.sum()*p; variance=float(expected@cov@expected)
                expected*=min(1.,np.sqrt(max(0.,base_var)/variance)) if variance>1e-28 else 0.
                assert expected.min()>=-1e-12 and expected.sum()<=b.sum()+1e-10 and expected@cov@expected<=base_var+1e-12
            error=float(np.max(np.abs(expected-targets[role].loc[date].to_numpy(float)))); max_error=max(max_error,error); assert error<1e-12
        daily.append({'date':str(date.date()),'eligible_codes':codes,'eligible_schedules':sorted(r.schedule_id for r in chosen),
            'risk_ready':ready,'single_eligible':len(codes)==1,'multiple_eligible':len(codes)>1,
            'information_l1_to_base':float(np.abs(targets['information'].loc[date]-base.loc[date]).sum()),
            'information_l1_to_control':float(np.abs(targets['information'].loc[date]-targets['equal_announced'].loc[date]).sum())})
    assert sorted(required)==['159919.SZ','510050.SH','510300.SH','510880.SH']
    assert pf['required_instruments']=={r:sorted(required) for r in targets}
    activity={}
    for role,control in [('deployed',base),('equal_announced',targets['equal_announced'])]:
        diff=(targets['information']-control).to_numpy(); sampled=diff[::20]; prior=np.vstack([np.zeros((1,44)),sampled[:-1]])
        interventions=int(((np.abs(sampled-prior).sum(axis=1)>.01)&(np.abs(sampled).sum(axis=1)>.01)).sum())
        active_days=int((np.abs(diff).sum(axis=1)>.01).sum())
        saved=report['result']['target_activity'][role]
        assert interventions==saved['interventions'] and active_days==saved['target_active_days']
        assert abs(float(np.abs(diff).sum(axis=1).max())-saved['maximum_l1_weight_gap'])<1e-12
        assert not saved['target_interventions_passed'] and interventions<12
        activity[role]={'interventions':interventions,'active_days':active_days,'minimum_interventions':12}
    result=report['result']; assert result['stop_stage']=='target_activity' and result['status']=='insufficient_effective_sample'
    for name in ['accounts.json','native-audits.json','required-sleeve-feasibility.json','required-sleeve-participation.json','development-metrics.json']: assert read_json(SOURCE/name)=={}
    assert not (SOURCE/'run').exists() and result['candidate_full_return'] is None and not result['full_candidate_replay_allowed'] and result['development_accounts']==0
    assert result['execution_scenarios']['planned']=={'normal':{'cost_multiple':1.,'delay_sessions':1},'cost':{'cost_multiple':4.,'delay_sessions':1}}
    assert result['execution_scenarios']['completed_accounts']=={} and result['gates']=={}
    old=read_json(PREP/'lane-before.json')['state']; trial=state['trials'][TRIAL]
    assert trial['status']=='completed' and trial['outcome']['finding']==result
    for key,value in old['trials'].items(): assert state['trials'][key]==value
    for key,value in old['directions'].items(): assert state['directions'][key]==value
    assert len(state['trials'])==len(old['trials'])+1 and state['versions'][:-1]==old['versions']
    assert state['rounds']=={**old['rounds'],TRIAL:211} and state['confirmations']==old['confirmations']
    assert state['exposures']==old['exposures']+[{**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}]
    expected=deepcopy(l.mandate(old)); expected['budget']['trials']+=1; expected['budget']['attempts']+=1
    expected['plan_allocation']['research']+=1; expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state)==expected
    delta={k:state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials']==delta['attempts']==1 and delta['data_calls']==0 and 0<delta['seconds']<=1200
    assert delta['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    proof={'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(objects),'market_members':565,
        'base_target_cells_equal':609*44,'independent_target_cells_checked':609*44*2,'maximum_target_error':max_error,
        'active_source_rows':437,'retained_schedules':62,'required_instruments':sorted(required),
        'eligible_days':sum(bool(x['eligible_codes']) for x in daily),'risk_ready_eligible_days':sum(x['risk_ready'] for x in daily),
        'single_eligible_days':sum(x['single_eligible'] for x in daily),'multiple_eligible_days':sum(x['multiple_eligible'] for x in daily),
        'target_activity':activity,'new_accounts':0,'candidate_full_return':None,'power_computed':False,
        'required_capital_or_participation_certified':False,'budget_delta':delta,'old_trials_preserved':len(old['trials']),
        'startup_metadata_rejection_preserved':True,'single_budget_revision':True,'formula_unchanged_on_resume':True,
        'audit_windows_member_key_failure_preserved':(OUT/'path-key-failure.json').exists(),
        'synthetic_tests':'3 passed in1.22s; source clocks, entitlement boundaries, amount-deletion, future-prefix and risk caps.',
        'temporary_scratch_directories_created':False,'formal_source_test_and_failure_evidence_retained':True}
    write_json(OUT/'readback.json',proof); write_json(OUT/'daily-eligibility-review.json',{'rows':daily})
    write_json(OUT/'NAS-objects.json',{'objects':objects,'references':refs}); write_json(OUT/'lane-before-audit.json',before)
    assert l.status()==before
    print(json.dumps(proof,ensure_ascii=False),flush=True)


def publish():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=read_json(OUT/'lane-before-audit.json'); assert l.status()==before
    proof=read_json(OUT/'readback.json'); update=read_json(OUT/'reflection-update.json')
    write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    bundle=s.freeze_tree(OUT)
    for n,r in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/n).read_bytes()==s.resolve(r['sha256']).read_bytes()
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection']); reflection.update(update)
    reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_target_readback=ref(OUT/'readback.json'))
    l.reflect(reflection)
    l.decide({'mode':'broad_search','reason':update['explanation'],'next_action':update['next_action'],'evidence_refs':[bundle]})
    after=l.status()
    for key in ['used','versions','exposures','rounds','confirmations']: assert after['state'][key]==before['state'][key]
    for key,value in before['state']['trials'].items():
        if key!=TRIAL: assert after['state']['trials'][key]==value
    final={'source_ref':read_json(ROOT/'reports/aer-announced-cash-development.json')['evidence_ref'],
        'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    p=ROOT/REPORT; write_json(p,final); obj=s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256']}),flush=True)


def post():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); r=read_json(ROOT/REPORT)
    assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
    m=read_json(s.resolve(r['review_ref']['sha256']))['files']
    for n in PROJECT: assert file_hash(ROOT/n)==m['project/'+n]['sha256']
    dest=ROOT/'artifacts/aer-announced-cash-post-v1'; assert not dest.exists(); dest.mkdir()
    write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':r['ledger_sha256'],
        'git_clean':True,'project_checks':project(dest/'project',PROJECT+[REPORT])})
    bundle=s.freeze_tree(dest)
    for n,item in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (dest/n).read_bytes()==s.resolve(item['sha256']).read_bytes()
    print(json.dumps({'post_ref':bundle,'git_head':git('rev-parse','HEAD')}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['audit','publish','post']); {'audit':audit,'publish':publish,'post':post}[p.parse_args().action]()
