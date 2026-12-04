"""Trend weights -> the src trend account engine and the continuity provider interface.

An IO boundary like provider.py (FSTA): outside the pure signal package and the shared
financial runtime. It never loads a tools bridge, a tools engine or a per-round provider.
Weights roles replay through quant_research.markets.trend_account; the stateful native Base
reads its admitted saved accounts by SHA and is re-audited by the same engine. Freezing is
not source or execution admission, and nothing here revises a mandate or publishes a result.
"""
from dataclasses import asdict
import json
import math
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity, require, runtime_identity, verify_ref
from quant_research.core.experiment import Experiment, canonical_hash
from quant_research.lanes.capital import initial_cash_for
from quant_research.markets import trend_account
from quant_research_signal_runtime import adapter, trend_base
from quant_research_signals import model


LANE = 'trend_following'
SCHEMA = 'signal_trend_provider_v2'
INPUTS = ('admission', 'runtime', 'quotes', 'events', 'calendar', 'event_proofs')
VARIANTS = {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)}
BASE_TABLES = ('corporate_actions', 'daily_account', 'daily_equity', 'decisions', 'execution_contract',
               'fills', 'positions', 'targets')


def declared_close_orders(weights, holdings, total_value, close):
    """Size the research candidate's frozen close targets for the next raw open."""
    orders = []
    for symbol in sorted(set(weights) | set(holdings)):
        old = int(holdings.get(symbol, {}).get("shares", 0))
        weight = float(weights.get(symbol, 0.))
        if weight == 0. and old == 0:
            continue
        price = float(close(symbol))
        wanted = int(weight * total_value / price // 100) * 100
        delta = wanted - old
        forced_exit = weight == 0. and old > 0
        if delta and (forced_exit or abs(delta) * price >= 500.):
            orders.append({"symbol": symbol, "action": "buy" if delta > 0 else "sell",
                           "shares": abs(delta), "reason": "target_exit" if forced_exit else "declared_rebalance"})
    return orders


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
            and scope.get('capability') == 'weights' and scope.get('account_model') == 'trend_etf_cash',
            'unsupported trend adoption scope')
    require(scope.get('initial_cash') == initial_cash_for(LANE), 'trend capital differs from the lane settings')
    # One account process, or the parent plus one account worker (B8 exception accepted 2026-11-07).
    require(scope.get('concurrency') in (1, 2), 'this provider scope runs one or two account processes')
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'scope needs resource basis, stop rule and source limitations')
    for key in ('prepare_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'finite positive adoption budget required', field=key)
    return scope


def _validated(specs, view):
    from quant_research_signals import trend, trend_fundamental
    first = next(iter(specs.values()))
    for role, spec in specs.items():
        require(len(spec.roles) == 1, 'each trend role is one declared arm', role=role)
        require(spec.definition['lane'] == LANE and spec.capability == 'weights', 'definition leaves scope', role=role)
        require(spec.preparation in (adapter.prepare_trend_inputs, trend.confirmation_inputs, trend_fundamental.inputs),
                'trend roles use the admitted trend preparation',
                role=role)
        require(spec.preparation is first.preparation, 'trend roles differ in preparation', role=role)
        if spec.preparation is trend.confirmation_inputs:
            require(spec.mechanism is trend.confirmation_allocation and
                    spec.parameters['key'] == spec.definition['formula_key'].split(':')[1] and
                    spec.parameters['start'] == spec.preparation_parameters['window']['start'] and
                    spec.parameters['end'] == spec.preparation_parameters['window']['end'],
                    'historical confirmation differs from its frozen definition or window')
            gate, runtime = view.values['admission'], view.values['runtime']
            require(gate['runtime_ref']['sha256'] == view.references['runtime']['sha256'] and
                    all(runtime['sources'][key]['sha256'] == view.references[key]['sha256']
                        for key in ('quotes', 'events', 'calendar', 'event_proofs')),
                    'historical confirmation execution lineage differs')
        if spec.preparation is trend_fundamental.inputs:
            allocation_role = spec.mechanism is trend_fundamental.allocation and (
                    spec.parameters.get('arm') in ('original', 'sign', 'identity', 'type', 'lag20', 'direct_parent') and
                    tuple(spec.roles) == (spec.parameters['arm'],))
            cash_role = (spec.mechanism is trend_fundamental.cash_reference and not spec.parameters
                         and tuple(spec.roles) == ('cash',))
            require(allocation_role or cash_role, 'fundamental mechanism/role differs')
            require({'quant_research_signals.trend_fundamental', 'quant_research_signals.trend_comparable',
                     'quant_research_signals.trend_components'} <= set(spec.code_files),
                    'fundamental calculation source identity missing')
            gate, runtime = view.values['admission'], view.values['runtime']
            require(gate['runtime_ref']['sha256'] == view.references['runtime']['sha256'] and
                    all(runtime['sources'][key]['sha256'] == view.references[key]['sha256']
                        for key in ('quotes', 'events', 'calendar', 'event_proofs')),
                    'fundamental execution lineage differs')
            source = view.values['reconstruction']
            require(all(source['calculation_inputs'][key]['sha256'] == view.references[key]['sha256']
                        for key in ('component_quotes', 'acceleration_states', 'parent_features', 'comparable_config')),
                    'fundamental input lineage differs')
        require(spec.code_files == first.code_files and spec.input_hashes == first.input_hashes
                and spec.environment == environment_identity(), 'batch identity differs', role=role)
        Experiment(**spec.definition)
        prepared = spec.input_hashes['prepared_values']
        adapter._validate_spec(spec, view, environment_identity(), adapter.input_fingerprint(
            view.values, version=prepared.split(':')[0] if ':' in prepared else 'legacy'))
        adapter.verify_code(spec.code_files, spec.mechanism)


def _body(spec):
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        fn = getattr(spec, key)
        body[key] = fn.__module__+'.'+fn.__qualname__ if fn else None
    return body


def freeze(cohorts, *, scope, destination, source_refs, source_release=None, execution_admission_ref=None,
           deployed_base=None, workspace=None):
    """Freeze one trial's roles on every cohort before generating any target or return.

    ``cohorts`` maps each cohort name to its admitted trend ``view``, its ``specs`` (the
    candidate and every control, each a single-arm SignalSpec on that view) and its
    ``base_accounts`` (normal/cost/delay -> the admitted saved Base tables). Every cohort
    has the same roles and code, and windows are distinct.
    Returns {cohort: {role: frozen provider}}, with 'base' for the stateful native Base. Each
    provider names its cohort and depends only on what that cohort reads, so a prepare
    verifies those references and no other cohort's.
    """
    _scope(scope)
    workspace = Path(workspace) if workspace is not None else Path.cwd()
    require(cohorts, 'trend provider needs at least one cohort')
    roles = None
    base_policies = {}
    windows, code_files = [], None
    for name, cohort in cohorts.items():
        specs, view, base_accounts = dict(cohort['specs']), cohort['view'], cohort.get('base_accounts', {})
        require(specs and len(specs) <= scope['max_definitions'] and 'candidate' in specs and 'base' not in specs,
                'trend roles need one candidate and no reserved Base name', cohort=name)
        require(roles is None or set(specs) == roles, 'every cohort freezes the same trend roles', cohort=name)
        roles = set(specs)
        from quant_research_signals import trend, trend_fundamental
        expected_inputs = set(INPUTS)
        first = next(iter(specs.values()))
        if first.preparation is trend.confirmation_inputs:
            expected_inputs.add('signal_quotes')
            if 'credit_confirmation' in first.preparation_parameters['features']:
                expected_inputs.add('margin')
        if first.preparation is trend_fundamental.inputs:
            expected_inputs.update(('component_quotes', 'acceleration_states', 'parent_features',
                                    'reconstruction', 'comparable_config'))
        require(set(view.references) == expected_inputs, 'trend input declaration differs', cohort=name)
        for ref in view.references.values():
            verify_ref(ref, workspace)
        _validated(specs, view)
        first = next(iter(specs.values()))
        require(code_files is None or first.code_files == code_files, 'cohorts differ in signal code', cohort=name)
        code_files = first.code_files
        require(all(spec.preparation_parameters.get('initial_cash') == scope['initial_cash'] for spec in specs.values()),
                'trend role capital differs from the frozen scope', cohort=name)
        windows.append(first.preparation_parameters['window'])
        if deployed_base is not None:
            base_policies[name] = trend_base.resolve(deployed_base, first.definition,
                first.preparation_parameters['window'], workspace)
        generated_base = base_policies.get(name, {}).get('native_decision') is not None
        require((generated_base and not base_accounts) or (not generated_base and
                set(base_accounts) == set(VARIANTS) and all(set(tables) == set(BASE_TABLES)
                                                          for tables in base_accounts.values())),
                'Base needs either the admitted native decision or all saved variant tables', cohort=name)
        for tables in base_accounts.values():
            for ref in tables.values():
                require(verify_ref(ref, workspace).stat().st_size == ref.get('bytes'),
                        'Base table bytes missing or changed', cohort=name)
    require(len({json.dumps(w, sort_keys=True) for w in windows}) == len(windows), 'cohort windows must be distinct')
    require(source_refs, 'source admission evidence is required')
    for ref in source_refs:
        verify_ref(ref, workspace)
    if execution_admission_ref is not None:
        verify_ref(execution_admission_ref, workspace)
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen provider destination already exists')
    destination.mkdir(parents=True)
    mappings = {}
    for name, digest in code_files.items():
        if not name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            continue  # Shared financial modules remain under the runtime identity.
        source = Path(sys.modules[name].__file__)
        require(file_hash(source) == digest, 'signal changed during freeze')
        target = destination/'src'/Path(*name.split('.'))
        target = target/'__init__.py' if name in ('quant_research_signals', 'quant_research_signal_runtime') else target.with_suffix('.py')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mappings[name] = reference(target)
    if deployed_base is not None:
        target = destination/'src/quant_research_signal_runtime/trend_base.py'
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(trend_base.__file__, target)
        mappings[trend_base.__name__] = reference(target)
    if any(policy.get('native_decision') is not None for policy in base_policies.values()):
        for name, module in trend_base.native_modules().items():
            target = destination/'src'/Path(*name.split('.')).with_suffix('.py')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(module.__file__, target)
            mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    frozen = {}
    for name, cohort in cohorts.items():
        view, specs = cohort['view'], cohort['specs']
        frozen[name] = {'window': next(iter(specs.values())).preparation_parameters['window'],
                        'references': view.references, 'formats': view.values['_input_formats'],
                        'limitations': list(view.limitations), 'roles': {role: _body(spec) for role, spec in specs.items()},
                        'base_accounts': cohort.get('base_accounts', {})}
        if deployed_base is not None:
            frozen[name]['base_policy'] = base_policies[name]
    packet = {'schema': SCHEMA, 'scope': scope, 'cohorts': frozen, 'source_refs': source_refs,
              'engine': {'module': trend_account.__name__, 'sha256': file_hash(trend_account.__file__)},
              'runtime': runtime_identity(), 'environment': environment_identity()}
    if deployed_base is not None:
        packet['deployed_base'] = deployed_base
    if source_release is not None:
        packet['source_release'] = source_release
    if execution_admission_ref is not None:
        packet['execution_admission_ref'] = execution_admission_ref
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')

    def unique(refs):
        seen, out = set(), []
        for ref in refs:
            key = (ref['path'], ref['sha256'])
            if key not in seen:
                seen.add(key)
                out.append(ref)
        return out
    entry_ref, packet_ref = reference(entry), reference(path)
    common = [*mappings.values(), packet_ref, *([execution_admission_ref] if execution_admission_ref is not None else [])]
    order = [*sorted(roles, key=lambda r: (r != 'candidate', r)), 'base']
    providers = {}
    for name, cohort in frozen.items():
        # Per-prepare verification (R-12) stays complete for what this cohort reads; other cohorts'
        # inputs and Base tables are not its dependencies (trend pilot record section 13).
        dependencies = unique([*common, *cohort['references'].values(), *_cohort_sources(packet, name)])
        # Only the native Base reads the saved Base tables; weights roles do not depend on them.
        base_refs = unique([ref for tables in cohort['base_accounts'].values() for ref in tables.values()])
        if 'base_policy' in cohort:
            # Old source files are provenance only. The selected src module implements
            # the routing and reads its complete verified data graph itself.
            policy = cohort['base_policy']
            base_refs = unique([ref for ref in policy['provenance_refs'] if Path(ref['path']).suffix != '.py'])
        providers[name] = {role: {'entrypoint': entry_ref, 'function': 'prepare', 'dependency_mode': 'frozen',
                                  'dependency_modules': mappings,
                                  'dependencies': dependencies+(base_refs if role == 'base' else []),
                                  'config': {'packet_ref': packet_ref, 'role': role, 'cohort': name}}
                           for role in order}
    return providers


def freeze_declaration(config, *, workspace, destination):
    """Freeze the shared JSON view/spec declarations through the ordinary trend API."""
    from quant_research_signal_runtime.declarations import signal_cohorts
    providers = freeze(signal_cohorts(config, workspace), scope=config['scope'], destination=destination,
                       source_refs=config['source_refs'], source_release=config.get('source_release'),
                       execution_admission_ref=config.get('execution_admission_ref'),
                       deployed_base=config.get('deployed_base'), workspace=workspace)
    return {'providers': providers, 'scope': config['scope']}


def _cohort_sources(packet, name):
    """The source evidence a cohort's prepare verifies: its own, and any that no other cohort reads."""
    def keys(cohort):
        return {(ref['path'], ref['sha256']) for ref in cohort['references'].values()}
    own = keys(packet['cohorts'][name])
    others = set().union(*(keys(cohort) for other, cohort in packet['cohorts'].items() if other != name)) - own
    return [ref for ref in packet['source_refs'] if (ref['path'], ref['sha256']) not in others]


def _verify_research(packet, request):
    """Formal research needs this provider's Base, an execution admission of this exact engine
    and committed sources."""
    mandate = request['mandate']
    base = mandate['benchmarks'][mandate['target']]
    require(base.get('function') == 'prepare' and base['entrypoint']['sha256'] == file_hash(__file__)
            and base['config'].get('role') == 'base'
            and base['config'].get('packet_ref') == request['config']['packet_ref']
            and base['config'].get('cohort') == request['config'].get('cohort'),
            'formal Base is not bound to this frozen trend provider; legacy tools cannot execute')
    require(packet.get('deployed_base'), 'formal trend research requires the deployed Source85 Base binding')
    require(packet.get('execution_admission_ref'), 'the src trend engine lacks an execution admission')
    admission = _read(packet['execution_admission_ref'], request['workspace'])
    gates = {ref['sha256'] for cohort in packet['cohorts'].values() for ref in
             (cohort['references']['admission'], cohort['base_policy']['references']['admission'])}
    require(admission.get('status') == 'passed' and admission.get('engine') == packet['engine']
            and gates <= set(admission.get('source_gates', ())),
            'execution admission does not cover this engine and every cohort source gate')
    require(packet.get('source_release'), 'committed execution source release required')
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    frozen_sources = {'src/quant_research_signal_runtime/trend_provider.py': __file__}
    frozen_sources['src/quant_research_signal_runtime/trend_base.py'] = trend_base.__file__
    if packet['deployed_base'].get('schema') == 'trend_deployed_base_v1':
        frozen_sources.update({'src/'+name.replace('.', '/')+'.py': module.__file__
                               for name, module in trend_base.native_modules().items()})
    for name in next(iter(next(iter(packet['cohorts'].values()))['roles'].values()))['code_files']:
        if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            module = sys.modules[name]
            relative = 'src/'+name.replace('.', '/')
            relative += '/__init__.py' if hasattr(module, '__path__') else '.py'
            frozen_sources[relative] = module.__file__
    required_paths = runtime_paths(request['workspace']) | {
        Path(request['workspace'])/relative for relative in frozen_sources}
    verify_release(packet['source_release'], request['workspace'], frozen_sources=frozen_sources,
                   required_paths=required_paths, entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))


class SignalTrend:
    """The trend ETF cash account on frozen signal targets or the admitted native Base.

    preflight and audit keep the historical bridge's checks; replay calls the src engine,
    whose replay already returns its full audit, so an account is audited once per process.
    """
    lane = LANE
    is_fire = False
    # A campaign account binds the account engine it replays with (an ordinary trial binds the whole
    # runtime and its provider instead); every table of a book is required (skeleton record 7.4).
    computation_dependencies = ('markets/trend_account.py',)
    account_tables = BASE_TABLES
    market_engine = trend_account

    def __init__(self, packet, cohort, view, config, workspace):
        self.workspace = workspace
        self.cohort = cohort
        frozen = packet['cohorts'][cohort]
        self.config = dict(config)
        self.initial_cash = packet['scope']['initial_cash']
        values = view.values
        gate, runtime = values['admission'], values['runtime']
        require(gate['status'] == 'passed' and gate['source_gate_before_candidate_design'],
                'source and executable-data admission must precede strategy design')
        require(gate.get('initial_cash') == self.initial_cash, 'capital differs from the execution admission')
        self.sources = {name: ref['sha256'] for name, ref in runtime['sources'].items()}
        self.sources['native_runtime'] = gate['runtime_ref']['sha256']
        self.execution_sources = self.sources.copy()
        self.sources.update({name: ref['sha256'] for name, ref in frozen['references'].items() if name not in INPUTS})
        self.source_gate = frozen['references']['admission']['sha256']
        roles = frozen['roles']
        scope = next(iter(roles.values()))['preparation_parameters']
        require(all(body['preparation_parameters']['assets'] == scope['assets'] and
                    body['preparation_parameters']['window'] == scope['window'] for body in roles.values()),
                'trend roles differ in admitted scope')
        self.assets = list(scope['assets'])
        require(set(self.assets) <= set(gate['ready_symbols']), 'requested assets were not admitted')
        quotes = values['quotes']
        quotes = quotes[quotes.source_admitted].copy()
        quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
        self.quotes = quotes[quotes.ts_code.isin(self.assets)]
        require(len(self.quotes) <= packet['scope']['max_rows'], 'input row budget exceeded')
        assets = set(self.assets)
        self.events = [e for e in values['events'] if e['symbol'] in assets]
        self.sessions = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
        require(len(self.sessions) <= packet['scope']['max_sessions'], 'session budget exceeded')
        require(scope['window'] == {'start': str(self.sessions[0].date()), 'end': str(self.sessions[-1].date())},
                'this provider requires the complete empty-start admitted window; no account slicing')
        self.account_window = dict(scope['window'])
        self.session = {'calendar': pd.DataFrame({'trade_date': self.sessions}),
            'quotes': self.sources['quotes'], 'events': self.sources['events'],
            'initial_positions': {}, 'initial_cash': self.initial_cash}
        self.base_accounts = frozen['base_accounts']
        self.mode = 'native' if config['role'] == 'base' else 'weights'

    def preflight(self, targets, details):
        self._base_invariant()
        require(targets.index.equals(self.sessions), 'target calendar differs from admitted sessions')
        if self.mode == 'native':
            require(len(targets.columns) == 0 and details.get('decision_mode') == 'stateful_native',
                    'native Base cannot pretend to have predetermined target weights')
        else:
            require(set(targets.columns) <= set(self.assets), 'target assets leave admitted scope')
            values = targets.to_numpy(float)
            require(np.isfinite(values).all() and (values >= 0).all(), 'invalid target weights')
            require((values.sum(axis=1) <= 1.+1e-9).all(), 'target gross exceeds cash account')
            active = targets.stack()
            active = active[active > 0]
            # Every positive (day, code) target has an admitted quote: the historical subset test, vectorized.
            available = pd.MultiIndex.from_arrays([self.quotes.trade_date, self.quotes.ts_code])
            require(bool(active.index.isin(available).all()), 'positive target lacks actual formation price')
        return {'status': 'passed', 'decision_mode': details['decision_mode'],
            'source_gate': self.source_gate, 'native_full_account_constraints_audited': True,
            **getattr(self, 'base_preflight_fields', {})}

    def _check(self, tables, targets):
        require(set(tables['targets'].ts_code) <= set(self.assets), 'realized targets leave mandate')
        require(pd.DatetimeIndex(pd.to_datetime(tables['daily_account'].trade_date)).equals(self.sessions),
                'account calendar differs from admitted request')
        if len(targets.columns):
            expected = targets.iloc[:-1].stack()
            actual = tables['targets'].copy()
            actual['formation_date'] = pd.to_datetime(actual.formation_date)
            actual = actual.set_index(['formation_date', 'ts_code']).target_weight
            require(set(actual.index) == set(expected.index), 'account targets differ from frozen policy')
            np.testing.assert_allclose(actual.sort_index().to_numpy(float), expected.sort_index().to_numpy(float),
                                       rtol=0, atol=1e-12)

    def _closes(self):
        """Raw formation closes by (day, code); account-invariant, built once per adapter (EP-2).

        The engine asserts unique (trade_date, ts_code) quotes before any decision is made.
        """
        if getattr(self, '_close', None) is None:
            keys = zip(self.quotes.trade_date.dt.strftime('%Y-%m-%d'), self.quotes.ts_code)
            self._close = dict(zip(keys, self.quotes.close.to_numpy().tolist()))
        return self._close

    def _prepared(self):
        """The engine's account-invariant quote view of these sessions, built once per adapter (EP-2)."""
        if getattr(self, '_prepared_quotes', None) is None:
            self._prepared_quotes = trend_account.PreparedQuotes(self.quotes, self.sessions.strftime('%Y-%m-%d').tolist())
        return self._prepared_quotes

    def audit(self, tables, targets, cost=1.):
        self._base_invariant()
        self._check(tables, targets)
        result = self.market_engine.audit(tables, self.quotes, self.events, cost=cost, initial_cash=self.initial_cash,
                                           prepared=self._prepared())
        self._base_invariant()
        return result

    def _base_invariant(self):
        if hasattr(self, 'base_execution_quotes'):
            pd.testing.assert_frame_equal(self.quotes, self.base_execution_quotes, check_exact=True)
            require(self.sources['quotes'] == self.session['quotes'], 'Source85 executable quote identity changed')

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        require(not withdrawal and delay in (1, 2) and cost in (1., 2.), 'execution leaves admitted variants')
        if self.mode == 'native':
            name = 'delay' if delay == 2 else ('cost' if cost == 2. else 'normal')
            require(not (delay == 2 and cost == 2.), 'combined untested stress path is unavailable')
            if getattr(self, 'native_decision', None) is not None:
                from quant_research_signal_runtime.trend_deployed import decision, prepare_market
                config = self.native_decision['config']
                market = prepare_market(self.quotes, self.native_decision['symbols'])
                def decide(day, portfolio):
                    return decision(day, portfolio, quotes=market,
                                    symbols=self.native_decision['symbols'], config=config)
                tables, audit = self.market_engine.replay(self.quotes, self.events,
                    self.sessions.strftime('%Y-%m-%d').tolist(), decide, cost=cost, delay=delay,
                    initial_cash=self.initial_cash, prepared=self._prepared())
                self._check(tables, targets)
                return tables, audit
            tables = {table: pd.read_parquet(verify_ref(ref, self.workspace))
                      for table, ref in self.base_accounts[name].items()}
            require(tables['execution_contract'].iloc[0].delay == delay and
                    tables['execution_contract'].iloc[0].cost == cost, 'cached native execution variant differs')
            return tables, self.audit(tables, targets, cost)
        dates = self.sessions.strftime('%Y-%m-%d').tolist()
        columns = list(targets.columns)
        rows = dict(zip(targets.index.strftime('%Y-%m-%d'), targets.to_numpy().tolist()))
        rebalance = set(pd.DatetimeIndex(details['decisions']).strftime('%Y-%m-%d'))
        close = self._closes()

        def decide(day, portfolio):
            weights = dict(zip(columns, rows[day]))
            # Preserve every declared numerical weight, including cash-policy
            # zeros. The complete target grid makes the independent comparison
            # exact and avoids an untyped, empty target column.
            target_positions = {s: {'target_weight': float(w)} for s, w in weights.items()}
            orders = []
            if day in rebalance:
                orders = declared_close_orders(weights, portfolio['holdings'], portfolio['total_value'],
                                               lambda symbol: close[day, symbol])
            return {'orders': orders, 'target_portfolio': {'target_positions': target_positions},
                    'decision_model': 'declared_close_target_policy', 'decision_date': day}
        tables, audit = self.market_engine.replay(self.quotes, self.events, dates, decide, cost=cost, delay=delay,
                                                  initial_cash=self.initial_cash, prepared=self._prepared())
        self._check(tables, targets)
        return tables, audit


def _cohort(packet, config, window):
    """The frozen cohort a provider names; the request must ask for exactly its window."""
    name = config.get('cohort')
    require(name in packet['cohorts'], 'cohort absent from the frozen trend provider')
    require(packet['cohorts'][name]['window'] == window, 'request differs from the frozen cohort window')
    return name


def load(request):
    """Verify the frozen graph and read the requested cohort's admitted trend view, with no account run."""
    from quant_research.lanes import stocks, fsta
    from quant_research.adapters import market_inputs
    from quant_research_signals import aer, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    packet = _read(request['config']['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown trend signal provider packet')
    scope = _scope(packet['scope'])
    if request.get('mandate', {}).get('purpose') == 'research':
        _verify_research(packet, request)
    require(request['lane'] == LANE and request['execution']['initial_cash'] == scope['initial_cash'],
            'request leaves frozen lane or capital')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'frozen account runtime or environment changed')
    require(packet['engine'] == {'module': trend_account.__name__, 'sha256': file_hash(trend_account.__file__)},
            'trend account engine changed after freeze')
    cohort = _cohort(packet, request['config'], request.get('window'))
    for ref in _cohort_sources(packet, cohort):
        verify_ref(ref, request['workspace'])
    frozen = packet['cohorts'][cohort]
    view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
    return packet, cohort, view


def prepare(request):
    """Continuity's ordinary provider entry. It never calls another provider."""
    started = time.perf_counter()
    config = dict(request['config'])
    role = config.get('role')
    require(config.get('packet_ref') and role, 'provider needs a frozen packet and a role')
    packet, cohort, view = load(request)
    frozen = packet['cohorts'][cohort]
    require(role == 'base' or role in frozen['roles'], 'role absent from the frozen trend provider')
    require(request.get('experiment') is not None or request.get('mandate', {}).get('purpose') != 'research',
            'formal trend preparation requires its frozen economic definition')
    frozen_definition = frozen['roles']['candidate']['definition']
    if request.get('experiment') is not None:
        require(Experiment(**request['experiment']).design_hash == Experiment(**frozen_definition).design_hash,
                'request economic definition differs from the frozen trend candidate')
    if role == 'base' and packet.get('deployed_base'):
        require(request.get('item') is None and request.get('cohort') is None,
                'Source85 benchmark request cannot select a candidate callback')
        policy = trend_base.resolve(packet['deployed_base'], frozen_definition, request['window'], request['workspace'])
        require(policy == frozen['base_policy'], 'deployed Base route differs from its frozen trial and cohort')
        result = trend_base.prepare(policy, packet['scope'], request['workspace'], account_type=SignalTrend)
        elapsed = time.perf_counter()-started
        require(elapsed <= packet['scope']['prepare_seconds'], 'account preparation exceeded frozen time budget')
        result['signal_preparation'] = {'total_prepare_seconds': elapsed}
        return result
    account = SignalTrend(packet, cohort, view, config, request['workspace'])
    require(request.get('window') == {'start': str(account.sessions[0].date()), 'end': str(account.sessions[-1].date())},
            'request differs from the frozen admitted window')
    require(list(request['constraints']['assets']) == account.assets, 'request leaves the frozen asset scope')
    measured = {}
    if role == 'base':
        targets = pd.DataFrame(index=account.sessions)
        mode = 'stateful_native'
        details = {'decisions': account.sessions[:-1], 'decision_mode': mode,
                   'receipt': pd.DataFrame({'formation_date': account.sessions, 'decision_mode': mode,
                       'policy_config_sha256': canonical_hash(config),
                       'source_gate_sha256': frozen['references']['admission']['sha256']})}
        identity = None
    else:
        specs = {name: specification(body) for name, body in frozen['roles'].items()}
        bundles = adapter.build_signals_once(tuple(specs.values()), view)
        spec = specs[role]
        # compute and evaluate prepare every role in the same worker process (EP-2).
        bundle = dict(zip(specs, bundles))[role]
        targets, details = adapter.legacy_output(bundle, spec.roles[0])
        targets = targets.reindex(account.sessions)
        from quant_research_signals import trend, trend_fundamental
        # Fixed-phase signals retain a final-session formation. The execution
        # engine, rather than the signal calendar, excludes its out-of-window fill.
        fixed_phase = spec.preparation in (trend.confirmation_inputs, trend_fundamental.inputs)
        formation_sessions = account.sessions if fixed_phase else account.sessions[:-1]
        require(set(details['decisions']) <= set(formation_sessions), 'formation dates leave evaluation window')
        require(details.get('decision_mode') == 'declared_target_policy', 'trend weights must be a declared target policy')
        identity = bundle.identity
    # execution.prepare runs the adapter preflight on every returned role, once.
    measured['total_prepare_seconds'] = time.perf_counter()-started
    require(measured['total_prepare_seconds'] <= packet['scope']['prepare_seconds'],
            'account preparation exceeded frozen time budget')
    result = {'adapter': account, 'targets': targets, 'details': details, 'sessions': account.sessions,
              'signal_preparation': measured}
    if identity is not None:
        result['signal_identity'] = identity
    return result
