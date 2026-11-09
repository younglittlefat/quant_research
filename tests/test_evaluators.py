"""The named evaluators equal the inline code they replaced (tests/engineering/evaluator_oracle.py, 782981d73)."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent/'engineering'))

import evaluator_oracle as oracle  # noqa: E402
from quant_research.adapters.storage import json_value  # noqa: E402
from quant_research.core import evaluation  # noqa: E402
from quant_research.core.experiment import EvidenceError  # noqa: E402


def same(a, b):
    assert json.dumps(json_value(a), sort_keys=True, allow_nan=False) == json.dumps(json_value(b), sort_keys=True, allow_nan=False)


def table(dates, rng, *, fire=False, scale=.01):
    frame = pd.DataFrame({'trade_date': dates, 'daily_return': rng.normal(.0003, scale, len(dates))})
    if fire:
        frame = frame.assign(withdrawal_cny=rng.uniform(0, 100, len(dates)), unmet_withdrawal_cny=rng.uniform(0, 5, len(dates)),
                             forced_sale_count=rng.integers(0, 2, len(dates)), reserve_breach=rng.integers(0, 2, len(dates)),
                             nav_cny=rng.uniform(9e4, 1.1e5, len(dates)), total_wealth_cny=rng.uniform(9e4, 1.2e5, len(dates)))
    # Saved tables are not always in date order; daily_returns sorts them.
    return {'daily_equity': frame.sample(frac=1, random_state=int(rng.integers(1 << 30))).reset_index(drop=True)}


ROLES = ('candidate', 'control', 'reverse', 'candidate_cost', 'control_cost', 'candidate_delay', 'control_delay')


def accounts(dates, seed, *, fire=False):
    rng = np.random.default_rng(seed)
    roles = ROLES + (evaluation.FIRE_HOUSEHOLD_ROLES if fire else ())
    return {role: table(dates, rng, fire=fire) for role in roles}


CASES = {
    # sessions, protocol, implementation check, stateful, interventions, Base, FIRE
    'two_years': (pd.bdate_range('2023-12-01', periods=300), None, {}, False, 17, True, False),
    'short_descriptive': (pd.bdate_range('2024-03-01', periods=40), 'descriptive_comparison_v1', {}, False, 3, False, False),
    'one_day_in_last_year': (pd.bdate_range('2024-01-01', '2025-01-01'), None, {}, False, 12, True, False),
    'absence': (pd.bdate_range('2022-01-03', periods=180), 'descriptive_comparison_v1',
                {'historical_absence': {'required_instruments': ['510300.SH', '511010.SH']}}, False, 4, True, False),
    'inactive': (pd.bdate_range('2022-01-03', periods=90), 'descriptive_comparison_v1',
                 {'historical_inactive_rule': {'rule': 'x'}}, False, 0, False, False),
    'stateful': (pd.bdate_range('2021-06-01', periods=120), 'descriptive_comparison_v1', {}, True, 0, True, False),
    'fire': (pd.bdate_range('2020-01-02', periods=500), None, {}, False, 40, True, True),
}


@pytest.mark.parametrize('name', sorted(CASES))
def test_campaign_v1_equals_the_inline_result(name):
    dates, protocol, check, stateful, interventions, with_base, fire = CASES[name]
    books = accounts(dates, sum(map(ord, name)), fire=fire)
    base = ({'base:'+role: table(dates, np.random.default_rng(7)) for role in ('candidate', 'candidate_cost', 'candidate_delay')}
            if with_base else None)
    old = oracle.campaign_result(books, interventions=interventions, comparison_protocol=protocol,
                                 details={'_implementation_check': check}, stateful=stateful,
                                 delivery_spec={'comparison_id': 'c'} if with_base else None, base_daily=base,
                                 base_refs={}, base_equivalences={}, is_fire=fire)
    new = evaluation.campaign_v1(books, interventions=interventions, comparison_protocol=protocol,
                                 implementation_check=check, stateful=stateful, base_daily=base, fire=fire)
    assert set(new) == {key for key in oracle.CAMPAIGN_FIELDS if key in old}
    for key in new:
        same(new[key], old[key])


def test_campaign_v1_keeps_the_inline_refusals():
    dates = pd.bdate_range('2023-01-02', periods=30)
    books = accounts(dates, 3)
    with pytest.raises(EvidenceError, match='insufficient valid dependent sample'):
        oracle.campaign_result(books, interventions=20, comparison_protocol=None, details={}, stateful=False)
    with pytest.raises(EvidenceError, match='insufficient valid dependent sample'):
        evaluation.campaign_v1(books, interventions=20, comparison_protocol=None, implementation_check={}, stateful=False)
    check = {'historical_inactive_rule': {'rule': 'x'}}
    longer = accounts(pd.bdate_range('2023-01-02', periods=80), 4)
    for call in (lambda: oracle.campaign_result(longer, interventions=1, comparison_protocol='descriptive_comparison_v1',
                                               details={'_implementation_check': check}, stateful=False),
                 lambda: evaluation.campaign_v1(longer, interventions=1, comparison_protocol='descriptive_comparison_v1',
                                                implementation_check=check, stateful=False)):
        with pytest.raises(EvidenceError, match='inactive rule unexpectedly'):
            call()


def targets(seed, *, long=False):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range('2024-01-02', periods=30)
    codes = ['510300.SH', '511010.SH', '518880.SH']
    wide = pd.DataFrame(rng.choice([0., .25, .5], size=(len(days), len(codes))), index=days, columns=codes)
    if not long:
        return wide
    stacked = wide.stack().rename('target_weight').reset_index()
    return stacked.rename(columns={'level_0': 'formation_date', 'level_1': 'ts_code'})


@pytest.mark.parametrize('long', [False, True])
@pytest.mark.parametrize('protocol', [None, 'descriptive_comparison_v1'])
def test_intervention_count_and_gate_equal_the_inline_code(long, protocol):
    for seed in range(6):
        c, b = targets(seed, long=long), targets(seed+100, long=long)
        if seed % 3 == 0:
            b = c.copy()  # zero interventions
        decisions = pd.bdate_range('2024-01-02', periods=30)[::(2 if seed % 2 else 1)]
        if seed == 5:
            decisions = decisions[:5]  # below the gate
        details = {'decisions': decisions}
        try:
            old, old_error = oracle.campaign_interventions(c, b, details, stateful=False, comparison_protocol=protocol,
                                                           item_id='I'), None
        except EvidenceError as error:
            old, old_error = None, error
        count = evaluation.target_interventions(c, b, decisions)
        if old_error is None:
            assert count == old
            evaluation.campaign_gate_v1(count, protocol, item='I')
        else:
            with pytest.raises(EvidenceError) as raised:
                evaluation.campaign_gate_v1(count, protocol, item='I')
            assert str(raised.value) == str(old_error) and raised.value.context == old_error.context
    assert oracle.campaign_interventions(targets(1), targets(2), {'decisions': []}, stateful=True,
                                         comparison_protocol='descriptive_comparison_v1', item_id='I') == 0


def trial_daily(seed, sessions, roles, variants=('normal', 'cost', 'delay')):
    rng = np.random.default_rng(seed)
    index = pd.bdate_range('2022-01-03', periods=sessions)
    return {f'{role}:{variant}': pd.Series(rng.normal(.0004, .01, sessions), index=index, name='daily_return')
            for role in roles for variant in variants}


EXECUTION = {'cost_multiple': 1., 'delay_sessions': 1, 'stress_cost_multiple': 2., 'stress_delay_sessions': 2}


def mandate(purpose, *, qualification=True, min_sessions=60):
    return {'purpose': purpose, 'target': 'deployed', 'benchmarks': {'deployed': {}, 'mechanism_control': {}},
            'statistics': {'min_sessions': min_sessions, 'block_sessions': 20, 'bootstrap_draws': 400, 'alpha': .05,
                           'max_confirmations': 3},
            'criteria': {'min_annual_return_gap': -.5, 'min_stress_return_gap': -.5, 'max_volatility_increment': .5,
                         'max_drawdown_increment': .5, 'min_sharpe_gap': -5.},
            **({'qualification': {'entrypoint': 'q'}} if qualification else {})}


QUALIFICATIONS = {
    'none': None,
    'passing': {'checks': {name: True for name in (*evaluation.BENCHMARK_REQUIRED_QUALIFICATION, 'shadow', 'extra')},
                'handoff_refs': {'shadow': {'path': 's'}, 'rollback': {'path': 'r'}}},
    'failing': {'checks': {'point_in_time': True, 'capacity': False}},
}


@pytest.mark.parametrize('kind', ['exploration', 'confirmation'])
@pytest.mark.parametrize('purpose', ['research', 'engineering_fixture'])
@pytest.mark.parametrize('qualification', sorted(QUALIFICATIONS))
@pytest.mark.parametrize('sessions', [40, 250])
def test_benchmark_trial_v1_equals_the_inline_judgment(kind, purpose, qualification, sessions):
    roles = ('candidate', 'deployed', 'mechanism_control', 'control:parent', 'control:cash')
    daily = trial_daily(sessions, sessions, roles)
    m = mandate(purpose, qualification=QUALIFICATIONS[qualification] is not None)
    request = {'mandate': m, 'execution': EXECUTION, 'trial': {'kind': kind}}
    old_handoffs, new_handoffs, seen = [], [], []
    old = oracle.benchmark_judgment(daily, request, list(roles), qualification_result=QUALIFICATIONS[qualification],
                                    handoffs=old_handoffs)

    def qualify(comparisons):
        seen.append(comparisons)
        return QUALIFICATIONS[qualification]
    new = evaluation.benchmark_trial_v1(daily, mandate=m, variants=list(oracle_variants()), roles=list(roles),
                                        trial_kind=kind, qualify=qualify, verify_handoff=new_handoffs.append)
    same(new, old)
    assert new_handoffs == old_handoffs
    assert list(new['checks']) == list(old['checks'])  # the same checks in the same order
    if QUALIFICATIONS[qualification] is not None:
        same(seen[0], old['comparisons'])  # the provider sees every comparison, as before


def oracle_variants():
    from quant_research.continuity.execution import variants
    return variants(EXECUTION)
