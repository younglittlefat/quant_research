"""Replay the original v4 implementation to identify old-model versus source drift."""
from pathlib import Path
import json
import time
import pandas as pd
from scripts.research.financial_sector_tactical_allocation.smoke.insight_round_workflow import _legacy_simulate_portfolio

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'artifacts/snapshots-fsta-v2/fsta'
OUT=ROOT/'artifacts/fsta-preparation/original-v4-parity'


def main():
    prices=pd.read_parquet(SOURCE/'prices.parquet')
    targets=pd.read_parquet(SOURCE/'base_targets.parquet')[['formation_date','ts_code','target_weight']]
    started=time.perf_counter()
    tables=_legacy_simulate_portfolio(prices,targets,cost_bps=20,declared_aum=100_000_000.)
    OUT.mkdir(parents=True,exist_ok=True)
    report={'status':'passed','source_model':'original v4 _legacy_simulate_portfolio; diagnostic reproduction only','tables':{}}
    for name,table in zip(['daily_equity','holdings','trade_ledger'],tables):
        table.to_parquet(OUT/(name+'.parquet'),index=False)
        old=pd.read_parquet(SOURCE/('legacy_base_'+name+'.parquet'))
        for column in old:
            if 'date' in column:
                old[column]=pd.to_datetime(old[column]);table[column]=pd.to_datetime(table[column])
        try:
            pd.testing.assert_frame_equal(old.reset_index(drop=True),table.reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-10,atol=1e-6)
            report['tables'][name]={'status':'passed','rows':len(table)}
        except AssertionError as error:
            report['status']='different';report['tables'][name]={'status':'different','detail':str(error)[:1800]}
    report['seconds']=time.perf_counter()-started
    (OUT/'parity.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
