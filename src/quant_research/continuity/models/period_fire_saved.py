"""Complete only a saved FIRE summary; financial functions are spec dependencies.

No account execution, new campaign registration, or historical overwrite is
available here. The original runner's summary expressions are retained.
"""
from pathlib import Path
from types import SimpleNamespace
import json

STAGE_VERSION = 1


def saved_inputs(ctx, cell, spec):
    """Verify saved workers, their original parent audits and all ten books."""
    from quant_research.adapters.storage import RunStore, file_hash
    from quant_research.continuity.contracts import verify_ref
    from quant_research.core.experiment import canonical_hash
    original = ctx.module("frozen_runner")
    read = lambda ref: json.loads(verify_ref(ref, ctx.workspace).read_bytes())
    result_path = Path(spec["result_path"])
    item_root = result_path.parent
    plan = read(spec["campaign_ref"]) if "campaign_ref" in spec else read(spec["plan_ref"])
    workload = read(spec["workload_ref"])
    admission = json.loads((item_root / "admission.json").read_bytes())
    pool = json.loads((item_root / "provider-pool-run.json").read_bytes())
    assert workload["result_path"] == spec["result_path"]
    assert workload["plan_id"] == spec["campaign_id"] == canonical_hash(plan)
    assert workload["item_id"] == cell["execution_item_id"] == spec["item_id"]
    expected = {**workload["native_accounts"], **workload["base_accounts"]}
    assert expected == spec["accounts"] == {**cell["native"], **cell["true_Base"]}
    assert pool["submitted"] == pool["requested"] and not pool["dispatch_stopped_reason"]
    cache = RunStore(spec["account_root"])
    references = {}
    for outcome in pool["results"]:
        assert outcome["status"] == "completed" and outcome["gate_decision"]["allowed"]
        value, proof = read(outcome["result_ref"]), read(outcome["validation_ref"])
        assert proof["status"] == "passed"
        source = RunStore(Path(outcome["result_ref"]["path"]).parent)
        for saved in value["accounts"].values():
            aid, identity = saved["account_id"], saved["identity"]
            assert canonical_hash(identity) == aid and aid not in references
            assert proof["accounts"][aid]["identity"] == identity
            assert proof["accounts"][aid]["audit"]["status"] == saved["audit"]["status"] == "passed"
            _, original_manifest = source.load_account(aid, identity, required=True)
            tables, manifest = cache.load_account(aid, identity, required=True)
            assert manifest == original_manifest
            assert file_hash(source.root / "accounts" / aid / "manifest.json") == saved["manifest_sha256"]
            assert file_hash(cache.root / "accounts" / aid / "manifest.json") == saved["manifest_sha256"]
            assert manifest["tables"] == proof["accounts"][aid]["tables"]
            assert set(tables) == set(spec["required_tables"]) and len(tables) == 10
            original._validate_campaign_account(cache, saved, tables, spec)
            references[aid] = saved
    assert set(references) == {row["account_id"] for row in expected.values()}
    # Original pool traverses native jobs then Base jobs, before the runner
    # restores explicit Base aliases to their native reference unchanged.
    roles = [job[0] for job in plan["account_jobs"]] + list(workload["base_accounts"])
    assert set(roles) == set(expected) and len(roles) == len(expected)
    accounts, refs, consumed = {}, {}, set()
    for role in roles:
        row = expected[role]
        aid = row["account_id"]
        assert references[aid]["identity"] == row["identity"]
        tables, _ = cache.load_account(aid, row["identity"], required=True)
        saved = references[aid]
        if aid in consumed:
            saved = {**saved, "reused": True, "cache_origin": "run"}
        refs[role], accounts[role] = saved, {"daily_equity": tables["daily_equity"]}
        consumed.add(aid)
    base_refs = {role: refs.pop(role) for role in workload["base_accounts"]}
    base_daily = {role: accounts.pop(role) for role in workload["base_accounts"]}
    for role, alias in workload["base_equivalences"].items():
        base_refs[role] = refs[alias["native_role"]]
        base_daily[role] = accounts[alias["native_role"]]
    designs = [d for d in plan["experiments"] if d["item_id"] == cell["execution_item_id"]]
    assert len(designs) == 1
    details = next(d["complete_details"]["metadata"] for d in cell["contract_row"]["directions"] if d["role"] == "candidate")
    assert admission["design_hash"] == canonical_hash(designs[0]) or admission["design_hash"] == designs[0].get("design_hash")
    return dict(design=designs[0], plan_id=workload["plan_id"],
        interventions=admission["interventions"], accounts=accounts, refs=refs,
        base_refs=base_refs, base_daily=base_daily, base_equivalences=workload["base_equivalences"],
        details=details, comparison_id=spec["comparison_id"], comparison_protocol=plan["comparison_protocol"])


def summarize_saved(ctx, *, design, plan_id, interventions, accounts, refs,
                    base_refs, base_daily, base_equivalences, details,
                    comparison_id, comparison_protocol, producer_elapsed_seconds):
    original = ctx.module("frozen_runner")
    daily = original.daily
    paired_metrics = original.paired_metrics
    block_evidence = original.block_evidence
    EvidenceError = original.EvidenceError
    experiment = SimpleNamespace(item_id=design["item_id"], to_dict=lambda: design)
    adapter = SimpleNamespace(is_fire=True)
    delivery_spec = {"comparison_id": comparison_id}
    stateful = details.get("implementation", {}).get("version") == 3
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
            'status':'completed','deployment_allowed':False,'elapsed_seconds':producer_elapsed_seconds}
    result['qualification'] = {'target_interventions_passed': interventions >= 12,
                              'minimum_interventions': 12, 'enough_inference_blocks': enough_blocks,
                              'comparison_protocol': comparison_protocol}
    absence = details.get('_implementation_check', {}).get('historical_absence')
    if absence:
        result['qualification'].update(original_required_participation_passed=False,
            historical_absent_required_instruments=absence['required_instruments'],
            historical_observation='Original participation requirement unmet in this period; descriptive supplement only.')
    if stateful:
        result['qualification']['target_interventions_status'] = 'unavailable_for_stateful_source_inputs'
    inactive_rule = details.get('_implementation_check', {}).get('historical_inactive_rule')
    if inactive_rule:
        if interventions != 0:
            raise EvidenceError('implementation', 'inactive rule unexpectedly has target interventions')
        result['qualification'].update(implementation_status='descriptive_not_activated',
            original_rule_implementation_passed=False, original_required_participation_passed=False,
            actual_rule_formations=0, ordinary_new_candidate_admission=False,
            scientific_qualification=False)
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
    return result
