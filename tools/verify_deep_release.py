"""Verify durable deep chains and publish their bounded acceptance receipt."""
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash,RunStore

ROOT=Path(__file__).resolve().parents[1];report=ROOT/'reports/second-pass-v1';detail=ROOT/'artifacts/review/second-pass-v1'
summary=read_json(report/'research_summary.json');decisions=read_json(report/'decision_index.json')['decisions'];cases=read_json(report/'micro_cases.json')['cases']
assert len(summary['results'])==len(decisions)==60 and len(cases)==300
assert all(c['status']=='complete' for c in cases)
counts=Counter(d['decision'] for d in decisions);assert dict(counts)=={'watch_insufficient_evidence':3,'close_exact_design':55,'blocked_execution_contract':2}
rows=cycles=forward=0;maximum_error=0.;snapshots={}
for d in decisions:
    folder=detail/d['item_id'];s=read_json(folder/'summary.json')
    assert file_hash(folder/'summary.json')==d['detail_sha256']
    trace=pd.read_parquet(folder/'decision_trace.parquet');rows+=len(trace)
    assert not trace.duplicated(['formation_date','ts_code']).any()
    if 'available_at' in trace:
        assert (pd.to_datetime(trace.available_at)<=trace.formation_date).all()
    p=pd.read_parquet(folder/'daily_attribution.parquet')
    for role in ['candidate','control']:
        life=pd.read_parquet(folder/(role+'_lifecycles.parquet'));cycles+=len(life);forward+=life.exit_forward_20.notna().sum()
        assert life.maximum_weight.gt(0).all()
        assert life.loc[life['exit'].isna(),['exit_forward_1','exit_forward_5','exit_forward_20','exit_forward_60']].isna().all().all()
        assert abs(p[role+'_net_pnl_cny'].sum()-s[role]['net_pnl_cny'])<1e-6
        maximum_error=max(maximum_error,s[role]['reconciliation_max_cny'])
    assert len(s['episodes'])==5
    for ep in s['episodes']:
        for role in ['candidate','control']:
            sub=folder/ep['kind'];orders=pd.read_parquet(sub/(role+'_orders.parquet'))
            assert orders.trade_date.between(pd.Timestamp(ep['start']),pd.Timestamp(ep['end'])).all()
            assert (pd.to_datetime(orders.formation)<pd.to_datetime(orders.trade_date)).all()
            path=pd.read_parquet(sub/(role+'_path.parquet'))
            observed=path.pnl_contribution_cny.sum();expected=p.loc[ep['start']:ep['end'],role+'_net_pnl_cny'].sum()
            assert abs(observed-expected)<1e-6
            for suffix in ['signals.parquet',role+'_boundary_orders.parquet',role+'_boundary_signals.parquet',role+'_lifecycles.parquet']:
                assert (sub/suffix).is_file()
    if 'cashflow' in s:
        for h in s['cashflow'].values():assert abs(h['closure_error'])<1e-6 and h['bond_max_market_value']==0
for c in cases:
    assert pd.Timestamp(c['formation'])<pd.Timestamp(c['entry']) and c['target_weight']>0 and c['entry_quantity']>0
for item in ['E53-04','E53-12']:
    tables,manifest=RunStore(detail/'persistence').load_account(item,required=True)
    assert manifest['identity']['contract_sha256']==file_hash(report/'diagnostic_contract.json')
    assert set(tables)>={'orders','positions','daily_equity','frozen_targets'}
assert read_json(detail/'persistence/contract.json')['script_sha256']==file_hash(detail/'persistence/executed_script.py')
compat=read_json(report/'compatibility.json');assert compat['targets_exact']==180
assert len(read_json(report/'independent_replay.json'))==5
assert len(read_json(report/'native_compatibility.json')['checks'])==5
receipt={'status':'passed','deep_items':60,'windows':300,'representative_complete_entry_chains':300,'both_account_chains':600,'formation_rank_rows':rows,'holding_segments_both_accounts':cycles,
         'exit20_available_segments':int(forward),'max_daily_pnl_reconciliation_error_cny':maximum_error,'target_compatibility':180,'old_wheel_replays':5,'new_native_replays':5,'new_diagnostic_accounts':2,
         'decisions':dict(counts),'deployment_allowed':False,'intraday_trade_mfe_mae':'not available; close-only asset-path diagnostics explicitly labeled','financial_first_vintage':'not established',
         'summary_sha256':file_hash(report/'research_summary.json'),'decision_index_sha256':file_hash(report/'decision_index.json'),'micro_cases_sha256':file_hash(report/'micro_cases.json')}
write_json(report/'deep_verification.json',receipt)
print(receipt)
