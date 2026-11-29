"""Bind regenerated sector formations and their original roles to a funded plan."""

import pandas as pd

from quant_research.continuity.contracts import require
from quant_research.runner import frame_identity

from .historical_fire68 import source_path
from .protocol import digest, parse_json


ITEM = 'FSTA08-04'
DEFINITION = '68af4e01e5dee7689641264a626f7ff898a04f874e7108e1cf1fc7afaf3fefff'
TASK = 'research-period-fsta-20261006'
LANE = 'financial_sector_tactical_allocation'
COHORTS = {'continuous', *(f'cash_start_{y}' for y in range(2020, 2027))}
ROLES = {'candidate', 'control', 'reverse', 'random', 'financial', 'bank'}
SECTOR_CONTRACTS = {
    ITEM: (DEFINITION, 'fsta08_source_reconstruction_v1', ROLES),
    'FSTA09-03': ('2d56d2e1e1351f6c451c1d62d6187fa959cb4488ec5bcb60851baaf2fb95af5f',
                  'fsta09_source_reconstruction_v1', ROLES | {'direct_parent'}),
}


def is_source_plan(plan):
    execution = plan['execution']
    ref = execution.get('independent_signal_source_ref')
    return (plan['runner'] == 'historical' and plan['lane'] == LANE and plan['definition_sha256'] == DEFINITION
            and plan['task_id'] == execution.get('run_id') == TASK and execution.get('cohort') in COHORTS
            and plan['trial_id'] == execution.get('comparison_id') and plan['trial_id'].endswith(':'+ITEM)
            and isinstance(ref, dict) and digest(ref.get('sha256')) and 'verified_reuse' not in execution)


class RebuiltSectorFormations:
    def __init__(self, execution, plan, gold, slots, workspace):
        self.ref = execution['independent_signal_source_ref']
        self.proof_bytes = source_path(self.ref, workspace).read_bytes()
        proof = parse_json(self.proof_bytes)
        self.item = proof['item']
        require(self.item in SECTOR_CONTRACTS, 'unknown reconstructed sector contract')
        definition, schema, roles = SECTOR_CONTRACTS[self.item]
        require(proof['schema'] == schema and proof['definition_sha256'] == definition
                and proof['cohorts'].keys() == COHORTS
                and [row['item_id'] for row in plan['experiments']] == [self.item] and plan['lane'] == LANE,
                'sector source proof differs from its registered experiment')
        cell = proof['cohorts'][execution['cohort']]
        original = parse_json(source_path(cell['market_plan_ref'], workspace).read_bytes())
        fields = {'verified_reuse', 'restored_source_refs', 'independent_signal_source_ref', 'process_environment',
                  'original_approved_plan'}
        require(original['runner'] == 'historical' and original['lane'] == LANE
                and original['task_id'] == execution['run_id'] == TASK and original['definition_sha256'] == definition
                and original['trial_id'] == cell['comparison_id'] == execution['comparison_id']
                and original['plan_revision'] == execution['plan_ref']['sha256'] and cell['original_plan_ref'] == execution['plan_ref']
                and {k:v for k,v in original['execution'].items() if k not in fields}
                == {k:v for k,v in execution.items() if k not in fields} and 'verified_reuse' not in execution,
                'FSTA08 registered original contract differs')
        require(set(slots.values()) == cell['roles'].keys() == roles, 'reconstructed sector role set differs')
        self.slots = slots
        self.prepared = {}
        for role, row in cell['roles'].items():
            accounts = {name:item['account_id'] for name, item in gold.items() if slots[name] == role}
            require(accounts == row['original_accounts'], 'FSTA08 account membership differs', role=role)
            targets, receipt = (pd.read_parquet(source_path(row[key], workspace))
                                for key in ('targets_ref', 'receipt_ref'))
            dates = pd.DatetimeIndex(receipt.formation_date)
            require(len(dates) and dates.is_unique and dates.is_monotonic_increasing
                    and dates.equals(pd.DatetimeIndex(targets.formation_date.unique()))
                    and dates.strftime('%Y-%m-%d').tolist() == row['decision_dates'], 'FSTA08 formation dates differ')
            identity = {'targets':frame_identity(targets), 'formation_receipt':frame_identity(receipt),
                        'decision_dates': [str(day) for day in dates]}
            require(all(all(gold[n]['identity'][k] == v for k,v in identity.items()) for n in accounts),
                    'FSTA08 recomputed account inputs differ', role=role)
            self.prepared[role] = targets, {'decisions':dates, 'receipt':receipt}

    def for_account(self, name):
        return self.prepared[self.slots[name]]
