"""FSTA weights -> the existing account engine and continuity provider interface.

This is an IO boundary, deliberately outside the pure signal package and shared
financial runtime. Its bytes and the signal modules are candidate dependencies.
It does not revise a mandate, grant source admission, or publish a comparison.
"""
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
from quant_research.core.admission import DecisionClock
from quant_research.core.experiment import Experiment
from quant_research.lanes.fsta import FSTAResearch, POLICY
from quant_research.markets.weight_account import PreparedWeightMarket, locked_target_coverage
from quant_research.markets.weight_integrity import validate_target_weight_contract
from quant_research_signal_runtime import adapter
from quant_research_signals import model


LANE = 'financial_sector_tactical_allocation'
SCHEMA = 'signal_fsta_provider_v2'


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'provider reference bytes missing or changed')
    return json.loads(path.read_bytes())


def _function(name):
    if name is None:
        return None
    module, function = name.rsplit('.', 1)
    require((module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter') and module in sys.modules,
            'signal function must be in a loaded frozen signal module')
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
            and scope.get('capability') == 'weights', 'unsupported signal adoption scope')
    require(scope.get('account_model') == 'fsta_adjusted_units' and scope.get('initial_cash') == 100_000_000,
            'FSTA account model or capital differs')
    # One account process, or the parent plus one account worker (B8 exception accepted 2026-11-07).
    require(scope.get('concurrency') in (1, 2), 'this provider scope runs one or two account processes')
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'scope needs resource basis, stop rule and source limitations')
    for key in ('prepare_seconds', 'task_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'finite positive adoption budget required', field=key)
    return scope


def freeze(specs, view, *, snapshot_root, scope, destination, source_refs, cohorts, required_instruments=(),
           market_ref=None, source_release=None):
    """Freeze an already defined batch, before generating targets or returns.

    Use the existing task's admitted source references. Freezing is not source
    approval. Existing ledger, Source, representative and full-N gates still run.
    No callable source is obtained from a legacy provider or tools file.
    """
    specs = tuple(specs)
    _scope(scope)
    require(specs and len(specs) <= scope['max_definitions'], 'definition budget exceeded')
    require(len({s.definition['item_id'] for s in specs}) == len(specs), 'duplicate definition')
    require(source_refs, 'source admission evidence is required')
    for ref in source_refs:
        verify_ref(ref, Path.cwd())
    if market_ref is not None:
        market = _read(market_ref, Path.cwd())
        require(market.get('schema') == 'signal_fsta_market_v1' and
                all(market['cohorts'].get(name, {}).get('window') == window for name, window in cohorts.items()),
                'market view differs from frozen cohorts')
    snapshot = Snapshot(snapshot_root)
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(snapshot.table('prices').trade_date).unique()))
    formations = pd.DatetimeIndex(sorted(pd.to_datetime(snapshot.table('base_targets').formation_date).unique()))
    declarations = {}
    require(cohorts and len(set(required_instruments)) == len(required_instruments), 'invalid cohort/instrument declaration')
    for name, window in cohorts.items():
        require(set(window) == {'start', 'end'} and window['start'] <= window['end'], 'invalid cohort window')
        days = calendar[(calendar >= window['start']) & (calendar <= window['end'])]
        require(len(days) >= 3 and str(days[0].date()) == window['start'] and str(days[-1].date()) == window['end'],
                'cohort endpoints absent from admitted calendar')
        dates = formations[(formations >= days[0]) & (formations < days[-2])]
        require(len(dates) > 0, 'cohort has no executable native monthly formation')
        declarations[name] = {'version': 2, 'signal_start': str(dates[0].date()),
                              'required_instruments': list(required_instruments),
                              'participation': {c: 'holding' for c in required_instruments}}
    require(all(s.code_files == specs[0].code_files and s.input_hashes == specs[0].input_hashes
                and s.environment == environment_identity() for s in specs), 'batch identity differs')
    require(all(s.definition['lane'] == LANE and s.capability == 'weights' for s in specs), 'definition leaves scope')
    # Validate the existing public contract without running a mechanism.
    for spec in specs:
        Experiment(**spec.definition)
        adapter._validate_spec(spec, view, environment_identity(),
                               adapter.input_fingerprint(view.values, version=(
                                   spec.input_hashes['prepared_values'].split(':')[0]
                                   if ':' in spec.input_hashes['prepared_values'] else 'legacy')))
        adapter.verify_code(spec.code_files, spec.mechanism)
    for name, ref in view.references.items():
        entry = snapshot.manifest['entries'].get(name)
        require(entry is not None and entry['sha256'] == ref['sha256'], 'signal input differs from account snapshot', table=name)
        verify_ref(ref, Path.cwd())
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen provider destination already exists')
    destination.mkdir(parents=True)
    mappings = {}
    for name, digest in specs[0].code_files.items():
        if not name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            continue  # Shared financial modules remain under the runtime identity.
        source = Path(sys.modules[name].__file__)
        require(file_hash(source) == digest, 'signal changed during freeze')
        target = destination/'src'/Path(*name.split('.'))
        target = target/'__init__.py' if name in ('quant_research_signals', 'quant_research_signal_runtime') else target.with_suffix('.py')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mappings[name] = reference(target)
    if market_ref is not None:
        from quant_research_signal_runtime import market
        for name in ('quant_research_signal_runtime', market.__name__):
            source = Path(sys.modules[name].__file__)
            target = destination/'src'/Path(*name.split('.'))
            target = target/'__init__.py' if name == 'quant_research_signal_runtime' else target.with_suffix('.py')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    bodies = []
    for spec in specs:
        body = asdict(spec)
        for key in ('mechanism', 'preparation'):
            fn = getattr(spec, key)
            body[key] = fn.__module__+'.'+fn.__qualname__ if fn else None
        bodies.append(body)
    packet = {'schema': SCHEMA, 'scope': scope, 'specifications': bodies,
              'references': view.references, 'formats': view.values['_input_formats'],
              'limitations': list(view.limitations), 'source_refs': source_refs,
              'snapshot_manifest': reference(Path(snapshot_root)/'manifest.json'),
              'snapshot_identity': snapshot.identity, 'runtime': runtime_identity(),
              'environment': environment_identity(), 'cohorts': cohorts,
              'account_implementation': declarations}
    if market_ref is not None:
        packet['market_ref'] = market_ref
    if source_release is not None:
        packet['source_release'] = source_release
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    provider = {'entrypoint': reference(entry), 'function': 'prepare',
                'dependency_mode': 'frozen', 'dependency_modules': mappings,
                'dependencies': [*mappings.values(), reference(path), *view.references.values(),
                                 packet['snapshot_manifest'], *source_refs],
                'config': {'packet_ref': reference(path)}}
    if market_ref is not None:
        provider['dependencies'].append(market_ref)
    return provider


def load(request, *, item_id=None):
    """Verify the actual frozen graph and prepare one batch, with no account run."""
    from quant_research.lanes import stocks, fsta
    from quant_research.adapters import market_inputs
    from quant_research_signals import aer, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    started = time.perf_counter()
    packet = _read(request['config']['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown signal provider packet')
    if request.get('mandate', {}).get('purpose') == 'research':
        require(packet.get('source_release'), 'committed execution source release required')
        from quant_research_signal_runtime.release import verify_release, runtime_paths
        frozen_sources = {'src/quant_research_signal_runtime/provider.py': __file__}
        for name in packet['specifications'][0]['code_files']:
            if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
                module = sys.modules[name]
                relative = 'src/'+name.replace('.', '/')
                relative += '/__init__.py' if hasattr(module, '__path__') else '.py'
                frozen_sources[relative] = module.__file__
        market_module = sys.modules.get('quant_research_signal_runtime.market')
        if market_module is not None:
            frozen_sources['src/quant_research_signal_runtime/market.py'] = market_module.__file__
        required_paths = runtime_paths(request['workspace']) | {
            Path(request['workspace'])/relative for relative in frozen_sources}
        verify_release(packet.get('source_release', {}), request['workspace'],
                       frozen_sources=frozen_sources, required_paths=required_paths,
                       entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
    scope = _scope(packet['scope'])
    require(request['lane'] == scope['lane'] and request['execution']['initial_cash'] == scope['initial_cash'],
            'request leaves frozen lane or capital')
    if item_id is not None:
        require(packet['cohorts'].get(request['config'].get('cohort')) == request.get('window'),
                'request differs from frozen cohort')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'frozen account runtime or environment changed')
    for ref in packet['source_refs']:
        verify_ref(ref, request['workspace'])
    manifest_path = verify_ref(packet['snapshot_manifest'], request['workspace'])
    # Snapshot is a real installed data directory, not a CAS manifest without its tables.
    snapshot = Snapshot(Path(packet['snapshot_manifest']['path']).parent)
    require(snapshot.identity == packet['snapshot_identity'] and
            file_hash(snapshot.root/'manifest.json') == file_hash(manifest_path), 'account snapshot identity differs')
    view = adapter.read_inputs(packet['references'], packet['formats'], packet['limitations'])
    for name, ref in view.references.items():
        require(snapshot.manifest['entries'][name]['sha256'] == ref['sha256'], 'signal/account input mismatch')
    frames = [v for v in view.values.values() if isinstance(v, pd.DataFrame)]
    require(max((len(v) for v in frames), default=0) <= scope['max_rows'], 'input row budget exceeded')
    specs = tuple(specification(s) for s in packet['specifications'])
    require(specs and len(specs) <= scope['max_definitions'], 'definition budget exceeded')
    require(len({s.definition['item_id'] for s in specs}) == len(specs), 'duplicate definition')
    require(all(s.definition['lane'] == LANE and s.capability == 'weights' for s in specs), 'definition leaves scope')
    if item_id is not None:
        specs = tuple(s for s in specs if s.definition['item_id'] == item_id)
        require(len(specs) == 1, 'requested definition absent from frozen provider')
    bundles = adapter.build_signals(specs, view)
    require(time.perf_counter()-started <= scope['prepare_seconds'], 'signal preparation exceeded frozen time budget')
    return packet, snapshot, specs, bundles, {'seconds': time.perf_counter()-started,
        'definitions': len(specs), 'max_input_rows': max(map(len, frames), default=0)}


class SignalFSTA(FSTAResearch):
    """Use FSTA's unchanged replay/audit with already generated monthly targets.

    Full-history source qualification remains mandatory. Shorter cash-start
    accounts report their own support without claiming standalone qualification,
    as the existing period adapter does. No account is scaled from another NAV.
    """
    def __init__(self, snapshot, specs, bundles, packet, config):
        self.lane, self.is_fire, self.initial_cash = LANE, False, packet['scope']['initial_cash']
        self.snapshot, self.clock = snapshot, DecisionClock()
        self.sources = {'fsta': snapshot.identity}
        self.session = {'signal_provider_sha256': file_hash(__file__),
                        'signal_packet_sha256': config['packet_ref']['sha256']}
        self.research_policy = POLICY
        self.specs = [Experiment(**s.definition) for s in specs]
        self.keys = [s.definition['formula_key'] for s in specs]
        self.bundles = dict(zip(self.keys, bundles))
        self.target_directions = {**FSTAResearch.target_directions}
        self.account_jobs = list(FSTAResearch.account_jobs)
        if all('direct_parent' in bundle.targets for bundle in bundles):
            self.target_directions['direct_parent'] = 5
            self.account_jobs.append(('direct_parent', 'direct_parent', 1., 1, False))
        self.prices = snapshot.table('prices').copy()
        self.prices.trade_date = pd.to_datetime(self.prices.trade_date)
        self.calendar = pd.DatetimeIndex(sorted(self.prices.trade_date.unique()))
        require(len(self.calendar) <= packet['scope']['max_sessions'], 'session budget exceeded')
        cohort = config['cohort']
        require(cohort in packet['cohorts'], 'cohort absent from frozen packet')
        self.account_window = packet['cohorts'][cohort]
        self.declaration = packet['account_implementation'][cohort]
        self.full_source = {}
        expected_base = snapshot.table('base_targets')[['formation_date', 'ts_code', 'target_weight']].copy()
        expected_base.formation_date = pd.to_datetime(expected_base.formation_date)
        expected_base = expected_base[expected_base.formation_date < self.calendar[-2]].reset_index(drop=True)
        # Execute the original source check on actual full-history outputs;
        # a hand-written passed field never grants an annual account permission.
        for key, bundle in self.bundles.items():
            pd.testing.assert_frame_equal(bundle.targets['control'], expected_base, check_exact=True)
            for role in bundle.targets:
                target, detail = adapter.legacy_output(bundle, role)
                self.full_source[key, role] = FSTAResearch.preflight(self, target, detail)
        if packet.get('market_ref') is not None:
            from quant_research_signal_runtime.market import install_market
            require(len(specs) == 1, 'admitted market source requires the selected definition')
            install_market(self, packet['market_ref'], definition_id=specs[0].definition['item_id'], cohort=cohort,
                           approved_policy_ref=config.get('_approved_policy_ref'))
        else:
            self.prices = self.prices[self.prices.trade_date.between(
                self.account_window['start'], self.account_window['end'])].copy()
        self.calendar = pd.DatetimeIndex(sorted(self.prices.trade_date.unique()))
        require(len(self.calendar) >= 3 and str(self.calendar[0].date()) == self.account_window['start']
                and str(self.calendar[-1].date()) == self.account_window['end'], 'cohort calendar is incomplete')
        self.prepared_market = PreparedWeightMarket(self.prices)

    def output(self, key, role):
        target, details = adapter.legacy_output(self.bundles[key], role)
        def crop(frame):
            days = pd.to_datetime(frame.formation_date)
            return frame[days.ge(self.calendar[0]) & days.lt(self.calendar[-2])].reset_index(drop=True)
        target = crop(target)
        details['receipt'] = crop(details['receipt'])
        if 'trace' in details:
            details['trace'] = crop(details['trace'])
        details['decisions'] = pd.DatetimeIndex(sorted(target.formation_date.unique()))
        details['implementation'] = dict(self.declaration)
        details['full_source_preflight'] = self.full_source[key, role]
        return target, details

    def targets(self, key, direction):
        role = next((r for r, d in self.target_directions.items() if d == direction), None)
        require(role is not None, 'unknown FSTA target direction')
        return self.output(key, role)

    def preflight(self, targets, details):
        validate_target_weight_contract(targets)
        coverage = locked_target_coverage(self.prices, targets, getattr(self, 'valuation_prices', self.prices),
                                           getattr(self, 'valuation_rights', ()))
        count, total = int(details['receipt'].source_qualified.gt(0).sum()), len(details['receipt'])
        require(total > 0 and details['full_source_preflight'] in self.full_source.values(),
                'missing actual full-history source qualification')
        for day in details['decisions']:
            self.clock.check_execution(day, self.calendar[self.calendar.searchsorted(day, side='right')])
        return {'status': 'passed', 'qualified_formations': count, 'total_formations': total,
                'full_source_preflight': details['full_source_preflight'],
                'standalone_support_passed': count >= 12 and count/total >= POLICY['minimum_qualified_fraction'],
                'target_coverage': {k: v for k, v in coverage.items() if k not in ('audit_rows', 'missing_rows')},
                'basis': 'Original full-history qualification; independent cash start; short cohorts are descriptive.'}


def prepare(request):
    """Continuity's ordinary provider entry. It never calls another provider."""
    started = time.perf_counter()
    config = dict(request['config'])
    if config.get('match_experiment'):
        require(config.get('role') == 'control', 'only the true Base may match the experiment source scope')
        experiment = request.get('experiment')
        if experiment is not None:
            require(isinstance(experiment, dict) and experiment.get('item_id'), 'Base needs the actual experiment identity')
            # Each finite source is definition-scoped. Select that definition's
            # control, whose exact equality to snapshot Base is checked below.
            # Never retain another definition's source just because targets agree.
            config['item_id'] = experiment['item_id']
        request = {**request, 'config': config}
    require(config.get('item_id') and config.get('role'), 'provider needs a definition and role')
    if not config.get('cohort'):
        packet = _read(config['packet_ref'], request['workspace'])
        matches = [name for name, window in packet['cohorts'].items() if window == request.get('window')]
        require(len(matches) == 1, 'request must select one frozen cohort')
        config['cohort'] = matches[0]
        request = {**request, 'config': config}
    mandate = request.get('mandate', {})
    # Approval comes from the dispatch mandate, never from candidate config.
    config['_approved_policy_ref'] = mandate.get('valuation_policy_refs', {}).get(config['item_id'])
    if mandate.get('purpose') == 'research':
        require(mandate.get('target') == 'research_base' and set(mandate.get('benchmarks', {})) == {'research_base'},
                'this limited path requires the original FSTA research Base')
        base = mandate['benchmarks']['research_base']
        require(base.get('strategy_id') == 'fsta_nonbank_equal_weight_control_v1'
                and base.get('function') == 'prepare' and base['entrypoint']['sha256'] == file_hash(__file__)
                and base['config'].get('role') == 'control'
                and base['config'].get('packet_ref') == config['packet_ref']
                and base['config'].get('cohort') in (None, config['cohort']),
                'formal Base is not bound to this frozen signal provider/cohort; legacy tools cannot execute')
    packet, snapshot, specs, bundles, measured = load(request, item_id=config['item_id'])
    account = SignalFSTA(snapshot, specs, bundles, packet, config)
    if mandate.get('purpose') == 'research':
        account.context = {'purpose': 'research'}  # native runner executes its task/history/representative guard
    targets, details = account.output(account.keys[0], config['role'])
    account.preflight(targets, details)
    measured['total_prepare_seconds'] = time.perf_counter()-started
    require(measured['total_prepare_seconds'] <= packet['scope']['prepare_seconds'],
            'account preparation exceeded frozen time budget')
    return {'adapter': account, 'targets': targets, 'details': details, 'sessions': account.calendar,
            'signal_preparation': measured, 'signal_identity': bundles[0].identity}
