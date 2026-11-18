from __future__ import annotations

import numpy as np
import pandas as pd

from .experiment import EvidenceError


def metrics(returns: pd.Series) -> dict:
    values = np.asarray(returns, dtype=float)
    if len(values) < 2 or not np.isfinite(values).all() or (values <= -1).any():
        raise EvidenceError("evaluation", "invalid return series", observations=len(values))
    nav = np.cumprod(1+values)
    peaks = np.maximum.accumulate(np.r_[1., nav])[1:]
    vol = values.std(ddof=1)*np.sqrt(252)
    return {"annual_return": float(nav[-1]**(252/len(values))-1), "annual_volatility": float(vol),
            "max_drawdown": float(np.min(nav/peaks-1)),
            "sharpe": float(values.mean()*252/vol) if vol > 1e-14 else None,
            "total_return": float(nav[-1]-1), "sessions": int(len(values))}


def paired_metrics(candidate: pd.DataFrame | pd.Series, control: pd.DataFrame | pd.Series) -> dict:
    a = candidate if isinstance(candidate,pd.Series) else candidate.set_index('trade_date').daily_return
    b = control if isinstance(control,pd.Series) else control.set_index('trade_date').daily_return
    if not a.index.equals(b.index):
        raise EvidenceError("comparison", "unmatched account calendars")
    cm, bm = metrics(a), metrics(b)
    return {"candidate": cm, "control": bm,
            "annual_return_gap": cm["annual_return"]-bm["annual_return"],
            "volatility_increment": cm["annual_volatility"]-bm["annual_volatility"],
            "drawdown_increment": abs(cm["max_drawdown"])-abs(bm["max_drawdown"])}


def block_evidence(excess: np.ndarray, *, block=20, draws=2000, seed=1964053) -> dict:
    """Circular moving-block bootstrap; centered null, explicit temporal dependence."""
    x = np.asarray(excess, float)
    if x.ndim != 1 or len(x) < block*3 or not np.isfinite(x).all():
        raise EvidenceError("statistics", "insufficient valid dependent sample", observations=len(x))
    rng = np.random.default_rng(seed)
    means = np.empty(draws)
    for first in range(0, draws, 100):
        size = min(100, draws-first)
        starts = rng.integers(0, len(x), size=(size, int(np.ceil(len(x)/block))))
        index = (starts[..., None]+np.arange(block)) % len(x)
        sample = x[index.reshape(size, -1)[:, :len(x)]]
        means[first:first+size] = sample.mean(axis=1)
    observed = x.mean()
    return {"mean_excess_annualized": float(observed*252),
            "mean_excess_ci_low": float(np.quantile(means, .025)*252),
            "mean_excess_ci_high": float(np.quantile(means, .975)*252),
            "one_sided_p": float((1+np.sum(means-observed >= observed))/(draws+1)),
            "block_sessions": block, "bootstrap_draws": draws, "seed": seed,
            "sample_status": "historically viewed exploratory data; not independent prospective OOS"}


def holm(pvalues: list[float]) -> np.ndarray:
    p = np.asarray(pvalues, float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise EvidenceError("statistics", "invalid p values")
    order = np.argsort(p)
    out = np.empty(len(p))
    out[order] = np.minimum(1, np.maximum.accumulate(p[order]*(len(p)-np.arange(len(p)))))
    return out


# Named evaluators (shared execution skeleton, docs/research-framework/execution-skeleton-evaluation-spec-20261109.md).
# Each is an existing evaluation moved here unchanged: inputs are saved account tables or daily
# returns, IO arrives as callables, and the outputs are the fields the callers already saved.

CAMPAIGN_MINIMUM_INTERVENTIONS = 12
DESCRIPTIVE_PROTOCOL = 'descriptive_comparison_v1'
FIRE_HOUSEHOLD_ROLES = ('candidate_withdrawal', 'control_withdrawal', 'candidate_withdrawal_cost', 'control_withdrawal_cost')
BENCHMARK_REQUIRED_QUALIFICATION = ('point_in_time', 'execution', 'capacity', 'risk_exposure', 'negative_controls', 'switching')


def daily_returns(table):
    """An account's daily return series by trade date."""
    f = table['daily_equity'].set_index('trade_date').sort_index()
    return f.daily_return


def session_returns(daily_equity, sessions):
    """An ordinary trial's daily return series: by trade date, on exactly the evaluation sessions."""
    frame = daily_equity.copy(); frame['trade_date'] = pd.to_datetime(frame['trade_date'])
    frame = frame.set_index('trade_date')
    if not frame.index.equals(sessions):
        raise EvidenceError('continuity', 'daily account has gaps, duplicates or extra sample')
    return frame.daily_return


def target_interventions(candidate, control, decisions, *, above=1e-8):
    """Formation dates on which the candidate's targets differ from the control's.

    A date counts when the total absolute weight difference exceeds ``above``; the default is
    any numerical difference."""
    if 'formation_date' in candidate:
        cw = candidate.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
        bw = control.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
    else:
        cw, bw = candidate, control
    return int(cw.sub(bw, fill_value=0).abs().sum(axis=1).reindex(decisions).gt(above).sum())


def campaign_gate_v1(interventions, comparison_protocol, *, item):
    """campaign_v1's evidence gate: fewer than 12 interventions stops the item before any account."""
    if interventions < CAMPAIGN_MINIMUM_INTERVENTIONS and comparison_protocol != DESCRIPTIVE_PROTOCOL:
        raise EvidenceError('signal', 'fewer than 12 independent formation interventions', item=item, actual=interventions)


def campaign_v1(accounts, *, interventions, comparison_protocol, implementation_check, stateful,
                base_daily=None, fire=False):
    """The campaign result fields.

    Candidate against control (normal, cost, delay) and against reverse, block inference, annual
    windows and the qualification record; with ``base_daily`` (role -> saved true-Base tables)
    each Base comparison; for FIRE the household outcome. ``accounts`` maps role -> tables.
    """
    daily = daily_returns
    comparison = paired_metrics(daily(accounts['candidate']), daily(accounts['control']))
    cost_comparison = paired_metrics(daily(accounts['candidate_cost']), daily(accounts['control_cost']))
    delay_comparison = paired_metrics(daily(accounts['candidate_delay']), daily(accounts['control_delay']))
    reverse_comparison = paired_metrics(daily(accounts['candidate']), daily(accounts['reverse']))
    enough_blocks = len(daily(accounts['candidate'])) >= 60
    inference = (block_evidence(daily(accounts['candidate'])-daily(accounts['control']), block=20, draws=2000, seed=731)
                 if enough_blocks or comparison_protocol != DESCRIPTIVE_PROTOCOL
                 else {'status': 'unavailable', 'reason': 'Fewer than three 20-session blocks; no qualification evidence.'})
    windows = []
    for year in sorted(daily(accounts['candidate']).index.year.unique()):
        a = daily(accounts['candidate']); v = daily(accounts['control']); m = a.index.year == year
        windows.append({'year': int(year), **(paired_metrics(a[m], v[m]) if int(m.sum()) >= 2
                        else {'status': 'unavailable', 'reason': 'Fewer than two observations in this annual slice.'})})
    qualification = {'target_interventions_passed': interventions >= CAMPAIGN_MINIMUM_INTERVENTIONS,
                     'minimum_interventions': CAMPAIGN_MINIMUM_INTERVENTIONS, 'enough_inference_blocks': enough_blocks,
                     'comparison_protocol': comparison_protocol}
    absence = implementation_check.get('historical_absence')
    if absence:
        qualification.update(original_required_participation_passed=False,
            historical_absent_required_instruments=absence['required_instruments'],
            historical_observation='Original participation requirement unmet in this period; descriptive supplement only.')
    if stateful:
        qualification['target_interventions_status'] = 'unavailable_for_stateful_source_inputs'
    if implementation_check.get('historical_inactive_rule'):
        if interventions != 0:
            raise EvidenceError('implementation', 'inactive rule unexpectedly has target interventions')
        qualification.update(implementation_status='descriptive_not_activated',
            original_rule_implementation_passed=False, original_required_participation_passed=False,
            actual_rule_formations=0, ordinary_new_candidate_admission=False,
            scientific_qualification=False)
    result = {'comparison': comparison, 'cost_comparison': cost_comparison, 'delay_comparison': delay_comparison,
              'reverse_comparison': reverse_comparison, 'inference': inference, 'year_windows': windows,
              'qualification': qualification}
    if base_daily is not None:
        result['base_comparisons'] = {role: paired_metrics(daily(accounts[role.removeprefix('base:')]), daily(table))
                                      for role, table in base_daily.items()}
    if fire:
        result['household'] = {}
        for role in FIRE_HOUSEHOLD_ROLES:
            frame = accounts[role]['daily_equity']
            result['household'][role] = {'withdrawal_cny': float(frame.withdrawal_cny.sum()),
                'unmet_withdrawal_cny': float(frame.unmet_withdrawal_cny.sum()),
                'forced_sales': int(frame.forced_sale_count.sum()), 'reserve_breaches': int(frame.reserve_breach.sum()),
                'terminal_nav': float(frame.nav_cny.iloc[-1]), 'total_wealth': float(frame.total_wealth_cny.iloc[-1])}
    return result


def benchmark_trial_v1(daily, *, mandate, variants, roles, trial_kind, qualify, verify_handoff):
    """The ordinary trial judgment.

    The candidate against every mandate benchmark under each execution variant (criteria from
    the mandate), every trial control compared but not judged, the lane qualification provider's
    checks, block inference and the status. ``daily`` maps 'role:variant' to daily returns;
    ``roles`` are the trial's prepared roles; ``qualify(comparisons)`` calls the frozen
    qualification provider; ``verify_handoff(ref)`` verifies a confirmation handoff reference.
    """
    m = mandate; stat = m['statistics']; c = m['criteria']; checks = {}; comparisons = {}
    checks['enough_sessions'] = len(daily['candidate:normal']) >= stat['min_sessions']
    for role in m['benchmarks']:
        comparisons[role] = {}
        for variant in variants:
            pair = paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
            comparisons[role][variant] = pair
            if role == 'mechanism_control': continue
            prefix = role+':'+variant+':'
            checks[prefix+'return'] = pair['annual_return_gap'] >= (c['min_annual_return_gap'] if variant == 'normal' else c['min_stress_return_gap'])
            checks[prefix+'volatility'] = pair['volatility_increment'] <= c['max_volatility_increment']
            checks[prefix+'drawdown'] = pair['drawdown_increment'] <= c['max_drawdown_increment']
            if variant == 'normal':
                a, b = pair['candidate']['sharpe'], pair['control']['sharpe']
                checks[prefix+'sharpe'] = a is not None and b is not None and a-b >= c['min_sharpe_gap']
    for role in roles:
        if role.startswith('control:'):
            comparisons[role] = {variant: paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
                                 for variant in variants}
    qualification = {'checks': {}, 'limitations': ['No frozen lane execution qualification provider'], 'eligible': False}
    if m.get('qualification') is not None:
        qualification = qualify(comparisons)
    required_checks = list(BENCHMARK_REQUIRED_QUALIFICATION)
    if trial_kind == 'confirmation': required_checks.append('shadow')
    for name in required_checks:
        checks['qualification:'+name] = qualification.get('checks', {}).get(name) is True
    for name, passed_check in qualification.get('checks', {}).items():
        checks['qualification:'+name] = passed_check is True
    if trial_kind == 'confirmation' and m['purpose'] == 'research':
        for name in ['shadow', 'switching', 'rollback']:
            ref = qualification.get('handoff_refs', {}).get(name)
            checks['handoff:'+name] = ref is not None
            if ref is not None: verify_handoff(ref)
    inference = {}
    if checks['enough_sessions']:
        for role in m['benchmarks']:
            if role == 'mechanism_control': continue
            evidence = block_evidence(daily['candidate:normal']-daily[role+':normal'],
                block=stat['block_sessions'], draws=stat['bootstrap_draws'], seed=731)
            # Fixed maximum number of confirmation looks across the whole lane
            # ledger. This is not a correction for all exploratory data mining.
            if trial_kind == 'confirmation':
                evidence['sample_status'] = 'registered prospective window; validity still depends on lane PIT and frozen implementation'
                checks[role+':confirmation'] = evidence['one_sided_p'] <= stat['alpha']/stat['max_confirmations']
            inference[role] = evidence
    passed = all(checks.values())
    if not passed:
        if any(not v for k, v in checks.items() if k.startswith(('qualification:', 'handoff:'))): status = 'blocked_qualification'
        elif not checks['enough_sessions']: status = 'inconclusive'
        else: status = 'not_better'
    elif trial_kind == 'confirmation':
        status = 'fixture_passed' if m['purpose'] == 'engineering_fixture' else 'review_ready'
    else:
        status = 'promising'
    return {'status': status, 'checks': checks, 'comparisons': comparisons, 'inference': inference,
            'qualification': qualification}


EVALUATORS = {'campaign_v1': campaign_v1, 'benchmark_trial_v1': benchmark_trial_v1}


# Campaign evaluation spec (skeleton steps 3b-1, 3b-3, 3b-4). A lane adapter may declare
# ``evaluation_spec``; the runner then dispatches the evidence gate and the evaluator by name and
# freezes the spec in the campaign plan. Without a declaration the default below applies and the
# plan is unchanged.

CAMPAIGN_SPEC_SCHEMA = 'campaign_evaluation_spec_v1'
DEFAULT_CAMPAIGN_SPEC = {'schema': CAMPAIGN_SPEC_SCHEMA, 'evaluator': 'campaign_v1', 'gate': {'rule': 'campaign_gate_v1'}}
TARGET_DIFFERENCE_GATE = 'target_difference_gate_v1'
GATE_RECEIPT_SCHEMA = 'campaign_gate_receipt_v1'


def _campaign_gate_count(target_sets, decisions, rule):
    return target_interventions(target_sets['candidate'][0], target_sets['control'][0], decisions)


def _campaign_gate(interventions, comparison_protocol, *, item, rule, receipt=None, cohort=None):
    if receipt is not None:
        raise EvidenceError('design', 'campaign_gate_v1 counts one cohort and takes no batch receipt', item=item)
    campaign_gate_v1(interventions, comparison_protocol, item=item)
    return None


def _no_parameters(gate):
    extra = set(gate) - {'rule'}
    if extra:
        raise EvidenceError('design', 'campaign evidence gate parameter not accepted by its rule', rule=gate['rule'],
                            parameters=sorted(extra))


def _difference_parameters(gate):
    """target_difference_gate_v1 takes every parameter explicitly; nothing has a default."""
    level = gate.get('level')
    required = {'rule', 'pair', 'minimum', 'above', 'level', 'on_shortfall'} | ({'cohorts'} if level == 'pooled' else set())
    if set(gate) != required:
        raise EvidenceError('design', 'target difference gate needs exactly pair, minimum, above, level, on_shortfall '
                            'and, when pooled, cohorts', parameters=sorted(gate))
    pair = gate['pair']
    if not (isinstance(pair, list) and len(pair) == 2 and pair[0] == 'candidate' and isinstance(pair[1], str)
            and pair[1] not in ('', 'candidate')):
        raise EvidenceError('design', 'the gate pair is the candidate and one declared comparison role', pair=pair)
    if type(gate['minimum']) is not int or gate['minimum'] < 0:
        raise EvidenceError('design', 'the gate minimum is a non-negative whole count', minimum=gate['minimum'])
    if type(gate['above']) not in (int, float) or not gate['above'] > 0:
        raise EvidenceError('design', 'the gate weight-difference threshold must be positive', above=gate['above'])
    if level not in ('per_cohort', 'pooled'):
        raise EvidenceError('design', 'unknown gate level', level=level)
    if gate['on_shortfall'] not in ('stop', 'descriptive'):
        raise EvidenceError('design', 'unknown gate shortfall action', on_shortfall=gate['on_shortfall'])
    if level == 'pooled':
        names = gate['cohorts']
        if not (isinstance(names, list) and names and all(isinstance(name, str) and name for name in names)
                and len(set(names)) == len(names)):
            raise EvidenceError('design', 'a pooled gate names its distinct cohorts', cohorts=names)


def _difference_count(target_sets, decisions, rule):
    first, second = rule['pair']
    if second not in target_sets:
        raise EvidenceError('design', 'gate role is not a target of this campaign', role=second)
    return target_interventions(target_sets[first][0], target_sets[second][0], decisions, above=rule['above'])


def _difference_gate(count, comparison_protocol, *, item, rule, receipt=None, cohort=None):
    """The declared pair's count at the declared level; a declared gate is not waived by the protocol."""
    record = {'rule': rule['rule'], 'pair': rule['pair'], 'above': rule['above'], 'level': rule['level'],
              'minimum': rule['minimum'], 'count': count}
    if rule['level'] == 'per_cohort':
        if receipt is not None:
            raise EvidenceError('design', 'a per-cohort gate takes no batch receipt', item=item)
        passed = count >= rule['minimum']
    else:
        if receipt is None:
            raise EvidenceError('design', 'a pooled gate needs its frozen batch receipt', item=item)
        verify_gate_receipt(receipt, item=item, rule=rule)
        row = receipt['cohorts'].get(cohort)
        if row is None or row.get('count') != count:
            raise EvidenceError('signal', 'pooled gate receipt count differs from this cohort', item=item, cohort=cohort,
                                receipt=None if row is None else row.get('count'), actual=count)
        passed = receipt['pooled']['passed']
        record.update(cohort=cohort, pooled_cohorts=receipt['pooled']['cohorts'], pooled_total=receipt['pooled']['total'])
    record['passed'] = passed
    if not passed and rule['on_shortfall'] == 'stop':
        raise EvidenceError('signal', 'declared evidence gate not met', item=item, level=rule['level'],
                            count=record.get('pooled_total', count), minimum=rule['minimum'])
    record['descriptive_only'] = not passed
    return record


def pooled_gate_receipt(item, rule, cohorts):
    """A pooled gate's batch count, frozen before any account of the candidate.

    ``cohorts`` maps every dispatched cohort to ``{'window': {'start', 'end'}, 'count': n}``, or for a
    recorded gap ``{'window': ..., 'gap': reason}``. The declared cohorts that are not gaps are
    pooled. Their windows must not overlap, so no formation date is counted twice."""
    import json
    rule = gate_rule(rule)
    if rule['rule'] != TARGET_DIFFERENCE_GATE or rule['level'] != 'pooled':
        raise EvidenceError('design', 'only a pooled gate has a batch receipt', rule=rule['rule'])
    try:
        rows = json.loads(json.dumps(cohorts, allow_nan=False))
    except (TypeError, ValueError) as error:
        raise EvidenceError('design', 'gate counts must be plain JSON', error=str(error))
    if not isinstance(rows, dict):
        raise EvidenceError('design', 'gate counts map each cohort to its count')
    for name, row in rows.items():
        window = row.get('window') if isinstance(row, dict) else None
        if not (isinstance(window, dict) and set(window) == {'start', 'end'} and
                pd.Timestamp(window['start']) <= pd.Timestamp(window['end'])):
            raise EvidenceError('design', 'gate cohort needs its window', cohort=name)
        if set(row) == {'window', 'count'}:
            if type(row['count']) is not int or row['count'] < 0:
                raise EvidenceError('design', 'gate cohort count must be a non-negative whole number', cohort=name)
        elif not (set(row) == {'window', 'gap'} and isinstance(row['gap'], str) and row['gap']):
            raise EvidenceError('design', 'gate cohort has either a count or a recorded gap', cohort=name)
    missing = [name for name in rule['cohorts'] if name not in rows]
    if missing:
        raise EvidenceError('design', 'pooled gate cohort was not dispatched', cohorts=missing)
    counted = [name for name in rule['cohorts'] if 'count' in rows[name]]
    spans = sorted((pd.Timestamp(rows[name]['window']['start']), pd.Timestamp(rows[name]['window']['end']), name)
                   for name in counted)
    for (_, end, first), (start, _, second) in zip(spans, spans[1:]):
        if start <= end:
            raise EvidenceError('design', 'pooled gate cohorts overlap', cohorts=[first, second])
    total = sum(rows[name]['count'] for name in counted)
    return {'schema': GATE_RECEIPT_SCHEMA, 'item_id': item, 'rule': rule, 'cohorts': rows,
            'pooled': {'cohorts': counted, 'gaps': [name for name in rule['cohorts'] if 'gap' in rows[name]],
                       'total': total, 'minimum': rule['minimum'], 'passed': total >= rule['minimum']}}


def verify_gate_receipt(receipt, *, item, rule):
    """A receipt is exactly what its own counts give for this candidate and rule."""
    if not isinstance(receipt, dict) or receipt.get('schema') != GATE_RECEIPT_SCHEMA:
        raise EvidenceError('design', 'unknown gate receipt')
    if receipt.get('item_id') != item or receipt.get('rule') != gate_rule(rule):
        raise EvidenceError('signal', 'gate receipt belongs to another candidate or rule', item=item)
    if pooled_gate_receipt(item, rule, receipt.get('cohorts')) != receipt:
        raise EvidenceError('signal', 'gate receipt total or decision differs from its own counts', item=item)


def _campaign_evaluation(item):
    accounts, base_daily = item['accounts'], item['base_daily']
    context = item.get('context') or {}
    if 'roles' in context or 'candidate:normal' in accounts:
        roles = context.get('roles', ())
        control = 'control' if 'control' in roles else 'control:control'
        reverse = 'reverse' if 'reverse' in roles else 'control:reverse'
        base = context.get('mandate', {}).get('target')
        variants = ('normal', 'cost', 'delay')
        if not {'candidate', control, reverse, base} <= set(roles):
            raise EvidenceError('evaluation', 'campaign evaluation needs candidate, mechanism control, reverse and true Base')
        if not set(variants) <= set(context.get('variants', ())):
            raise EvidenceError('evaluation', 'campaign evaluation needs normal, cost and delay variants')
        required = {role+':'+variant for role in ('candidate', control, reverse, base) for variant in variants}
        if not required <= set(accounts):
            raise EvidenceError('evaluation', 'campaign evaluation lacks declared account scenarios',
                                missing=sorted(required-set(accounts)))
        accounts = {name+('' if variant == 'normal' else '_'+variant): accounts[role+':'+variant]
                    for role, name in (('candidate', 'candidate'), (control, 'control'), (reverse, 'reverse'))
                    for variant in variants}
        base_daily = {'base:'+name: item['accounts'][base+':'+variant]
                      for name, variant in (('candidate', 'normal'), ('candidate_cost', 'cost'),
                                            ('candidate_delay', 'delay'))}
    return campaign_v1(accounts, interventions=item['interventions'], comparison_protocol=item['comparison_protocol'],
                       implementation_check=item['implementation_check'], stateful=item['stateful'],
                       base_daily=base_daily, fire=item['fire'])


def _benchmark_campaign_evaluation(item):
    """benchmark_trial_v1 on a campaign's accounts, named 'role:variant' as in an ordinary trial.

    The campaign adapter's ``context`` supplies the frozen mandate, variants, roles, trial kind
    and sessions, and the qualification and handoff calls. Daily returns are built exactly as an
    ordinary trial's evaluation builds them. The trial status is returned as ``judgment``; the
    campaign's own ``status`` stays the runner's."""
    context = item['context']
    if context is None:
        raise EvidenceError('evaluation', 'benchmark_trial_v1 needs its campaign adapter evaluation context')
    daily = {name: session_returns(tables['daily_equity'], context['sessions']) for name, tables in item['accounts'].items()}
    judged = benchmark_trial_v1(daily, mandate=context['mandate'], variants=context['variants'], roles=context['roles'],
                                trial_kind=context['trial_kind'], qualify=context['qualify'],
                                verify_handoff=context['verify_handoff'])
    result = {'judgment': judged['status'], 'checks': judged['checks'], 'comparisons': judged['comparisons'],
              'inference': judged['inference'], 'qualification': judged['qualification']}
    if item['base_daily'] is not None:
        result['base_comparisons'] = {role: paired_metrics(daily_returns(item['accounts'][role.removeprefix('base:')]),
                                                           daily_returns(table))
                                      for role, table in item['base_daily'].items()}
    return result


# rule -> (count(target_sets, decisions, rule), check(count, protocol, *, item, rule, receipt, cohort) -> record or
# None, validate(gate)). Each evaluator names the gate rules its qualification record is defined for.
CAMPAIGN_GATES = {'campaign_gate_v1': (_campaign_gate_count, _campaign_gate, _no_parameters),
                  TARGET_DIFFERENCE_GATE: (_difference_count, _difference_gate, _difference_parameters)}
def _fire_campaign_evaluation(item):
    from .fire_evaluation import fire_household_v1
    return fire_household_v1(item)


def _aer_campaign_evaluation(item):
    from .aer_evaluation import aer_descriptive_v1
    context = item['context']
    if context is None:
        raise EvidenceError('evaluation', 'AER descriptive evaluation needs its frozen provider context')
    rule = context['evaluation_spec']['gate']
    from .aer_evaluation import ACCOUNT_TABLES
    accounts = {name: tables if set(ACCOUNT_TABLES) <= set(tables) else context['load_account'](name)
                for name, tables in item['accounts'].items()}
    judged = aer_descriptive_v1(accounts, prepared=context['prepared'], mandate=context['mandate'],
        variants=context['variants'], control=rule['control'], base=rule['base'],
        comparison_protocol=item['comparison_protocol'], group_contract=rule['group_contract'],
        identities={name: ref['identity'] for name, ref in context['account_refs'].items()})
    judged['qualification'] = {'status': judged['judgment'], 'target_activity': judged['target_activity'],
        'gates': judged['gates'], 'deployment_qualified': False, 'power_family': judged['power_family']}
    if judged.get('conditional_observations'):
        judged['qualification'].update(original_required_participation_passed=False,
                                       conditional_observations=judged['conditional_observations'])
    if item['base_daily'] is not None:
        judged['base_comparisons'] = {role: paired_metrics(daily_returns(item['accounts'][role.removeprefix('base:')]),
                                                           daily_returns(table))
                                      for role, table in item['base_daily'].items()}
    return judged


from .aer_evaluation import CAMPAIGN_GATE as AER_CAMPAIGN_GATE
from .aer_evaluation import campaign_gate as _aer_gate, campaign_gate_count as _aer_gate_count
from .aer_evaluation import campaign_gate_parameters as _aer_gate_parameters

CAMPAIGN_GATES[AER_CAMPAIGN_GATE] = (_aer_gate_count, _aer_gate, _aer_gate_parameters)
CAMPAIGN_EVALUATORS = {'campaign_v1': _campaign_evaluation, 'benchmark_trial_v1': _benchmark_campaign_evaluation,
                       'fire_household_v1': _fire_campaign_evaluation, 'aer_descriptive_v1': _aer_campaign_evaluation}
CAMPAIGN_EVALUATOR_GATES = {'campaign_v1': {'campaign_gate_v1'}, 'benchmark_trial_v1': {TARGET_DIFFERENCE_GATE},
                           'fire_household_v1': {'campaign_gate_v1'}, 'aer_descriptive_v1': {AER_CAMPAIGN_GATE}}
# Fields the runner itself writes into a campaign result; an evaluator never returns them.
CAMPAIGN_RESULT_RESERVED = frozenset({'item_id', 'plan_id', 'design', 'interventions', 'accounts', 'status',
                                      'deployment_allowed', 'elapsed_seconds', 'delivery_comparison_id',
                                      'base_accounts', 'base_equivalences', 'evidence_gate'})


def gate_rule(gate):
    """A validated evidence gate declaration."""
    import json
    try:
        gate = json.loads(json.dumps(gate, allow_nan=False))
    except (TypeError, ValueError) as error:
        raise EvidenceError('design', 'campaign evaluation spec must be plain JSON', error=str(error))
    if not isinstance(gate, dict) or gate.get('rule') not in CAMPAIGN_GATES:
        raise EvidenceError('design', 'unknown campaign evidence gate', gate=gate)
    CAMPAIGN_GATES[gate['rule']][2](gate)
    return gate


def campaign_spec(declared=None):
    """The validated campaign evaluation spec; ``None`` is the default, today's campaign behavior."""
    import json
    if declared is None:
        return json.loads(json.dumps(DEFAULT_CAMPAIGN_SPEC))
    try:
        spec = json.loads(json.dumps(declared, allow_nan=False))
    except (TypeError, ValueError) as error:
        raise EvidenceError('design', 'campaign evaluation spec must be plain JSON', error=str(error))
    if not isinstance(spec, dict) or set(spec) != {'schema', 'evaluator', 'gate'} or spec['schema'] != CAMPAIGN_SPEC_SCHEMA:
        raise EvidenceError('design', 'campaign evaluation spec needs exactly its schema, evaluator and gate')
    if spec['evaluator'] not in CAMPAIGN_EVALUATORS:
        raise EvidenceError('design', 'unknown campaign evaluator', evaluator=spec['evaluator'])
    spec['gate'] = gate_rule(spec['gate'])
    if spec['gate']['rule'] not in CAMPAIGN_EVALUATOR_GATES[spec['evaluator']]:
        raise EvidenceError('design', 'evidence gate does not define this evaluator qualification',
                            evaluator=spec['evaluator'], rule=spec['gate']['rule'])
    return spec
