"""Independent frozen role providers of one cohort as one campaign adapter (execution skeleton 3b-3).

An ordinary trial prepares its candidate, the mandate benchmarks and its controls, each through
its own frozen provider, then compares and judges them (``continuity.execution``). This adapter
gives ``runner.run_campaign`` the same roles: each role's targets, identity and replay stay with
the adapter its own provider prepared, and the declared evaluator judges the saved accounts.
Lane-neutral: the lane binding supplies the providers, the request and the evaluation spec.
"""
from pathlib import Path

from .contracts import require, verify_ref
from .execution import prepare, provider_call, session_identity, variants
from ..adapters.storage import Snapshot
from ..core.experiment import Experiment, canonical_hash


class ProviderCampaign:
    """One candidate on one cohort: every role prepared once from its own frozen provider.

    Roles are 'candidate', every mandate benchmark and 'control:<name>' controls, in the order
    given, as ``continuity.execution.definitions`` names an ordinary trial's roles. Account jobs
    are 'role:variant' for the request's normal, cost and delay execution, so the accounts and the
    qualification provider see the names of an ordinary trial.
    """
    is_fire = False

    def __init__(self, providers, request, workspace, *, evaluation_spec, trial_kind):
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
            require(p['adapter'].sources == engine.sources, 'Base and candidate use different sources', role=role)
            require(p['sessions'].equals(candidate['sessions']), 'Base and candidate calendars differ', role=role)
            require(type(p['adapter']).__name__ == type(engine).__name__, 'Base and candidate execution engines differ',
                    role=role)
            require(session_identity(p) == session_identity(candidate), 'Base and candidate execution session inputs differ',
                    role=role)
            require(p['adapter'].initial_cash == engine.initial_cash and not p['adapter'].is_fire and
                    tuple(p['adapter'].computation_dependencies) == tuple(engine.computation_dependencies),
                    'campaign roles differ in capital or account code', role=role)
        require(not engine.is_fire, 'provider campaigns do not run household withdrawals')
        self.lane, self.initial_cash, self.sources = engine.lane, engine.initial_cash, engine.sources
        self.account_tables = getattr(engine, 'account_tables', None)  # a delivery contract requires them
        self.computation_dependencies = tuple(engine.computation_dependencies)
        self.evaluation_sessions = candidate['sessions']
        self.role_adapters = {role: p['adapter'] for role, p in self.prepared.items()}
        self.specs = [Experiment(**request['experiment'])]
        self.keys = [self.specs[0].item_id]
        self.target_directions = {role: role for role in roles}
        self.variants = variants(request['execution'])
        self.account_jobs = [(role+':'+variant, role, cost, delay, False)
                             for role in roles for variant, (cost, delay) in self.variants.items()]
        self.evaluation_spec = evaluation_spec
        self.trial_kind = trial_kind
        # EP-8: an automatic account worker prepares a job's role through the same public prepare.
        self.prepare_spec = {role: (providers[role], request, str(self.workspace), role) for role in roles}
        self.evaluation_identity = {'mandate_sha256': canonical_hash(mandate), 'roles': roles,
                                    'variants': {name: list(value) for name, value in self.variants.items()},
                                    'trial_kind': trial_kind,
                                    'providers': {role: canonical_hash(providers[role]) for role in roles}}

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
        return {'mandate': mandate, 'variants': self.variants, 'roles': self.roles, 'trial_kind': self.trial_kind,
                'sessions': self.evaluation_sessions, 'qualify': qualify,
                'verify_handoff': lambda ref: verify_ref(ref, workspace)}
