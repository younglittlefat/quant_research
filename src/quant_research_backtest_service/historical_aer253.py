"""Bind the five regenerated gold signals to their original ETF accounts."""

import pandas as pd

from quant_research.continuity.contracts import require
from .historical_fire68 import source_path
from .protocol import parse_json


class RebuiltGoldAllocation:
    def __init__(self, execution, plan, workspace):
        self.ref = execution['independent_signal_source_ref']
        self.proof_bytes = source_path(self.ref, workspace).read_bytes()
        proof = parse_json(self.proof_bytes)
        dates = plan['delivery_contract']['sessions']
        cell = proof['cohorts'][execution['cohort']]
        require(proof['schema'] == 'aer253_source_reconstruction_v1' and proof['item'] == 'AER253-04'
                and proof['definition'] == 'c07e6ddf8e844d008c64997d3d310c7d10bf03b5b040f3e615e3b99f79faecef'
                and plan['lane'] == 'adaptive_etf_rotation' and execution['comparison_id'].endswith(':AER253-04')
                and execution['run_id'] in {'research-period-aer-20261006', 'research-selected-history-aer-20261112'}
                and 'verified_reuse' not in execution
                and cell['window'] == {'start': dates[0], 'end': dates[-1]}
                and set(cell['roles']) == {'information', 'fixed', 'gold', 'matched', 'ten'},
                'ETF source reconstruction belongs to a different comparison')
        self.frames = {role: tuple(pd.read_parquet(source_path(entry[key], workspace))
                                   for key in ('targets_ref', 'receipt_ref')) for role, entry in cell['roles'].items()}

    def inputs(self, key, target, details):
        roles = {'candidate': 'information', 'control': 'fixed', 'reverse': 'gold',
                 'original_matched': 'matched', 'original_ten': 'ten',
                 **{'control:'+name: name for name in ('fixed', 'gold', 'matched', 'ten')}}
        if key in ('__base__', 'deployed'):
            return target, details
        rebuilt, receipt = self.frames[roles[key]]
        require(not set(rebuilt.columns) - set(target.columns), 'ETF account omits a signal carrier')
        formed = rebuilt.reindex(columns=target.columns, fill_value=0.).rename_axis(target.index.name)
        pd.testing.assert_frame_equal(formed, target, check_exact=True)
        receipt = receipt.copy()
        if 'source_qualified' in details['receipt']:
            # PeriodAER declared 1 for every returned receipt row, including fallback days.
            receipt['source_qualified'] = 1
        pd.testing.assert_frame_equal(receipt, details['receipt'], check_exact=True)
        return formed, {**details, 'receipt': receipt}
