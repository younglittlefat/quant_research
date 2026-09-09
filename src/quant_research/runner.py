from __future__ import annotations
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,time
import numpy as np
import pandas as pd
from .adapters.storage import RunStore,write_json,read_json,file_hash,json_value
from .core.experiment import canonical_hash,validate_campaign,EvidenceError
from .core.evaluation import paired_metrics,block_evidence,holm


def code_identity():
    root=Path(__file__).parent
    return {str(p.relative_to(root)).replace('\\','/'):file_hash(p) for p in sorted(root.rglob('*.py')) if '__pycache__' not in str(p)}


def frame_identity(frame):
    return hashlib.sha256(pd.util.hash_pandas_object(frame,index=True).values.tobytes()+str(list(frame.columns)).encode()).hexdigest()


def daily(table):
    f=table['daily_equity'].set_index('trade_date').sort_index()
    return f.daily_return


def run_campaign(adapter,root,*,limit=None):
    store=RunStore(Path(root)/adapter.lane)
    designs=[e.to_dict() for e in adapter.specs]
    plan={'lane':adapter.lane,'round_number':adapter.specs[0].round_number,'experiments':designs,
          'quota':validate_campaign(adapter.specs),'source_identities':adapter.sources,'code_files':code_identity(),
          'initial_cash':50000.,'statistical_plan':{'block_sessions':20,'bootstrap_draws':2000,'seed':731,'holm_family':15,'historical_sample_reused':True},
          'roles':['candidate','control','reverse','candidate_cost','control_cost','candidate_delay','control_delay']+(['candidate_withdrawal','control_withdrawal','candidate_withdrawal_cost','control_withdrawal_cost'] if adapter.is_fire else [])}
    plan_id=store.freeze('plan.json',plan)
    cache=RunStore(Path(root)/'_accounts')
    results=[];start=time.perf_counter()
    for experiment,key in list(zip(adapter.specs,adapter.keys))[:limit]:
        item_start=time.perf_counter();item_dir=store.root/'items'/experiment.item_id
        item_dir.mkdir(parents=True,exist_ok=True)
        if (item_dir/'result.json').exists():
            existing=read_json(item_dir/'result.json')
            if existing['plan_id']!=plan_id:raise EvidenceError('identity','completed item plan mismatch')
            for name,ref in existing['accounts'].items():cache.load_account(ref['account_id'],ref['identity'])
            results.append(existing);print(experiment.item_id,'verified checkpoint',flush=True);continue
        target_sets={}
        with store.timed('target_preflight',item=experiment.item_id):
            for name,direction in [('candidate',1),('control',0),('reverse',-1)]:
                target_sets[name]=adapter.targets(key,direction)
        c,details=target_sets['candidate'];b,_=target_sets['control']
        if 'formation_date' in c:
            cw=c.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            bw=b.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
        else:cw,bw=c,b
        interventions=int(cw.sub(bw,fill_value=0).abs().sum(axis=1).reindex(details['decisions']).gt(1e-8).sum())
        if interventions<12:raise EvidenceError('signal','fewer than 12 independent formation interventions',item=experiment.item_id,actual=interventions)
        write_json(item_dir/'admission.json',{'status':'passed','interventions':interventions,'source_identities':adapter.sources,'design_hash':experiment.design_hash,'source_min':int(details['receipt'].source_qualified.min()),'return_observed':False})
        accounts={};refs={}
        jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
              ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
              ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False)]
        if adapter.is_fire:jobs += [('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True)]
        for role,target_key,cost,delay,withdrawal in jobs:
            targets,target_details=target_sets[target_key]
            identity={'sources':adapter.sources,'code_files':plan['code_files'],'targets':frame_identity(targets),'decision_dates':[str(d) for d in target_details['decisions']],
                      'engine':type(adapter).__name__,'fire':adapter.is_fire,'cost':cost,'delay':delay,'withdrawal':withdrawal,'initial_cash':50000.}
            account_id=canonical_hash(identity)
            with store.timed('account',item=experiment.item_id,role=role,account_id=account_id):
                loaded=cache.load_account(account_id,identity)
                if loaded:
                    tables,manifest=loaded;reused=True
                else:
                    tables,audit=adapter.replay(targets,target_details,cost=cost,delay=delay,withdrawal=withdrawal,account_id=account_id)
                    manifest=cache.save_account(account_id,tables,identity,audit)
                    # Durable readback is mandatory before an account can count.
                    loaded_tables,_=cache.load_account(account_id,identity)
                    for name,frame in loaded_tables.items():pd.testing.assert_frame_equal(frame,tables[name],check_dtype=True)
                    reused=False
                accounts[role]=tables
                refs[role]={'account_id':account_id,'identity':identity,'audit':manifest['audit'],'reused':reused}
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
    write_json(store.root/'progress.json',{'requested':15,'completed':len(results),'status':'completed' if len(results)==15 else 'incomplete','elapsed_seconds':time.perf_counter()-start})
    return results
