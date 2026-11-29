"""Supply independently re-formed stock selections to the original cash account."""

import pandas as pd

from quant_research.continuity.contracts import require
from .historical_fire68 import source_path
from .protocol import parse_json


class RebuiltEMN56:
    def __init__(self, execution, plan, workspace):
        self.ref = execution['independent_signal_source_ref']
        self.proof_bytes = source_path(self.ref, workspace).read_bytes()
        proof = parse_json(self.proof_bytes)
        cfg = plan['delivery_contract']['base_provider']['config']
        require(execution['run_id'] == 'research-period-emn-20261006'
                and execution['comparison_id'].endswith(':EMN56-01')
                and plan['lane'] == 'equity_market_neutral'
                and proof['schema'] == 'emn56_source_reconstruction_v1'
                and proof['item'] == 'EMN56-01' and proof['catalog_ref'] == cfg['target_catalog_ref']
                and proof['snapshot'] == cfg['source_identity']
                and set(proof['roles']) == {'candidate', 'control', 'parent', 'reverse'}
                and 'verified_reuse' not in execution, 'EMN56 formation proof differs from the original contract')
        self.roles = {}
        for role, record in proof['roles'].items():
            require(not any(record[k] for k in ('different_dates', 'different_target_fields', 'different_receipt_fields')),
                    'EMN56 reconstructed source differs', role=role)
            self.roles[role] = tuple(pd.read_parquet(source_path(record[k], workspace))
                                     for k in ('targets_ref', 'receipt_ref'))

    def inputs(self, role, target, details):
        if role not in self.roles:
            require(role in {'base_source_version', '__base__'}, 'Unexpected original EMN56 role', role=role)
            return target, details
        rebuilt, receipt = self.roles[role]
        dates = pd.DatetimeIndex(details['decisions'])
        def within_cohort(frame, original, keys):
            selected = frame.loc[frame.formation_date.isin(dates)]
            require(not selected.duplicated(keys).any() and not original.duplicated(keys).any()
                    and len(selected) == len(original), 'EMN56 reconstructed cohort coverage differs')
            # The old deterministic account accumulated positions in its archived row order.
            index = original.set_index(keys).index
            ordered = selected.set_index(keys).loc[index].reset_index()[original.columns]
            pd.testing.assert_frame_equal(ordered, original.reset_index(drop=True), check_exact=True)
            return ordered
        return (within_cohort(rebuilt, target, ['formation_date', 'ts_code']),
                {**details, 'receipt': within_cohort(receipt, details['receipt'], ['formation_date'])})
