"""Trend lane limited pilot (docs/research-framework/trend-pilot-20261108.md): TREND61 on the new path.

The oracle is round 61 as archived: each trial's request, accounts and evaluation restored by SHA
under ROOT/oracle/<trial>. Commands (run from the repository root, PYTHONPATH=src, PYTHONHASHSEED=0):

    freeze   --trial T --output DIR        frozen signal_trend providers for every role of trial T
    targets  --trial T --providers P --output FILE
                                           original providers (isolated, engineering) versus the new
                                           providers: targets, decisions, receipt, implementation, trace
    run      --trial T --arm A|B --output DIR [--providers P] [--processes 2]
                                           compute and evaluate one trial in a new engineering root;
                                           A = archived providers (tools bridge and engine), B = new
    compare  --trial T --run DIR           every role:variant account (8 tables) and the evaluation's
                                           comparisons and checks against the oracle, exact

No ledger, no central write, no production cache, no research task. A run holds the machine
timing mutex of execution_b3 and pins itself to performance cores (EP-1).
"""
import argparse
import copy
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from execution_b3 import exclusive_timing, stage_profile  # noqa: E402
from quant_research.adapters.storage import RunStore, read_json, write_json  # noqa: E402
from quant_research.continuity import execution  # noqa: E402
from quant_research.continuity.contracts import environment_identity, runtime_identity, verify_ref  # noqa: E402
from quant_research.core.experiment import canonical_hash  # noqa: E402
from quant_research_signal_runtime import adapter, trend_provider  # noqa: E402
from quant_research_signal_runtime.observation import observe_process  # noqa: E402
from quant_research_signals import trend  # noqa: E402
from quant_research_signals.model import SignalSpec  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108')
FORMATS = {'admission': {'format': 'json'}, 'runtime': {'format': 'json'}, 'quotes': {'format': 'parquet'},
           'events': {'format': 'json'}, 'calendar': {'format': 'json'}, 'event_proofs': {'format': 'json'}}
LIMITS = ('Original retained-vintage and exposed historical-window restrictions remain.',
          'Engineering pilot: TREND61 reproduction; the src engine has no execution admission yet.')
CLOCK = {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'}
SESSION_SELECTION = ('coloss_budget', 'path_jackknife', 'liquidity_recovery', 'gap_risk', 'close_vwap')
TABLES = trend_provider.BASE_TABLES


def oracle(trial):
    return ROOT/'oracle'/trial


def archived_request(trial):
    return read_json(oracle(trial)/'request.json')


def engineering_request(request, providers=None):
    """The archived request as an engineering fixture on the measured code; B swaps in new providers."""
    request = copy.deepcopy(request)
    request['mandate']['purpose'] = 'engineering_fixture'
    if providers is not None:
        request['trial']['candidate'] = providers['candidate']
        request['trial']['controls'] = {name: providers[name] for name in request['trial']['controls']}
        request['mandate']['benchmarks'][request['mandate']['target']] = providers['base']
    request['mandate_sha256'] = canonical_hash(request['mandate'])
    request['runtime'], request['environment'] = runtime_identity(), environment_identity()
    return request


def _reference(ref):
    return trend_provider.reference(verify_ref(ref, REPO))


def admitted_view(request):
    gate_ref = request['trial']['candidate']['config']['admission_ref']
    gate = read_json(verify_ref(gate_ref, REPO))
    runtime = read_json(verify_ref(gate['runtime_ref'], REPO))
    refs = {'admission': _reference(gate_ref), 'runtime': _reference(gate['runtime_ref']),
            **{name: _reference(runtime['sources'][name]) for name in ('quotes', 'events', 'calendar', 'event_proofs')}}
    return adapter.read_inputs(refs, FORMATS, LIMITS)


def role_specs(request, view):
    """One single-arm specification per role, named by the archived provider's model."""
    bound = adapter.specification_identity(view)
    providers = {'candidate': request['trial']['candidate'], **request['trial']['controls']}
    specs = {}
    for role, provider in providers.items():
        cfg = provider['config']
        params = {'arm': cfg['arm'], 'policy_config_sha256': canonical_hash(cfg),
                  'source_gate_sha256': cfg['admission_ref']['sha256']}
        model = cfg.get('model')
        if model in SESSION_SELECTION:
            mechanism = getattr(trend, model)  # one named round 61 rule per model
        elif model in ('breadth_gate', 'low_correlation'):
            mechanism = trend.cross_asset_gate
            params['model'] = model
        elif model in ('path_efficiency', 'relief_downside', 'relief_direction'):
            mechanism = trend.relative_path
            params['model'] = model
        elif model == 'correlation_budget':
            mechanism = trend.allocation
            params.update(model=model, trace=False, daily_parent=cfg.get('daily_parent', False))
        elif model is None:
            mechanism = trend.absolute_momentum
        else:
            raise ValueError('unsupported archived trend mechanism: '+str(model))
        preparation = {'symbols': cfg['symbols'], 'assets': request['constraints']['assets'],
                       'window': request['window'], 'initial_cash': request['execution']['initial_cash'], 'features': ()}
        specs[role] = SignalSpec(request['experiment'], mechanism, params, clock=CLOCK, roles=(cfg['arm'],),
                                 limitations=LIMITS, **bound, preparation=adapter.prepare_trend_inputs,
                                 preparation_parameters=preparation)
    return specs


def freeze(trial, output):
    request = archived_request(trial)
    view = admitted_view(request)
    specs = role_specs(request, view)
    base = request['mandate']['benchmarks'][request['mandate']['target']]['config']['base_accounts']
    base_accounts = {variant: {table: _reference(ref) for table, ref in tables.items()} for variant, tables in base.items()}
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': trend_provider.LANE, 'capability': 'weights',
             'account_model': 'trend_etf_cash', 'initial_cash': request['execution']['initial_cash'], 'concurrency': 2,
             'budget_basis': 'trend-pilot-20261108 section 4: 4 GiB process tree, 120 s per role preparation',
             'stop_rule': 'Any non-exact target, decision, receipt, implementation, account table or evaluation '
                          'comparison stops the path; no epsilon and no reselected trial.',
             'limitations': list(LIMITS), 'prepare_seconds': 120, 'process_tree_rss_bytes': 4*2**30,
             'max_rows': 400_000, 'max_sessions': 3000, 'max_definitions': 10}
    output = Path(output)
    providers = trend_provider.freeze(specs, view, scope=scope, destination=output/'provider',
                                      source_refs=[view.references['admission']], base_accounts=base_accounts)
    write_json(output/'providers.json', providers)
    return {'trial': trial, 'roles': sorted(providers), 'packet': providers['base']['config']['packet_ref']}


def _frames_equal(a, b):
    try:
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        return True
    except AssertionError as error:
        return str(error)[:300]


def targets(trial, providers_path, output):
    """A06: each role's original provider output against the new provider's, field by field."""
    request = engineering_request(archived_request(trial))
    providers = read_json(providers_path)
    new_request = engineering_request(archived_request(trial), providers)
    roles = {'candidate': (request['trial']['candidate'], providers['candidate']),
             **{name: (provider, providers[name]) for name, provider in request['trial']['controls'].items()},
             'base': (request['mandate']['benchmarks'][request['mandate']['target']], providers['base'])}
    result = {}
    for role, (old_provider, new_provider) in roles.items():
        old = execution.provider_call(old_provider, request, REPO)
        new = execution.provider_call(new_provider, new_request, REPO)
        (ot, od), (nt, nd) = (old['targets'], old['details']), (new['targets'], new['details'])
        row = {'targets': _frames_equal(nt, ot), 'decisions': bool(pd.DatetimeIndex(nd['decisions']).equals(
                   pd.DatetimeIndex(od['decisions']))), 'decision_mode': nd.get('decision_mode') == od.get('decision_mode'),
               'implementation': nd.get('implementation') == od.get('implementation'),
               'trace': (_frames_equal(nd['formation_trace'], od['formation_trace'])
                         if 'formation_trace' in od or 'formation_trace' in nd else 'absent in both')}
        if role == 'base':
            # The Base receipt names its own provider configuration; every other column must agree.
            keep = [c for c in od['receipt'].columns if c != 'policy_config_sha256']
            row['receipt'] = _frames_equal(nd['receipt'][keep], od['receipt'][keep])
            row['receipt_note'] = 'policy_config_sha256 names each provider configuration'
        else:
            row['receipt'] = _frames_equal(nd['receipt'], od['receipt'])
        row['exact'] = all(value is True or value == 'absent in both' for key, value in row.items()
                           if key not in ('receipt_note',))
        result[role] = row
    summary = {'schema': 'trend_pilot_targets_v1', 'trial': trial, 'roles': result,
               'exact': all(row['exact'] for row in result.values()),
               'code': {'runtime_sha256': canonical_hash(runtime_identity())},
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), summary)
    return {'trial': trial, 'exact': summary['exact'],
            'failed': {role: row for role, row in result.items() if not row['exact']}}


def run(trial, arm, output, providers_path=None, processes=2, budget_gib=None):
    exclusive_timing()
    from quant_research.adapters import placement
    from quant_research import runner
    placed = placement.apply()
    budget = runner.AccountWorkers.__init__.__kwdefaults__['budget']
    if processes != runner.ACCOUNT_PROCESSES_ALLOWED or budget_gib is not None:
        # Engineering only, to inform the B8 ruling: research keeps ACCOUNT_PROCESSES_ALLOWED and the
        # 4 GiB budget (record section 8.6). Only this timing process and its workers see the override.
        runner.ACCOUNT_PROCESSES_ALLOWED = processes
        if budget_gib is not None:
            budget = runner.AccountWorkers.__init__.__kwdefaults__['budget'] = int(budget_gib*2**30)
    output = Path(output)
    assert not output.exists(), 'each run uses a new directory and a cold engineering cache'
    assert arm in ('A', 'B') and (arm == 'A') == (providers_path is None), 'B needs the frozen new providers'
    request = engineering_request(archived_request(trial), read_json(providers_path) if providers_path else None)
    output.mkdir(parents=True)
    write_json(output/'request.json', request)
    started, cpu = time.perf_counter(), time.process_time()
    with observe_process(output=output/'observation.json') as measured:
        execution.compute(request, output, REPO)
        computed = time.perf_counter()
        evaluation = execution.evaluate(request, output, REPO)
        finished = time.perf_counter()
    write_json(output/'evaluation.json', evaluation)
    result = {'schema': 'trend_pilot_run_v1', 'trial': trial, 'arm': arm, 'code_root': str(Path(execution.__file__).parents[1]),
              'runtime_identity_sha256': canonical_hash(runtime_identity()), 'environment': environment_identity(),
              'placement': placed, 'processes_allowed': processes, 'budget_bytes': budget,
              'plans': plans(output), 'wall_seconds': finished-started,
              'compute_seconds': computed-started, 'evaluate_seconds': finished-computed,
              'parent_cpu_seconds': time.process_time()-cpu, 'stages': stage_profile(output), 'measurement': measured,
              'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', result)
    return {k: result[k] for k in ('trial', 'arm', 'wall_seconds', 'compute_seconds', 'evaluate_seconds')} | {
        'plans': {stage: plan['processes'] for stage, plan in result['plans'].items()},
        'peak_rss': measured['peak_process_tree_rss_bytes'], 'status': evaluation['status'],
        'placement': placed.get('status'), 'account_results': result['stages']['account_results']}


def plans(root):
    """The process plan each parallel stage recorded (compute's accounts, evaluate's audits)."""
    found = {}
    for line in (Path(root)/'events.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line) if line.strip() else {}
        if row.get('phase') == 'started' and row.get('stage') in ('parallel_accounts', 'parallel_audits'):
            found[row['stage']] = row['plan']
    return found


def compare(trial, run_root):
    """Every role:variant account's tables and the evaluation, exact against the archived round."""
    original, current = oracle(trial), Path(run_root)
    old_refs = read_json(original/'accounts.json')['accounts']
    new_refs = read_json(current/'accounts.json')['accounts']
    assert set(old_refs) == set(new_refs), 'account roles differ'
    old_store, new_store = RunStore(original), RunStore(current)
    accounts, exact = {}, 0
    for key in sorted(old_refs):
        old, _ = old_store.load_account(old_refs[key]['account_id'], old_refs[key]['identity'], required=True)
        new, _ = new_store.load_account(new_refs[key]['account_id'], new_refs[key]['identity'], required=True)
        row = {'tables': sorted(new) == sorted(old) == sorted(TABLES)}
        for table in TABLES:
            row[table] = _frames_equal(new[table], old[table]) if table in new and table in old else 'missing'
        row['exact'] = all(value is True for value in row.values())
        exact += row['exact']
        accounts[key] = row
    old_eval, new_eval = read_json(original/'evaluation.json'), read_json(current/'evaluation.json')
    evaluation = {name: new_eval[name] == old_eval[name] for name in ('status', 'checks', 'comparisons', 'inference')}
    evaluation['qualification_checks'] = new_eval['qualification'].get('checks') == old_eval['qualification'].get('checks')
    summary = {'schema': 'trend_pilot_compare_v1', 'trial': trial, 'run': str(current), 'accounts': accounts,
               'exact_accounts': exact, 'total_accounts': len(accounts), 'evaluation': evaluation,
               'exact': exact == len(accounts) and all(evaluation.values()),
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(current/'comparison.json', summary)
    return {'trial': trial, 'exact': summary['exact'], 'accounts': f'{exact}/{len(accounts)}', 'evaluation': evaluation,
            'failed': {key: row for key, row in accounts.items() if not row['exact']}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('freeze', 'targets', 'run', 'compare'):
        command = commands.add_parser(name)
        command.add_argument('--trial', required=True)
        if name in ('freeze', 'targets', 'run'):
            command.add_argument('--output', type=Path, required=True)
        if name in ('targets', 'run'):
            command.add_argument('--providers', type=Path, required=name == 'targets')
        if name == 'run':
            command.add_argument('--arm', choices=('A', 'B'), required=True)
            command.add_argument('--processes', type=int, default=2,
                                 help='most account processes, engineering only (research keeps the B8 limit)')
            command.add_argument('--budget-gib', type=float, help='engineering-only account memory budget')
        if name == 'compare':
            command.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'freeze':
        result = freeze(args.trial, args.output)
    elif args.command == 'targets':
        result = targets(args.trial, args.providers, args.output)
    elif args.command == 'run':
        result = run(args.trial, args.arm, args.output, args.providers, args.processes, args.budget_gib)
    else:
        result = compare(args.trial, args.run)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
