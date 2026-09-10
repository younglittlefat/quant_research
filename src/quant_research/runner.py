from __future__ import annotations
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,time
import numpy as np
import pandas as pd
from .adapters.storage import RunStore,write_json,read_json,file_hash,json_value
from .core.experiment import canonical_hash,validate_campaign,EvidenceError
from .core.evaluation import paired_metrics,block_evidence,holm
from .adapters.admission import admit_research


def code_identity():
    root=Path(__file__).parent
    return {str(p.relative_to(root)).replace('\\','/'):file_hash(p) for p in sorted(root.rglob('*.py')) if '__pycache__' not in str(p)}


def frame_identity(frame):
    return hashlib.sha256(pd.util.hash_pandas_object(frame,index=True).values.tobytes()+str(list(frame.columns)).encode()).hexdigest()


def daily(table):
    f=table['daily_equity'].set_index('trade_date').sort_index()
    return f.daily_return


def computation_identity(adapter):
    # Targets already bind feature/selection output. Account reuse additionally
    # binds actual execution code; every reused account receives today's audit.
    all_files=code_identity()
    return {name:all_files[name] for name in adapter.computation_dependencies}


def run_campaign(adapter,root,*,limit=None,reopening=None):
    store=RunStore(Path(root)/adapter.lane)
    jobs=getattr(adapter,'account_jobs',None)
    if jobs is None:
        jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
              ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
              ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False)]
        if adapter.is_fire:jobs += [('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True)]
    directions=getattr(adapter,'target_directions',{'candidate':1,'control':0,'reverse':-1})
    designs=[e.to_dict() for e in adapter.specs]
    if len({(e.decision_time,e.execution_time,e.timezone) for e in adapter.specs})!=1:
        raise EvidenceError('timing','one adapter campaign must use one declared decision/execution clock')
    plan={'lane':adapter.lane,'round_number':adapter.specs[0].round_number,'experiments':designs,
          'quota':validate_campaign(adapter.specs,minimum=1,maximum=max(25,len(adapter.specs))),'source_identities':adapter.sources,'code_files':code_identity(),
          'initial_cash':adapter.initial_cash,'statistical_plan':{'block_sessions':20,'bootstrap_draws':2000,'seed':731,'holm_family':len(designs),'historical_sample_reused':True},
          'roles':[j[0] for j in jobs]}
    if hasattr(adapter,'research_policy'):
        plan['research_policy']=adapter.research_policy
        plan['account_jobs']=jobs
        plan['target_directions']=directions
    if (store.root/'plan.json').exists():
        previous=read_json(store.root/'plan.json')
        expected={k:v for k,v in previous.items() if k not in ['admission','reopening']}
        if json_value(plan)!=expected:
            raise EvidenceError('identity','resume differs from frozen campaign; historical versions require explicit replay',lane=adapter.lane)
        plan=previous
    else:
        plan['admission']=admit_research(adapter.specs,adapter.sources,reopening)
        plan['reopening']=reopening
    plan_id=store.freeze('plan.json',plan)
    cache=RunStore(Path(root)/'_accounts')
    results=[];start=time.perf_counter()
    for experiment,key in list(zip(adapter.specs,adapter.keys))[:limit]:
        item_start=time.perf_counter();item_dir=store.root/'items'/experiment.item_id
        item_dir.mkdir(parents=True,exist_ok=True)
        if (item_dir/'result.json').exists():
            existing=read_json(item_dir/'result.json')
            if existing.get('status')!='completed':
                raise EvidenceError('persistence','result exists without completed state',item=experiment.item_id)
            if existing['plan_id']!=plan_id:raise EvidenceError('identity','completed item plan mismatch')
            if set(existing.get('accounts',{}))!=set(plan['roles']):
                raise EvidenceError('persistence','completed item account roles missing',item=experiment.item_id)
            for name,ref in existing['accounts'].items():
                if canonical_hash(ref['identity'])!=ref['account_id']:
                    raise EvidenceError('identity','account identity and address disagree',role=name)
                cache.load_account(ref['account_id'],ref['identity'],required=True)
                manifest_path=cache.root/'accounts'/ref['account_id']/'manifest.json'
                if ref.get('manifest_sha256')!=file_hash(manifest_path):
                    raise EvidenceError('persistence','completed account manifest changed',item=experiment.item_id,role=name)
            results.append(existing);print(experiment.item_id,'verified checkpoint',flush=True);continue
        target_sets={}
        with store.timed('target_preflight',item=experiment.item_id):
            for name,direction in directions.items():
                target_sets[name]=adapter.targets(key,direction)
        c,details=target_sets['candidate'];b,_=target_sets['control']
        feasibility={name:adapter.preflight(t,d) for name,(t,d) in target_sets.items()}
        if 'formation_date' in c:
            cw=c.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            bw=b.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
        else:cw,bw=c,b
        interventions=int(cw.sub(bw,fill_value=0).abs().sum(axis=1).reindex(details['decisions']).gt(1e-8).sum())
        if interventions<12:raise EvidenceError('signal','fewer than 12 independent formation interventions',item=experiment.item_id,actual=interventions)
        write_json(item_dir/'admission.json',{'status':'passed','interventions':interventions,'source_identities':adapter.sources,'design_hash':experiment.design_hash,'source_min':int(details['receipt'].source_qualified.min()),'feasibility':feasibility,'return_observed':False})
        accounts={};refs={}
        for role,target_key,cost,delay,withdrawal in jobs:
            targets,target_details=target_sets[target_key]
            identity={'sources':adapter.sources,'computation_files':computation_identity(adapter),'targets':frame_identity(targets),'decision_dates':[str(d) for d in target_details['decisions']],
                      'engine':type(adapter).__name__,'fire':adapter.is_fire,'cost':cost,'delay':delay,'withdrawal':withdrawal,'initial_cash':adapter.initial_cash}
            account_id=canonical_hash(identity)
            with store.timed('account',item=experiment.item_id,role=role,account_id=account_id):
                loaded=cache.load_account(account_id,identity)
                if loaded:
                    tables,manifest=loaded;reused=True
                    audit=adapter.audit(tables,targets,cost)
                else:
                    tables,audit=adapter.replay(targets,target_details,cost=cost,delay=delay,withdrawal=withdrawal,account_id=account_id)
                    manifest=cache.save_account(account_id,tables,identity,audit)
                    # Durable readback is mandatory before an account can count.
                    loaded_tables,_=cache.load_account(account_id,identity)
                    for name,frame in loaded_tables.items():pd.testing.assert_frame_equal(frame,tables[name],check_dtype=True)
                    reused=False
                accounts[role]=tables
                refs[role]={'account_id':account_id,'identity':identity,'audit':audit,'manifest_sha256':file_hash(cache.root/'accounts'/account_id/'manifest.json'),'reused':reused}
            print(experiment.item_id,role,'readback' if reused else 'replayed',flush=True)
        comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['control']))
        cost_comparison=paired_metrics(daily(accounts['candidate_cost']),daily(accounts['control_cost']))
        delay_comparison=paired_metrics(daily(accounts['candidate_delay']),daily(accounts['control_delay']))
        reverse_comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['reverse']))
        inference=block_evidence(daily(accounts['candidate'])-daily(accounts['control']),block=20,draws=2000,seed=731)
        windows=[]
        for year in sorted(daily(accounts['candidate']).index.year.unique()):
            a=daily(accounts['candidate']);v=daily(accounts['control']);m=a.index.year==year
            windows.append({'year':int(year),**paired_metrics(a[m],v[m])})
        result={'item_id':experiment.item_id,'plan_id':plan_id,'design':experiment.to_dict(),'interventions':interventions,'accounts':refs,'comparison':comparison,
                'cost_comparison':cost_comparison,'delay_comparison':delay_comparison,'reverse_comparison':reverse_comparison,'inference':inference,'year_windows':windows,
                'status':'completed','deployment_allowed':False,'elapsed_seconds':time.perf_counter()-item_start}
        if adapter.is_fire:
            result['household']={}
            for role in ['candidate_withdrawal','control_withdrawal','candidate_withdrawal_cost','control_withdrawal_cost']:
                frame=accounts[role]['daily_equity']
                result['household'][role]={'withdrawal_cny':float(frame.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(frame.unmet_withdrawal_cny.sum()),'forced_sales':int(frame.forced_sale_count.sum()),'reserve_breaches':int(frame.reserve_breach.sum()),'terminal_nav':float(frame.nav_cny.iloc[-1]),'total_wealth':float(frame.total_wealth_cny.iloc[-1])}
        write_json(item_dir/'result.json',result)
        results.append(result)
        store.event('research_item_completed',item=experiment.item_id,elapsed_seconds=result['elapsed_seconds'])
        print(experiment.item_id,'research completed',flush=True)
    write_json(store.root/'results.json',results)
    write_json(store.root/'progress.json',{'requested':len(designs),'completed':len(results),'status':'completed' if len(results)==len(designs) else 'incomplete','elapsed_seconds':time.perf_counter()-start})
    return results
