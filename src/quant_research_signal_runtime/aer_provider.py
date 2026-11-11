"""Frozen AER signal roles and the actual deployed daily Base on the native ETF account."""
from dataclasses import asdict
import json
import math
from pathlib import Path
import shutil
import sys
import time

import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash
from quant_research.continuity.contracts import environment_identity, require, runtime_identity, verify_ref
from quant_research.core.experiment import Experiment, canonical_hash
from quant_research.core.aer_evaluation import ACCOUNT_TABLES
from quant_research.lanes import aer_actual
from quant_research.lanes.capital import initial_cash_for
from quant_research_signal_runtime import adapter
from quant_research_signals import model


LANE = 'adaptive_etf_rotation'
SCHEMA = 'signal_aer_provider_v1'


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'AER reference bytes missing or changed')
    return json.loads(path.read_bytes())


def _function(name):
    if name is None:
        return None
    module, function = name.rsplit('.', 1)
    require((module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter')
            and module in sys.modules, 'signal function must be in a loaded frozen signal module')
    value = getattr(sys.modules[module], function, None)
    require(callable(value) and value.__module__ == module and value.__qualname__ == function,
            'signal function declaration differs')
    return value


def specification(body):
    body = dict(body)
    for key in ('mechanism', 'preparation'):
        body[key] = _function(body.get(key))
    for key in ('roles', 'limitations'):
        body[key] = tuple(body[key])
    return model.SignalSpec(**body)


def _scope(scope):
    require(scope.get('rule') == 'signal_limited_adoption_v1' and scope.get('lane') == LANE
            and scope.get('capability') == 'weights' and scope.get('account_model') == 'aer_actual_daily_etf',
            'unsupported AER adoption scope')
    require(scope.get('initial_cash') == initial_cash_for(LANE), 'AER capital differs from lane settings')
    require(scope.get('concurrency') in (1, 2), 'AER scope runs one or two account processes')
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'scope needs resource basis, stop rule and source limitations')
    for key in ('prepare_seconds', 'task_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'finite positive adoption budget required', field=key)
    return scope


def _references(value):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            yield value
        else:
            for child in value.values():
                yield from _references(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            yield from _references(child)


def _unique(refs):
    return list({(ref['path'], ref['sha256']): ref for ref in refs}.values())


def _body(spec):
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        function = getattr(spec, key)
        body[key] = function.__module__+'.'+function.__qualname__ if function else None
    return body


def _quote_subset(actual, expected):
    """An admitted history may be a strict dated subset of the execution snapshot."""
    actual, expected = actual.copy(), expected.copy()
    for frame in (actual, expected):
        frame.trade_date = pd.to_datetime(frame.trade_date)
        require(not frame.duplicated(['trade_date', 'ts_code']).any(), 'AER quote source has duplicate keys')
    actual, expected = (frame.set_index(['trade_date', 'ts_code']) for frame in (actual, expected))
    require(set(actual.columns) <= set(expected.columns) and actual.index.isin(expected.index).all(),
            'AER signal quote keys or fields leave the execution snapshot')
    pd.testing.assert_frame_equal(actual, expected.loc[actual.index, actual.columns], check_exact=True)


def freeze(cohorts, *, scope, destination, source_refs, source_release=None, execution_admission_ref=None,
           workspace=None):
    """Freeze cohort -> {view, specs, base_config, window}, returning cohort -> role -> provider.

    Each public role maps to one single-arm SignalSpec. ``base_config`` is the original
    aer_actual configuration, including the true physical-prefix stream and official calendar.
    The caller supplies each empty-start cohort's own window and inputs. This performs no
    signal calculation, account replay, source admission or research registration.
    """
    _scope(scope)
    workspace = Path(workspace or Path.cwd())
    require(cohorts and source_refs, 'AER freeze needs cohorts and source evidence')
    roles, code_files, windows, frozen = None, None, [], {}
    for name, cohort in cohorts.items():
        specs, view = dict(cohort['specs']), cohort['view']
        require(specs and 'candidate' in specs and 'base' not in specs and len(specs) <= scope['max_definitions'],
                'AER roles need a candidate and no reserved Base name', cohort=name)
        require(roles is None or set(specs) == roles, 'cohorts differ in AER roles', cohort=name)
        roles = set(specs)
        require({'base', 'returns', 'observed'} <= set(view.references), 'AER Base and risk inputs missing')
        for role, spec in specs.items():
            require(len(spec.roles) == 1 and spec.definition['lane'] == LANE and spec.capability == 'weights',
                    'each AER role needs one declared weight arm', role=role)
            require(code_files is None or spec.code_files == code_files, 'AER signal code differs between roles')
            code_files = spec.code_files
            experiment = Experiment(**spec.definition)
            require(spec.clock.get('timezone') == 'Asia/Shanghai' and
                    spec.clock.get('information_cutoff') == '23:59' and spec.clock.get('execution') == 'T+1'
                    and experiment.timezone == 'Asia/Shanghai' and experiment.decision_time == '23:59'
                    and experiment.execution_time == '09:30',
                    'AER signal clock differs from the actual daily Base and source visibility rule')
            prepared = spec.input_hashes['prepared_values']
            adapter._validate_spec(spec, view, environment_identity(), adapter.input_fingerprint(view.values,
                version=prepared.split(':')[0] if ':' in prepared else 'legacy'))
            adapter.verify_code(spec.code_files, spec.mechanism)
            require(spec.preparation is not None and spec.preparation_parameters.get('window') == cohort['window'],
                    'AER signal preparation must name its exact cohort', role=role)
        base_config = dict(cohort['base_config'])
        snapshot = Snapshot(workspace/base_config['snapshot_root'])
        require(snapshot.identity == base_config['snapshot_identity'], 'AER execution snapshot changed')
        for quote_name, table in (('quotes', 'etf_quotes'), ('base_quotes', 'base_quotes')):
            if quote_name in view.references:
                _quote_subset(view.values[quote_name], snapshot.table(table))
        refs = [*view.references.values(), *_references(base_config), reference(snapshot.root/'manifest.json')]
        refs.extend(reference(snapshot.root/entry['file']) for entry in snapshot.manifest['entries'].values())
        refs = _unique(refs)
        for ref in refs:
            verify_ref(ref, workspace)
        window = cohort['window']
        windows.append(window)
        frozen[name] = {'window': window, 'references': view.references, 'formats': view.values['_input_formats'],
            'limitations': list(view.limitations), 'roles': {role: _body(spec) for role, spec in specs.items()},
            'base_config': base_config, 'dependencies': refs}
    require(len({json.dumps(window, sort_keys=True) for window in windows}) == len(windows),
            'AER cohort windows must be distinct')
    for ref in [*source_refs, *([execution_admission_ref] if execution_admission_ref is not None else [])]:
        verify_ref(ref, workspace)
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen provider destination already exists')
    destination.mkdir(parents=True)
    mappings = {}
    for name, digest in code_files.items():
        if not name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            continue
        source = Path(sys.modules[name].__file__)
        require(file_hash(source) == digest, 'AER signal changed during freeze')
        target = destination/'src'/Path(*name.split('.'))
        target = target/'__init__.py' if hasattr(sys.modules[name], '__path__') else target.with_suffix('.py')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    packet = {'schema': SCHEMA, 'scope': scope, 'cohorts': frozen, 'source_refs': source_refs,
        'runtime': runtime_identity(), 'environment': environment_identity(),
        'source_release': source_release, 'execution_admission_ref': execution_admission_ref}
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    packet_ref = reference(path)
    providers = {}
    for name, cohort in frozen.items():
        dependencies = _unique([*mappings.values(), packet_ref, *cohort['dependencies'], *source_refs,
                               *([execution_admission_ref] if execution_admission_ref is not None else [])])
        providers[name] = {role: {'entrypoint': reference(entry), 'function': 'prepare', 'dependency_mode': 'frozen',
            'dependency_modules': mappings, 'dependencies': dependencies,
            'config': {'packet_ref': packet_ref, 'cohort': name, 'role': role}}
            for role in [*sorted(roles, key=lambda r: (r != 'candidate', r)), 'base']}
    return providers


def freeze_declaration(config, *, workspace, destination):
    from quant_research_signal_runtime.declarations import signal_cohorts
    cohorts = signal_cohorts(config, workspace)
    providers = freeze(cohorts, scope=config['scope'], destination=destination, source_refs=config['source_refs'],
        source_release=config.get('source_release'), execution_admission_ref=config.get('execution_admission_ref'),
        workspace=workspace)
    return {'providers': providers, 'scope': config['scope']}


def _verify_research(packet, request):
    mandate = request['mandate']
    base = mandate['benchmarks'][mandate['target']]
    require(base.get('function') == 'prepare' and base['entrypoint']['sha256'] == file_hash(__file__)
            and base['config'].get('role') == 'base' and
            base['config'].get('packet_ref') == request['config']['packet_ref'] and
            base['config'].get('cohort') == request['config']['cohort'],
            'formal AER Base must use this frozen provider and cohort')
    require(packet.get('execution_admission_ref'), 'AER public provider needs an execution admission')
    admission = _read(packet['execution_admission_ref'], request['workspace'])
    require(admission.get('status') == 'passed' and admission.get('runtime') == packet['runtime']
            and admission.get('provider_sha256') == file_hash(__file__),
            'AER admission does not cover the actual provider and runtime')
    from quant_research_signal_runtime.release import runtime_paths, verify_release
    sources = {'src/quant_research_signal_runtime/aer_provider.py': __file__}
    for name in next(iter(next(iter(packet['cohorts'].values()))['roles'].values()))['code_files']:
        if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            module = sys.modules[name]
            relative = 'src/'+name.replace('.', '/')+('/__init__.py' if hasattr(module, '__path__') else '.py')
            sources[relative] = module.__file__
    verify_release(packet.get('source_release') or {}, request['workspace'], frozen_sources=sources,
        required_paths=runtime_paths(request['workspace']) | {Path(request['workspace'])/relative for relative in sources},
        entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))


def prepare(request):
    from quant_research.lanes import stocks, fsta
    from quant_research.adapters import market_inputs
    """Ordinary continuity provider entry, with every role on the true Base's account adapter."""
    from quant_research_signals import aer, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    started = time.perf_counter()
    config = request['config']
    packet = _read(config['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown AER signal provider packet')
    scope = _scope(packet['scope'])
    require(request['lane'] == LANE and request['execution']['initial_cash'] == scope['initial_cash'],
            'request leaves frozen AER lane or capital')
    require(request['execution'].get('initial_positions', {}) == {}, 'AER cohorts require an independent empty start')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'frozen AER runtime or environment changed')
    require(config.get('cohort') in packet['cohorts'], 'cohort absent from frozen AER provider')
    frozen = packet['cohorts'][config['cohort']]
    require(request['window'] == frozen['window'], 'request differs from frozen AER cohort')
    role = config.get('role')
    require(role == 'base' or role in frozen['roles'], 'role absent from frozen AER provider')
    if request.get('experiment') is not None:
        require(canonical_hash(Experiment(**request['experiment']).to_dict()) == canonical_hash(
            Experiment(**frozen['roles']['candidate']['definition']).to_dict()),
            'AER request experiment differs from the frozen candidate definition')
    for ref in [*frozen['dependencies'], *packet['source_refs']]:
        verify_ref(ref, request['workspace'])
    if request.get('mandate', {}).get('purpose') == 'research':
        _verify_research(packet, request)
    prepared = aer_actual.prepare({**request, 'config': frozen['base_config']})
    prepared['adapter'].account_tables = ACCOUNT_TABLES
    require(len(prepared['sessions']) <= scope['max_sessions'], 'AER session budget exceeded')
    view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
    require(max((len(value) for value in view.values.values() if isinstance(value, pd.DataFrame)), default=0)
            <= scope['max_rows'], 'AER input row budget exceeded')
    if role != 'base':
        spec = specification(frozen['roles'][role])
        inputs = spec.preparation(view.values, **spec.preparation_parameters)
        pd.testing.assert_frame_equal(inputs['base'], prepared['targets'], check_exact=True)
        bundle = adapter.build_signal_once(spec, view)
        targets, details = adapter.legacy_output(bundle, spec.roles[0])
        require(targets.index.equals(prepared['sessions']) and targets.columns.equals(prepared['targets'].columns),
                'AER target axes differ from the true Base')
        require(details['decisions'].isin(prepared['sessions']).all(), 'AER decisions leave cohort')
        from quant_research.continuity.implementation import prepare_check
        details['_implementation_check'] = prepare_check(prepared['adapter'], targets, details,
                                                         prepared['sessions'], request['constraints'])
        prepared.update(targets=targets, details=details, signal_identity=bundle.identity)
    prepared['signal_preparation'] = {'total_prepare_seconds': time.perf_counter()-started}
    require(prepared['signal_preparation']['total_prepare_seconds'] <= scope['prepare_seconds'],
            'AER preparation exceeded frozen time budget')
    return prepared


def qualify(request):
    """Preserve the actual deployed Base's evidence-derived qualification checks."""
    return aer_actual.qualify(request)
