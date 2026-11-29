from copy import deepcopy
from hashlib import sha256

import pandas as pd
import pytest

from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity
from quant_research_backtest_service.historical_fire68 import (
    COHORT_TASKS, DEFINITION, ITEM, LANE, MODES, ROLES, SCHEMA, RebuiltFormations,
)
from quant_research_backtest_service.historical_replacement import historical_store_prefix
from quant_research_backtest_service.protocol import canonical_bytes


def reference(path):
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def save(path, value):
    path.write_bytes(canonical_bytes(value))
    return reference(path)


@pytest.fixture
def original(tmp_path):
    cohort = 'cash_start_2020'
    task = COHORT_TASKS[cohort]
    job_roles = dict(zip(ROLES, ('candidate', 'control:control', 'control:extra', 'control:parent',
                                'control:reverse', 'deployed')))
    by_name = {role: job + ':normal' for role, job in job_roles.items()}
    plan = {'lane': LANE, 'experiments': [{'item_id': ITEM}],
            'account_jobs': [[by_name[role], job, 1, 1, False] for role, job in job_roles.items()]}
    cid = f'campaign:{canonical_hash(plan)}:{ITEM}'
    execution = {'comparison_id': cid, 'cohort': cohort, 'run_id': task,
                 'plan_ref': save(tmp_path / 'old-plan.json', plan)}
    market = {'runner': 'historical', 'lane': LANE, 'trial_id': cid, 'task_id': task, 'definition_sha256': DEFINITION,
              'plan_revision': execution['plan_ref']['sha256'],
              'execution': {**execution, 'process_environment': {'PYTHONHASHSEED': '0'}, 'verified_reuse': {}}}
    market_ref = save(tmp_path / 'market-plan.json', market)
    proof = {'schema': SCHEMA, 'item': ITEM, 'definition_sha256': DEFINITION,
             'cohorts': {label: {} for label in COHORT_TASKS}}
    roles = {}
    dates = pd.to_datetime(['2019-12-31', '2020-02-02'])
    gold = {}
    for role in ROLES:
        targets = pd.DataFrame({'formation_date': dates, 'target_weight': [0.4, 0.6]})
        receipt = pd.DataFrame({'formation_date': dates, 'source_qualified': [1, 5]})
        if role == 'base':
            receipt['economic_policy'] = MODES[role]
        target_path, receipt_path = tmp_path / f'{role}-targets.parquet', tmp_path / f'{role}-receipt.parquet'
        targets.to_parquet(target_path)
        receipt.to_parquet(receipt_path)
        identity = {'targets': frame_identity(targets), 'formation_receipt': frame_identity(receipt),
                    'decision_dates': [str(date) for date in dates], 'role': role}
        aid = canonical_hash(identity)
        gold[by_name[role]] = {'account_id': aid, 'identity': identity}
        accounts = {by_name[role]: aid}
        if role == 'base':
            accounts['base:candidate:normal'] = aid
            gold['base:candidate:normal'] = gold[by_name[role]]
        roles[role] = {'mode': MODES[role], 'decision_dates': dates.strftime('%Y-%m-%d').tolist(),
                       'targets_ref': reference(target_path), 'receipt_ref': reference(receipt_path),
                       'original_accounts': accounts}
    proof['cohorts'][cohort] = {'comparison_id': cid, 'original_plan_ref': execution['plan_ref'],
                              'market_plan_ref': market_ref, 'roles': roles}
    return tmp_path, plan, market, execution, proof, gold


def bind(original, *, proof=None, **extra):
    workspace, plan, market, execution, original_proof, gold = original
    ref = save(workspace / 'proof.json', proof or original_proof)
    capsule = {**execution, 'independent_signal_source_ref': ref, **extra}
    return capsule, RebuiltFormations(capsule, plan, gold, workspace)


def test_fresh_fire68_values_bind_every_role_base_alias_and_queue(original):
    capsule, formations = bind(original)
    candidate_targets, candidate = formations.for_account('candidate:normal')
    base_targets, base = formations.for_account('base:candidate:normal')
    assert candidate['mode'] == 'formation60' and 'economic_policy' not in candidate['receipt']
    assert candidate_targets['target_weight'].tolist() == [0.4, 0.6]
    assert base['mode'] == 'deployed_daily_carry'
    assert formations.for_account('deployed:normal')[0] is base_targets
    assert set(formations.prepared) == set(ROLES)
    approved = {**original[2], 'execution': capsule}
    assert historical_store_prefix(approved) == 'qr_bt_eng_fire_salvage_'
    assert historical_store_prefix(original[2]) == 'qr_bt_eng_'
    for change in ({'task_id': 'another-task'}, {'trial_id': 'diagnostic'},
                   {'definition_sha256': 'a' * 64}, {'execution': {**capsule, 'verified_reuse': {}}}):
        assert historical_store_prefix({**approved, **change}) is None


@pytest.mark.parametrize(('mutation', 'error'), [
    ('scope', 'do not bind the original'),
    ('role', 'role set differs'),
    ('alias', 'account or formation policy differs'),
    ('mode', 'account or formation policy differs'),
    ('date', 'decisions or receipt policy differs'),
    ('target', 'financial formations differ'),
])
def test_fire68_rejects_changed_original_role_and_fresh_values(original, mutation, error):
    workspace, _, _, execution, proof, _ = original
    changed = deepcopy(proof)
    cell = changed['cohorts'][execution['cohort']]
    candidate = cell['roles']['candidate']
    if mutation == 'scope':
        cell['comparison_id'] = 'different'
    elif mutation == 'role':
        del cell['roles']['reverse']
    elif mutation == 'alias':
        del cell['roles']['base']['original_accounts']['base:candidate:normal']
    elif mutation == 'mode':
        candidate['mode'] = 'deployed_daily_carry'
    elif mutation == 'date':
        candidate['decision_dates'] = ['2019-12-31', '2020-02-03']
    else:
        before = pd.read_parquet(candidate['targets_ref']['path'])
        before.loc[0, 'target_weight'] += 0.1
        changed_target = workspace / 'changed-target.parquet'
        before.to_parquet(changed_target)
        candidate['targets_ref'] = reference(changed_target)
    with pytest.raises(ValueError, match=error):
        bind(original, proof=changed)
