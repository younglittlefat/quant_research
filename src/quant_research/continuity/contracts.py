"""Frozen task contracts and file identities; no strategy selection heuristics."""
from datetime import date, datetime, timezone
from importlib.resources import files
from importlib.metadata import version
import json
import math
import os
import platform
from pathlib import Path

from ..adapters.storage import file_hash
from ..core.experiment import EvidenceError, canonical_hash


def require(condition, reason, **context):
    if not condition:
        raise EvidenceError('continuity', reason, **context)


def utcnow():
    return datetime.now(timezone.utc)


def number(value, *, minimum=0):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= minimum


class BudgetExhausted(EvidenceError):
    pass


def budget_require(condition, resource):
    if not condition:
        raise BudgetExhausted('continuity', 'resource budget exhausted', resource=resource)


def required(payload, names):
    for name in names:
        require(name in payload and payload[name] is not None and payload[name] != '', 'missing field', field=name)


def memory():
    from ..adapters.central import published_memory
    return published_memory()


def runtime_identity():
    root = Path(__file__).resolve().parents[1]
    return {p.relative_to(root).as_posix(): file_hash(p) for p in sorted(root.rglob('*.py'))}


def environment_identity():
    return {'python':platform.python_version(), 'system':platform.system(), 'machine':platform.machine(),
            'packages':{name:version(name) for name in ['numpy','pandas','pyarrow','scipy']},
            # The legacy cash engine retains Python set iteration order. A
            # variable set after interpreter startup is not proof of its actual
            # hash seed, so bind a probe as well as the declared environment.
            'process': {'python_hash_seed': os.environ.get('PYTHONHASHSEED'),
                        'hash_probe': hash('quant-research-native-execution-v1'),
                        'numeric_threads': {name: os.environ.get(name) for name in
                            ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')}}}


def verify_ref(ref, workspace):
    required(ref, ['path', 'sha256'])
    from ..adapters.central import resolve_evidence
    return resolve_evidence(ref, workspace)


def verify_provider(provider, workspace):
    required(provider, ['entrypoint', 'function', 'config', 'dependencies'])
    require(provider['function'].isidentifier(), 'invalid provider function')
    verify_ref(provider['entrypoint'], workspace)
    for ref in provider['dependencies']:
        verify_ref(ref, workspace)
    require(provider.get('dependency_mode', 'verify') in ('verify', 'frozen'), 'unknown dependency loading mode')
    for name, ref in provider.get('dependency_modules', {}).items():
        require(all(part.isidentifier() for part in name.split('.')), 'invalid dependency module name')
        require(ref in provider['dependencies'], 'module mapping must reference a declared dependency')


def validate_mandate(mandate, workspace):
    required(mandate, ['lane', 'objective', 'purpose', 'target', 'benchmarks', 'constraints',
                       'execution', 'criteria', 'statistics', 'budget', 'history_note'])
    from ..lanes.adapters import REGISTRY
    require(mandate['lane'] in REGISTRY, 'unknown lane')
    require(mandate['purpose'] in ['research', 'engineering_fixture'], 'invalid purpose')
    require(mandate['target'] in ['research_base', 'research_champion', 'deployed'], 'invalid replacement target')
    require(mandate['target'] in mandate['benchmarks'], 'replacement Base is missing')
    require(set(mandate['benchmarks']) <= {'research_base', 'research_champion', 'deployed', 'mechanism_control'}, 'unknown benchmark role')
    for provider in mandate['benchmarks'].values():
        verify_provider(provider, workspace)
        if mandate['purpose'] == 'research':
            required(provider, ['strategy_id', 'reference_refs'])
            require(provider['reference_refs'], 'real Base needs evidence of its role')
            for ref in provider['reference_refs']: verify_ref(ref, workspace)
    if mandate.get('qualification') is not None:
        verify_provider(mandate['qualification'], workspace)
    scope = mandate['constraints']
    required(scope, ['assets', 'holding_sessions', 'max_gross', 'tushare_points'])
    require(bool(scope['assets']) and len(scope['holding_sessions']) == 2, 'invalid lane scope')
    require(isinstance(scope['assets'], list) and all(isinstance(a,str) and a for a in scope['assets']), 'assets must be a list of names')
    lo, hi = scope['holding_sessions']
    require(number(lo, minimum=1) and number(hi, minimum=lo), 'invalid holding bounds')
    require(number(scope['max_gross'], minimum=.001) and scope['max_gross'] <= 1, 'this version supports unlevered long-only accounts')
    require(number(scope['tushare_points']) and scope['tushare_points'] <= 8000, 'data permission exceeds 8000 points')
    execution = mandate['execution']
    required(execution, ['initial_cash', 'cost_multiple', 'stress_cost_multiple', 'delay_sessions', 'stress_delay_sessions', 'description'])
    require(number(execution['initial_cash'], minimum=1), 'invalid capital')
    require(number(execution['cost_multiple'], minimum=.001) and execution['stress_cost_multiple'] > execution['cost_multiple'], 'invalid cost stress')
    require(isinstance(execution['delay_sessions'], int) and execution['delay_sessions'] >= 1 and
            isinstance(execution['stress_delay_sessions'], int) and execution['stress_delay_sessions'] > execution['delay_sessions'], 'invalid delay stress')
    criteria = mandate['criteria']
    for name in ['min_annual_return_gap', 'min_sharpe_gap', 'max_volatility_increment', 'max_drawdown_increment', 'min_stress_return_gap']:
        require(name in criteria and number(criteria[name]), 'invalid fixed criterion', metric=name)
    stat = mandate['statistics']
    for name in ['block_sessions', 'bootstrap_draws', 'min_sessions', 'max_confirmations']:
        require(isinstance(stat.get(name), int) and stat[name] > 0, 'invalid statistical plan', field=name)
    require(stat['min_sessions'] >= 3*stat['block_sessions'] and stat['bootstrap_draws'] >= 100, 'insufficient statistical plan')
    require(number(stat.get('alpha'), minimum=.000001) and stat['alpha'] <= .1, 'invalid confirmation alpha')
    for name in ['trials', 'attempts', 'seconds', 'data_calls', 'storage_bytes']:
        require(name in mandate['budget'], 'missing budget', resource=name)
        if mandate['budget'][name] is None: continue  # Explicitly unlimited; usage is still recorded.
        require(number(mandate['budget'].get(name)), 'invalid budget', resource=name)
        if name != 'seconds': require(type(mandate['budget'][name]) is int, 'count budgets must be integers', resource=name)
    require(all(mandate['budget'][k] is None or mandate['budget'][k] >= 1 for k in ['trials','attempts']), 'empty research budget')
    from .workflow import validate_allocation
    validate_allocation(mandate)
    if mandate.get('period_coverage_policy') is not None:
        from .period_coverage import validate_policy
        validate_policy(mandate['period_coverage_policy'])
    if mandate.get('historical_execution_scopes') is not None:
        from .period_coverage import validate_historical_scopes
        validate_historical_scopes(mandate, workspace)
    canonical_hash(mandate)


def window(value):
    start, end = date.fromisoformat(value['start']), date.fromisoformat(value['end'])
    require(start <= end, 'invalid sample window')
    return start, end


def overlaps(a, b):
    a0, a1 = window(a); b0, b1 = window(b)
    return a0 <= b1 and b0 <= a1
