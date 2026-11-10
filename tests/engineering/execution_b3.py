"""B3 same-load measurement of the batch execution path on a frozen FSTA work package.

Each run is one fresh process: for every cohort it repeats batch-run's work on the
frozen production request (prepare, source observation, run_campaign) in an
independent NAS engineering root with its own empty account cache. No task ledger,
no central write and no production cache write. Every new account is compared
exactly with the production saved account of the same identity.

    python -B tests/engineering/execution_b3.py freeze --output ROOT/protocol.json --package W1 --item ITEM --cohort C ...
    python -B tests/engineering/execution_b3.py run --protocol ROOT/protocol.json --package W1 --label A1 [--profile]
"""
import argparse
import collections
import cProfile
import io
import json
import os
import pstats
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.contracts import environment_identity, runtime_identity, verify_ref
from quant_research.continuity.execution import prepare
from quant_research.runner import AccountWorkers, run_campaign
from quant_research_signal_runtime.observation import Guard, observe_process
from quant_research_signal_runtime.reporting import source_observation

RESEARCH = Path(r'\\fnos\backtesting_archive\quant_research\research\research-fsta-workflow-20261106')
PLAN = RESEARCH/'batch-period-identity'/'batch.json'


def ref(path):
    path = Path(path)
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def freeze_provider(destination):
    """Freeze the v41 batch input again under the current committed code, as batch-freeze does without a task."""
    import quant_research_signals.sector  # noqa: F401 - frozen functions must be loaded
    from quant_research_signal_runtime import adapter, provider as signal_provider
    from quant_research_signal_runtime.release import freeze_release, runtime_paths
    from quant_research_signals.model import SignalSpec
    destination = Path(destination)
    assert not destination.exists()
    plan = read_json(PLAN)
    config = read_json(verify_ref(plan['input_ref'], Path.cwd()))
    original = read_json(verify_ref(plan['provider_ref'], Path.cwd()))
    windows = read_json(verify_ref(original['config']['packet_ref'], Path.cwd()))['cohorts']
    view = adapter.read_inputs(config['references'], config['formats'], config['limitations'])
    binding = adapter.specification_identity(view, shared_preparation=True)
    specs = []
    for declaration in config['specifications']:
        declaration = dict(declaration)
        declaration['mechanism'] = signal_provider._function(declaration['mechanism'])
        declaration['preparation'] = signal_provider._function(declaration.get('preparation'))
        specs.append(SignalSpec(**declaration, **binding))
    paths = runtime_paths(Path.cwd()) | {Path(sys.modules[name].__file__) for name in binding['code_files']}
    release = freeze_release(Path.cwd(), paths)
    market_ref = config.get('market_ref')
    if market_ref is not None and 'bytes' not in market_ref:
        market_ref = signal_provider.reference(verify_ref(market_ref, Path.cwd()))
    # Engineering campaigns run offline, so account workers cannot recover a deleted local
    # reference from CAS. Point such a reference at main's byte-identical copy and record it.
    relocations = []
    source_refs = relocate_history({'history_refs': config['source_refs']}, relocations)['history_refs']
    destination.mkdir(parents=True)
    write_json(destination/'source-relocations.json', relocations)
    frozen = signal_provider.freeze(specs, view, snapshot_root=config['snapshot_root'], scope=config['scope'],
        destination=destination/'provider', source_refs=source_refs, cohorts=windows,
        required_instruments=config.get('required_instruments', ()), market_ref=market_ref, source_release=release)
    frozen['config'].update(config['base_config'])
    frozen.update(config['base_metadata'])
    RunStore(destination).freeze('provider.json', frozen)
    return ref(destination/'provider.json')


def freeze(output, package, item, cohorts, budget_seconds, provider_ref=None):
    output = Path(output)
    plan = read_json(PLAN)
    assert item in plan['item_ids']
    rows = []
    for cohort in cohorts:
        root = Path(plan['output_root'])/item/cohort
        rows.append({'item': item, 'cohort': cohort, 'request_ref': ref(root/'request.json'),
                     'feasibility_ref': ref(root/'feasibility.json')})
    protocol = read_json(output) if output.exists() else {
        'schema': 'b3_execution_protocol_v1', 'created_at': datetime.now(timezone.utc).isoformat(),
        'main_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
        'runtime_identity': runtime_identity(), 'environment_identity': environment_identity(),
        'plan_ref': ref(PLAN), 'production_account_cache': plan['account_cache'], 'packages': {}}
    if provider_ref is not None:
        assert protocol.get('provider_ref', provider_ref) == provider_ref, 'one protocol uses one provider'
        protocol['provider_ref'] = provider_ref
    assert package not in protocol['packages'], 'a frozen package is never replaced'
    protocol['packages'][package] = {'cohorts': rows, 'budget_seconds': budget_seconds}
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, protocol)
    return protocol


def relocate_history(card, relocations):
    """Point a history reference whose original worktree path was removed at main's byte-identical copy."""
    refs = []
    for item in card['history_refs']:
        path = Path(item['path'])
        if not path.is_file() and 'quant-research' in path.parts:
            copy = Path.cwd().joinpath(*path.parts[path.parts.index('quant-research')+1:])
            assert copy.is_file() and file_hash(copy) == item['sha256'], 'no byte-identical copy of history evidence'
            relocations.append({'original': item['path'], 'copy': str(copy), 'sha256': item['sha256']})
            item = {**item, 'path': str(copy)}
        refs.append(item)
    return {**card, 'history_refs': refs}


def stage_profile(root):
    stages, nested, results = collections.defaultdict(float), collections.defaultdict(float), collections.Counter()
    for events in Path(root).rglob('events*.jsonl'):  # events.jsonl without a task context
        rows = [json.loads(line) for line in events.read_text(encoding='utf-8').splitlines() if line.strip()]
        start = {row['span_id']: row for row in rows if row.get('phase') == 'started'}
        for row in rows:
            if row.get('phase') == 'completed' and row['span_id'] in start:
                begin = start[row['span_id']]
                seconds = (datetime.fromisoformat(row['at'])-datetime.fromisoformat(begin['at'])).total_seconds()
                (stages if begin.get('parent_span_id') is None else nested)[begin.get('stage')] += seconds
            if row.get('phase') == 'account_result':
                results[row.get('cache_origin')] += 1
    return {'top_level': dict(stages), 'nested': dict(nested), 'account_results': dict(results)}


def _signature(identity):
    return json.dumps([identity.get(key) for key in ('targets', 'cost', 'delay', 'withdrawal', 'decision_dates',
                                                    'account_window', 'initial_cash')], sort_keys=True)


def compare_accounts(cache, production_roots):
    """Match each new account to the production account of the same targets, costs and window.

    Account addresses differ by design (the v41 packet hash and the research-only
    implementation check enter the identity), so tables are compared through the
    existing representative comparison, which maps only verified account addresses.
    """
    from quant_research.continuity.representative import compare_account_tables
    production = {}
    for root in production_roots:
        for manifest_path in sorted((Path(root)/'accounts').glob('*/manifest.json')):
            production.setdefault(_signature(read_json(manifest_path)['identity']), (root, manifest_path.parent.name))
    exact, mismatched, unmatched, fields = 0, [], [], collections.Counter()
    for manifest_path in sorted((Path(cache)/'accounts').glob('*/manifest.json')):
        aid, identity = manifest_path.parent.name, read_json(manifest_path)['identity']
        match = production.get(_signature(identity))
        if match is None:
            unmatched.append(aid)
            continue
        root, pid = match
        original_identity = read_json(Path(root)/'accounts'/pid/'manifest.json')['identity']
        for key in set(identity) | set(original_identity):
            if identity.get(key) != original_identity.get(key):
                fields[key] += 1
        books, _ = RunStore(cache).load_account(aid, identity, required=True)
        original, _ = RunStore(root).load_account(pid, original_identity, required=True)
        try:
            compare_account_tables(books, original, account_id=aid, identity=identity,
                                   reference_id=pid, reference_identity=original_identity)
            exact += 1
        except (AssertionError, ValueError) as error:
            mismatched.append({'account_id': aid, 'production_id': pid, 'error': str(error)[:300]})
    return {'accounts': exact+len(mismatched)+len(unmatched), 'exact': exact, 'mismatched': mismatched,
            'unmatched': unmatched, 'identity_fields_differing': dict(fields)}


_TIMING_MUTEX = []


def exclusive_timing():
    """EP-7: one timing run per machine. A named mutex the OS releases when this process ends."""
    if sys.platform != 'win32' or _TIMING_MUTEX:
        return
    import ctypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, True, 'Local\\quant-research-b3-timing')
    if not handle or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        raise SystemExit('another B3 timing run is active on this machine; run timings one at a time')
    _TIMING_MUTEX.append(handle)


class W8Batch:
    """The engineering binding of the lane-neutral cohort batch: the frozen production request on the
    measured code with a declared engineering purpose (the research-only release, Base-binding and task
    guards do not run; the computation is the same and is checked exactly against production), and the
    descriptive comparison protocol as the research task sets it."""

    def __init__(self, provider, cohorts, root, cache, relocations, rows):
        self.provider, self.output, self.cache, self.relocations, self.rows = provider, root, cache, relocations, rows
        self.cohorts = {(row['item'], row['cohort']): row for row in cohorts}
        self._units = {}

    def verify(self):
        return None

    def root(self, key, spec):
        return self.output/key[0]/key[1]

    def unit(self, key):
        row = self.cohorts[key]
        started = time.perf_counter()
        frozen = read_json(verify_ref(row['request_ref'], Path.cwd()))
        card = relocate_history(read_json(verify_ref(row['feasibility_ref'], Path.cwd())), self.relocations)
        request = {**frozen['request'], 'runtime': runtime_identity(),
                   'mandate': {**frozen['request']['mandate'], 'purpose': 'engineering_fixture'}}
        candidate = json.loads(json.dumps(self.provider))
        candidate['config'].update(item_id=key[0], role='candidate', cohort=key[1])
        candidate['config'].pop('match_experiment', None)
        assert {k: v for k, v in candidate['config'].items() if k != 'packet_ref'} == \
            {k: v for k, v in frozen['provider']['config'].items() if k != 'packet_ref'}, 'candidate config differs from dispatch'
        self._units[key] = (candidate, request, card, started)
        return {'provider': candidate, 'request': request}, [candidate, request, str(Path.cwd()), 'candidate']

    def options(self, key, spec):
        return {'account_cache': str(self.cache), 'comparison_protocol': 'descriptive_comparison_v1',
                'engineering_fixture': True}

    def prepare(self, key, store):
        candidate, request, card, started = self._units.pop(key)
        prepared = prepare(candidate, request, Path.cwd(), role='candidate')
        assert not hasattr(prepared['adapter'], 'context'), 'engineering run must not carry a research context'
        observation = source_observation(prepared)
        self.rows.append({'item': key[0], 'cohort': key[1], 'prepare_seconds': time.perf_counter()-started,
                          'source_formations': observation['full_history_distinct_nonconstant_source_formations']})
        return prepared['adapter'], card


def run(protocol_path, package, label, profile, account_workers=2):
    # Since EP-8 (bed13ceeb) a campaign without explicit workers starts its own inside the engineering
    # offline scope. Those cannot restore evidence the frozen W8 inputs name in worktrees cleaned
    # since (some only inside frozen input files), so that mode fails on every cohort. Explicit
    # workers start before the scope, as batch-run's do (skeleton record section 7.3).
    assert account_workers >= 2, 'run W8 with explicit account workers (--account-workers 2); see record 7.3'
    exclusive_timing()
    try:
        from quant_research.adapters import placement
        placed = placement.apply()  # EP-1: both arms of a comparison run on the same core type
    except ImportError:  # code measured from before EP-1: the launcher pins the process instead
        placed = {'status': 'external_launcher_affinity', 'pid': os.getpid()}
    protocol = read_json(protocol_path)
    assert (runtime_identity(), environment_identity()) == (protocol['runtime_identity'], protocol['environment_identity'])
    work = protocol['packages'][package]
    root = Path(protocol_path).parent/label
    assert not root.exists(), 'each run uses a new directory and a cold engineering cache'
    root.mkdir()
    cache = root/'account-cache'
    rows, relocations, started, cpu = [], [], time.perf_counter(), time.process_time()
    profiler = cProfile.Profile() if profile else None
    plan = read_json(verify_ref(protocol['plan_ref'], Path.cwd()))
    # The v41 Base provider: same specifications and cohorts as the dispatch-time provider,
    # re-frozen after the period-label fix, so its runtime equals current main.
    provider = read_json(verify_ref(protocol.get('provider_ref') or plan['provider_ref'], Path.cwd()))
    packet = read_json(verify_ref(provider['config']['packet_ref'], Path.cwd()))
    guard = Guard(provider)
    guard.install()
    from quant_research.continuity import cohort_batch
    # Skeleton 3b-2: the cohorts run through the lane-neutral batch stage that batch-run uses, with
    # this engineering binding in place of FSTA's research binding.
    binding = W8Batch(provider, work['cohorts'], root, cache, relocations, rows)
    pending = [(row['item'], row['cohort']) for row in work['cohorts']]

    def campaign(adapter, cohort_root, **options):
        began = time.perf_counter()
        result = run_campaign(adapter, cohort_root, **options)
        rows[-1]['campaign_seconds'] = time.perf_counter()-began
        assert time.perf_counter()-started <= work['budget_seconds'], 'measurement budget exceeded'
        return result
    if profiler: profiler.enable()
    measured = cohort_batch.dispatch(pending, {}, binding, processes=account_workers,
                                     observe=lambda: observe_process(output=root/'observation.json'),
                                     budget_bytes=packet['scope']['process_tree_rss_bytes'],
                                     workers=AccountWorkers, campaign=campaign)
    if profiler: profiler.disable()
    wall, cpu_seconds = time.perf_counter()-started, time.process_time()-cpu
    result = {'label': label, 'package': package, 'profiled': profile, 'account_processes': account_workers,
              'placement': placed, 'wall_seconds': wall, 'parent_cpu_seconds': cpu_seconds,
              'excluded_from_timing': 'research-only release verification and central delivery registration',
              'history_relocations': relocations,
              'cohorts': rows, 'stages': stage_profile(root), 'measurement': measured,
              'old_tools_executions': len(guard.rejected),
              'exactness': compare_accounts(cache, [Path(plan['output_root'])/row['item']/row['cohort']/'_accounts'
                                                    for row in work['cohorts']]),
              'finished_at': datetime.now(timezone.utc).isoformat()}
    if profiler:
        profiler.dump_stats(root/'profile.pstats')
        text = io.StringIO()
        pstats.Stats(profiler, stream=text).sort_stats('cumulative').print_stats(45)
        (root/'profile-cumulative.txt').write_text(text.getvalue(), encoding='utf-8')
        text = io.StringIO()
        pstats.Stats(profiler, stream=text).sort_stats('tottime').print_stats(45)
        (root/'profile-tottime.txt').write_text(text.getvalue(), encoding='utf-8')
    write_json(root/'result.json', result)
    return {k: result[k] for k in ('label', 'wall_seconds', 'parent_cpu_seconds', 'cohorts', 'stages')} | {
        'exact': result['exactness']['exact'], 'accounts': result['exactness']['accounts'],
        'peak_rss': measured['peak_process_tree_rss_bytes'], 'placement': placed.get('status')}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    freezing = commands.add_parser('freeze')
    freezing.add_argument('--output', type=Path, required=True)
    freezing.add_argument('--package', required=True)
    freezing.add_argument('--item', required=True)
    freezing.add_argument('--cohort', action='append', required=True)
    freezing.add_argument('--budget-seconds', type=float, default=5400.)
    freezing.add_argument('--provider', type=Path, help='provider.json frozen under the measured code')
    providing = commands.add_parser('provider')
    providing.add_argument('--destination', type=Path, required=True)
    running = commands.add_parser('run')
    running.add_argument('--protocol', type=Path, required=True)
    running.add_argument('--package', required=True)
    running.add_argument('--label', required=True)
    running.add_argument('--profile', action='store_true')
    running.add_argument('--account-workers', type=int, default=2,
                         help='account processes per cohort, at least 2 (explicit workers; record 7.3)')
    args = parser.parse_args(argv)
    if args.command == 'provider':
        result = freeze_provider(args.destination)
    elif args.command == 'freeze':
        result = freeze(args.output, args.package, args.item, args.cohort, args.budget_seconds,
                        ref(args.provider) if args.provider else None)
        result = {'packages': result['packages'], 'main_commit': result['main_commit']}
    else:
        result = run(args.protocol, args.package, args.label, args.profile, args.account_workers)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
