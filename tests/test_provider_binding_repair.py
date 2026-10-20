"""A partial runtime repair cannot erase the original gate or economic work."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.adapters.performance_gate import PerformanceGate
from quant_research.adapters.storage import write_json, read_json
from quant_research.continuity import provider_binding as b
from quant_research.core.experiment import canonical_hash, EvidenceError


def saved(root, name, value):
    path = root/(name+'.json')
    write_json(path, value)
    return b.reference(path)


def repair_case(root, monkeypatch):
    lane, old_version, new_version = 'fixture_lane', 'a'*64, 'b'*64
    gate = PerformanceGate(root/'gate', require_nas=False)
    old_groups, new_groups, transitions = {}, {}, []
    for key, stage, limit in [('compute', 'compute', 3), ('delivery', 'research_delivery', 1)]:
        approval = dict(schema='performance_gate_acceptance_v1', lane=lane,
            comparable_key=key, stage=stage, entry_version=old_version, max_inflight=limit,
            parallel_pilot=False, status='passed', correctness_passed=True)
        accepted = saved(root, key+'-old-approval', approval)
        gate.register(lane, key, old_version, accepted, stage=stage, max_inflight=limit)
        attempts = ['successful-0', 'successful-1', 'failure'] if key == 'compute' else ['failure']
        for task in attempts:
            reservation = gate.reserve(lane, key, key+task, old_version, cell_id=key+task, pilot=True)
            good = task != 'failure'
            args = dict(status='completed' if good else 'failed', wall_seconds=10.,
                        correctness_passed=good, observation_complete=True, failure_code=None if good else 'NI')
            observed = saved(root, key+task, dict(schema='performance_gate_observation_v1',
                **reservation, stage=stage, entry_version=old_version, **args))
            gate.observe(reservation, evidence_ref=observed, **args)
        folder = gate._folder(lane, key)
        before_refs = {}
        for file, field in [('state.json','before_state_ref'), ('events.jsonl','before_events_ref'),
                            ('completed.jsonl','before_index_ref')]:
            dest = root/(key+'-before-'+file)
            dest.write_bytes((folder/file).read_bytes())
            before_refs[field] = b.reference(dest)
        state = read_json(folder/'state.json')['state']
        new_approval = saved(root, key+'-new-approval', {**approval, 'entry_version':new_version})
        change = saved(root, key+'-actual-code-change', {'fix':'selected implementation check'})
        common = dict(lane=lane, comparable_key=key, stage=stage,
                      block_id=state['block']['id'], old_entry_version=old_version)
        repair = saved(root, key+'-repair', dict(schema='performance_gate_repair_v1',
            **common, repair_id=key+'-repair', new_entry_version=new_version,
            change_ref=change, new_acceptance_ref=new_approval))
        sample = dict(schema='performance_gate_validation_sample_v1', lane=lane,
            comparable_key=key, stage=stage, entry_version=new_version, sample_id=key+'-limited',
            wall_seconds=11., status='completed', correctness_passed=True, observation_complete=True)
        validation = saved(root, key+'-validation', dict(schema='performance_gate_validation_v1',
            **common, repair_ref=repair, new_entry_version=new_version, correctness_passed=True,
            observation_complete=True, limited_validation=True, performance_recovered=True,
            bounded_pilot_only=True, samples=[dict(sample_id=sample['sample_id'], wall_seconds=11.,
                evidence_ref=saved(root,key+'-sample',sample))]))
        gate.recover(lane,key,repair_ref=repair,validation_ref=validation)
        old_groups[key] = dict(lane=lane, comparable_key=key, stage=stage,
                               acceptance_ref=accepted, baseline_ref=None)
        new_groups[key] = {**old_groups[key], 'acceptance_ref':new_approval}
        transitions.append(dict(comparable_key=key, **before_refs, transition_ref=validation))
    core = dict(schema='provider_pool_execution_v2', purpose='research', max_workers=3,
                environment={'Python':'same'}, runtime={'transport':old_version}, approved_models={'native':{}})
    envelope = dict(gate_root=str(root/'gate'), output_root=str(root/'old-output'),
                    parent_writer_authority_ref={'Root':'unchanged'}, groups={'native':old_groups['compute']})
    old_pool = SimpleNamespace(core=core, envelope=envelope, gate=gate, entry_version=old_version)
    new_pool = SimpleNamespace(core={**core,'runtime':{'transport':new_version}},
        envelope={**envelope,'output_root':str(root/'new-output'),'groups':{'native':new_groups['compute']}},
        gate=gate, entry_version=new_version)
    closure = dict(model_key='native',lane=lane,comparable_key='delivery',entry_version=old_version,
                   acceptance_ref=old_groups['delivery']['acceptance_ref'],baseline_ref=None,
                   max_inflight=1,output_root=str(root/'old-delivery'))
    old_binding = dict(pilot=True,closure_group=closure)
    new_binding = dict(pilot=True,closure_group={**closure,'entry_version':new_version,
        'acceptance_ref':new_groups['delivery']['acceptance_ref'],'output_root':str(root/'new-delivery')})
    plan = dict(lane=lane,experiments=[{'item_id':'strategy-03','formula':'unchanged'}],
        code_files={'transport':old_version},delivery_contract={'version':55,'mandate':'same'},
        feasibility={'events':4},account_jobs=[['candidate','candidate',1.,1,False]])
    new_plan = {**plan,'code_files':{'transport':new_version},'delivery_contract':{'version':56,'mandate':'same'}}
    old_plan_ref, new_plan_ref = saved(root,'old-plan',plan), saved(root,'new-plan',new_plan)
    old_cid, new_cid = ['campaign:'+canonical_hash(p)+':strategy-03' for p in (plan,new_plan)]
    job = dict(cell_id='same-original-cell',lane=lane,provider={},provider_sha256='same',
        request={'runtime':{'transport':old_version},'window':{'start':'2024-01-02','end':'2024-12-31'}},
        selection=None,scenarios=[{'expected_identity':{'financial_files':'unchanged'}}],
        computation_mode='native',job_id='old-attempt')
    next_job = {**job,'job_id':'new-attempt','request':{**job['request'],'runtime':{'transport':new_version}}}
    old_inventory = {'comparisons':{old_cid:dict(model_key='native',job_models={'candidate':'native'},
                                               jobs={'candidate':saved(root,'old-job',job)})}}
    new_inventory = {'comparisons':{new_cid:dict(model_key='native',job_models={'candidate':'native'},
                                               jobs={'candidate':saved(root,'new-job',next_job)})}}
    contexts = {'old':(old_binding,old_pool,old_inventory),'new':(new_binding,new_pool,new_inventory)}
    monkeypatch.setattr(b,'load_binding',lambda ref,*args,**kw:contexts[ref])
    workload = saved(root,'old-workload',{'original':'frozen complete inventory'})
    failure = saved(root,'original-failure',dict(status='blocked',delivery_comparison_id=old_cid,
        workload_ref=workload,reason='NI mismatch before candidate funds'))
    resume = saved(root,'saved-resume',dict(original_comparison_id=old_cid, comparison_id=new_cid,
        original_binding_ref='old',repaired_binding_ref='new'))
    packet = dict(schema='native_provider_execution_repair_v1',author='/root',
        previous_binding_ref='old',next_binding_ref='new',reason='Original runtime repair only',
        change_ref=saved(root,'actual-change',{'fix':'actual'}),gate_transitions=transitions,
        comparison_links=[dict(old_comparison_id=old_cid,new_comparison_id=new_cid,
            old_plan_ref=old_plan_ref,new_plan_ref=new_plan_ref,failure_ref=failure)],resume_refs={new_cid:resume})
    body = dict(comparisons=[{'comparison_id':old_cid,'workload_ref':workload}],
                deliveries=[{'comparison_id':old_cid,'status':'blocked'}])
    state = dict(lane=lane,lease=None,pending=None,trials={})
    return packet,body,state,contexts,gate


def test_explicit_partial_repair_preserves_counts_samples_and_all_old_prefixes(tmp_path,monkeypatch):
    packet,body,state,contexts,gate = repair_case(tmp_path,monkeypatch)
    result = b.repair_binding('old','new',body,state,tmp_path,saved(tmp_path,'packet',packet))
    assert result == packet
    snapshot = read_json(gate._folder(state['lane'],'compute')/'state.json')['state']
    assert snapshot['successful_cells'] == 2 and snapshot['failed_attempts'] == 1
    assert snapshot['baseline'] is None and len(snapshot['baseline_pending']) == 2
    assert snapshot['recovery_count'] == 1
    assert body['deliveries'][0]['status'] == 'blocked'


@pytest.mark.parametrize('change',['reset','financial','missing_gate','source','runtime_rules','wrong_failure','typed'])
def test_explicit_repair_rejects_lost_history_and_changed_economics(tmp_path,monkeypatch,change):
    packet,body,state,contexts,gate = repair_case(tmp_path,monkeypatch)
    if change == 'reset':
        before = read_json(Path(packet['gate_transitions'][0]['before_state_ref']['path']))
        before['state']['successful_cells'] = 0
        packet['gate_transitions'][0]['before_state_ref'] = saved(tmp_path,'reset',before)
    elif change == 'missing_gate':
        packet['gate_transitions'].pop()
    elif change == 'runtime_rules':
        contexts['new'][1].core['max_workers'] = 2
    elif change == 'wrong_failure':
        packet['comparison_links'][0]['failure_ref'] = saved(tmp_path,'wrong-failure',
            dict(status='blocked',delivery_comparison_id='another comparison',workload_ref={'other':True}))
    elif change == 'typed':
        link = packet['comparison_links'][0]
        plan = read_json(link['new_plan_ref']['path'])
        plan['account_jobs'][0][2] = True
        link['new_plan_ref'] = saved(tmp_path,'changed-type-plan',plan)
        new_cid = 'campaign:'+canonical_hash(plan)+':strategy-03'
        inventory = contexts['new'][2]['comparisons']
        inventory[new_cid] = inventory.pop(link['new_comparison_id'])
        link['new_comparison_id'] = new_cid
    elif change == 'source':
        link = packet['comparison_links'][0]
        plan = read_json(link['new_plan_ref']['path'])
        plan['source_identities'] = 'changed'
        link['new_plan_ref'] = saved(tmp_path,'changed-source-plan',plan)
        new_cid = 'campaign:'+canonical_hash(plan)+':strategy-03'
        inventory = contexts['new'][2]['comparisons']
        inventory[new_cid] = inventory.pop(link['new_comparison_id'])
        link['new_comparison_id'] = new_cid
    else:
        inventory = next(iter(contexts['new'][2]['comparisons'].values()))
        job = read_json(inventory['jobs']['candidate']['path'])
        job['scenarios'][0]['expected_identity']['financial_files'] = 'changed'
        inventory['jobs']['candidate'] = saved(tmp_path,'changed-job',job)
    with pytest.raises(EvidenceError):
        b.repair_binding('old','new',body,state,tmp_path,saved(tmp_path,'bad-packet',packet))


def test_same_task_explicit_repair_retains_original_binding_and_clock(tmp_path,monkeypatch):
    from quant_research.continuity import session
    from test_continuity import setup_case
    ledger,_,_ = setup_case(tmp_path/'lane')
    monkeypatch.setattr(b,'load_binding',lambda *args,**kw:None)
    ordinary = []
    monkeypatch.setattr(b,'extend_binding',lambda *args:ordinary.append(args))
    original = session.prepare_session(ledger,run_id='repair-original-task',provider_execution_ref='old')
    ordinary.clear()
    packet = dict(previous_binding_ref='old',next_binding_ref='new',resume_refs={})
    calls = []
    def validated(previous,next_ref,body,state,workspace,repair_ref):
        calls.append((previous,next_ref,repair_ref))
        return packet
    monkeypatch.setattr(b,'repair_binding',validated)
    repaired = session.prepare_session(ledger,run_id=original['run_id'],resume=True,
        provider_execution_ref='new',provider_execution_repair_ref={'original':'exact evidence'})
    assert not ordinary and calls == [('old','new',{'original':'exact evidence'})]
    for key in ('run_id','started_at','timing_path','comparisons','deliveries','validation_ref'):
        assert repaired[key] == original[key]
    assert repaired['provider_execution_history'] == ['old']
    assert repaired['provider_execution_repairs'] == [{**packet,'repair_evidence_ref':{'original':'exact evidence'}}]
