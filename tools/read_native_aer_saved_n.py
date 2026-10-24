"""Root assembles explicit pending-M read inputs for the registered saved N.

No account engine, Source, binding, central delivery or financial function is
changed here. The pending proposal is an unaccepted input, never a receipt.
"""
from copy import deepcopy
from pathlib import Path
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from run_native_aer_batch import read


def pending_read_input(body, spec, *, observation_root, policy_ref, workspace):
    from quant_research.continuity.batch_policy import current_policy_ref, load_M_delivery_proposals
    from quant_research.continuity.campaign_delivery import final_result
    assert current_policy_ref() == policy_ref and policy_ref is not None
    rows = [r for r in load_M_delivery_proposals(observation_root, lane=body['lane'], policy_ref=policy_ref)
            if r['comparison_id'] == spec['comparison_id']]
    assert len(rows) == 1
    row = rows[0]
    assert row['item_id'] == spec['comparison_id'] and row['status'] == 'completed'
    assert not row.get('economic_review_ref')
    final_result(spec, workspace, result=read(row['result_ref']))
    assert Path(row['result_ref']['path']).resolve() == Path(spec['result_path']).resolve()
    accepted = [r for r in body['deliveries'] if r['item_id'] == row['item_id']]
    assert not accepted or accepted == [row]
    result = body if accepted else {**body, 'deliveries': [*body['deliveries'], row]}
    return result


def read_saved_one(ctx, q, *, ledger, frozen, cell, prepared, folder, result_path, check_guard, numeric):
    """Supply an explicit proposed read set to unchanged inspectors and N core."""
    from quant_research.continuity import session
    from quant_research.continuity.delivery import inspect_comparison
    from quant_research.continuity.models import period_aer, period_aer_batch
    item, comparison = cell['item'], cell['comparison_id']
    expected = {**cell['native'], **cell['true_Base']}
    after = ledger.status()
    with session.readonly_session_reads():
        compact, _, revision = session.load_session(ledger, state=after['state'], materialize_accounts=False)
        chosen = next(row for row in compact['comparisons'] if row['comparison_id'] == comparison)
        selected = session.materialize_session_body({**compact, 'comparisons': [chosen]}, ctx.workspace)
        spec = selected['comparisons'][0]
        assert spec['accounts'] == expected and len(spec['pairs']) == 9 and len(spec['required_tables']) == 7
        read_set = pending_read_input(selected, spec, observation_root=q['compute_observation_root'],
                                      policy_ref=q['policy_ref'], workspace=ctx.workspace)
        observed, eligible, evidence = inspect_comparison(spec, read_set, after['state'], ctx.workspace)
    # The authoritative session has not been changed or claimed as accepted.
    assert not observed['errors'] and observed['complete'] and eligible, (eligible, observed['complete'], observed['errors'])
    write_json(folder/'comparison-spec.json', spec)
    write_json(folder/'observed.json', observed)
    summary = dict(item=item, cohort=frozen['cohort'], candidate_id=cell['candidate_id'],
        comparison_id=comparison, complete=True, eligible=True, errors=[],
        comparison_spec_ref=reference(folder/'comparison-spec.json'), observed_ref=reference(folder/'observed.json'),
        result_ref=reference(result_path), full_role_NI=expected, logical_roles=12, pairs=9, distinct_accounts=9)
    write_json(folder/'summary.json', summary)
    n_root = folder/'N'
    assert not (n_root/'result.json').exists(), 'reuse a completed N by reference; never overwrite it'
    n_root.mkdir(exist_ok=False)
    tick = time.perf_counter()
    group = frozen['stage_profiles']['N']
    reservation = period_aer_batch.reserve_stage(group, item+'-N', cell['candidate_id']+':'+frozen['cohort'])
    try:
        unique, rolemap, raw_evidence = period_aer.read_saved_books(ctx, dict(
            adapter=prepared['adapter'], spec=spec, observed=observed,
            account_root=Path(spec['account_root']), numeric=numeric, output=n_root, guard=check_guard))
    except Exception as error:
        period_aer_batch.observe_stage(group, reservation, n_root, time.perf_counter()-tick,
                                      correct=False, failure_code=type(error).__name__)
        raise
    write_json(n_root/'result.json', dict(status='passed_saved_original_seven_books_pending_economic_review',
        item=item, cohort=frozen['cohort'], candidate_id=cell['candidate_id'], comparison_id=comparison,
        unique_accounts=unique, role_to_account=rolemap, seven_table_original_refs=raw_evidence,
        all_pairs=observed['comparisons'], all_role_summaries=observed['account_summary']['roles'],
        full_original_period_analysis_ref=reference(folder/'observed.json'), financial_calls=0,
        independent_reviewer=False, scientific_promotion=False))
    write_json(n_root/'clock.json', dict(wall_seconds=time.perf_counter()-tick, clock='N_machine'))
    period_aer_batch.observe_stage(group, reservation, n_root, time.perf_counter()-tick, correct=True)
    return dict(item=item, cohort=frozen['cohort'], comparison_id=comparison,
        summary_ref=reference(folder/'summary.json'), N_ref=reference(n_root/'result.json'),
        status='awaiting_Root_batch_economic_review', qualification_ref=reference(result_path))
