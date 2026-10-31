"""Manifest-verified FIRE cache transport; no account execution or Source change."""
from copy import deepcopy
from pathlib import Path
import json
import time

import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, json_value, write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.cell_pipeline import reference
from quant_research.core.experiment import canonical_hash

STAGE_VERSION = 1


def cache_complete(cell, shared_root):
    expected = {row['account_id']: row for row in
                [*cell['native'].values(), *cell['true_Base'].values()]}
    for aid, row in expected.items():
        assert canonical_hash(row['identity']) == aid
        folder = Path(shared_root)/'accounts'/aid
        if not (folder/'manifest.json').is_file():
            assert not folder.exists(), 'Incomplete cache remains isolated; never replay it'
            return False
    return True


def materialize_cached_campaign(cell, shared_root, campaign, *, workspace,
                                summary_context, summarize_saved,
                                register_plan, register_comparison):
    """Use frozen Pure/NI and immutable audited bytes, then the original summary.

    Callers retain their original Source/Pure preparation, session/lease checks,
    delivery registration, full N, economic review, PUBLIC and native closure.
    Missing accounts select the original M before this function is entered.
    A corrupt or partial present cache fails the cell instead of replaying it.
    """
    started = time.perf_counter()
    campaign, workspace = Path(campaign), Path(workspace)
    assert not campaign.exists()
    assert cache_complete(cell, shared_root)
    plan = json.loads(verify_ref(cell['plan_ref'], workspace).read_bytes())
    row = cell['contract_row']
    assert plan['lane'] == 'bank_fire_cashflow'
    assert plan['account_jobs'] == row['account_jobs']
    assert len(plan['experiments']) == 1
    design = plan['experiments'][0]
    assert design['item_id'] == cell['execution_item_id']
    pid = canonical_hash(plan)
    assert cell['comparison_id'] == 'campaign:'+pid+':'+design['item_id']
    assert cell['native'] == row['native_full_NI']
    assert cell['true_Base'] == row['actual_Base_full_NI']
    assert row['source_only_target_events']['count'] > 0

    lane_root = campaign/plan['lane']
    item_root = lane_root/'items'/design['item_id']
    item_root.mkdir(parents=True)
    write_json(lane_root/'plan.json', plan)
    plan_ref = reference(lane_root/'plan.json')
    register_plan(plan_ref)

    directions = {d['role']: d for d in row['directions']}
    receipt = pd.read_parquet(verify_ref(directions['candidate']['receipt_ref'], workspace))
    details = deepcopy(directions['candidate']['complete_details']['metadata'])
    admission = dict(status=('descriptive_not_activated'
        if details.get('_implementation_check', {}).get('historical_inactive_rule') else 'passed'),
        interventions=row['source_only_target_events']['count'],
        source_identities=plan['source_identities'], design_hash=canonical_hash(design),
        source_min=int(receipt.source_qualified.min()),
        feasibility={key:value['preflight'] for key,value in directions.items()},
        return_observed=False)
    if details.get('_implementation_check', {}).get('historical_inactive_rule'):
        admission.update(original_rule_implementation_passed=False,
                         actual_rule_formations=0, scientific_qualification=False)
    write_json(item_root/'admission.json', admission)

    work_rows=[]
    for role,target,cost,delay,withdrawal in plan['account_jobs']:
        ni=cell['native'][role]
        work_rows.append(dict(lane=plan['lane'],item_id=design['item_id'],role=role,
            account_id=ni['account_id'],target_key=target,cost=cost,delay=delay,
            withdrawal=withdrawal,initial_cash=ni['identity']['initial_cash']))
    computation = cell['native']['candidate']['identity']['computation_files']
    assert all(z['identity']['computation_files']==computation for z in cell['native'].values())
    workload=dict(comparisons=work_rows,unique_accounts=len({z['account_id'] for z in work_rows}),
        role_count=len(work_rows),economic_mechanisms=1,item_id=design['item_id'],plan_id=pid,
        native_accounts=cell['native'],base_accounts=cell['true_Base'],
        base_equivalences=row['actual_Base_alias_metadata'],computation_files=computation,
        result_path=str((item_root/'result.json').resolve()))
    write_json(item_root/'workload.json',workload)
    spec=register_comparison(plan_ref,reference(item_root/'workload.json'),campaign/'_accounts')

    source=RunStore(shared_root); target=RunStore(campaign/'_accounts')
    expected={**cell['native'],**cell['true_Base']}; unique={}
    for value in expected.values():
        aid,identity=value['account_id'],value['identity']
        if aid in unique:
            assert unique[aid]['identity']==identity
            continue
        manifest=source.verify_account_files(aid,identity)
        assert manifest['audit']['status']=='passed'
        assert set(manifest['tables'])==set(plan['delivery_contract']['required_tables']) and len(manifest['tables'])==10
        original_manifest_sha=file_hash(source.root/'accounts'/aid/'manifest.json')
        target.copy_account_from(source,aid,identity)
        copied=target.verify_account_files(aid,identity)
        assert copied==manifest
        assert file_hash(target.root/'accounts'/aid/'manifest.json')==original_manifest_sha
        unique[aid]=dict(account_id=aid,identity=identity,audit=manifest['audit'],
            manifest_sha256=original_manifest_sha,reused=True,cache_origin='shared')

    daily={}; refs={}; seen=set()
    roles=[j[0] for j in plan['account_jobs']]+list(cell['true_Base'])
    aliases=row['actual_Base_alias_metadata']
    for role in roles:
        value=expected[role];aid=value['account_id']
        if aid not in daily:
            folder=target.root/'accounts'/aid
            manifest=json.loads((folder/'manifest.json').read_bytes())
            daily[aid]={'daily_equity':pd.read_parquet(folder/manifest['tables']['daily_equity']['file'])}
        ref=unique[aid]
        if aid in seen:ref={**ref,'cache_origin':'run'}
        refs[role]=ref;seen.add(aid)
    native_refs={job[0]:refs[job[0]] for job in plan['account_jobs']}
    base_refs={role:refs[role] for role in cell['true_Base']}
    for role,alias in aliases.items():base_refs[role]=native_refs[alias['native_role']]
    accounts={role:daily[value['account_id']] for role,value in cell['native'].items()}
    base_daily={role:daily[value['account_id']] for role,value in cell['true_Base'].items()}
    original=summary_context.module('frozen_runner')
    for role,value in expected.items():
        original._validate_campaign_account(target,refs[role],daily[value['account_id']],spec)
    summary=summarize_saved(summary_context,design=design,plan_id=pid,
        interventions=admission['interventions'],accounts=accounts,refs=native_refs,
        base_refs=base_refs,base_daily=base_daily,base_equivalences=aliases,
        details=details,comparison_id=cell['comparison_id'],
        comparison_protocol=plan['comparison_protocol'],producer_elapsed_seconds=0.0)
    summary['elapsed_seconds']=time.perf_counter()-started
    summary=json_value(summary)
    write_json(item_root/'result.json',summary)
    write_json(item_root/'delivery.json',dict(planned_roles=plan['roles'],
        completed_roles=list(native_refs),missing_roles=[],
        unique_accounts=len({r['account_id'] for r in native_refs.values()})))
    write_json(lane_root/'results.json',[summary])
    write_json(lane_root/'delivery-summary.json',dict(planned=1,completed=1,
        items=[dict(item_id=design['item_id'],status='completed',reason=None,
                    result_path=str(item_root/'result.json'))]))
    proof=dict(schema='native_FIRE_manifest_cached_M_v1',item=cell['item'],
        preparation_plan_ref=cell['plan_ref'],full_NI=expected,
        verified_distinct_NI=len(unique),new_NI=0,worker_dispatches=0,
        source_root=str(Path(shared_root)),account_root=str(target.root),
        manifests={aid:dict(sha256=r['manifest_sha256'],identity=r['identity']) for aid,r in unique.items()},
        result_ref=reference(item_root/'result.json'),wall_seconds=time.perf_counter()-started,
        original_full_N_required=True,successful_accounts_recomputed=0)
    write_json(item_root/'cached-M-reuse.json',proof)
    return item_root/'result.json', proof



def saved_cached_inputs(ctx, cell, spec):
    """Verify a completed manifest-backed M, without a fictitious pool receipt."""
    read=lambda ref:json.loads(verify_ref(ref,ctx.workspace).read_bytes())
    result_path=Path(spec['result_path'])
    item=result_path.parent
    proof=json.loads((item/'cached-M-reuse.json').read_bytes())
    plan=read(spec['plan_ref'])
    workload=read(spec['workload_ref'])
    admission=json.loads((item/'admission.json').read_bytes())
    assert proof['schema']=='native_FIRE_manifest_cached_M_v1' and proof['item']==cell['item']
    assert proof['new_NI']==proof['worker_dispatches']==proof['successful_accounts_recomputed']==0
    assert proof['original_full_N_required']
    assert workload['result_path']==spec['result_path']
    assert workload['plan_id']==spec['campaign_id']==canonical_hash(plan)
    assert workload['item_id']==spec['item_id']==cell['execution_item_id']
    expected={**workload['native_accounts'],**workload['base_accounts']}
    assert expected==spec['accounts']=={**cell['native'],**cell['true_Base']}==proof['full_NI']
    assert read(proof['result_ref'])['delivery_comparison_id']==cell['comparison_id']
    cache=RunStore(spec['account_root']);unique={}
    for value in expected.values():
        aid,identity=value['account_id'],value['identity']
        assert canonical_hash(identity)==aid
        if aid in unique:
            assert unique[aid]['identity']==identity
            continue
        manifest=cache.verify_account_files(aid,identity)
        assert manifest['audit']['status']=='passed'
        assert set(manifest['tables'])==set(spec['required_tables']) and len(manifest['tables'])==10
        sha=file_hash(cache.root/'accounts'/aid/'manifest.json')
        assert proof['manifests'][aid]==dict(sha256=sha,identity=identity)
        unique[aid]=dict(account_id=aid,identity=identity,audit=manifest['audit'],
            manifest_sha256=sha,reused=True,cache_origin='shared')
    assert set(unique)==set(proof['manifests']) and len(unique)==proof['verified_distinct_NI']
    roles=[job[0] for job in plan['account_jobs']]+list(workload['base_accounts'])
    refs,accounts,daily,seen={},{},{},set()
    for role in roles:
        value=expected[role];aid=value['account_id']
        if aid not in daily:
            folder=cache.root/'accounts'/aid
            manifest=json.loads((folder/'manifest.json').read_bytes())
            daily[aid]={'daily_equity':pd.read_parquet(folder/manifest['tables']['daily_equity']['file'])}
        saved=unique[aid]
        if aid in seen:
            saved={**saved,'cache_origin':'run'}
        refs[role]=saved;accounts[role]=daily[aid];seen.add(aid)
        ctx.module('frozen_runner')._validate_campaign_account(cache,saved,daily[aid],spec)
    base_refs={role:refs.pop(role) for role in workload['base_accounts']}
    base_daily={role:accounts.pop(role) for role in workload['base_accounts']}
    for role,alias in workload['base_equivalences'].items():
        base_refs[role]=refs[alias['native_role']]
        base_daily[role]=accounts[alias['native_role']]
    design=next(d for d in plan['experiments'] if d['item_id']==cell['execution_item_id'])
    assert admission['design_hash']==canonical_hash(design) or admission['design_hash']==design.get('design_hash')
    details=next(d['complete_details']['metadata'] for d in cell['contract_row']['directions'] if d['role']=='candidate')
    return dict(design=design,plan_id=workload['plan_id'],interventions=admission['interventions'],
        accounts=accounts,refs=refs,base_refs=base_refs,base_daily=base_daily,
        base_equivalences=workload['base_equivalences'],details=details,
        comparison_id=spec['comparison_id'],comparison_protocol=plan['comparison_protocol'])
