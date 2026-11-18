"""Independent frozen role providers of one cohort as one campaign adapter (execution skeleton 3b-3).

An ordinary trial prepares its candidate, the mandate benchmarks and its controls, each through
its own frozen provider, then compares and judges them (``continuity.execution``). This adapter
gives ``runner.run_campaign`` the same roles: each role's targets, identity and replay stay with
the adapter its own provider prepared, and the declared evaluator judges the saved accounts.
Lane-neutral: the lane binding supplies the providers, the request and the evaluation spec.
"""
from pathlib import Path

from .contracts import require, verify_ref
from .execution import prepare, provider_call, session_identity, variants, execution_sources
from ..adapters.storage import RunStore, Snapshot
from ..core.experiment import Experiment, canonical_hash


class ProviderCampaign:
    """One candidate on one cohort: every role prepared once from its own frozen provider.

    Roles are 'candidate', every mandate benchmark and 'control:<name>' controls, in the order
    given, as ``continuity.execution.definitions`` names an ordinary trial's roles. Account jobs
    are 'role:variant' for the request's normal, cost and delay execution, so the accounts and the
    qualification provider see the names of an ordinary trial.
    """
    is_fire = False

    def __init__(self, providers, request, workspace, *, evaluation_spec, trial_kind, account_jobs=None):
        roles = list(providers)
        mandate = request['mandate']
        require(roles and roles[0] == 'candidate', 'the candidate is the first campaign role')
        require(set(mandate['benchmarks']) <= set(roles) and
                all(role == 'candidate' or role in mandate['benchmarks'] or role.startswith('control:') for role in roles),
                'campaign roles are the candidate, every mandate benchmark and named controls')
        require(evaluation_spec is not None, 'a provider campaign declares its evaluation spec')
        for ref in request.get('data_refs', []):
            verify_ref(ref, workspace)
        self.request, self.workspace, self.roles = request, Path(workspace), roles
        self.providers = dict(providers)
        self.prepared = {}
        with Snapshot.reuse_scope():
            for role in roles:
                self.prepared[role] = prepare(providers[role], request, self.workspace, role=role)
        candidate = self.prepared['candidate']
        engine = candidate['adapter']
        for role in roles[1:]:
            # The ordinary trial's conditions for comparing roles (continuity.execution.compute).
            p = self.prepared[role]
            require(execution_sources(p['adapter']) == execution_sources(engine),
                    'Base and candidate use different execution sources', role=role)
            require(p['sessions'].equals(candidate['sessions']), 'Base and candidate calendars differ', role=role)
            require(type(p['adapter']).__name__ == type(engine).__name__, 'Base and candidate execution engines differ',
                    role=role)
            require(session_identity(p) == session_identity(candidate), 'Base and candidate execution session inputs differ',
                    role=role)
            require(p['adapter'].initial_cash == engine.initial_cash and p['adapter'].is_fire == engine.is_fire and
                    tuple(p['adapter'].computation_dependencies) == tuple(engine.computation_dependencies),
                    'campaign roles differ in capital or account code', role=role)
        self.is_fire = engine.is_fire
        self.lane, self.initial_cash, self.sources = engine.lane, engine.initial_cash, engine.sources
        self.account_tables = getattr(engine, 'account_tables', None)  # a delivery contract requires them
        self.computation_dependencies = tuple(engine.computation_dependencies)
        self.evaluation_sessions = candidate['sessions']
        self.role_adapters = {role: p['adapter'] for role, p in self.prepared.items()}
        if hasattr(engine, 'execution_sources'):
            self.role_source_identities = {role: p['adapter'].sources for role, p in self.prepared.items()}
        self.specs = [Experiment(**request['experiment'])]
        self.keys = [self.specs[0].item_id]
        self.target_directions = {role: role for role in roles}
        if evaluation_spec['gate']['rule'] == 'campaign_gate_v1' and 'control' not in self.target_directions:
            require('control:control' in roles, 'campaign gate requires its explicit mechanism control')
            self.target_directions['control'] = 'control:control'
            self.role_adapters['control'] = self.role_adapters['control:control']
        self.variants = variants(request['execution'])
        expected = (engine.required_account_jobs(roles, self.variants)
                    if hasattr(engine, 'required_account_jobs') else
                    [(role+':'+variant, role, cost, delay, False)
                     for role in roles for variant, (cost, delay) in self.variants.items()])
        require(not self.is_fire or hasattr(engine, 'required_account_jobs'),
                'household provider must declare its complete account scenarios')
        self.account_jobs = [tuple(job) for job in (expected if account_jobs is None else account_jobs)]
        require(self.account_jobs == [tuple(job) for job in expected],
                'declared campaign jobs differ from the provider required scenarios')
        require(len({job[0] for job in self.account_jobs}) == len(self.account_jobs) and
                {job[1] for job in self.account_jobs} == set(roles), 'campaign account roles repeat or are missing')
        self.evaluation_spec = evaluation_spec
        self.trial_kind = trial_kind
        if evaluation_spec['evaluator'] == 'aer_descriptive_v1':
            from ..core.evaluation import campaign_spec
            from ..core.aer_evaluation import pre_account_evidence
            validated = campaign_spec(evaluation_spec)
            rule = validated['gate']
            require(self.lane == 'adaptive_etf_rotation' and rule['criteria'] == mandate['criteria'] and
                    rule['base'] == mandate['target'] and rule['control'] in self.prepared,
                    'AER campaign gate differs from the actual lane criteria, deployed Base or necessary control')
            self.pre_account_evidence = pre_account_evidence(self.prepared, criteria=rule['criteria'],
                initial_cash=self.initial_cash, control=rule['control'], base=rule['base'])
            require(self.pre_account_evidence['descriptive_feasibility_passed'],
                    'AER required sleeve fails original first-positive capital feasibility')
        # EP-8: an automatic account worker prepares a job's role through the same public prepare.
        self.prepare_spec = {role: (providers[role], request, str(self.workspace), role) for role in roles}
        self.evaluation_identity = {'mandate_sha256': canonical_hash(mandate), 'roles': roles,
                                    'variants': {name: list(value) for name, value in self.variants.items()},
                                    'trial_kind': trial_kind,
                                    'providers': {role: canonical_hash(providers[role]) for role in roles}}
        if self.is_fire or account_jobs is not None:
            self.evaluation_identity['account_jobs'] = self.account_jobs

    def targets(self, key, role):
        require(key == self.keys[0], 'unknown provider campaign candidate')
        p = self.prepared[role]
        return p['targets'], p['details']

    def preflight(self, targets, details):
        require(False, 'a provider campaign preflights each target with its own role adapter')

    def evaluation_context(self, refs, account_root):
        """What benchmark_trial_v1 needs besides the accounts; the IO stays here, as in evaluate."""
        mandate, request, workspace = self.request['mandate'], self.request, self.workspace
        accounts = {name: refs[name] for name, *_ in self.account_jobs}

        def qualify(comparisons):
            return provider_call(mandate['qualification'], {**request, 'accounts_root': str(account_root),
                'accounts': accounts, 'comparisons': comparisons,
                'audits': {name: ref['audit'] for name, ref in accounts.items()}}, workspace)

        def load_account(name):
            from ..adapters.storage import file_hash
            ref = accounts[name]
            cache = RunStore(account_root)
            tables, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
            require(file_hash(cache.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'] and
                    manifest['audit']['status'] == 'passed', 'evaluation account manifest or audit changed')
            return tables
        return {'mandate': mandate, 'variants': self.variants, 'roles': self.roles, 'trial_kind': self.trial_kind,
                'sessions': self.evaluation_sessions, 'qualify': qualify,
                'prepared': self.prepared, 'request': request, 'account_refs': accounts, 'initial_cash': self.initial_cash,
                'evaluation_spec': self.evaluation_spec,
                'load_account': load_account,
                'verify_handoff': lambda ref: verify_ref(ref, workspace)}
