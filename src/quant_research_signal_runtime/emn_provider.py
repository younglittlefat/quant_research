"""Declared EMN roles on the existing native stock cash account and public batch."""
from dataclasses import asdict
import json
import math
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.market_inputs import load_stock_market
from quant_research.adapters.storage import Snapshot, file_hash
from quant_research.continuity.contracts import environment_identity, require, runtime_identity, verify_ref
from quant_research.core.admission import DecisionClock
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import Experiment
from quant_research.core.source_audit import cash_sources
from quant_research.lanes.adapters import Context
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy
from quant_research_signal_runtime import adapter
from quant_research_signal_runtime.provider import reference, specification
from quant_research_signals import report_revision


LANE = 'equity_market_neutral'
SCHEMA = 'signal_emn_provider_v1'
SELECTIONS = {'candidate': 'eps_revision', 'base': 'size_stratified',
              'control:eps_removed': 'eps_removed', 'control:reverse': 'reverse_eps_revision'}
VARIANTS = {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)}


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'EMN reference bytes missing or changed')
    return json.loads(path.read_bytes())


def _scope(scope):
    require(scope.get('rule') == 'signal_limited_adoption_v1' and scope.get('lane') == LANE
            and scope.get('capability') == 'weights' and scope.get('account_model') == 'stock_raw_cash',
            'unsupported EMN execution scope')
    require(scope.get('initial_cash') == 1_000_000. and scope.get('slot_limit') == 50
            and scope.get('execution_units') == 'a_share_board_v1', 'EMN capital or board-unit contract differs')
    require(scope.get('concurrency') in (1, 2) and scope.get('limitations')
            and scope.get('budget_basis') and scope.get('stop_rule'), 'EMN resource and source limitations required')
    for key in ('prepare_seconds', 'task_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'positive finite EMN budget required', field=key)
    return scope


def _body(spec):
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        fn = getattr(spec, key)
        body[key] = fn.__module__ + '.' + fn.__qualname__ if fn else None
    return body


def freeze(cohorts, *, scope, destination, source_refs, authorization_ref, base_identity,
           source_release=None, execution_admission_ref=None, workspace=None):
    _scope(scope)
    workspace = Path(workspace or Path.cwd())
    require(set(base_identity) == {'strategy_id', 'reference_refs'}, 'EMN reference identity has unexpected fields')
    require(cohorts and source_refs and base_identity.get('strategy_id')
            and base_identity.get('reference_refs'), 'EMN needs admitted sources and explicit causal reference identity')
    _read(authorization_ref, workspace)
    for ref in [*source_refs, *base_identity['reference_refs']]:
        verify_ref(ref, workspace)
    if execution_admission_ref is not None:
        _read(execution_admission_ref, workspace)
    frozen, code_files, windows = {}, None, set()
    for name, cohort in cohorts.items():
        view, specs, window = cohort['view'], cohort['specs'], dict(cohort['window'])
        require(set(specs) == set(SELECTIONS), 'EMN requires candidate, causal reference and its two controls')
        require(len(specs) <= scope['max_definitions'], 'EMN definition budget exceeded')
        require(set(window) == {'start', 'end'} and window['start'] < window['end'], 'invalid EMN window')
        key = json.dumps(window, sort_keys=True)
        require(key not in windows, 'duplicate EMN cohort window')
        windows.add(key)
        for role, spec in specs.items():
            experiment = Experiment(**spec.definition)
            require(experiment.lane == LANE and spec.capability == 'weights' and tuple(spec.roles) == (role,),
                    'EMN role differs from definition')
            require(spec.mechanism is report_revision.build and spec.preparation is report_revision.prepare
                    and spec.parameters == {'selection': SELECTIONS[role], 'role': role, 'top_n': 50}
                    and spec.preparation_parameters == {'window': window, 'anchor': '2021-01-04',
                        'step': 20, 'rank_min': 301, 'rank_max': 1800},
                    'EMN declaration differs from frozen formula, reference or phase')
            require(spec.clock == {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'}
                    and experiment.timezone == 'Asia/Shanghai' and experiment.holding_sessions == 20
                    and experiment.decision_time == '23:59' and experiment.execution_time == '09:30',
                    'EMN decision clock differs')
            require(code_files is None or spec.code_files == code_files, 'EMN signal code differs across roles')
            code_files = spec.code_files
            fingerprint = spec.input_hashes['prepared_values']
            adapter._validate_spec(spec, view, environment_identity(), adapter.input_fingerprint(
                view.values, version=fingerprint.split(':')[0] if ':' in fingerprint else 'legacy'))
            adapter.verify_code(spec.code_files, spec.mechanism)
        snapshot = Snapshot(Path(workspace)/cohort['snapshot_root']/'stocks')
        frozen[name] = {'window': window, 'references': view.references, 'formats': view.values['_input_formats'],
            'limitations': list(view.limitations), 'roles': {role: _body(spec) for role, spec in specs.items()},
            'snapshot_root': str((Path(workspace)/cohort['snapshot_root']).resolve()),
            'snapshot_manifest': reference(snapshot.root/'manifest.json'), 'snapshot_identity': snapshot.identity}
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen EMN destination already exists')
    destination.mkdir(parents=True)
    mappings = {}
    for name, digest in code_files.items():
        if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            source = Path(sys.modules[name].__file__)
            require(file_hash(source) == digest, 'EMN signal changed during freeze')
            target = destination/'src'/Path(*name.split('.'))
            target = target/'__init__.py' if source.name == '__init__.py' else target.with_suffix('.py')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    packet = {'schema': SCHEMA, 'scope': scope, 'cohorts': frozen, 'source_refs': source_refs,
              'authorization_ref': authorization_ref, 'base_identity': base_identity,
              'runtime': runtime_identity(), 'environment': environment_identity(),
              'source_release': source_release, 'execution_admission_ref': execution_admission_ref}
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    packet_ref = reference(path)
    providers = {}
    for name, row in frozen.items():
        dependencies = [*mappings.values(), packet_ref, *row['references'].values(), row['snapshot_manifest'],
                        *source_refs, authorization_ref, *base_identity['reference_refs']]
        if execution_admission_ref is not None:
            dependencies.append(execution_admission_ref)
        providers[name] = {role: {'entrypoint': reference(entry), 'function': 'prepare',
            'dependency_mode': 'frozen', 'dependency_modules': mappings, 'dependencies': dependencies,
            'config': {'packet_ref': packet_ref, 'cohort': name, 'role': role}} for role in SELECTIONS}
        providers[name]['base'].update(base_identity)
    return providers


class SignalEMN:
    is_fire = False
    execution_units = 'a_share_board_v1'
    slot_limit = 50
    account_tables = ('daily_equity', 'orders', 'positions', 'corporate_actions', 'tax_ledger',
                      'accounting', 'targets', 'frozen_targets', 'formation_receipt')
    computation_dependencies = ('markets/cash_account.py', 'markets/book.py', 'markets/trading_units.py',
                                'core/audit.py', 'core/source_audit.py', 'adapters/market_inputs.py')

    def __init__(self, context, window, instruments):
        self.lane, self.context = LANE, context
        self.start, self.end = window['start'], window['end']
        self.account_window = dict(window)
        self.initial_cash = 1_000_000.
        self.clock = DecisionClock('23:59', '09:30', 'Asia/Shanghai')
        self.snapshot = context.snapshot('stocks')
        market = context.get('stock_market', lambda: load_stock_market(self.snapshot))
        # A dated delisting/code change is not evidence of zero recovery.
        # Missing held marks still fail in the native market. Even if quotes
        # continue under a revised symbol, crossing the event needs admission.
        fields = [name for name in ('delist_date', 'symbol_end_date') if name in instruments]
        terminal = instruments.set_index('ts_code')[fields].min(axis=1).dropna()
        self.terminal_dates = terminal.to_dict()
        self.market = market
        self.sources = {'stocks': self.snapshot.identity}
        self.session = {'provider_sha256': file_hash(__file__), 'execution_units': self.execution_units,
                        'slot_limit': self.slot_limit}

    @property
    def evaluation_sessions(self):
        days = self.market.calendar
        return days[(days >= self.start) & (days <= self.end)]

    def preflight(self, targets, details):
        TargetPolicy(targets, slot_limit=50, clock=self.clock)
        require(set(targets.ts_code) <= set(self.market.codes), 'EMN target lacks native stock source')
        require(targets.groupby('formation_date').size().le(50).all(), 'EMN target exceeds fifty names')
        return {'status': 'passed', 'initial_cash': self.initial_cash, 'slot_limit': 50,
                'execution_units': 'a_share_board_v1'}

    def audit(self, result, targets, cost=1.):
        positions = result['positions']
        terminal = positions.ts_code.map(self.terminal_dates)
        crossing = terminal.notna() & positions.trade_date.ge(terminal) & (
            positions.position_before.gt(0) | positions.position_after.gt(0))
        require(not crossing.any(), 'EMN held terminal corporate event needs explicit execution admission',
                codes=sorted(positions.loc[crossing, 'ts_code'].unique()))
        audit = audit_cash_account(result, initial_cash=self.initial_cash, execution_units=self.execution_units)
        audit['sources'] = cash_sources(result, self.market, cost_multiple=cost)
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        require(cost in (1., 2.) and delay in (1, 2) and withdrawal is False, 'EMN scenario differs')
        result = cash_account.replay(self.market, TargetPolicy(targets, slot_limit=50, clock=self.clock),
            initial_cash=self.initial_cash, start=self.start, end=self.end, cost_multiple=cost,
            withdrawal=False, delay=delay, execution_units='a_share_board_v1')
        audit = self.audit(result, targets, cost)
        result['frozen_targets'], result['formation_receipt'] = targets, details['receipt']
        return result, audit

    def source_projection(self, key):
        targets, details = self._targets, self._details
        codes = sorted(set(targets.ts_code))
        days = self.evaluation_sessions
        indices = np.ix_(self.market.calendar.get_indexer(days), [self.market.code_index[code] for code in codes])
        values = {'targets': targets, 'receipt': details['receipt']}
        for name, array in self.market.arrays.items():
            values['execution/'+name] = pd.DataFrame(array[indices], index=days, columns=codes)
        values['execution/actions'] = [event for event in self.market.actions if event['ts_code'] in codes]
        values['execution/delisted'] = {code: str(day) for code, day in self.market.delisted.items() if code in codes}
        values['execution/suspensions'] = sorted((str(day), code) for day, code in self.market.suspensions if code in codes)
        return values, details['decisions']

    @staticmethod
    def required_account_jobs(roles, variants=None):
        require(variants is None or variants == VARIANTS, 'EMN variants differ')
        require(set(roles) >= {'candidate', 'control:eps_removed', 'control:reverse'}
                and ('base' in roles or 'research_base' in roles), 'EMN comparison roles missing')
        return [(role+':'+name, role, cost, delay, False)
                for role in roles for name, (cost, delay) in VARIANTS.items()
                if role != 'control:reverse' or name == 'normal']


def prepare(request):
    started = time.perf_counter()
    packet = _read(request['config']['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown EMN provider packet')
    scope = _scope(packet['scope'])
    require(request['lane'] == LANE and request['execution']['initial_cash'] == scope['initial_cash']
            and request['execution'].get('execution_units') == scope['execution_units']
            and request['execution'].get('slot_limit') == 50, 'EMN execution request differs')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'EMN frozen runtime or environment changed')
    _read(packet['authorization_ref'], request['workspace'])
    row = packet['cohorts'][request['config']['cohort']]
    require(request['window'] == row['window'], 'EMN cohort window changed')
    require(Experiment(**request['experiment']).design_hash ==
            Experiment(**row['roles']['candidate']['definition']).design_hash, 'EMN candidate definition changed')
    for ref in [row['snapshot_manifest'], *packet['source_refs']]:
        verify_ref(ref, request['workspace'])
    if request.get('mandate', {}).get('purpose') == 'research':
        admission = _read(packet['execution_admission_ref'], request['workspace'])
        require(admission.get('status') == 'passed' and admission.get('runtime') == packet['runtime']
                and admission.get('provider_sha256') == file_hash(__file__), 'EMN execution admission differs')
        from quant_research_signal_runtime.release import verify_release, runtime_paths
        sources = {'src/quant_research_signal_runtime/emn_provider.py': __file__}
        for module in next(iter(row['roles'].values()))['code_files']:
            if module.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
                path = Path(sys.modules[module].__file__)
                suffix = '/__init__.py' if path.name == '__init__.py' else '.py'
                sources['src/'+module.replace('.', '/')+suffix] = str(path)
        verify_release(packet['source_release'], request['workspace'], frozen_sources=sources,
                       required_paths=runtime_paths(request['workspace']))
        base = request['mandate']['benchmarks'][request['mandate']['target']]
        require(base['strategy_id'] == packet['base_identity']['strategy_id']
                and base['entrypoint']['sha256'] == file_hash(__file__)
                and base['config'] == {**request['config'], 'role': 'base'}, 'EMN causal reference route changed')
    role = request['config']['role']
    require(role in SELECTIONS, 'unknown EMN role')
    view = adapter.read_inputs(row['references'], row['formats'], row['limitations'])
    bundle = adapter.build_signal_once(specification(row['roles'][role]), view)
    targets, details = adapter.legacy_output(bundle, role)
    context = Context(row['snapshot_root'], initial_cash=scope['initial_cash'])
    account = SignalEMN(context, row['window'], view.values['instruments'])
    require(account.snapshot.identity == row['snapshot_identity'], 'EMN execution snapshot changed')
    account.snapshot.frames.clear()
    context.objects.clear()
    account._targets, account._details = targets, details
    sessions = account.evaluation_sessions
    require(len(sessions) <= scope['max_sessions'] and len(account.market.calendar)*len(account.market.codes)
            <= scope['max_rows'], 'EMN account source exceeds frozen budget')
    require(len(sessions) > 1 and {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())}
            == row['window'], 'EMN account endpoints missing from execution calendar')
    source_days = pd.DatetimeIndex(view.values['calendar'])
    require(sessions.equals(source_days[(source_days >= row['window']['start'])
                                       & (source_days <= row['window']['end'])]), 'EMN account calendar differs')
    account.preflight(targets, details)
    seconds = time.perf_counter()-started
    require(seconds <= scope['prepare_seconds'], 'EMN prepare time budget exceeded')
    return {'adapter': account, 'targets': targets, 'details': details, 'sessions': sessions,
            'signal_identity': bundle.identity, 'signal_preparation': {'total_prepare_seconds': seconds}}


def freeze_declaration(config, *, workspace, destination):
    from quant_research_signal_runtime.declarations import signal_cohorts
    providers = freeze(signal_cohorts(config, workspace), scope=config['scope'], destination=destination,
        source_refs=config['source_refs'], authorization_ref=config['authorization_ref'],
        base_identity=config['base_identity'], source_release=config.get('source_release'),
        execution_admission_ref=config.get('execution_admission_ref'), workspace=workspace)
    return {'providers': providers, 'scope': config['scope']}
