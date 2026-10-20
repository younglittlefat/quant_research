"""Parent-only saved 7-book numeric export. No replay, Central query or agent prose."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import time
import traceback
import native_after24203_money_context as ctx


def main(args):
    ctx.environment()
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
    from quant_research.continuity.contracts import canonical_hash
    from quant_research.continuity.execution import prepare
    from quant_research.continuity import session
    from quant_research import runner
    from archive_c112_and_adopt_c113 import archive
    from read_c1095_AER_finite_original_books_v4 import numeric

    c = ctx.load(args, 'saved_books_read')
    assert 'saved_books_read' in c['authorization']['authorized_modes']
    money_link_ref = {'path': args.machine_link, 'sha256': args.machine_link_sha256}
    money_link = ctx.read(money_link_ref)
    money, money_archive = ctx.read(money_link['result_ref']), ctx.read(money_link['archive_ref'])
    assert money['status'] == 'machine_material_complete_STOP_FOR_actual_agent_economic_review'
    assert money['Source_version'] == 180 and money_archive['status'] == 'passed'
    assert money_archive['proof_ref'] == money_link['result_ref']
    assert (money['item'], money['cohort'], money['candidate_id'], money['window']) == (
        args.item, args.cohort, c['selected']['candidate_id'], c['selected']['window'])
    assert money['Parent_input_result_ref'] == c['link']['result_ref']
    assert money['current_runtime'] == c['pure']['current_runtime'] and money['current_code'] == c['pure']['current_code']
    summary = ctx.read(money['summary_ref'])
    comparison, obs = ctx.read(summary['comparison_spec_ref']), ctx.read(summary['observed_ref'])
    assert summary['complete'] and summary['eligible'] and obs['complete'] and not obs['errors']
    assert comparison['candidate_id'] == c['selected']['candidate_id'] and comparison['window'] == c['selected']['window']
    assert comparison['comparison_id'] == money['comparison_id'] == summary['comparison_id']
    assert len(comparison['accounts']) == 12 and len(comparison['pairs']) == len(obs['comparisons']) == 9
    participation = ctx.read(summary['original_role_participation_ref'])
    assert len(participation) == 6 and all(p['status'] == 'passed' for p in participation.values())
    catalog = c['catalog']
    store = CentralStore()
    D = Path(store.archive_root) / 'quant_research/working' / ctx.B / ctx.READ_NAME / args.item / args.cohort
    assert not D.exists(), 'Preserve previous saved-book read/failure; no automatic retry.'
    D.mkdir(parents=True)
    tick, cpu = time.perf_counter(), time.process_time()
    try:
        with Snapshot.reuse_scope():
            c['guard']()
            base_prepared = prepare(c['provider'], c['request'], ctx.P, role='benchmark')
            assert list(base_prepared['targets'].columns) == catalog['codes']
            base = base_prepared['adapter']
            a = type(base)(c['route']['config'], c['selected']['window'], item_id=args.item, cohort=args.cohort)
            assert type(a).__name__ == 'PeriodAER' and a.initial_cash == 50000
            assert a.specs[0].to_dict() == c['request']['experiment']
            session.validate_representative(c['inputs']['current_representative_ref'], ctx.P, adapter=a)
            unique, rolemap = {}, {}
            evidence = [ctx.ref(args.machine_link), summary['observed_ref'], summary['comparison_spec_ref'],
                summary['original_role_participation_ref'], summary['result_ref']]
            for role, row in comparison['accounts'].items():
                identity, aid = row['identity'], row['account_id']
                assert identity == ctx.execution_identity(c, role) and canonical_hash(identity) == aid
                assert identity['initial_cash'] == 50000 and identity['withdrawal'] is False
                rolemap[role] = aid
                if aid in unique:
                    assert unique[aid]['identity'] == identity
                    continue
                books, manifest = RunStore(comparison['account_root']).load_account(aid, identity, required=True)
                assert set(books) == set(a.account_tables) and len(books) == 7
                assert manifest['audit']['status'] == manifest['audit']['sources']['status'] == 'passed'
                assert identity['sources'] == a.sources and len(identity['computation_files']) == 8
                folder = Path(comparison['account_root']) / 'accounts' / aid
                raw_refs = [ctx.ref(folder / 'manifest.json'), *[ctx.ref(folder / t['file']) for t in manifest['tables'].values()]]
                numbers = numeric(books, identity, a)
                assert numbers['metrics'] == obs['period_analysis'][role]['periods']['continuous']['metrics']
                np = D / (aid + '-numeric.json')
                write_json(np, json_value(numbers))
                unique[aid] = {'manifest_ref': ctx.ref(folder / 'manifest.json'), 'identity': identity,
                    'numeric_ref': ctx.ref(np), 'raw_seven_table_refs': raw_refs[1:]}
                evidence.extend([*raw_refs, ctx.ref(np)])
            assert len(unique) == 9 and len(rolemap) == 12
            original_stages = {role: {k: v for k, v in p['periods'].items() if k.startswith('regime_')}
                for role, p in obs['period_analysis'].items()}
            assert set(original_stages) == set(rolemap) and all(original_stages.values())
            stages = D / 'original-fixed-market-stages.json'
            write_json(stages, {'source_observed_ref': summary['observed_ref'], 'full_original_role_stages': original_stages,
                'short_or_null_stage_metrics_preserved': True, 'calendar_quarters_are_not_market_stages': True})
            evidence.append(ctx.ref(stages))
            native = ctx.read(summary['result_ref'])
            preflight_ref = ctx.ref(Path(money_link['result_ref']['path']).parent / 'preflight.json')
            rp = D / 'result.json'
            write_json(rp, json_value({'status': 'passed_saved_original_books_numerical_material_PENDING_actual_agent_read',
                'item': args.item, 'cohort': args.cohort, 'candidate_id': comparison['candidate_id'],
                'window': comparison['window'], 'comparison_id': comparison['comparison_id'], 'Source_version': 180,
                'operation_request_ref': c['operation']['request_ref'],
                'operation_process_guard_ref': c['operation']['request']['operation_process_guard_ref'],
                'operation_process_receipt_ref': c['operation']['request']['operation_process_receipt_ref'],
                'machine_link_ref': ctx.ref(args.machine_link), 'summary_ref': money['summary_ref'],
                'Parent_input_ref': c['link']['result_ref'], 'request_ref': c['cell']['request_ref'],
                'original_definition': catalog['items'][args.item], 'unique_accounts': unique, 'role_to_account': rolemap,
                'unique_account_count': 9, 'role_count': 12, 'pair_count': 9, 'all_pairs': obs['comparisons'],
                'all_role_summaries': obs['account_summary']['roles'], 'original_fixed_market_stages_ref': ctx.ref(stages),
                'full_original_period_analysis_ref': summary['observed_ref'], 'original_participation': participation,
                'preflight_ref': preflight_ref, 'preflight': ctx.read(preflight_ref),
                'inference': native['inference'], 'qualification': native['qualification'], 'seven_table_original_refs': evidence,
                'full_numeric_cash_NAV_orders_quantity_prices_fees_rights_ADV_bridges_passed': True,
                'actual_agent_review_complete': False, 'six_field_review_generated': False, 'actual_agent_reviews': 0,
                'financial_calls': 0, 'research_ledger_writes': 0, 'Source_changes': 0, 'new_periods_officially_completed': 0,
                'scientific_promotion': False, 'production_change': False}))
        clock = D / 'clock.json'
        write_json(clock, {'UTC': datetime.now(timezone.utc).isoformat(), 'wall_seconds_before_archive': time.perf_counter() - tick,
            'CPU_seconds': time.process_time() - cpu, 'human_seconds': None, 'financial_calls': 0})
        refs = [ctx.ref(rp), ctx.ref(clock), ctx.ref(__file__), ctx.ref(Path(ctx.__file__)), ctx.ref(Path(numeric.__code__.co_filename)),
            ctx.ref(ctx.SELECTION), c['input_link_ref'], *c['link'].values(), *money_link.values(),
            c['inputs']['source_values_adoption_ref'], c['inputs']['pure_result_ref'], c['inputs']['pure_archive_ref'], c['inputs']['Parent_adoption_ref'],
            c['inputs']['current_representative_ref'], c['inputs']['process_guard_ref'], c['inputs']['inspected_process_receipt_ref'],
            c['selection']['catalog_ref'], preflight_ref, *ctx.operation_evidence(c['operation']), *evidence]
        back = Path(store.archive_root) / 'quant_research/period_readbacks' / ctx.B / ctx.READ_NAME / args.item / args.cohort
        back.parent.mkdir(parents=True, exist_ok=True)
        archive(store, refs, back, D / 'archive.json', {'proof_ref': ctx.ref(rp), 'actual_agent_reviews': 0, 'financial_calls': 0})
        local = ctx.WG / 'reports' / ctx.B / 'native-AER-after24203-reviews-20261014'
        write_json(local / f'{ctx.READ_NAME}-{args.item}-{args.cohort}-link.json',
            {'result_ref': ctx.ref(rp), 'archive_ref': ctx.ref(D / 'archive.json'), 'clock_ref': ctx.ref(clock)})
        print({'status': 'saved_original_books_archived_PENDING_actual_agent_read', 'item': args.item, 'cohort': args.cohort}, flush=True)
    except BaseException:
        write_json(D / 'failure.json', {'traceback': traceback.format_exc(), 'financial_calls': 0,
            'actual_agent_reviews': 0, 'six_field_review_generated': False, 'automatic_retry': False})
        raise


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    ctx.add_cli(p, '--parent-read')
    p.add_argument('--machine-link')
    p.add_argument('--machine-link-sha256')
    args = p.parse_args()
    if not args.parent_read:
        print('DEFAULT STOP: saved-book numerical export only after Parent actual money; no calls.')
    else:
        ctx.require_cli(p, args)
        if not args.machine_link or not args.machine_link_sha256:
            p.error('Actual machine link and exact SHA required; no calls.')
        main(args)
