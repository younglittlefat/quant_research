def _run_campaign(adapter,root,*,limit=None,reopening=None,account_cache=None,feasibility=None,_validated=None,comparison_protocol=None,_ledger=None):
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
    if comparison_protocol is not None:
        if comparison_protocol != 'descriptive_comparison_v1':
            raise EvidenceError('design','unknown comparison protocol')
        plan['comparison_protocol'] = comparison_protocol
    if _ledger is not None:
        from .continuity.campaign_delivery import contract_binding
        plan.update(account_jobs=jobs, target_directions=directions,
                    strategy_keys={e.item_id:key for e,key in zip(adapter.specs,adapter.keys)},
                    delivery_contract=contract_binding(_ledger, adapter))
    if feasibility is not None:
        from .adapters.admission import assess_feasibility
        plan['feasibility'] = {key: assess_feasibility(value) for key, value in feasibility.items()}
        if set(plan['feasibility']) != {e.item_id for e in adapter.specs} or any(
                c['decision'] != 'proceed_historical' for c in plan['feasibility'].values()):
            raise EvidenceError('research_feasibility', 'campaign needs ready inputs for every frozen item')
    if hasattr(adapter,'research_policy'):
        plan['research_policy']=adapter.research_policy
        plan['account_jobs']=jobs
        plan['target_directions']=directions
    if (store.root/'plan.json').exists():
        previous=read_json(store.root/'plan.json')
        if _ledger is not None:
            plan['delivery_contract'] = contract_binding(_ledger, adapter, frozen=previous)
        expected={k:v for k,v in previous.items() if k not in ['admission','reopening']}
        if json_value(plan)!=expected:
            raise EvidenceError('identity','resume differs from frozen campaign; historical versions require explicit replay',lane=adapter.lane)
        plan=previous
    else:
        plan['admission']=admit_research(adapter.specs,adapter.sources,reopening,adapter=adapter)
        plan['reopening']=reopening
    plan_id=store.freeze('plan.json',plan)
    if _ledger is not None:
        from .continuity.session import register_campaign, reference
        register_campaign(_ledger, plan_ref=reference(store.root/'plan.json'))
    cache=RunStore(Path(root)/'_accounts')
    results=[];start=time.perf_counter()
    computation_files=None
    for experiment,key in [pair for pair in list(zip(adapter.specs,adapter.keys))[:limit] if pair[0].item_id in SELECTED_ITEMS]:
        item_start=time.perf_counter();item_dir=store.root/'items'/experiment.item_id
        item_dir.mkdir(parents=True,exist_ok=True)
        if (item_dir/'result.json').exists():
            existing=read_json(item_dir/'result.json')
            if existing.get('status')!='completed':
                raise EvidenceError('persistence','result exists without completed state',item=experiment.item_id)
            if existing['plan_id']!=plan_id:raise EvidenceError('identity','completed item plan mismatch')
            if set(existing.get('accounts',{}))!=set(plan['roles']):
                raise EvidenceError('persistence','completed item account roles missing',item=experiment.item_id)
            if plan.get('delivery_contract'):
                expected_base = {'base:'+role for role,target,*_ in plan['account_jobs'] if target == 'candidate'}
                if set(existing.get('base_accounts',{})) != expected_base:
                    raise EvidenceError('persistence','completed item actual Base roles missing',item=experiment.item_id)
            for name,ref in {**existing['accounts'], **existing.get('base_accounts',{})}.items():
                if canonical_hash(ref['identity'])!=ref['account_id']:
                    raise EvidenceError('identity','account identity and address disagree',role=name)
                tables,_ = cache.load_account(ref['account_id'],ref['identity'],required=True)
                manifest_path=cache.root/'accounts'/ref['account_id']/'manifest.json'
                if ref.get('manifest_sha256')!=file_hash(manifest_path):
                    raise EvidenceError('persistence','completed account manifest changed',item=experiment.item_id,role=name)
                if plan.get('delivery_contract'):
                    _validate_campaign_account(cache, ref, tables, plan['delivery_contract'])
            results.append(existing)
            for ref in existing['accounts'].values():
                store.event('account_result', account_id=ref['account_id'], new_accounts=0, reused_accounts=1,
                            cache_origin='verified_checkpoint')
            from .continuity.delivery import candidate_identity
            store.event('research_delivery', item_id=experiment.item_id, status='completed',
                        comparison_id=existing.get('delivery_comparison_id'),
                        candidate_id=candidate_identity(experiment.to_dict()) if existing.get('delivery_comparison_id') else None,
                        classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'))
            store.event('evidence_available', item_id=experiment.item_id, evidence_kind='returns',
                        evidence_path=str(item_dir/'result.json'))
            if _validated is not None: _validated.add(experiment.item_id)
            if _ledger is not None:
                from .continuity.session import record_delivery, reference
                record_delivery(_ledger, item_id=existing['delivery_comparison_id'],
                    comparison_id=existing['delivery_comparison_id'], classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'),
                    status='completed', result_ref=reference(item_dir/'result.json'))
            print(experiment.item_id,'verified checkpoint',flush=True);continue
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
        if interventions<12 and comparison_protocol != 'descriptive_comparison_v1':
            raise EvidenceError('signal','fewer than 12 independent formation interventions',item=experiment.item_id,actual=interventions)
        write_json(item_dir/'admission.json',{'status':'passed','interventions':interventions,'source_identities':adapter.sources,'design_hash':experiment.design_hash,'source_min':int(details['receipt'].source_qualified.min()),'feasibility':feasibility,'return_observed':False})
        store.event('evidence_available', item_id=experiment.item_id, evidence_kind='targets',
                    evidence_path=str(item_dir/'admission.json'))
        accounts={};refs={}
        if computation_files is None:computation_files=computation_identity(adapter)
        from .adapters.research_efficiency import workload_rows
        def identify(targets, target_details, cost, delay, withdrawal):
            identity = account_identity(adapter, targets, target_details, cost=cost, delay=delay,
                                        withdrawal=withdrawal, computation_files=computation_files)
            return identity, canonical_hash(identity)
        workload = workload_rows(adapter.lane, experiment.item_id, target_sets, jobs, identify)
        native_inventory = {role: {'identity': identity, 'account_id': account_id}
            for role,target_key,cost,delay,withdrawal in jobs
            for identity,account_id in [identify(*target_sets[target_key],cost,delay,withdrawal)]}
        base_inventory = {}; base_work = {}; base_equivalences = {}; delivery_spec = None
        if _ledger is not None:
            from .continuity.campaign_delivery import prepare_base
            from .continuity.session import register_campaign_comparison, reference
            try:
                base_inventory, base_work, base_equivalences = prepare_base(_ledger, adapter, plan, experiment, native_inventory)
            except Exception as exc:
                failure = {'item_id': experiment.item_id, 'plan_id': plan_id,
                           'reason': type(exc).__name__+': '+str(exc), 'status': 'Base comparison unavailable'}
                RunStore(item_dir).freeze('base-failure-'+canonical_hash(failure)+'.json', failure)
                raise
            workload.update(item_id=experiment.item_id, plan_id=plan_id,
                native_accounts=native_inventory, base_accounts=base_inventory, base_equivalences=base_equivalences,
                computation_files=computation_files, result_path=str((item_dir/'result.json').resolve()))
        RunStore(item_dir).freeze('workload.json', workload)
        if _ledger is not None:
            delivery_spec = register_campaign_comparison(_ledger, plan_ref=reference(store.root/'plan.json'),
                workload_ref=reference(item_dir/'workload.json'), account_root=cache.root)
        for role,target_key,cost,delay,withdrawal in jobs:
            targets,target_details=target_sets[target_key]
            identity=account_identity(adapter,targets,target_details,cost=cost,delay=delay,withdrawal=withdrawal,computation_files=computation_files)
            account_id=canonical_hash(identity)
            with store.timed('account',item=experiment.item_id,role=role,account_id=account_id) as counters:
                accounts[role],refs[role]=execute_account(adapter,cache,store,account_id,identity,targets,target_details,
                    cost=cost,delay=delay,withdrawal=withdrawal,shared_cache=account_cache)
                if delivery_spec:
                    _validate_campaign_account(cache, refs[role], accounts[role], delivery_spec)
                counters.update(new_accounts=int(not refs[role]['reused']), reused_accounts=int(refs[role]['reused']))
            print(experiment.item_id,role,'readback' if refs[role]['reused'] else 'replayed',flush=True)
        base_refs = {}; base_daily = {}
        for role,row in base_inventory.items():
            if role in base_equivalences:
                alias = base_equivalences[role]['native_role']
                base_refs[role], base_daily[role] = refs[alias], accounts[alias]
            else:
                job = base_work[role]; p = job['prepared']
                base_daily[role], base_refs[role] = execute_account(p['adapter'],cache,store,row['account_id'],row['identity'],
                    p['targets'],p['details'],cost=job['cost'],delay=job['delay'],withdrawal=job['withdrawal'],shared_cache=account_cache)
                _validate_campaign_account(cache, base_refs[role], base_daily[role], delivery_spec)
        comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['control']))
        cost_comparison=paired_metrics(daily(accounts['candidate_cost']),daily(accounts['control_cost']))
        delay_comparison=paired_metrics(daily(accounts['candidate_delay']),daily(accounts['control_delay']))
        reverse_comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['reverse']))
        enough_blocks = len(daily(accounts['candidate'])) >= 60
        inference=(block_evidence(daily(accounts['candidate'])-daily(accounts['control']),block=20,draws=2000,seed=731)
            if enough_blocks or comparison_protocol != 'descriptive_comparison_v1'
            else {'status':'unavailable','reason':'Fewer than three 20-session blocks; no qualification evidence.'})
        windows=[]
        for year in sorted(daily(accounts['candidate']).index.year.unique()):
            a=daily(accounts['candidate']);v=daily(accounts['control']);m=a.index.year==year
            windows.append({'year':int(year),**(paired_metrics(a[m],v[m]) if int(m.sum()) >= 2
                else {'status':'unavailable','reason':'Fewer than two observations in this annual slice.'})})
        result={'item_id':experiment.item_id,'plan_id':plan_id,'design':experiment.to_dict(),'interventions':interventions,'accounts':refs,'comparison':comparison,
                'cost_comparison':cost_comparison,'delay_comparison':delay_comparison,'reverse_comparison':reverse_comparison,'inference':inference,'year_windows':windows,
                'status':'completed','deployment_allowed':False,'elapsed_seconds':time.perf_counter()-item_start}
        result['qualification'] = {'target_interventions_passed': interventions >= 12,
                                  'minimum_interventions': 12, 'enough_inference_blocks': enough_blocks,
                                  'comparison_protocol': comparison_protocol}
        if delivery_spec:
            result.update(delivery_comparison_id=delivery_spec['comparison_id'], base_accounts=base_refs,
                base_equivalences=base_equivalences,
                base_comparisons={role:paired_metrics(daily(accounts[role.removeprefix('base:')]),daily(table))
                                  for role,table in base_daily.items()})
        if adapter.is_fire:
            result['household']={}
            for role in ['candidate_withdrawal','control_withdrawal','candidate_withdrawal_cost','control_withdrawal_cost']:
                frame=accounts[role]['daily_equity']
                result['household'][role]={'withdrawal_cny':float(frame.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(frame.unmet_withdrawal_cny.sum()),'forced_sales':int(frame.forced_sale_count.sum()),'reserve_breaches':int(frame.reserve_breach.sum()),'terminal_nav':float(frame.nav_cny.iloc[-1]),'total_wealth':float(frame.total_wealth_cny.iloc[-1])}
        write_json(item_dir/'result.json',result)
        if delivery_spec:
            from .continuity.session import record_delivery, reference
            record_delivery(_ledger, item_id=delivery_spec['comparison_id'], comparison_id=delivery_spec['comparison_id'],
                classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'),
                status='completed', result_ref=reference(item_dir/'result.json'))
        write_json(item_dir/'delivery.json', {'planned_roles': plan['roles'], 'completed_roles': list(refs),
                                            'missing_roles': sorted(set(plan['roles'])-set(refs)),
                                            'unique_accounts': len({r['account_id'] for r in refs.values()})})
        store.event('research_delivery', item_id=experiment.item_id, status='completed',
                    comparison_id=delivery_spec['comparison_id'] if delivery_spec else None,
                    candidate_id=delivery_spec['candidate_id'] if delivery_spec else None,
                    classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'))
        store.event('evidence_available', item_id=experiment.item_id, evidence_kind='returns', evidence_path=str(item_dir/'result.json'))
        results.append(result)
        if _validated is not None: _validated.add(experiment.item_id)
        write_json(store.root/'progress.json',{'requested':len(designs),'completed':len(results),'status':'incomplete','elapsed_seconds':time.perf_counter()-start})
        store.event('research_item_completed',item=experiment.item_id,elapsed_seconds=result['elapsed_seconds'])
        print(experiment.item_id,'research completed',flush=True)
    write_json(store.root/'results.json',results)
    write_json(store.root/'progress.json',{'requested':len(designs),'completed':len(results),'status':'completed' if len(results)==len(designs) else 'incomplete','elapsed_seconds':time.perf_counter()-start})
    return results
