"""Frozen historical target policy on the existing FIRE native account."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import read_json, file_hash
from quant_research.lanes.fire_reference import FIREReference


class HistoricalReference(FIREReference):
    def __init__(self,context,*,start,end,definition_path):
        self.definition_path=Path(definition_path)
        self.definition=read_json(self.definition_path)
        super().__init__(context,start=start,end=end,required_instruments=self.definition['required_instruments'])
        self.session.update({'strategy_id':self.definition['strategy_id'],
                             'policy':'frozen_historical_daily_target_next_open_v1',
                             'definition_sha256':file_hash(self.definition_path)})

    def base_targets(self):
        p=Path(self.definition['targets_ref']['path'])
        assert file_hash(p)==self.definition['targets_ref']['sha256']
        targets=pd.read_parquet(p)
        receipt=targets.groupby('formation_date',as_index=False).agg(
            source_qualified=('ts_code','size'),target_gross=('target_weight','sum'))
        receipt['economic_policy']='frozen_historical_daily_target_next_open_v1'
        receipt['strategy_id']=self.definition['strategy_id']
        return targets,{'decisions':pd.DatetimeIndex(receipt.formation_date),'receipt':receipt}
