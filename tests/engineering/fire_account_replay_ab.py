"""Replay FIRE80's original funded books from the frozen targets and actual market."""
import argparse
import time
from pathlib import Path

import pandas as pd

from quant_research import runner
from quant_research.adapters import placement
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.implementation import inspect_participation
from quant_research.core.experiment import canonical_hash
from quant_research.core import admission
from quant_research.lanes import fire_reference
from quant_research.markets import book, cash_account
from quant_research_signal_runtime.fire_provider import SignalFire, Context
from quant_research_signal_runtime.observation import observe_process


def replay_cohort(entries, root):
    rows, visited = [], set()
    shared = account = None
    for spec in entries:
        plan = read_json(verify_ref(spec['plan_ref'], root))
        frozen_request = read_json(Path(spec['plan_ref']['path']).parent.parent/'request.json')
        provider = frozen_request['providers']['candidate']
        assert canonical_hash(provider) == plan['evaluation_inputs']['providers']['candidate']
        packet = read_json(verify_ref(provider['config']['packet_ref'], root))
        frozen = packet['cohorts'][provider['config']['cohort']]
        assert frozen['window'] == spec['window'] and not frozen.get('account_source')
        source = {k: frozen[k] for k in ('snapshot_root','snapshot_manifests','source_identities')}
        base = frozen['deployed_base']
        base_content = {}
        for name, value in base.items():
            if name.endswith('_ref'):
                path = verify_ref(value, root)
                assert 'bytes' not in value or path.stat().st_size == value['bytes']
                base_content[name] = value['sha256']
            else:
                base_content[name] = value
        source['deployed_base'] = base_content
        if shared is None:
            shared = source
            for ref in source['snapshot_manifests'].values():
                verify_ref(ref, root)
            ctx = Context(source['snapshot_root'], initial_cash=spec['initial_cash'])
            account = SignalFire(ctx, **spec['window'])
            assert account.sources == source['source_identities']
            account.sources['deployed_i9a3_targets'] = base['targets_ref']['sha256']
            account.session['deployed_i9a3_source'] = base['source_ref']['sha256']
            ctx.snapshot('stocks').frames.clear()
            ctx.objects.clear()
        assert shared == source
        store = RunStore(spec['account_root'])
        for role, original in spec['accounts'].items():
            aid, identity = original['account_id'], original['identity']
            if aid in visited:
                continue
            visited.add(aid)
            gold, manifest = store.load_account(aid, identity, required=True)
            targets, receipt = gold['frozen_targets'], gold['formation_receipt']
            assert canonical_hash(identity) == aid and account.sources == identity['sources']
            assert type(account).__name__ == identity['engine'] and account.is_fire == identity['fire']
            assert account.initial_cash == identity['initial_cash'] and account.session == identity['execution_session']
            assert account.account_window == identity['account_window'] and account.execution_units == identity['execution_units']
            assert runner.frame_identity(targets) == identity['targets']
            assert runner.frame_identity(receipt) == identity['formation_receipt']
            mode, = receipt.economic_policy.unique()
            assert mode in ('formation60','deployed_daily_carry')
            details = {'mode': mode, 'receipt': receipt}
            start, cpu = time.perf_counter(), time.process_time()
            got, audit = account.replay(targets, details, account_id=aid,
                                        **{k: identity[k] for k in ('cost','delay','withdrawal')})
            if identity.get('implementation_check'):
                audit['implementation'] = inspect_participation(got, identity['implementation_check'], identity['delay'])
            elapsed, cpu_seconds = time.perf_counter()-start, time.process_time()-cpu
            assert audit == manifest['audit'] and set(got) == set(gold) and len(got) == 9
            for name, frame in got.items():
                pd.testing.assert_frame_equal(frame, gold[name], check_exact=True,
                                              check_column_type=False if frame.shape == (0, 0) else 'equiv')
            rows.append(dict(item=spec['item_id'], role=role, account=aid, seconds=elapsed,
                             cpu=cpu_seconds, manifest=canonical_hash(manifest)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cohort', default='all')
    args = parser.parse_args()
    assert args.output.resolve().is_relative_to(Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-performance-20261118').resolve())
    assert not args.output.exists()
    root = Path.cwd()
    body = read_json(root/'artifacts/research-sessions/research-fire-dividend-decomposition-20261118/session.json')['record']
    assert len(body['comparisons']) == 40
    grouped = {}
    for spec in body['comparisons']:
        window = spec['window']
        name = 'continuous' if window['start'][:4] != window['end'][:4] else 'cash_start_'+window['start'][:4]
        grouped.setdefault(name, []).append(spec)
    assert len(grouped) == 8 and all(len(rows)==5 for rows in grouped.values())
    placed = placement.apply()
    rows = []
    with observe_process() as resources:
        for name, entries in grouped.items():
            if args.cohort not in (name, 'all'):
                continue
            group = replay_cohort(entries, root)
            rows.extend(group)
            write_json(args.output.parent/args.output.stem/(name+'.json'), group)
            print(name, len(group), sum(row['seconds'] for row in group), flush=True)
    assert rows and (args.cohort != 'all' or len(rows) == 547)
    assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes'] <= 8*2**30
    write_json(args.output, dict(rows=rows, placement=placed, resources=resources,
               seconds=sum(r['seconds'] for r in rows), cpu=sum(r['cpu'] for r in rows),
               code={m.__name__: file_hash(m.__file__) for m in (book,cash_account,fire_reference,admission)}))


if __name__ == '__main__':
    main()
