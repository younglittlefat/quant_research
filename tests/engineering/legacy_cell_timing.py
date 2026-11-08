"""Same-load timing of one legacy-provider cell (EMN, trend, FIRE, AER) on the code PYTHONPATH selects.

execution_b3 times frozen signal-runtime work packages (FSTA). The other lanes still run frozen
legacy providers, so their cell is fixed by the lane's saved representative preparation: its
provider and request. One fresh process prepares once and replays every account job of the
lane's campaign into a new NAS engineering directory with an empty account cache. No ledger,
no central write, no production cache.

Legacy adapters always carry a data ``context``, which run_campaign takes for a research task,
so this entry repeats the campaign's per-item account work instead: targets for every direction,
adapter preflight, the account jobs (the adapter's own, else the runner default), each through
execute_account inside the scopes run_campaign opens on the measured code (EP-4's event journals
and ordered background verification exist only after EP). Research-only work (plan, delivery
registration, implementation check, Base pairing) is excluded on both code versions.

Run it once per code version, one at a time (it holds the same machine mutex as execution_b3):
for example a pre-EP src extracted with ``git archive`` and the current src, each with its own
PYTHONPATH and the lane's registered environment. Code from before EP-1 has no placement module;
launch it with the performance-core affinity mask and the result records the external launcher.
``compare`` checks every account of a run exactly against another run or saved books, matched by
targets, costs and window as in execution_b3 (account addresses may differ by changed code files).

    python -B tests/engineering/legacy_cell_timing.py run --preparation PREP.json --role ROLE --output ROOT/LABEL
    python -B tests/engineering/legacy_cell_timing.py compare --run ROOT/LABEL --against ROOT/OTHER/account-cache
"""
import argparse
import json
import os
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import quant_research  # noqa: E402
from execution_b3 import compare_accounts, exclusive_timing, stage_profile  # noqa: E402
from quant_research import runner  # noqa: E402
from quant_research.adapters.storage import RunStore, Snapshot, read_json, write_json  # noqa: E402
from quant_research.continuity.contracts import environment_identity, runtime_identity, verify_ref  # noqa: E402
from quant_research.continuity.execution import prepare  # noqa: E402
from quant_research.core.experiment import canonical_hash  # noqa: E402
from quant_research_signal_runtime.observation import observe_process  # noqa: E402

# runner._run_campaign's default jobs for an adapter without its own account_jobs.
DEFAULT_JOBS = [('candidate', 'candidate', 1., 1, False), ('control', 'control', 1., 1, False),
                ('reverse', 'reverse', 1., 1, False), ('candidate_cost', 'candidate', 2., 1, False),
                ('control_cost', 'control', 2., 1, False), ('candidate_delay', 'candidate', 1., 2, False),
                ('control_delay', 'control', 1., 2, False)]
FIRE_JOBS = [('candidate_withdrawal', 'candidate', 1., 1, True), ('control_withdrawal', 'control', 1., 1, True),
             ('candidate_withdrawal_cost', 'candidate', 2., 1, True), ('control_withdrawal_cost', 'control', 2., 1, True)]


def _campaign_scopes(stack):
    """The scopes run_campaign opens on the measured code; returns its verification queue, if any."""
    opened = []
    try:
        from quant_research.adapters.storage import event_streams
        stack.enter_context(event_streams())
        opened.append('event_streams')
    except ImportError:
        pass
    verification = None
    if hasattr(runner, '_verification_scope'):
        verification = stack.enter_context(runner._verification_scope(True))
        opened.append('background_verification')
    return verification, opened


def _accounts(adapter, root, verification, workers=None):
    """As runner._run_campaign per item, without the research-only steps.

    With ``workers`` (EP-8, code after EP phase 2) the item's pending accounts are replayed in the
    planned processes first, exactly as the campaign does, then written one by one."""
    jobs = getattr(adapter, 'account_jobs', None) or DEFAULT_JOBS+(FIRE_JOBS if adapter.is_fire else [])
    directions = getattr(adapter, 'target_directions', {'candidate': 1, 'control': 0, 'reverse': -1})
    store, cache, rows = RunStore(root/'campaign'), RunStore(root/'account-cache'), []
    computation_files = runner.computation_identity(adapter)
    for experiment, key in zip(adapter.specs, adapter.keys):
        with store.timed('target_preflight', item=experiment.item_id):
            target_sets = {name: adapter.targets(key, direction) for name, direction in directions.items()}
        for targets, details in target_sets.values():
            adapter.preflight(targets, details)
        planned = []
        for role, target_key, cost, delay, withdrawal in jobs:
            targets, details = target_sets[target_key]
            identity = runner.account_identity(adapter, targets, details, cost=cost, delay=delay,
                                               withdrawal=withdrawal, computation_files=computation_files)
            planned.append((role, targets, details, cost, delay, withdrawal, identity, canonical_hash(identity)))
        precomputed = {}
        if workers is not None:
            pending, seen = [], set()
            for role, targets, details, cost, delay, withdrawal, identity, account_id in planned:
                if account_id in seen or (cache.root/'accounts'/account_id/'manifest.json').exists():
                    continue
                seen.add(account_id)
                pending.append({'account_id': account_id, 'identity': identity, 'targets': targets, 'details': details,
                                'cost': cost, 'delay': delay, 'withdrawal': withdrawal})
            if len(pending) > 1 and (processes := workers.plan(len(pending))) > 1:
                with store.timed('parallel_accounts', item=experiment.item_id, accounts=len(pending),
                                 processes=processes, plan=workers.plan_record):
                    precomputed = runner.compute_accounts_parallel(adapter, pending, workers)
        for role, targets, details, cost, delay, withdrawal, identity, account_id in planned:
            with store.timed('account', item=experiment.item_id, role=role, account_id=account_id):
                runner.execute_account(adapter, cache, store, account_id, identity, targets, details, cost=cost,
                    delay=delay, withdrawal=withdrawal, **({'verification': verification} if verification else {}),
                    **({'precomputed': precomputed.pop(account_id)} if account_id in precomputed else {}))
            rows.append({'item': experiment.item_id, 'role': role, 'account_id': account_id})
    return rows


SUBSTITUTIONS = {
    # Engineering only: the frozen trend bridge loads tools/trend_account.py by SHA. This replaces
    # that engine object in the parent and every worker with markets/trend_account.py, the EP phase 2
    # engine exact against it, to measure what a provider bound to the new engine would gain. The
    # account identities still name the frozen engine, so these books are never research evidence.
    'trend-src': 'quant_research.markets.trend_account',
}


def _substitute(adapter, substitution):
    import importlib
    adapter.engine = importlib.import_module(SUBSTITUTIONS[substitution])


def _substituting_worker_init(spec, substitution):
    runner._account_worker_init(spec)
    if 'adapter' in runner._ACCOUNT_WORKER:
        _substitute(runner._ACCOUNT_WORKER['adapter'], substitution)


def run(preparation, role, output, preload=None, processes=1, substitution=None):
    exclusive_timing()
    try:
        from quant_research.adapters import placement
        placed = placement.apply()
    except ImportError:  # code from before EP-1: the launcher pins the process instead
        placed = {'status': 'external_launcher_affinity', 'pid': os.getpid()}
    output = Path(output)
    assert not output.exists(), 'each run uses a new directory and a cold engineering cache'
    if preload:
        __import__(preload)
    prep = read_json(preparation)
    provider = read_json(verify_ref(prep['provider_ref'], Path.cwd()))
    saved = read_json(verify_ref(prep['request_ref'], Path.cwd()))
    output.mkdir(parents=True)
    # The saved request on the measured code; nothing else changes.
    request = {**saved, 'runtime': runtime_identity()}
    started, cpu = time.perf_counter(), time.process_time()
    with observe_process(output=output/'observation.json') as measured:
        with Snapshot.reuse_scope():
            prepared = prepare(provider, request, Path.cwd(), role=role)
            if substitution:
                _substitute(prepared['adapter'], substitution)
            prepared_at = time.perf_counter()
            workers = None
            with ExitStack() as stack:
                verification, scopes = _campaign_scopes(stack)
                if processes > 1:  # the most processes allowed; the plan may choose fewer (record section 8.6)
                    spec = prepared['adapter'].prepare_spec
                    workers = stack.enter_context(runner.AccountWorkers(processes, start=False, **(
                        {'initializer': _substituting_worker_init, 'initargs': (tuple(spec), substitution)}
                        if substitution else {'spec': spec})))
                accounts = _accounts(prepared['adapter'], output, verification, workers)
            finished = time.perf_counter()  # queued background checks finish before the scope closes
        del prepared
    result = {'schema': 'legacy_cell_timing_v1', 'lane': saved['lane'], 'window': saved['window'],
              'preparation': str(preparation), 'role': role, 'code_root': str(Path(quant_research.__file__).parent),
              'runtime_identity_sha256': canonical_hash(runtime_identity()), 'environment': environment_identity(),
              'placement': placed, 'campaign_scopes': scopes, 'accounts': accounts,
              'processes_allowed': processes, 'process_plan': workers.plan_record if workers is not None else None,
              'engine_substitution': substitution and {'name': substitution, 'module': SUBSTITUTIONS[substitution],
                                                       'scope': 'engineering only; identities name the frozen engine'},
              'wall_seconds': finished-started, 'prepare_seconds': prepared_at-started,
              'campaign_seconds': finished-prepared_at, 'parent_cpu_seconds': time.process_time()-cpu,
              'stages': stage_profile(output), 'measurement': measured,
              'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', result)
    return {k: result[k] for k in ('lane', 'wall_seconds', 'prepare_seconds', 'campaign_seconds', 'code_root',
                                   'campaign_scopes')} | {
        'accounts': len(accounts), 'account_results': result['stages']['account_results'],
        'peak_rss': measured['peak_process_tree_rss_bytes'], 'placement': placed.get('status')}


def compare(run_root, against):
    result = compare_accounts(Path(run_root)/'account-cache', [Path(path) for path in against])
    write_json(Path(run_root)/('comparison-'+canonical_hash([str(p) for p in against])[:12]+'.json'),
               {'against': [str(p) for p in against], **result})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    running = commands.add_parser('run')
    running.add_argument('--preparation', type=Path, required=True, help='saved representative preparation result.json')
    running.add_argument('--role', required=True, help='prepare role the saved representative used')
    running.add_argument('--output', type=Path, required=True)
    running.add_argument('--preload', help='module a frozen provider needs loaded first')
    running.add_argument('--substitute', choices=sorted(SUBSTITUTIONS), help='engineering-only engine substitution')
    running.add_argument('--processes', type=int, default=1,
                         help='most account processes, the parent included (EP-8; code after EP phase 2)')
    comparing = commands.add_parser('compare')
    comparing.add_argument('--run', type=Path, required=True)
    comparing.add_argument('--against', type=Path, action='append', required=True,
                           help='a root holding accounts/<id>/manifest.json, e.g. another run\'s account-cache')
    args = parser.parse_args(argv)
    if args.command == 'run':
        result = run(args.preparation, args.role, args.output, args.preload, args.processes, args.substitute)
    else:
        result = compare(args.run, args.against)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
