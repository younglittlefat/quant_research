"""Frozen FIRE signals and the deployed daily Base on the native household book.

The existing FIRE adapter owns cash, reserves, integer fills, entitlements,
FIFO dividend taxes and withdrawals. This boundary owns frozen inputs and roles.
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
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.capital import initial_cash_for
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.fire_reference import FIREReference
from quant_research_signal_runtime import adapter
from quant_research_signals import model


LANE = 'bank_fire_cashflow'
SCHEMA = 'signal_fire_provider_v1'
VARIANTS = {'normal': (1., 1, False), 'cost': (2., 1, False), 'delay': (1., 2, False),
            'withdrawal': (1., 1, True), 'withdrawal_cost': (2., 1, True)}


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'FIRE reference bytes missing or changed')
    return json.loads(path.read_bytes())


def _function(name):
    if name is None:
        return None
    module, function = name.rsplit('.', 1)
    require((module.startswith('quant_research_signals.') or module == adapter.__name__) and module in sys.modules,
            'FIRE signal function must belong to a loaded frozen signal module')
    value = getattr(sys.modules[module], function, None)
    require(callable(value) and value.__module__ == module and value.__qualname__ == function,
            'FIRE signal function declaration differs')
    return value


def specification(body):
    body = dict(body)
    for key in ('mechanism', 'preparation'):
        body[key] = _function(body.get(key))
    for key in ('roles', 'limitations'):
        body[key] = tuple(body[key])
    return model.SignalSpec(**body)


def _body(spec):
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        fn = getattr(spec, key)
        body[key] = fn.__module__+'.'+fn.__qualname__ if fn else None
    return body


def _scope(scope):
    require(scope.get('rule') == 'signal_limited_adoption_v1' and scope.get('lane') == LANE
            and scope.get('capability') == 'weights' and scope.get('account_model') == 'fire_raw_cash',
            'unsupported FIRE adoption scope')
    require(scope.get('initial_cash') == initial_cash_for(LANE), 'FIRE lane capital differs')
    require(scope.get('concurrency') in (1, 2), 'FIRE scope allows one or two account processes')
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'FIRE scope needs resource basis, stop rule and limitations')
    for key in ('prepare_seconds', 'task_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'finite positive FIRE adoption budget required', field=key)
    return scope


def _snapshots(root):
    """Verify every account input, including files absent from a signal view."""
    return {name: Snapshot(Path(root)/name) for name in ('fire', 'stocks')}


def freeze(cohorts, *, scope, destination, source_refs, source_release=None, execution_admission_ref=None):
    """Freeze role SignalSpecs, admitted views and FIRE/stock snapshots per cohort.

    Each cohort declares ``window``, ``view``, ``specs`` (campaign role -> spec),
    ``signal_roles`` (campaign role -> arm in that spec), and ``snapshot_root``.
    A spec can expose all its controls together, sharing the preparation cache.
    ``deployed_base`` optionally declares verified I9A3 sources and validation.
    Its daily stream is generated once at freeze and shared across cohorts.
    Without that declaration the original frozen FIRE snapshot remains the Base.
    """
    _scope(scope)
    require(cohorts and source_refs, 'FIRE cohorts and source admission evidence required')
    for ref in source_refs:
        _read(ref, Path.cwd()) if str(ref['path']).endswith('.json') else verify_ref(ref, Path.cwd())
    if execution_admission_ref is not None:
        _read(execution_admission_ref, Path.cwd())
    frozen, roles, code_files, windows = {}, None, None, set()
    for name, cohort in cohorts.items():
        view, specs, arms = cohort['view'], dict(cohort['specs']), cohort['signal_roles']
        require(specs and len(specs) <= scope['max_definitions'] and 'candidate' in specs and 'base' not in specs,
                'FIRE roles need a candidate and reserve the Base name', cohort=name)
        require(set(arms) == set(specs) and (roles is None or set(specs) == roles),
                'FIRE cohorts must declare the same roles and their signal arms', cohort=name)
        roles = set(specs)
        window = dict(cohort['window'])
        require(set(window) == {'start', 'end'} and window['start'] < window['end'], 'invalid FIRE cohort window')
        key = json.dumps(window, sort_keys=True)
        require(key not in windows, 'duplicate FIRE cohort window')
        windows.add(key)
        first = next(iter(specs.values()))
        for role, spec in specs.items():
            require(spec.definition['lane'] == LANE and spec.capability == 'weights' and arms[role] in spec.roles,
                    'FIRE role leaves the frozen definition', role=role)
            require(spec.code_files == first.code_files and spec.input_hashes == first.input_hashes,
                    'FIRE role input or code identity differs', role=role)
            Experiment(**spec.definition)
            prepared = spec.input_hashes['prepared_values']
            adapter._validate_spec(spec, view, environment_identity(), adapter.input_fingerprint(
                view.values, version=prepared.split(':')[0] if ':' in prepared else 'legacy'))
            adapter.verify_code(spec.code_files, spec.mechanism)
        require(code_files is None or code_files == first.code_files, 'FIRE cohorts differ in signal code')
        code_files = first.code_files
        snapshots = _snapshots(cohort['snapshot_root'])
        frozen[name] = {'window': window, 'references': view.references, 'formats': view.values['_input_formats'],
            'limitations': list(view.limitations), 'roles': {role: _body(spec) for role, spec in specs.items()},
            'signal_roles': dict(arms), 'snapshot_root': str(Path(cohort['snapshot_root']).resolve()),
            'snapshot_manifests': {domain: reference(snap.root/'manifest.json') for domain, snap in snapshots.items()},
            'source_identities': {domain: snap.identity for domain, snap in snapshots.items()}}
        if cohort.get('account_source') is not None:
            source = dict(cohort['account_source'])
            require(set(source) == {'mode', 'share_exchange_ref'} and source['mode'] == 'native_coherent_stream',
                    'unsupported FIRE historical account source')
            _read(source['share_exchange_ref'], Path.cwd())
            frozen[name]['account_source'] = source
            frozen[name]['source_identities']['share_exchange'] = source['share_exchange_ref']['sha256']
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen FIRE provider destination already exists')
    destination.mkdir(parents=True)
    generated = {}
    for name, cohort in cohorts.items():
        declaration = cohort.get('deployed_base')
        if declaration is None:
            continue
        from quant_research_signal_runtime import fire_deployed
        key = json.dumps(declaration, sort_keys=True)
        if key not in generated:
            end = max(row['window']['end'] for row in cohorts.values()
                      if row.get('deployed_base') == declaration)
            generated[key] = fire_deployed.freeze_base(declaration,
                destination/'deployed_base'/str(len(generated)), end=end)
        frozen[name]['deployed_base'] = generated[key]
    mappings = {}
    dependencies_code = dict(code_files)
    if generated:
        dependencies_code[fire_deployed.__name__] = file_hash(fire_deployed.__file__)
    for name, digest in dependencies_code.items():
        if not name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            continue
        source = Path(sys.modules[name].__file__)
        require(file_hash(source) == digest, 'FIRE signal changed during freeze')
        target = destination/'src'/Path(*name.split('.'))
        target = target/'__init__.py' if name in ('quant_research_signals', 'quant_research_signal_runtime') else target.with_suffix('.py')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    packet = {'schema': SCHEMA, 'scope': scope, 'cohorts': frozen, 'source_refs': source_refs,
              'runtime': runtime_identity(), 'environment': environment_identity()}
    if source_release is not None:
        packet['source_release'] = source_release
    if execution_admission_ref is not None:
        packet['execution_admission_ref'] = execution_admission_ref
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    packet_ref = reference(path)
    providers = {}
    for name, cohort in frozen.items():
        dependencies = [*mappings.values(), packet_ref, *cohort['references'].values(),
                        *cohort['snapshot_manifests'].values(), *source_refs]
        if cohort.get('account_source'):
            dependencies.append(cohort['account_source']['share_exchange_ref'])
        if cohort.get('deployed_base'):
            dependencies.extend(value for key, value in cohort['deployed_base'].items() if key.endswith('_ref'))
        if execution_admission_ref is not None:
            dependencies.append(execution_admission_ref)
        order = [*sorted(roles, key=lambda role: (role != 'candidate', role)), 'base']
        providers[name] = {role: {'entrypoint': reference(entry), 'function': 'prepare', 'dependency_mode': 'frozen',
            'dependency_modules': mappings, 'dependencies': dependencies,
            'config': {'packet_ref': packet_ref, 'cohort': name, 'role': role}} for role in order}
    return providers


class SignalFire(FIRERound6):
    """The existing native household book, with explicit campaign scenario obligations."""

    def __init__(self, context, **window):
        super().__init__(context, **window)
        self.account_window = {'start': self.start, 'end': self.end}

    @classmethod
    def from_coherent_source(cls, context, window, source, workspace):
        """Recover the admitted period book without adding the stock union market."""
        from quant_research.markets.share_exchange import ShareExchange601989
        account = cls.__new__(cls)
        FIREReference.__init__(account, context, **window)
        account.sources['stocks'] = context.snapshot('stocks').identity
        descriptor = _read(source['share_exchange_ref'], workspace)
        event = ShareExchange601989(endpoint=descriptor['event']['endpoint'])
        event.validate()
        expected = {'event_id': event.event_id, 'old_code': event.old_code, 'new_code': event.new_code,
            'record_date': str(event.record_date.date()), 'effective_date': str(event.effective_date.date()),
            'release_date': str(event.release_date.date()), 'ratio_numerator': 1339, 'ratio_denominator': 10000,
            'endpoint': event.endpoint, 'protocol_sha': event.protocol_sha, 'source_sha': event.source_sha,
            'locked_rights_valuation': 'same_day_successor_raw_close',
            'quantity_status': 'research_integer_endpoint_not_broker_allocation'}
        require(descriptor['event'] == expected, 'FIRE share exchange descriptor changed')
        for key, digest in (('protocol_ref', event.protocol_sha), ('source_ref', event.source_sha)):
            require(descriptor[key]['sha256'] == digest, 'FIRE share exchange reference changed')
            verify_ref(descriptor[key], workspace)
        verify_ref(descriptor['market_admission_ref'], workspace)
        require(event.new_code in account.market.codes and event.new_code in account.market.stocks,
                'FIRE exchange successor lacks its actual stock market source')
        account.share_exchange = event
        account.sources['share_exchange'] = source['share_exchange_ref']['sha256']
        account.session.update(source_mode='native_coherent_stream', share_exchange=expected)
        account.account_window = dict(window)
        account.account_tables = (*account.account_tables, 'share_exchange_ledger')
        account.computation_dependencies = (*account.computation_dependencies, 'lanes/fire_complements.py',
            'markets/share_exchange.py', 'core/share_exchange_audit.py', 'core/audit.py', 'core/source_audit.py')
        account._coherent_stream = True
        return account

    def base_targets(self):
        if getattr(self, 'deployed_base', None):
            base = self.deployed_base
            targets = pd.read_parquet(verify_ref(base['targets_ref'], self.deployed_base_workspace))
            receipt = pd.read_parquet(verify_ref(base['receipt_ref'], self.deployed_base_workspace))
            details = {'decisions': pd.DatetimeIndex(receipt.formation_date), 'receipt': receipt}
        else:
            targets, details = super().base_targets()
        if getattr(self, 'deployed_base', None) or getattr(self, '_coherent_stream', False):
            from quant_research_signals.fire import crop_coherent_frame, crop_daily_carry_frame
            crop = crop_daily_carry_frame if getattr(self, 'deployed_base', None) else crop_coherent_frame
            targets = crop(targets, self.market.calendar, start=self.start, end=self.end)
            receipt = targets.groupby('formation_date', as_index=False).agg(
                source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
            receipt['economic_policy'] = 'deployed_daily_carry'
            details = {'receipt': receipt, 'decisions': pd.DatetimeIndex(receipt.formation_date),
                       'mode': 'deployed_daily_carry'}
        return targets, details

    @staticmethod
    def required_account_jobs(roles, variants=None):
        require(variants is None or variants == {name: (cost, delay) for name, (cost, delay, _) in VARIANTS.items()
                                               if name in ('normal', 'cost', 'delay')},
                'FIRE execution variants differ from the native household contract')
        reverse = 'control:reverse' if 'control:reverse' in roles else 'reverse'
        require('candidate' in roles and ('base' in roles or 'deployed' in roles) and reverse in roles,
                'FIRE campaign requires candidate, deployed Base and reverse')
        return [(role+':'+variant, role, cost, delay, withdrawal)
                for role in roles for variant, (cost, delay, withdrawal) in VARIANTS.items()
                if role != reverse or variant == 'normal']


def _verify_research(packet, request):
    base = request['mandate']['benchmarks'][request['mandate']['target']]
    require(base.get('function') == 'prepare' and base['entrypoint']['sha256'] == file_hash(__file__)
            and base['config'] == {**request['config'], 'role': 'base'},
            'formal FIRE Base must use this frozen native provider')
    require(packet.get('execution_admission_ref'), 'FIRE public provider requires execution admission')
    admission = _read(packet['execution_admission_ref'], request['workspace'])
    require(admission.get('status') == 'passed' and admission.get('runtime') == packet['runtime']
            and admission.get('provider_sha256') == file_hash(__file__),
            'FIRE execution admission does not cover the frozen provider and runtime')
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    frozen_sources = {'src/quant_research_signal_runtime/fire_provider.py': __file__}
    if any(cohort.get('deployed_base') for cohort in packet['cohorts'].values()):
        from quant_research_signal_runtime import fire_deployed
        frozen_sources['src/quant_research_signal_runtime/fire_deployed.py'] = fire_deployed.__file__
    for name in next(iter(next(iter(packet['cohorts'].values()))['roles'].values()))['code_files']:
        if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            module = sys.modules[name]
            suffix = '/__init__.py' if Path(module.__file__).name == '__init__.py' else '.py'
            frozen_sources['src/'+name.replace('.', '/')+suffix] = module.__file__
    verify_release(packet.get('source_release', {}), request['workspace'], frozen_sources=frozen_sources,
                   required_paths=runtime_paths(request['workspace']))


def prepare(request):
    """Prepare one frozen role through continuity's ordinary provider entry."""
    from quant_research.lanes import stocks, fsta
    from quant_research.adapters import market_inputs
    from quant_research_signals import aer, equity, fire, holdouts, native, operators, pit, preparation, sector, trend
    started = time.perf_counter()
    config = request['config']
    packet = _read(config['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown FIRE provider packet')
    scope = _scope(packet['scope'])
    require(request['lane'] == LANE and request['execution']['initial_cash'] == scope['initial_cash'],
            'request leaves frozen FIRE lane or capital')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'frozen FIRE account runtime or environment changed')
    if request.get('mandate', {}).get('purpose') == 'research':
        _verify_research(packet, request)
    require(config.get('cohort') in packet['cohorts'], 'FIRE cohort absent from frozen provider')
    frozen = packet['cohorts'][config['cohort']]
    require(request['window'] == frozen['window'], 'request differs from frozen FIRE cohort')
    require(Experiment(**request['experiment']).design_hash ==
            Experiment(**frozen['roles']['candidate']['definition']).design_hash,
            'FIRE request experiment differs from the frozen candidate definition')
    role = config.get('role')
    require(role == 'base' or role in frozen['roles'], 'FIRE role absent from frozen provider')
    for ref in [*frozen['snapshot_manifests'].values(), *packet['source_refs']]:
        verify_ref(ref, request['workspace'])
    context = Context(frozen['snapshot_root'], initial_cash=scope['initial_cash'])
    account = (SignalFire.from_coherent_source(context, frozen['window'], frozen['account_source'], request['workspace'])
               if frozen.get('account_source') else SignalFire(context, **frozen['window']))
    require(account.sources == frozen['source_identities'], 'frozen FIRE account sources changed')
    if frozen.get('deployed_base'):
        base = frozen['deployed_base']
        for key, ref in base.items():
            if key.endswith('_ref'):
                verify_ref(ref, request['workspace'])
        account.deployed_base = base
        account.deployed_base_workspace = request['workspace']
        account.sources['deployed_i9a3_targets'] = base['targets_ref']['sha256']
        account.session['deployed_i9a3_source'] = base['source_ref']['sha256']
    # The completed union market owns its quote buffers. Release this private
    # construction cache before reading the signal frame. Snapshot objects stay
    # available for the dated-universe check and the deployed Base targets.
    context.snapshot('stocks').frames.clear()
    context.objects.clear()
    sessions = account.evaluation_sessions
    require(len(sessions) <= scope['max_sessions'] and
            request['window'] == {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())},
            'FIRE requires the complete admitted cohort calendar')
    require(len(account.market.calendar)*len(account.market.codes) <= scope['max_rows'], 'FIRE row budget exceeded')
    result = {}
    if role == 'base':
        for ref in frozen['references'].values():
            require(verify_ref(ref, request['workspace']).stat().st_size == ref.get('bytes'),
                    'FIRE signal reference bytes missing or changed')
        targets, details = account.base_targets()
    else:
        view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
        spec = specification(frozen['roles'][role])
        bundle = adapter.build_signal_once(spec, view)
        targets, details = adapter.legacy_output(bundle, frozen['signal_roles'][role])
        require(details.get('mode') in ('formation60', 'deployed_daily_carry'),
                'FIRE weights require a supported native rebalance policy')
        result['signal_identity'] = bundle.identity
    seconds = time.perf_counter()-started
    require(seconds <= scope['prepare_seconds'], 'FIRE preparation exceeded frozen time budget')
    return {**result, 'adapter': account, 'targets': targets, 'details': details, 'sessions': sessions,
            'signal_preparation': {'total_prepare_seconds': seconds}}


def freeze_declaration(config, *, workspace, destination):
    """JSON declaration entry used by the shared batch freezer."""
    from quant_research_signal_runtime.declarations import signal_cohorts
    cohorts = signal_cohorts(config, workspace)
    providers = freeze(cohorts, scope=config['scope'], destination=destination,
        source_refs=config['source_refs'], source_release=config.get('source_release'),
        execution_admission_ref=config.get('execution_admission_ref'))
    return {'providers': providers, 'scope': config['scope']}
