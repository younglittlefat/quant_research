"""Parent-only one of fourteen exact annual scopes; default STOP, no auto-next/retry."""
from pathlib import Path
from datetime import datetime, timezone
from contextlib import redirect_stdout
import argparse
import os
import time
import traceback
import native_after24101_money_context as ctx

def main(args):
    ctx.environment()
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import RunStore, Snapshot, file_hash, json_value, read_json, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import canonical_hash, runtime_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check, inspect_participation
    from quant_research.continuity.period_coverage import implementation_constraints, supplement_admission
    from quant_research.continuity.delivery import inspect_comparison
    from quant_research.lanes.aer_actual import ActualDailyETF
    from quant_research import runner
    from archive_c112_and_adopt_c113 import archive
    from verify_native_AER_json_checkpoint_20261013 import checkpoint
    from run_aer_period_supplement_v4 import before

    c = ctx.load(args, 'money_one')
    inp, chosen, request, route = (c[k] for k in ('inputs', 'selected', 'request', 'route'))
    ctx.verified_path(inp['checkpoint_helper_ref'])
    assert inp['checkpoint_helper_ref'] == ctx.ref(Path(checkpoint.__code__.co_filename))
    assert inp['before']['Source_version'] == 180 and isinstance(inp['before']['session_revision'], str)
    store = CentralStore()
    ledger = MySQLResearchLedger(ctx.LANE, workspace=ctx.P, store=store)

    def fresh():
        c['guard']()
        s = ledger.status()
        assert ledger._preflight(s['state'])['status'] == 'passed'
        body, _, revision = session.load_session(ledger, state=s['state'])
        assert s['state']['active_version'] == 180 and ledger.mandate(s['state']) == c['mandate']
        assert body['run_id'] == inp['run_id'] and body['started_at'] == inp['started_at']
        assert body['status'] == 'active' and body['scope'] == 'historical_supplement'
        assert body['completion_contract']['implementation_checks'] is True
        assert 'only quant_research original native definitions' in body['round_scope']
        assert body['validation_ref'] == inp['current_representative_ref']
        assert not s['state'].get('lease') and not s['state'].get('pending') and not body.get('pending')
        assert not any(t['status'] in ('planned', 'running', 'retryable') for t in s['state']['trials'].values())
        assert runner.code_identity() == c['pure']['current_code'] and runtime_identity() == c['pure']['current_runtime']
        session.require_session(ledger, s['state'], batch=True)
        assert not any(x['candidate_id'] == chosen['candidate_id'] and x['window'] == chosen['window'] for x in body['comparisons'])
        assert checkpoint(s, body, revision) == inp['before'], 'Parent full checkpoint changed; no auto-refresh.'
        return s, body, revision

    status, body, revision = fresh()
    assert request['constraints'] == implementation_constraints(c['mandate'], body, chosen['candidate_id'], ctx.P, experiment=request['experiment'])
    assert request['historical_admission'] == supplement_admission([request['experiment']], body, ctx.P)
    firstproof = None
    if (args.item, args.cohort) != ctx.FIRST:
        firstproof = inp['first_actual_economic_binding_ref']
        f = ctx.read(firstproof)
        assert f['status'] == 'passed' and f['actual_reviewed_comparisons'] == 1 and len(f['bindings']) == 1
        binding = f['bindings'][0]
        assert (binding['item'], binding['cohort']) == ctx.FIRST
        firstchosen = next(x for x in c['selection']['cases'] if (x['item_id'], x['cohort']) == ctx.FIRST)
        spec = next(x for x in body['comparisons'] if x['comparison_id'] == binding['comparison_id'])
        assert spec['candidate_id'] == firstchosen['candidate_id'] and spec['window'] == firstchosen['window']
        assert any(d.get('comparison_id') == binding['comparison_id'] and d.get('economic_review_ref') == binding['review_ref']
            and d.get('status') == 'completed' for d in body['deliveries'])
        ctx.verified_path(binding['review_ref'])
    base_root = Path(store.archive_root) / 'quant_research/working' / ctx.B / ctx.MONEY_NAME
    D = base_root / args.item / args.cohort
    root = base_root / 'campaigns' / args.item / args.cohort
    material = base_root / 'material' / args.item / args.cohort
    assert not D.exists() and not root.exists() and not material.exists(), 'Preserve old attempts; no retry or re-money.'
    D.mkdir(parents=True)
    tick, cpu, begun = time.perf_counter(), time.process_time(), False
    try:
        write_json(D / 'started.json', {'UTC': datetime.now(timezone.utc).isoformat(), 'PID': os.getpid(),
            'driver_ref': ctx.ref(__file__), 'Parent_input_ref': c['link']['result_ref'], 'automatic_retry': False})
        with Snapshot.reuse_scope():
            x = prepare(c['provider'], request, ctx.P, role='benchmark')
            base = x['adapter']
            assert type(base).__name__ == 'PeriodAER' and base.initial_cash == 50000
            assert list(x['targets'].columns) == c['catalog']['codes']
            assert base.audit.__func__ is ActualDailyETF.audit
            assert x['_dependency_receipt'] == c['frozen']['dependency_receipt']
            a = type(base)(route['config'], chosen['window'], item_id=args.item, cohort=args.cohort)
            assert a.sources == base.sources and a.sessions.equals(base.sessions)
            assert a.role_names == ['candidate', 'matched', 'deployed_base'] and len(a.account_jobs) == 9
            assert a.specs[0].to_dict() == request['experiment'] and a.row['candidate_id'] == chosen['candidate_id']
            session.validate_representative(inp['current_representative_ref'], ctx.P, adapter=a)
            card, pre = before(a)
            checks, prepared_by_direction = {}, {}
            for key, direction in a.target_directions.items():
                targets, details = a.targets(args.item, direction)
                assert list(targets.columns) == c['catalog']['codes']
                fp = c['frozen']['directions'][direction]
                assert fp['economic_role'] == a.role_names[direction]
                assert runner.frame_identity(targets) == fp['targets'] and runner.frame_identity(details['receipt']) == fp['receipt']
                if a.role_names[direction] != 'deployed_base':
                    expected = ctx.expected_participation(c, a.role_names[direction])
                    assert details['implementation']['participation'] == expected
                    assert set(details['implementation']['required_instruments']) == set(expected)
                    for r in fp['original_input_refs'].values():
                        ctx.verified_path(r)  # Includes warnings; immutable PURE proves all original frames/details.
                    check = prepare_check(a, targets, details, a.sessions, request['constraints'], historical_admission=request['historical_admission'])
                    assert check['status'] == 'passed'
                else:
                    check = None
                assert json_value(check) == fp['actual_implementation_check']
                checks[key], prepared_by_direction[direction] = check, (targets, details)
            for label, target, cost, delay, withdrawal in a.account_jobs:
                assert withdrawal is False
                targets, details = prepared_by_direction[a.target_directions[target]]
                identity = json_value(runner.account_identity(a, targets, details, cost=cost, delay=delay, withdrawal=False))
                assert identity == ctx.pure_role(c, label)['prepared_native_identity']
            for suffix, cost, delay in (('', 1., 1), ('_cost', 4., 1), ('_delay', 1., 2)):
                identity = json_value(runner.account_identity(base, x['targets'], x['details'], cost=cost, delay=delay, withdrawal=False))
                assert identity == ctx.pure_role(c, 'base:candidate' + suffix)['prepared_native_identity']
            refs = [ctx.ref(__file__), ctx.ref(Path(ctx.__file__)), ctx.ref(ctx.SELECTION), c['input_link_ref'],
                *c['link'].values(), inp['source_values_adoption_ref'], inp['source_result_ref'], inp['source_archive_ref'], inp['pure_result_ref'],
                inp['pure_archive_ref'], inp['Parent_adoption_ref'], inp['current_representative_ref'],
                inp['process_guard_ref'], inp['inspected_process_receipt_ref'], inp['checkpoint_helper_ref'],
                c['frozen_ref'], c['cell']['request_ref'], c['frozen']['route_ref'], c['selection']['catalog_ref']]
            refs.append(ctx.ref(Path(before.__code__.co_filename)))
            refs.extend([c['pure']['source_fresh_input_ref'], c['pure_fresh']['current_representative_result_ref'],
                c['pure_fresh']['current_representative_archive_ref']])
            if firstproof:
                refs.append(firstproof)
            card[args.item]['history_refs'].extend(refs)
            pre.update(actual_implementation_checks=checks, original_Source_scope_refs=refs,
                no_new_rule_or_formula=True, actual_agent_reviews=0)
        RunStore(D).freeze('preflight.json', pre)
        RunStore(D).freeze('feasibility.json', card)
        gate = D / 'gate.json'
        write_json(gate, {'status': 'frozen_one_original_annual_full_comparison_STOP_after_material',
            'driver_ref': ctx.ref(__file__), 'item': args.item, 'cohort': args.cohort, 'candidate_id': chosen['candidate_id'],
            'window': chosen['window'], 'experiment_sha256': canonical_hash(request['experiment']), 'Source_version': 180,
            'before': inp['before'], 'request_ref': c['cell']['request_ref'], 'Parent_input_result_ref': c['link']['result_ref'],
            'current_representative_ref': inp['current_representative_ref'], 'Parent_adoption_ref': inp['Parent_adoption_ref'],
            'first_actual_economic_binding_ref': firstproof, 'pure_result_ref': inp['pure_result_ref'],
            'preflight_ref': ctx.ref(D / 'preflight.json'), 'feasibility_ref': ctx.ref(D / 'feasibility.json'),
            'original_role_mapping': a.research_policy['role_mapping'], 'native_jobs': a.account_jobs,
            'initial_cash': 50000, 'ordinary_Base_cache_reuse_only_if_exact_identity': True,
            'financial_kernel': 'existing quant_research.runner.run_campaign', 'automatic_retry': False,
            'automatic_next_job': False, 'automatic_economic_review': False, 'scientific_promotion': False})
        gate_back = Path(store.archive_root) / 'quant_research/period_readbacks' / ctx.B / (ctx.MONEY_NAME + '-gate') / args.item / args.cohort
        gate_back.parent.mkdir(parents=True, exist_ok=True)
        archive(store, [ctx.ref(gate), ctx.ref(D / 'preflight.json'), ctx.ref(D / 'feasibility.json'), *refs],
            gate_back, D / 'gate-archive.json', {'proof_ref': ctx.ref(gate), 'financial_calls': 0})
        assert checkpoint(*fresh()) == inp['before']
        assert not root.exists() and not material.exists()
        RunStore(root).freeze('preflight.json', pre)
        write_json(D / 'financial-campaign-started.json', {'UTC': datetime.now(timezone.utc).isoformat(),
            'gate_ref': ctx.ref(gate), 'automatic_retry': False})
        begun = True
        with Snapshot.reuse_scope(), (D / 'native.log').open('w', encoding='utf-8') as stream, redirect_stdout(stream), session.session_scope(ledger) as timer:
            with timer.stage('original_annual_AER_native_period', metadata={'item': args.item, 'cohort': args.cohort}):
                nt, nc = time.perf_counter(), time.process_time()
                runner.run_campaign(a, root, feasibility=card, account_cache=ctx.O / 'aer-native-account-cache')
                write_json(D / 'native-clock.json', {'wall_seconds': time.perf_counter() - nt,
                    'CPU_seconds': time.process_time() - nc, 'scope': 'one original complete annual campaign'})
        result_path = root / ctx.LANE / 'items' / args.item / 'result.json'
        result = read_json(result_path)
        aft = ledger.status()
        ab, _, av = session.load_session(ledger, state=aft['state'])
        comparison = next(s for s in ab['comparisons'] if s['comparison_id'] == result['delivery_comparison_id'])
        assert comparison['candidate_id'] == chosen['candidate_id'] and comparison['window'] == chosen['window']
        observed, eligible, _ = inspect_comparison(comparison, ab, aft['state'], ctx.P)
        assert eligible and observed['complete'] and not observed['errors']
        assert len(comparison['accounts']) == 12 and len(comparison['pairs']) == 9
        assert len({r['account_id'] for r in comparison['accounts'].values()}) == 9
        participation = {}
        for role, row in comparison['accounts'].items():
            assert row['identity'] == ctx.execution_identity(c, role)
            target = next((t for n, t, *_ in a.account_jobs if n == role), None)
            if target not in checks or checks[target] is None:
                continue
            books, _ = RunStore(comparison['account_root']).load_account(row['account_id'], row['identity'], required=True)
            participation[role] = inspect_participation(books, checks[target], row['identity']['delay'])
            assert participation[role]['status'] == 'passed'
        assert len(participation) == 6
        write_json(material / 'observed.json', observed)
        write_json(material / 'comparison-spec.json', comparison)
        write_json(material / 'original-role-implementation-participation.json', participation)
        summary = material / 'summary.json'
        write_json(summary, {'status': 'machine_material_complete_pending_actual_agent_read', 'item': args.item,
            'cohort': args.cohort, 'candidate_id': chosen['candidate_id'], 'window': chosen['window'],
            'comparison_id': comparison['comparison_id'], 'result_ref': ctx.ref(result_path),
            'observed_ref': ctx.ref(material / 'observed.json'), 'comparison_spec_ref': ctx.ref(material / 'comparison-spec.json'),
            'original_role_participation_ref': ctx.ref(material / 'original-role-implementation-participation.json'),
            'roles': 12, 'pairs': 9, 'complete': True, 'eligible': True, 'actual_agent_review_complete': False})
        trees = []
        for label, folder in (('raw', root), ('material', material)):
            bundle = store.freeze_tree(folder)
            back = Path(store.archive_root) / 'quant_research/period_readbacks' / ctx.B / ctx.MONEY_NAME / args.item / args.cohort / label
            assert not back.exists()
            store.restore_tree(bundle['sha256'], back)
            tree = read_json(store.resolve(bundle['sha256']))
            assert all(file_hash(back / name) == r['sha256'] for name, r in tree['files'].items())
            trees.append({'kind': label, 'archive': bundle, 'readback': str(back), 'files': len(tree['files']), 'full_SHA_passed': True})
        rp = D / 'result.json'
        write_json(rp, {'status': 'machine_material_complete_STOP_FOR_actual_agent_economic_review',
            'item': args.item, 'cohort': args.cohort, 'candidate_id': chosen['candidate_id'], 'window': chosen['window'],
            'comparison_id': comparison['comparison_id'], 'summary_ref': ctx.ref(summary), 'archives': trees,
            'operation_request_ref': c['operation']['request_ref'],
            'Source_version': 180, 'after': checkpoint(aft, ab, av), 'Parent_input_link_ref': c['input_link_ref'],
            'Parent_input_result_ref': c['link']['result_ref'], 'current_code': c['pure']['current_code'],
            'current_runtime': c['pure']['current_runtime'], 'actual_agent_reviews': 0, 'new_periods_officially_completed': 0,
            'automatic_next_job': False, 'scientific_promotion': False, 'production_change': False})
        cp = D / 'clock.json'
        write_json(cp, {'UTC': datetime.now(timezone.utc).isoformat(), 'wall_seconds_before_archive': time.perf_counter() - tick,
            'CPU_seconds': time.process_time() - cpu, 'human_seconds': None})
        tail = Path(store.archive_root) / 'quant_research/period_readbacks' / ctx.B / (ctx.MONEY_NAME + '-tail') / args.item / args.cohort
        tail.parent.mkdir(parents=True, exist_ok=True)
        archive(store, [ctx.ref(rp), ctx.ref(cp), ctx.ref(gate), ctx.ref(D / 'gate-archive.json'), ctx.ref(summary),
            ctx.ref(D / 'native-clock.json'), ctx.ref(D / 'native.log'), ctx.ref(D / 'financial-campaign-started.json'), *refs],
            tail, D / 'archive.json', {'proof_ref': ctx.ref(rp), 'actual_agent_reviews': 0})
        local = ctx.WG / 'reports' / ctx.B / 'native-AER-after24101-machine-links-20261013'
        write_json(local / f'{ctx.MONEY_NAME}-{args.item}-{args.cohort}-link.json',
            {'result_ref': ctx.ref(rp), 'archive_ref': ctx.ref(D / 'archive.json'), 'clock_ref': ctx.ref(cp)})
        print({'status': 'one_original_annual_archived_STOP_for_actual_read', 'item': args.item, 'cohort': args.cohort}, flush=True)
    except BaseException:
        write_json(D / 'failure.json', {'traceback': traceback.format_exc(), 'financial_campaign_begun': begun,
            'automatic_retry': False, 'partial_original_accounts_and_registered_comparison_preserved': True,
            'actual_agent_reviews': 0, 'new_periods_officially_completed': 0})
        write_json(D / 'failure-clock.json', {'wall_seconds': time.perf_counter() - tick, 'CPU_seconds': time.process_time() - cpu})
        raise


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    ctx.add_cli(p, '--parent-execute')
    args = p.parse_args()
    if not args.parent_execute:
        print('DEFAULT STOP: Parent actual PURE/representative/adoption/full checkpoint required; no calls.')
    else:
        ctx.require_cli(p, args)
        main(args)
