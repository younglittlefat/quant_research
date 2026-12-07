"""Private fixture delivery transport and original-API completion only.

No account calculation, production capability, financial rule or gate definition
is introduced here. A copied PUBLIC tail can leave its initial private delivery
reservations open; their actual accepted evidence must be verified before the
unchanged provider API may finish them.
"""
import json
from pathlib import Path
import time

from quant_research.adapters.storage import write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output


def _read(ref):
    return json.loads(pinned(ref).read_bytes())


def binding_locations_private(ctx, binding_ref):
    """Preserve an already private binding; foreign bindings still get copied."""
    assert ctx.spec['purpose'] == 'engineering_fixture'
    namespace = nas_output(ctx.parameters['fixture_root']).resolve()
    assert namespace.is_relative_to(Path(r'\\fnos\quant\backtesting_archive\quant_research\tests\round13').resolve())
    binding = _read(binding_ref)
    profile = _read(binding['profile_ref'])
    locations = (profile['gate_root'], profile['output_root'],
                 binding['closure_group']['output_root'])
    return all(nas_output(path).resolve().is_relative_to(namespace) for path in locations)


def complete_saved_private_deliveries(ctx, q):
    """Validate the saved chain, then finish only its unclosed private clocks."""
    assert ctx.spec['purpose'] == 'engineering_fixture' and q['author'] == '/root'
    assert q == _read(ctx.stage['request_ref'])
    assert q['production_writes_authorized'] is False and q['financial_calls_authorized'] is False
    root = nas_output(q['output_root'])
    assert root.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
    assert not root.exists()
    root.mkdir(parents=True)
    started = time.perf_counter()
    store = ctx.function('central_store')()
    assert store.formal_writes_forbidden is True
    ledger = ctx.function('ledger')('bank_fire_cashflow', workspace=ctx.workspace, store=store)
    session, delivery, provider = ctx.module('session'), ctx.module('delivery'), ctx.module('provider_binding')
    state = ledger.status()['state']
    assert ledger._preflight(state)['status'] == 'passed'
    chain = _read(q['saved_chain_ref'])
    assert chain['status'] == 'passed_isolated_original_FIRE_batch_PUBLIC_and_native'
    assert chain['production_writes'] == chain['formal_closed_cells'] == 0
    public = _read(chain['PUBLIC_ref'])
    _read(chain['native_ref'])
    assert public['status'] == 'passed' and _read(public['archive_ref'])['status'] == 'passed'
    computed = _read(q['M_N_result_ref'])
    records = {row['comparison_id']: row for row in computed['records']}
    assert set(records) == {row['comparison_id'] for row in public['bindings']}
    assert chain['fixture_closed_cells'] == len(records)
    prepared, table_refs = [], {}
    with session.readonly_session_reads():
        body, _, revision = session.load_session(ledger, state=state, materialize_accounts=False)
        assert binding_locations_private(ctx, body['provider_execution_ref'])
        assert all(row in body['deliveries'] for row in _read(public['accepted_deliveries_ref'])['rows'])
        specs = {row['comparison_id']: row for row in body['comparisons']}
        binding, pool, _ = provider.load_binding(body['provider_execution_ref'], ctx.workspace, lane=body['lane'])
        group = binding['closure_group']
        before = pool.gate.check(group['lane'], group['comparable_key'], group['entry_version'])
        for bound in public['bindings']:
            record = records[bound['comparison_id']]
            selected = session.materialize_session_body({**body, 'comparisons': [specs[bound['comparison_id']]]}, ctx.workspace)
            spec = selected['comparisons'][0]
            observed, eligible, _ = delivery.inspect_comparison(spec, selected, state, ctx.workspace)
            assert eligible and observed['complete'] and not observed['errors']
            delivery.verify_review(bound['review_ref'], spec, observed, ctx.workspace)
            numeric, summary = _read(record['N_ref']), _read(record['summary_ref'])
            assert summary['full_role_NI'] == spec['accounts']
            assert numeric['all_pairs'] == observed['comparisons']
            assert numeric['all_role_summaries'] == observed['account_summary']['roles']
            for ref in numeric['ten_table_original_refs']:
                assert reference(pinned(ref)) == ref
                table_refs[(ref['path'], ref['sha256'])] = ref
            folder = Path(group['output_root']) / ctx.function('canonical_hash')(spec['comparison_id'])
            reservation = _read(reference(folder/'started.json'))
            assert reservation['binding_ref'] == body['provider_execution_ref']
            assert reservation['comparison_id'] == spec['comparison_id']
            # Existing completed observations are immutable, including their clocks.
            completed = (folder/'observation.json').exists()
            prepared.append((spec, summary, observed, folder, completed))
        write_json(root/'before.json', dict(binding_ref=body['provider_execution_ref'],
            session_revision=revision, gate=before, tables=list(table_refs.values()),
            saved_chain_ref=q['saved_chain_ref'], M_N_result_ref=q['M_N_result_ref']))
        for spec, summary, observed, folder, completed in prepared:
            if not completed:
                provider.finish_delivery(body, ledger.mandate(state), ctx.workspace, spec,
                    correct=True, evidence_refs=[summary['result_ref'], *observed['account_refs']])
        after = pool.gate.check(group['lane'], group['comparable_key'], group['entry_version'])
        assert after['pending_count'] == 0
        assert session.load_session(ledger, state=state, materialize_accounts=False)[2] == revision
    for ref in table_refs.values():
        assert reference(pinned(ref)) == ref
    result = dict(status='passed_private_saved_delivery_tail',
        saved_chain_ref=q['saved_chain_ref'], M_N_result_ref=q['M_N_result_ref'],
        before_gate=before, after_gate=after, original_API_completed=sum(not row[4] for row in prepared),
        all_saved_NI_summaries_pairs_and_tables_exact=True, table_files=len(table_refs),
        production_writes=0, financial_replays=0, central_deliveries_added=0,
        financial_rules_and_gate_definitions_changed=False, wall_seconds=time.perf_counter()-started)
    write_json(root/'result.json', result)
    return result
