"""Declared role providers on the existing task/campaign/cohort lifecycle.

This is the binding for the public batch actions, not another scheduler or ledger.
Lane modules freeze their signals; this module owns requests, Base selection and
the identity that must remain unchanged on resume.
"""
from copy import deepcopy
from importlib import import_module
from pathlib import Path
import shutil
import sys
import time
import uuid
import math

from quant_research.adapters.storage import RunStore, read_json, file_hash
from quant_research.continuity.contracts import require, verify_ref, runtime_identity, verify_provider
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.execution import prepare
from quant_research.core.experiment import Experiment, canonical_hash
from quant_research.core.evaluation import campaign_spec, CAMPAIGN_GATES, TARGET_DIFFERENCE_GATE
from quant_research_signal_runtime.provider import reference

SCHEMA = 'signal_role_batch_v1'
MODULES = ('quant_research_signal_runtime.trend_provider', 'quant_research_signal_runtime.aer_provider',
           'quant_research_signal_runtime.fire_provider', 'quant_research_signal_runtime.emn_provider')


def validate(config):
    require(config.get('schema') == SCHEMA, 'unknown role batch schema')
    require(config.get('items') and config.get('output_root') and config.get('account_cache'),
            'role batch needs items and output/account roots')
    for key, item in config['items'].items():
        require(key == item['definition']['item_id'], 'batch item differs from its economic definition')
        require(item['provider_module'] in MODULES, 'batch provider must be a public lane adapter')
        cohorts = item['provider_input'].get('cohorts', {})
        require(cohorts and all(row.get('specifications', {}).get('candidate', {}).get('definition') ==
                               item['definition'] for row in cohorts.values()),
                'candidate signal definition differs from the registered economic definition')
        campaign_spec(item['evaluation_spec'])
        role_scope = item['provider_input'].get('role_scope')
        if role_scope is not None:
            require(item['provider_module'] == 'quant_research_signal_runtime.aer_provider'
                    and isinstance(role_scope, dict) and isinstance(role_scope.get('mandatory'), list),
                    'supplemental role scope requires an explicit AER mandatory list')
            gate = item['evaluation_spec']['gate']
            require(gate.get('rule') == 'aer_event_activity_v1' and 'candidate' in role_scope['mandatory']
                    and gate.get('control') in role_scope['mandatory'],
                    'AER primary activity control cannot be supplemental')
        require(item.get('feasibility_ref'), 'batch item needs its frozen feasibility card')


def research_evidence_contract(items, windows, mandate, *, scope='research'):
    """Keep the user-approved trend rule mandatory at the formal boundary."""
    if scope == 'historical_supplement':
        return  # Original definitions/evaluation are bound separately by supplement_admission.
    if mandate.get('purpose') != 'research' or mandate['lane'] != 'trend_following':
        return
    years = [name for name in windows if name.startswith('cash_start_')]
    require(set(years) == {'cash_start_'+str(year) for year in range(2020, 2027)} and 'continuous' in windows,
            'trend research requires all seven annual cohorts and its continuous risk account')
    expected = {'evaluator': 'annual_benchmark_v1', 'annual_cohorts': years, 'continuous_cohort': 'continuous'}
    for item in items.values():
        gate = item['evaluation_spec']['gate']
        require(item.get('pooled_evaluation') == expected and
                item['evaluation_spec']['evaluator'] == 'benchmark_trial_v1' and
                gate.get('rule') == TARGET_DIFFERENCE_GATE and gate.get('level') == 'pooled' and
                gate.get('above') == .05 and gate.get('minimum') == 12 and gate.get('cohorts') == years and
                gate.get('on_shortfall') == 'stop' and gate.get('pair', [None])[0] == 'candidate' and
                gate['pair'][1] in ('control:direct_parent', 'control:parent7'),
                'formal trend batch differs from its frozen pooled evidence contract')


def _selection_history(ledger, state, card, *, historical):
    from quant_research.continuity import session
    session._require_selection_history(ledger, state, card)
    require(card['classification'] in ('inherited', 'duplicate') if historical else
            card['classification'] not in ('duplicate', 'unknown'),
            'batch classification differs from its research task scope')


def freeze(ledger, *, run_id, input_ref, destination):
    from . import workflow
    from .release import freeze_release, runtime_paths
    from quant_research.adapters.admission import assess_feasibility
    config = read_json(verify_ref(input_ref, ledger.workspace))
    validate(config)
    body = workflow.task(ledger, run_id)
    require(body['status'] == 'active', 'freeze requires an active task')
    period, windows = workflow.period_windows(body, ledger.workspace)
    historical = body.get('scope') == 'historical_supplement'
    if historical:
        from quant_research.continuity.period_coverage import supplement_admission
        admitted = supplement_admission([Experiment(**row['definition']).to_dict()
                                         for row in config['items'].values()], body, ledger.workspace)
        legacy_links = admitted.get('definition_bindings', {})
        inventory_ids = {legacy_links.get(item, {}).get('inventory_candidate_id', cid)
                         for item, cid in admitted['definitions'].items()}
        require(inventory_ids <= set(period['strategy_ids']),
                'batch definitions leave selected historical inventory')
    else:
        require(not period.get('strategy_ids') or set(config['items']) == set(period['strategy_ids']),
                'batch items differ from frozen period denominator')
    workflow._research_paths(ledger, body, [destination, config['output_root'], config['account_cache']])
    state = ledger.status()['state']
    mandate = ledger.mandate(state)
    research_evidence_contract(config['items'], windows, mandate, scope=body.get('scope', 'research'))
    # These are the same dispatch checks, performed before copying providers or
    # acquiring a representative account. A malformed later item must not leave
    # a partially frozen batch and force unrelated account verification again.
    for item in config['items'].values():
        card = read_json(verify_ref(item['feasibility_ref'], ledger.workspace))
        assess_feasibility(card, workspace=ledger.workspace)
        if mandate.get('purpose') == 'research':
            _selection_history(ledger, state, card, historical=historical)
    paths = runtime_paths(ledger.workspace)
    for package in ('quant_research_signals', 'quant_research_signal_runtime'):
        paths |= set((Path(ledger.workspace)/'src'/package).glob('*.py'))
    release = freeze_release(ledger.workspace, paths)
    root = Path(destination)
    require(not root.exists(), 'batch freeze destination already exists')
    from . import batch_performance
    perf_timer = batch_performance.journal(body, ledger.workspace)
    items, scope = {}, None
    for key, item in config['items'].items():
        require(item['definition']['lane'] == body['lane'], 'batch definition belongs to another lane')
        declaration = {**item['provider_input'], 'source_release': release}
        module = import_module(item['provider_module'])
        require(module.LANE == body['lane'], 'provider module belongs to another lane')
        with perf_timer.stage('provider_freeze', parent_mechanism=key):
            frozen = module.freeze_declaration(
                declaration, workspace=ledger.workspace, destination=root/key)
        require(bool(frozen['providers']) and
                (set(frozen['providers']) <= set(windows) if historical else
                 set(frozen['providers']) == set(windows)),
                'public provider lacks the declared cohort matrix')
        current = frozen['scope']
        budget = {k: current[k] for k in ('concurrency', 'process_tree_rss_bytes', 'task_seconds')}
        require(scope is None or scope == budget, 'batch candidates have different resource budgets')
        scope = budget
        providers = {}
        for cohort, raw in frozen['providers'].items():
            require('candidate' in raw and 'base' in raw, 'provider lacks candidate or true Base')
            roles = {}
            for role, provider in raw.items():
                name = (mandate['target'] if role == 'base' else role if role == 'candidate' or
                        role in mandate['benchmarks'] or role.startswith('control:') else 'control:'+role)
                require(name not in roles, 'provider roles collide after naming')
                roles[name] = provider
            providers[cohort] = {'candidate': roles.pop('candidate'), **roles}
        items[key] = {'definition': item['definition'], 'providers': providers,
                      'evaluation_spec': item['evaluation_spec'], 'feasibility_ref': item['feasibility_ref']}
        if declaration.get('role_scope') is not None:
            require(frozen.get('role_scope') == declaration['role_scope'], 'frozen supplemental role scope changed')
            items[key]['role_scope'] = deepcopy(frozen['role_scope'])
        if item.get('pooled_evaluation') is not None:
            require(item['pooled_evaluation'] == {'evaluator': 'annual_benchmark_v1',
                'annual_cohorts': [n for n in windows if n.startswith('cash_start_')],
                'continuous_cohort': 'continuous'}, 'unsupported annual evidence specification')
            items[key]['pooled_evaluation'] = item['pooled_evaluation']
    # New declarations may use the 2026-11-13 user-authorized 8 GiB ceiling.
    # Dispatch still enforces each manifest's frozen budget, including old 4 GiB batches.
    require(scope['concurrency'] in (1, 2) and 0 < scope['process_tree_rss_bytes'] <= 8 << 30 and
            type(scope['task_seconds']) in (int, float) and math.isfinite(scope['task_seconds']) and
            scope['task_seconds'] > 0,
            'batch exceeds adopted process or memory scope')
    manifest = {'schema': SCHEMA, 'lane': body['lane'], 'items': items, 'windows': windows,
                'task_scope': body.get('scope', 'research'),
                'target': mandate['target'], 'base_strategy_id': mandate['benchmarks'][mandate['target']]['strategy_id'],
                'source_release': release, 'scope': scope}
    store = RunStore(root)
    store.freeze('roles.json', manifest)
    manifest_ref = reference(root/'roles.json')
    shutil.copyfile(__file__, root/'base_provider.py')
    entry = reference(root/'base_provider.py')
    base = {'entrypoint': entry, 'function': 'prepare_base', 'dependency_mode': 'frozen',
            'dependency_modules': {__name__: entry}, 'dependencies': [entry, manifest_ref],
            'strategy_id': manifest['base_strategy_id'],
            'reference_refs': deepcopy(mandate['benchmarks'][mandate['target']].get('reference_refs', [])),
            'config': {'manifest_ref': manifest_ref}}
    store.freeze('provider.json', base)
    plan = {'schema': SCHEMA, 'run_id': run_id, 'lane': body['lane'], 'item_ids': list(items),
            'manifest_ref': manifest_ref, 'provider_ref': reference(root/'provider.json'),
            'period_plan_ref': body['period_plan_ref'], 'input_ref': input_ref, 'source_release': release,
            'output_root': config['output_root'], 'account_cache': config['account_cache']}
    if body['lane'] == 'trend_following' and any(
            row['evaluation_spec']['evaluator'] == 'benchmark_trial_v1' for row in items.values()):
        from . import trend_qualification
        shutil.copyfile(trend_qualification.__file__, root/'qualification.py')
        entry = reference(root/'qualification.py')
        plan['qualification'] = {'entrypoint': entry, 'function': 'qualify', 'dependency_mode': 'frozen',
            'dependency_modules': {trend_qualification.__name__: entry}, 'dependencies': [entry], 'config': {}}
    store.freeze('batch.json', plan)
    plan_ref = reference(root/'batch.json')
    expected = batch_performance.workload(config, manifest, mandate)
    perf_timer.event('batch_expectation', plan_sha256=plan_ref['sha256'], workload=expected)
    return {'plan_ref': plan_ref, 'provider_ref': reference(root/'provider.json'), 'workload': expected}


def _manifest(ref, workspace):
    data = read_json(verify_ref(ref, workspace))
    require(data.get('schema') == SCHEMA, 'unknown frozen role manifest')
    return data


def period_execution_scope(body, spec, workspace, payload):
    """Project only evidence-bound supplemental roles after their full audit."""
    if body.get('lane') != 'adaptive_etf_rotation' or spec.get('kind') != 'campaign':
        return None
    plan = read_json(verify_ref(spec['plan_ref'], workspace))
    binding = plan.get('delivery_contract', {})
    manifest_ref = binding.get('base_provider', {}).get('config', {}).get('manifest_ref')
    if manifest_ref is None:
        return None
    manifest = read_json(verify_ref(manifest_ref, workspace))
    if manifest.get('schema') != SCHEMA:
        return None
    item = manifest['items'][spec['item_id']]
    if item.get('role_scope') is None:
        return None

    require(canonical_hash(plan) == spec['campaign_id'] and
            spec['comparison_id'] == 'campaign:'+spec['campaign_id']+':'+spec['item_id'],
            'period role scope differs from its frozen campaign')
    definition = Experiment(**item['definition']).to_dict()
    require([Experiment(**entry).to_dict() for entry in plan['experiments']] == [definition] and
            definition['item_id'] == spec['item_id'] and
            candidate_identity(definition) == spec['candidate_id'] and
            plan['lane'] == manifest['lane'] == definition['lane'] == body['lane'],
            'period role scope differs from its candidate definition or lane')
    target = manifest['target']
    gate = item['evaluation_spec']['gate']
    require(plan.get('evaluation_spec') == item['evaluation_spec'] and
            gate.get('rule') == 'aer_event_activity_v1' and
            binding['base_role'] == spec['base_role'] == gate.get('base') == target and
            target != 'candidate', 'period role scope changes the evaluator or true Base')
    campaign_spec(item['evaluation_spec'])
    windows, providers = manifest['windows'], item['providers']
    require(set(windows) == set(providers) and all(target in roles for roles in providers.values()),
            'period role scope lacks its full cohort or true Base matrix')
    names = [name for name, window in windows.items() if window == spec['window']]
    require(len(names) == 1, 'period role scope requires one exact cohort window')
    from .aer_provider import _cohort_role_scope
    scope = _cohort_role_scope({name: set(roles)-{target} for name, roles in providers.items()},
                               item['role_scope'], workspace)
    require(target not in scope['mandatory']+scope['supplemental'] and
            gate.get('control') in scope['mandatory'],
            'period primary activity control or true Base cannot be supplemental')
    current = providers[names[0]]
    require(not any(role.startswith('base:') for role in current),
            'period provider role collides with a true Base account alias')
    require(plan['evaluation_inputs']['providers'] ==
            {role: canonical_hash(provider) for role, provider in current.items()},
            'period role scope differs from frozen cohort providers')

    scenarios = ('normal', 'cost', 'delay')
    expected = {role+':'+scenario for role in current for scenario in scenarios}
    expected |= {'base:candidate:'+scenario for scenario in scenarios}
    pairs = {role+':'+scenario: ['candidate:'+scenario, role+':'+scenario]
             for role in current if role != 'candidate' for scenario in scenarios}
    pairs.update({'base:candidate:'+scenario: ['candidate:'+scenario, 'base:candidate:'+scenario]
                  for scenario in scenarios})
    require(spec['candidate_role'] == 'candidate:normal' and set(spec['accounts']) == expected and
            set(spec['candidate_accounts']) == {'candidate:'+scenario for scenario in scenarios} and
            spec['pairs'] == pairs,
            'period role scope lacks actual roles, scenarios or matching pairs')
    from quant_research.continuity.period_coverage import _EXECUTION_FIELDS
    require(payload == {'pairs': spec['pairs'], 'capital': spec['initial_cash'],
                        'roles': {role: {field: account['identity'].get(field)
                                         for field in _EXECUTION_FIELDS}
                                  for role, account in spec['accounts'].items()}},
            'period role scope differs from the actual signature payload')
    removed = {role+':'+scenario for role in scope['supplemental'] if role in current
               for scenario in scenarios}
    for role in removed:
        scenario = role.rsplit(':', 1)[1]
        require(payload['roles'][role] == payload['roles']['candidate:'+scenario],
                'supplemental period role changes funding or execution', role=role)
    projected = deepcopy(payload)
    projected['roles'] = {role: row for role, row in projected['roles'].items() if role not in removed}
    projected['pairs'] = {role: pair for role, pair in projected['pairs'].items() if role not in removed}
    projected['role_scope'] = scope
    refs = [spec['plan_ref'], manifest_ref]
    for absent in scope['absent'].values():
        for evidence in absent.values():
            if evidence['evidence_ref'] not in refs:
                refs.append(evidence['evidence_ref'])
    return projected, refs


def execution_guard(plan, workspace):
    from .observation import Guard
    manifest = _manifest(plan['manifest_ref'], workspace)
    guard = Guard(read_json(verify_ref(plan['provider_ref'], workspace)))
    for item in manifest['items'].values():
        for providers in item['providers'].values():
            for provider in providers.values():
                verify_provider(provider, workspace)
                guard.allowed.update([provider['entrypoint']['sha256'],
                                      *(ref['sha256'] for ref in provider.get('dependency_modules', {}).values())])
    if plan.get('qualification'):
        verify_provider(plan['qualification'], workspace)
        guard.allowed.add(plan['qualification']['entrypoint']['sha256'])
    return guard


def prepare_base(request):
    """Resolve the true Base by full economic identity and exact cohort, with no old code."""
    manifest = _manifest(request['config']['manifest_ref'], request['workspace'])
    require(manifest['lane'] == request['lane'], 'Base manifest belongs to another lane')
    names = [name for name, window in manifest['windows'].items() if window == request['window']]
    items = [item for item in manifest['items'].values()
             if candidate_identity(Experiment(**item['definition']).to_dict()) ==
                candidate_identity(Experiment(**request['experiment']).to_dict())]
    require(len(names) == len(items) == 1, 'Base requires one exact definition and cohort')
    provider = items[0]['providers'][names[0]][manifest['target']]
    mandate = deepcopy(request['mandate'])
    mandate['benchmarks'][mandate['target']] = provider
    return prepare(provider, {**request, 'mandate': mandate}, request['workspace'], role=manifest['target'])


class Binding:
    def __init__(self, ledger, plan, manifest, mandate, body=None):
        self.ledger, self.plan, self.manifest, self.mandate = ledger, plan, manifest, mandate
        self.body = body

    def verify(self):
        self.release_started = time.perf_counter()
        from .release import verify_release, runtime_paths
        return verify_release(self.plan['source_release'], self.ledger.workspace,
                              required_paths=runtime_paths(self.ledger.workspace),
                              entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))

    def check_registered(self, key, spec):
        original = read_json(verify_ref(spec['plan_ref'], self.ledger.workspace))
        item, cohort = key
        row = self.manifest['items'][item]
        require([Experiment(**value).to_dict() for value in original['experiments']] ==
                [Experiment(**row['definition']).to_dict()], 'registered definition differs')
        require(original.get('evaluation_spec') == row['evaluation_spec'] and
                original['evaluation_inputs']['providers'] ==
                {role: canonical_hash(p) for role, p in row['providers'][cohort].items()},
                'registered provider or evaluator differs')
        require(original['delivery_contract']['base_provider'] ==
                read_json(verify_ref(self.plan['provider_ref'], self.ledger.workspace)), 'registered true Base differs')

    def completed(self, spec):
        from .workflow import _completed
        return _completed(spec, self.ledger.workspace)

    reference = staticmethod(reference)

    def classification(self, key, spec):
        row = self.manifest['items'][key[0]]
        return read_json(verify_ref(row['feasibility_ref'], self.ledger.workspace))['classification']

    def root(self, key, spec):
        return Path(spec['plan_ref']['path']).parent.parent if spec else Path(self.plan['output_root'])/key[0]/key[1]

    def request(self, key):
        item, cohort = key
        row = self.manifest['items'][item]
        providers = row['providers'][cohort]
        definition = Experiment(**row['definition']).to_dict()
        mandate = deepcopy(self.mandate)
        mandate['benchmarks'] = {role: providers[role] for role in mandate['benchmarks']}
        constraints = mandate['constraints']
        if self.manifest.get('task_scope') == 'historical_supplement':
            from quant_research.continuity.period_coverage import implementation_constraints
            require(self.body is not None and self.body.get('scope') == 'historical_supplement',
                    'historical provider preparation needs its actual task scope')
            constraints = implementation_constraints(mandate, self.body, candidate_identity(definition),
                self.ledger.workspace, experiment=row['definition'])
        request = {'lane': self.manifest['lane'], 'window': self.manifest['windows'][cohort],
                   'execution': mandate['execution'], 'constraints': constraints, 'mandate': mandate,
                   'runtime': runtime_identity(), 'experiment': definition,
                   'implementation_checks': True,
                   'require_dependency_modules': True}
        return providers, request

    def unit(self, key):
        providers, request = self.request(key)
        return {'providers': providers, 'request': request}, {
            role: (provider, request, str(self.ledger.workspace), role) for role, provider in providers.items()}

    def options(self, key, spec):
        options = {'_ledger': self.ledger, 'account_cache': self.plan['account_cache'],
                   'comparison_protocol': 'descriptive_comparison_v1'}
        if self.body is not None and self.body.get('scope') == 'historical_supplement':
            from quant_research.continuity.period_coverage import supplement_admission
            definition = Experiment(**self.manifest['items'][key[0]]['definition']).to_dict()
            options['_historical_admission'] = supplement_admission([definition], self.body, self.ledger.workspace)
        if spec:
            recovery = read_json(verify_ref(spec['plan_ref'], self.ledger.workspace)).get('execution_recovery_ref')
            if recovery:
                options['execution_recovery_ref'] = recovery
        return options

    def prepare(self, key, store):
        self.active_cohort = key
        self.prepare_started = time.perf_counter()
        from quant_research.continuity.provider_campaign import ProviderCampaign
        providers, request = self.request(key)
        row = self.manifest['items'][key[0]]
        card = read_json(verify_ref(row['feasibility_ref'], self.ledger.workspace))
        store.freeze('feasibility.json', card)
        return ProviderCampaign(providers, request, self.ledger.workspace,
                                evaluation_spec=row['evaluation_spec'], trial_kind='exploration'), card

    def gate_count(self, key):
        providers, request = self.request(key)
        rule = self.manifest['items'][key[0]]['evaluation_spec']['gate']
        targets = {}
        for role in rule['pair']:
            row = prepare(providers[role], request, self.ledger.workspace, role=role)
            targets[role] = (row['targets'], row['details'])
        count, _, _ = CAMPAIGN_GATES[rule['rule']]
        return {'window': request['window'], 'count': count(targets, targets['candidate'][1]['decisions'], rule)}

    def receipt_root(self, item):
        return Path(self.plan['output_root'])/item/'gate'


def run(ledger, *, plan_ref, item_ids=None, dry_run=False):
    from . import workflow
    from .observation import Guard, observe_process
    from quant_research.continuity import cohort_batch, session
    from quant_research.runner import AccountWorkers, run_campaign
    from quant_research.continuity.ledger import reuse_verified_ledger_reads
    from quant_research.adapters import placement
    placed = placement.apply()
    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    manifest = _manifest(plan['manifest_ref'], ledger.workspace)
    body = workflow.task(ledger, plan['run_id'])
    workflow._research_paths(ledger, body, [plan['output_root'], plan['account_cache']])
    _, windows = workflow.period_windows(body, ledger.workspace)
    require(plan['period_plan_ref'] == body['period_plan_ref'] and manifest['windows'] == windows,
            'role batch period matrix changed')
    selected = item_ids or plan['item_ids']
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(manifest['items']),
            'unknown or repeated batch selection')
    state = ledger.status()['state']
    mandate = ledger.mandate(state)
    require(manifest['lane'] == body['lane'] == mandate['lane'], 'role batch belongs to another lane')
    require(manifest.get('task_scope', body.get('scope', 'research')) == body.get('scope', 'research'),
            'batch task scope changed')
    research_evidence_contract(manifest['items'], windows, mandate, scope=body.get('scope', 'research'))
    binding = Binding(ledger, plan, manifest, mandate, body)
    # Settlement and dispatch make their own authoritative reads.
    del state
    matrix = workflow.comparisons(body, windows, selected)
    if body.get('scope') == 'historical_supplement':
        # Selection limits this batch's work, never the task's full coverage denominator.
        matrix = {key: spec for key, spec in matrix.items()
                  if key[1] in manifest['items'][key[0]]['providers']}
    from . import batch_performance
    perf_timer = batch_performance.journal(body, ledger.workspace)
    previous_observations = batch_performance.report(perf_timer) or {}
    forecast = previous_observations.get('forecasts', {}).get(plan_ref['sha256'])
    if forecast:
        print(f"batch {plan_ref['sha256']} release={forecast.get('release_commit')} "
              f"expected Base accounts={forecast['estimated_unique_base_accounts']}", file=sys.stderr, flush=True)
    pending, registered = cohort_batch.settle(ledger, body, matrix, binding, dry_run=dry_run)
    if not pending:
        return {'run_id': body['run_id'], 'status': 'completed', 'dispatched_cohorts': 0,
                'registered_cohorts': registered, 'candidate_performance': batch_performance.report(perf_timer)}
    require(body['status'] == 'active', 'closed task has incomplete batch')
    if not dry_run:
        from quant_research.continuity.order_service import reject_legacy_dispatch
        reject_legacy_dispatch(ledger)
    state = ledger.status()['state']
    require(ledger.mandate(state) == mandate, 'role batch mandate changed during settlement')
    ledger._preflight(state)
    if mandate.get('purpose') == 'research':
        # ProviderCampaign has no native adapter.context. Bind its task/history
        # before dispatch just as the ordinary campaign path does.
        session.require_session(ledger, state, batch=True)
        for item in selected:
            card = read_json(verify_ref(manifest['items'][item]['feasibility_ref'], ledger.workspace))
            _selection_history(ledger, state, card, historical=body.get('scope') == 'historical_supplement')
    del state
    base = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    require(mandate['benchmarks'][mandate['target']] == base, 'batch differs from admitted true Base')
    binding.verify()
    guard = execution_guard(plan, ledger.workspace)
    guard.install()
    if dry_run:
        for key in pending:
            binding.prepare(key, RunStore(Path(plan['output_root'])/'preflight'/key[0]/key[1]))
        worker_pid = None
        if manifest['scope']['concurrency'] == 2:
            _, worker_spec = binding.unit(pending[0])
            with AccountWorkers(2, worker_spec, budget=manifest['scope']['process_tree_rss_bytes']) as workers:
                probe = workers.start_probe({'role': 'candidate'})
                if probe is not None:
                    measured = probe.result()
                    require('error' not in measured, 'worker public preparation failed', observation=measured)
                    worker_pid = measured['pid']
        return {'run_id': body['run_id'], 'status': 'dry_run_ready', 'pending_cohorts': pending,
                'worker_ready_pid': worker_pid, 'placement': placed, 'accounts_computed': 0, 'central_writes': 0,
                'workload': forecast}
    receipts = {}
    for item in selected:
        rule = manifest['items'][item]['evaluation_spec']['gate']
        if rule.get('level') == 'pooled':
            receipts.update(cohort_batch.pooled_receipts([key for key in matrix if key[0] == item], binding, rule))
    # Every read still verifies all current event-body fingerprints in its own
    # transaction. Reuse only the decoded projection across this serial batch.
    def observed_campaign(adapter, root, **options):
        key = binding.active_cohort
        saved = (Path(root)/adapter.lane/'items'/key[0]/'result.json').is_file()
        started = time.perf_counter()
        results = run_campaign(adapter, root, **options)
        phases = {'release_and_setup': binding.prepare_started-binding.release_started,
                  'role_preparation': started-binding.prepare_started, 'campaign': time.perf_counter()-started}
        batch_performance.observe_candidate(perf_timer, plan_ref['sha256'], manifest['target'],
                                           key, results, phases, saved, len(adapter.prepared['candidate']['sessions']))
        # A whole matrix can arrive in one command. Surface the evidence while it is running.
        if key == last_by_item[key[0]]:
            check = batch_performance.report(perf_timer)
            if check:
                item = key[0]
                print(f"performance {item}: {check['candidates'].get(item)}, "
                      f"reuse warnings={[w for w in check['warnings'] if w['item_id'] == item]}", file=sys.stderr, flush=True)

        return results

    last_by_item = {key[0]:key for key in pending if key[0] not in receipts or
                    (receipts[key[0]]['receipt']['pooled']['passed'] and
                     'gap' not in receipts[key[0]]['receipt']['cohorts'][key[1]])}
    with reuse_verified_ledger_reads(), session.session_scope(ledger):
        measured = cohort_batch.dispatch(pending, matrix, binding,
            processes=manifest['scope']['concurrency'],
            observe=lambda: observe_process(output=Path(plan['output_root'])/'observations'/(uuid.uuid4().hex+'.json')),
            budget_bytes=manifest['scope']['process_tree_rss_bytes'],
            workers=lambda count, spec: AccountWorkers(count, spec, budget=manifest['scope']['process_tree_rss_bytes']),
            campaign=observed_campaign, receipts=receipts)
    return {'run_id': body['run_id'], 'status': 'completed' if all(r['receipt']['pooled']['passed'] for r in receipts.values())
            else 'insufficient_evidence', 'gate_decisions': cohort_batch.receipt_decisions(receipts),
            'candidate_performance': batch_performance.report(perf_timer),
            'measurement': measured, 'placement': placed, 'old_tools_executions': len(guard.rejected)}


def representative_template(ledger, *, run_id, plan_ref, reference_run_id, destination, output,
                            reason, authorization_ref, cohort='continuous', cost=1., delay=1):
    """Use the existing representative/revise flow for the batch's actual Base."""
    from . import workflow
    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    require(plan['run_id'] == run_id, 'batch plan belongs to another task')
    body = workflow.task(ledger, run_id)
    require(body['status'] == 'active', 'representative inputs need an active task')
    workflow._research_paths(ledger, body, [destination, output])
    root = Path(destination)
    require(not root.exists(), 'representative input directory already exists')
    manifest = _manifest(plan['manifest_ref'], ledger.workspace)
    require(cohort in manifest['windows'], 'unknown representative cohort')
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['benchmarks'][mandate['target']] = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    if plan.get('qualification'):
        mandate['qualification'] = plan['qualification']
    mandate.setdefault('efficiency_policy', {}).update(execution_mode=SCHEMA, require_provider_pool=False)
    # A representative is one actual Base account. The manifest still binds every candidate/cohort.
    binding = Binding(ledger, plan, manifest, mandate, body)
    _, request = binding.request((plan['item_ids'][0], cohort))
    request['mandate'] = mandate
    provider = mandate['benchmarks'][mandate['target']]
    prepared = prepare(provider, request, ledger.workspace, role=mandate['target'])
    from quant_research.continuity.execution import execution_sources
    market = execution_sources(prepared['adapter'])
    previous = workflow.task(ledger, reference_run_id)
    receipt = read_json(verify_ref(previous['validation_ref'], ledger.workspace))
    matches = [a for a in receipt.get('account_refs', []) if
        a['identity'].get('account_window') == request['window'] and
        a['identity']['initial_cash'] == mandate['execution']['initial_cash'] and
        all(a['identity'].get('execution_sources', a['identity']['sources']).get(k) == v
            for k, v in market.items())]
    require(len(matches) == 1, 'reference task lacks one exact Base source/calendar/capital account')
    account, store = matches[0], RunStore(root)
    store.freeze('candidate-mandate.json', mandate)
    store.freeze('base-request.json', request)
    store.freeze('representative-input.json', {'plan_ref': plan_ref, 'request_ref': reference(root/'base-request.json'),
        'output': str(output), 'reference_root': account['root'],
        'reference_account': {k: v for k, v in account.items() if k != 'root'}, 'cost': cost, 'delay': delay})
    store.freeze('revise-input.json', {'mandate': mandate, 'reason': reason, 'authorization_ref': authorization_ref})
    return {'representative_input': str(root/'representative-input.json'), 'revise_input': str(root/'revise-input.json'),
            'reference_account': account['account_id'], 'reference_validation_ref': previous['validation_ref']}
