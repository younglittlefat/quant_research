"""Use operator-reconstructed FIRE68 formations with the original funded carrier."""

from pathlib import Path

import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.runner import frame_identity

from .protocol import digest, parse_json


ITEM = 'FIRE68-04'
DEFINITION = '18ae3e46450d0a419dfc1f4231002dbcf0e12ee295b9c7c6c088e210eb188037'
LANE = 'bank_fire_cashflow'
SCHEMA = 'fire68_source_reconstruction_v1'
COHORT_TASKS = {
    **{f'cash_start_{year}': 'research-selected-history-fire-20261112' for year in range(2020, 2024)},
    **{cohort: 'research-period-fire-20261009' for cohort in ('continuous', 'cash_start_2024',
                                                             'cash_start_2025', 'cash_start_2026')},
}
ROLES = ('candidate', 'control', 'extra', 'parent', 'reverse', 'base')
MODES = {role: 'deployed_daily_carry' if role == 'base' else 'formation60' for role in ROLES}
_CAPSULE_FIELDS = {'process_environment', 'verified_reuse', 'restored_source_refs',
                   'independent_signal_source_ref'}


def is_source_plan(plan):
    execution = plan['execution']
    trial = plan['trial_id']
    task = COHORT_TASKS.get(execution.get('cohort'))
    ref = execution.get('independent_signal_source_ref')
    return (plan['runner'] == 'historical' and plan['lane'] == LANE and plan['definition_sha256'] == DEFINITION
            and task is not None and plan['task_id'] == execution.get('run_id') == task
            and trial.startswith('campaign:') and trial.endswith(':' + ITEM) and trial == execution.get('comparison_id')
            and isinstance(ref, dict) and digest(ref.get('sha256')) and 'verified_reuse' not in execution)


def source_path(ref, workspace):
    require(set(ref) == {'path', 'sha256', 'bytes'} and Path(ref['path']).is_absolute()
            and digest(ref['sha256']) and type(ref['bytes']) is int and ref['bytes'] > 0,
            'FIRE68 reconstruction lacks a pinned source reference')
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref['bytes'], 'FIRE68 reconstructed source byte count changed')
    return path


def slot_role(name, jobs):
    if name.startswith('base:'):
        return 'base'
    role = jobs[name]
    return 'base' if role == 'deployed' else role.removeprefix('control:')


class RebuiltFormations:
    """Bind every admitted logical account to its regenerated source and old input identity."""

    evidence_key = 'independent_fire68_signal_source'
    formation_source = 'independent_fire68_and_i9a3_sources'

    def __init__(self, execution, plan, gold, workspace):
        self.workspace = workspace
        self.ref = execution['independent_signal_source_ref']
        self.proof_bytes = source_path(self.ref, workspace).read_bytes()
        proof = parse_json(self.proof_bytes)
        cohort = execution['cohort']
        require(proof['schema'] == SCHEMA and proof['item'] == ITEM and proof['definition_sha256'] == DEFINITION
                and proof['cohorts'].keys() == COHORT_TASKS.keys() and cohort in COHORT_TASKS,
                'Independent FIRE68 reconstruction has the wrong scope')
        cell = proof['cohorts'][cohort]
        original = parse_json(source_path(cell['market_plan_ref'], workspace).read_bytes())
        frozen_capsule = {key: value for key, value in original['execution'].items() if key not in _CAPSULE_FIELDS}
        current_capsule = {key: value for key, value in execution.items() if key not in _CAPSULE_FIELDS}
        require(original['runner'] == 'historical' and original['lane'] == plan['lane'] == LANE
                and original['definition_sha256'] == DEFINITION and COHORT_TASKS[cohort] == original['task_id']
                and original['trial_id'] == execution['comparison_id'] == cell['comparison_id']
                and original['plan_revision'] == execution['plan_ref']['sha256']
                and cell['original_plan_ref'] == execution['plan_ref'] and current_capsule == frozen_capsule
                and [item['item_id'] for item in plan['experiments']] == [ITEM]
                and 'verified_reuse' not in execution,
                'Independent FIRE68 formations do not bind the original historical replay')

        jobs = {name: role for name, role, *_ in plan['account_jobs']}
        self.slots = {name: slot_role(name, jobs) for name in gold}
        self.roles = cell['roles']
        self.prepared = {}
        self.gold = gold
        require(self.roles.keys() == set(self.slots.values()) == set(ROLES),
                'Independent FIRE68 formation role set differs')
        for role, row in self.roles.items():
            accounts = {name: gold[name]['account_id'] for name in gold if self.slots[name] == role}
            require(row['mode'] == MODES[role] and row['original_accounts'] == accounts,
                    'Independent FIRE68 original account or formation policy differs', role=role)
            self.prepared[role] = self._read(role, row)

    def for_account(self, name):
        return self.prepared[self.slots[name]]

    def _read(self, role, row):
        targets = pd.read_parquet(source_path(row['targets_ref'], self.workspace))
        receipt = pd.read_parquet(source_path(row['receipt_ref'], self.workspace))
        decisions = pd.DatetimeIndex(pd.to_datetime(row['decision_dates'], format='%Y-%m-%d'))
        require(len(decisions) > 0 and decisions.is_unique and decisions.is_monotonic_increasing
                and decisions.strftime('%Y-%m-%d').tolist() == row['decision_dates']
                and decisions.equals(pd.DatetimeIndex(receipt['formation_date']))
                and decisions.equals(pd.DatetimeIndex(targets['formation_date']).unique())
                and ('economic_policy' not in receipt or set(receipt['economic_policy']) == {row['mode']}),
                'Independent FIRE68 decisions or receipt policy differs', role=role)
        hashes = {'targets': frame_identity(targets), 'formation_receipt': frame_identity(receipt),
                  'decision_dates': [str(date) for date in decisions]}
        require(all(all(self.gold[slot]['identity'][field] == value for field, value in hashes.items())
                    for slot in row['original_accounts']),
                'Independent FIRE68 financial formations differ from the original inputs', role=role)
        return targets, {'mode': row['mode'], 'receipt': receipt, 'decisions': decisions}
