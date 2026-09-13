"""Verify stable declared total funding against the real failed dynamic scope."""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
from io import BytesIO
from math import fsum
import time
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from trend_early_definitions import file_ref,read_reference
from trend_history_early_portfolios import native_specs
from trend_family_cash import replay_family
from trend_family_audit import audit_family

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'

def main():
    folder=OUT/'input-finalization/early46e-sum-repair';started=time.perf_counter()
    spec=spec_from_file_location('prior_family_cash',folder/'prior-trend_family_cash.py');old=module_from_spec(spec);spec.loader.exec_module(old)
    contract=read_json(OUT/'TREND-HISTORY-EARLY-REPAIR-46E-contract.json')
    r=read_json(OUT/'TREND-HISTORY-EARLY-REPAIR-46E/ceb77f938a6045a49c243ca955b3078a/requests/5c321e3aecfcf1542e6475040fac3f60230ea77752c8e189eddb906e2bd5cc94.json')
    w=read_reference(contract['workload_ref']);gate=read_reference(contract['execution_admission_ref']);record=r['record'];specs=native_specs(record,w)
    assert all(fsum(s['initial_cash'] for s in item['sleeves'])==100000. for item in w['records'] if item['allocation_policy'])
    cohort=next(c for c in r['cohorts'] if c['window_id'] in gate['ready_definition_cohorts'][record['definition_id']])
    scope=next(x for x in read_reference(gate['family_flow_scopes_ref'])['records'] if x['cohort']['window_id']==cohort['window_id'])
    flow=pd.read_parquet(scope['state_ref']['path']).set_index('trade_date');flow.index=pd.to_datetime(flow.index).strftime('%Y-%m-%d')
    dates=pd.DatetimeIndex(r['dates']);dates=dates[(dates>=pd.Timestamp(cohort['formation_start']))&(dates<=pd.Timestamp(cohort['end_date']))]
    base={c['component_id']:c['weight'] for c in record['components']};checks=[]
    for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
        before=old.replay_family(specs,dates,base,record['allocation_policy'],cost=cost,delay=delay,flow_state=flow)
        after=replay_family(specs,dates,base,record['allocation_policy'],cost=cost,delay=delay,flow_state=flow);checked=audit_family(after,specs,flow_state=flow)
        assert float(after['execution_contract'].initial_cash.iloc[0])==100000.
        restored={};nav_diff=float((before['daily_account'].nav-after['daily_account'].nav).abs().max())
        for name,frame in after.items():
            a=before[name].copy();b=frame.copy()
            if name=='daily_account':a=a.drop(columns='nav');b=b.drop(columns='nav')
            if name=='execution_contract':a=a.drop(columns=['initial_cash','engine_version']);b=b.drop(columns=['initial_cash','engine_version'])
            pd.testing.assert_frame_equal(a,b,check_exact=True)
            buffer=BytesIO();frame.to_parquet(buffer,index=False,compression='zstd');restored[name]=pd.read_parquet(BytesIO(buffer.getvalue()))
        assert audit_family(restored,specs,flow_state=flow)==checked
        checks.append(dict(variant=variant,tables=len(after),cash_fills_positions_fees_daily_returns_exact=True,normalized_nav_max_difference=nav_diff,audit=checked))
    body=read_json(OUT/'input-finalization/early46-runtime-transition/repair.json')
    body.update(failed_trial='TREND-HISTORY-EARLY-REPAIR-46E',
        reason='Use math.fsum for declared total funding; all seven original dynamic allocations sum exactly to100000. Preserve cash, positions, fills, fees and daily returns; correct the normalized NAV denominator and total-funding metadata with all audit tolerances unchanged.',
        static_reuse_contract_refs=[file_ref(OUT/'TREND-HISTORY-EARLY-REPAIR-46E-contract.json')],checks=checks,cohort=cohort,
        seconds=time.perf_counter()-started,data_calls=0,prior_identity_repair_ref=file_ref(OUT/'input-finalization/early46-runtime-transition/repair.json'),
        normalized_nav_correction=True,changed_economic_tables=1,cash_fills_daily_returns_exact=True,all_seven_dynamic_fsum_exact_100000=True,
        verification_code_ref=file_ref(__file__),economic_equality_scope='All CNY amounts, positions, actual trades, fees and daily return series. Only daily_account.nav denominator and execution metadata differ as recorded.')
    body['current_code_refs']={n:file_ref(ROOT/'tools'/n) for n in body['current_code_refs']}
    write_json(folder/'repair.json',body);ledger=MySQLResearchLedger('trend_following',workspace=ROOT);bundle=ledger.store.freeze_tree(folder)
    for reference in [*body['current_code_refs'].values(),body['verification_code_ref']]:
        obj=ledger.store.stage_object(Path(reference['path']));obj['sources']=['quant-research:'+Path(reference['path']).relative_to(ROOT).as_posix()];ledger.store.register_objects([obj])
    print(dict(status='passed',paths=3,seconds=body['seconds'],nav_differences=[c['normalized_nav_max_difference'] for c in checks],bundle=bundle['sha256']))

if __name__=='__main__':main()
