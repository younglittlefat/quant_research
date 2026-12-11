"""Freeze a bounded historical pool, technical exclusions, and common ranking."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference
from quant_research.continuity.session import reference
from quant_research.core.experiment import canonical_hash
from provider import HistoricalReference

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
SNAPSHOT=R6/'reference-snapshot-v2'
START,END='2019-01-02','2025-12-31'


def path_identity(frame):
    frame=frame[frame.formation_date.ge('2019-01-01') & frame.formation_date.le('2026-09-18')].copy()
    frame=frame.sort_values(['formation_date','ts_code']).reset_index(drop=True)
    return canonical_hash([[str(r.formation_date.date()),r.ts_code,round(float(r.target_weight),12)] for r in frame.itertuples()])


def main():
    store=RunStore(OUT/'screen');context=Context(SNAPSHOT)
    base=FIREReference(context,start=START,end=END)
    base_targets,_=base.base_targets();seen={path_identity(base_targets):'deployed Base'}
    pool=[];excluded=[]
    folders=[OUT/'early-target-recovery'/f'iter{i:02}' for i in range(9,16)]+[OUT/'late-target-recovery'/str(i) for i in (33,34)]
    for folder in folders:
        all_targets=pd.read_parquet(folder/'expanded-targets.parquet')
        definitions=read_json(folder/'definitions.json')
        for spec in definitions:
            sid=spec['method_id']
            targets=all_targets[all_targets.strategy_id.eq(sid)][['formation_date','ts_code','target_weight']].copy()
            reason=None
            if targets.empty:reason='definition is legacy/proxy or absent from recovered real target frames'
            elif spec.get('diagnostic_only') or spec.get('negative_control'):reason='diagnostic/control rather than economic strategy'
            elif any(x in spec.get('method_type','') for x in ('audit','replay_gate','order_level_net_replay','execution_date_stress','nav_tier_capacity_curve','lot_min_fee_deployability_curve','small_account_true_fill_capacity','limit_suspension_next_open_stress','limit_suspension_price_band_replay','pay_date_after_tax_cashflow_ledger')):
                reason='execution/capacity/accounting diagnostic rather than independently specified allocation strategy'
            if reason:excluded.append({'strategy_id':sid,'reason':reason,'definition':spec});continue
            targets=targets.sort_values(['formation_date','ts_code']).reset_index(drop=True)
            digest=path_identity(targets)
            if digest in seen:
                excluded.append({'strategy_id':sid,'reason':'same economic target path at1e-12 precision','alias_of':seen[digest],'definition':spec});continue
            dates=targets[targets.formation_date.ge('2019-01-01')].copy()
            unavailable=[]
            for code,group in dates.groupby('ts_code'):
                positive=group[group.target_weight.gt(1e-12)]
                if positive.empty:continue
                if code not in base.market.code_index:
                    unavailable.append({'instrument':code,'reason':'missing market carrier'});continue
                for day in positive.formation_date:
                    q=base.market.quote(day,code)
                    if not np.isfinite(q['close']) or q['close']<=0:
                        unavailable.append({'instrument':code,'date':str(day.date()),'reason':'positive target before listing or without native observed mark'});break
            if unavailable:
                excluded.append({'strategy_id':sid,'reason':'real source or listing failure','issues':unavailable,'definition':spec});continue
            # Preserve the original formula. Only the execution account is normalized.
            folder_out=OUT/'definitions'/sid;folder_out.mkdir(parents=True,exist_ok=True)
            target_path=folder_out/'targets.parquet'
            targets.to_parquet(target_path)
            instruments=sorted(set(targets[targets.target_weight.gt(1e-12)].ts_code)&{'511010.SH','511260.SH'})
            definition={'strategy_id':sid,'spec':spec,'targets_ref':reference(target_path),
                'required_instruments':instruments,'origin':str(folder),'original_definition_ref':reference(folder/'definitions.json'),
                'target_recipe_cost_bps':5. if folder.name.startswith('iter') and folder.name!='iter09' else None,
                'target_date':'source/configuration formation date; native next-session open, not original same-close paper fill',
                'source_qualification':'current-vintage historical replay; original source/PIT limits retained; not certified future replacement',
                'special_mapping':'I15 bank_etf sleeve is original literal512880 securities ETF; do not rename it a bank ETF',
                'definition_recovery':'Late33/34 current-version formula replay changes old source/calendar/base inputs; exact prior targets and overlap differences preserved.' if folder.name in ('33','34') else 'Original code target recipe at its historical5bps planning assumption; actual normalized accounts charged10bps.'}
            path=folder_out/'definition.json';write_json(path,definition)
            try:
                adapter=HistoricalReference(context,start=START,end=END,definition_path=path)
                t,d=adapter.base_targets();adapter.preflight(t,d)
            except Exception as exc:
                excluded.append({'strategy_id':sid,'reason':'actual account preparation failed','error':str(exc),'definition_ref':reference(path)});continue
            seen[digest]=sid
            pool.append({'strategy_id':sid,'definition_ref':reference(path),'target_path_identity':digest})
    plan={'schema':'fire_historical_screen_v1','lane':'bank_fire_cashflow','capital':1_000_000,
        'scope':'Recovered real target definitions of Iter09–15 plus BFI33/34; excludes proxy, execution-only diagnostics, actual aliases and unavailable/listing violations. Bounded pool, not whole-lane historical optimum.',
        'cohort':{'start':START,'end':END,'sessions':[str(d.date()) for d in base.evaluation_sessions]},
        'execution':{'cost':1.,'actual_commission_bps':10.,'minimum_commission_cny':5.,'delay':1,'withdrawal':False,'capacity':'1%native prior ADV20','initial_positions':{}},
        'ranking':['Calmar descending (annualized return / absolute maximum drawdown)','Sharpe descending','actual total fees ascending','strategy_id lexical for exact ties'],
        'technical_replacement':'Freeze all eligible scores and total order before formal matrix; replace only actual source/execution-definition failure, never bad formal returns. Preserve every failed account/review.',
        'full_matrix':'26cohorts×6scenarios; deployment Base and user-selected treasury remain independent roles; top10 excludes daily Base',
        'sources':base.sources,'snapshot':str(SNAPSHOT),'provider_ref':reference(ROOT/'tools/research/round7-fire/provider.py'),
        'pool':pool,'exclusions':excluded,'top_count':10,'new_research_quota':False}
    store.freeze('plan.json',plan)
    print(json.dumps({'eligible':len(pool),'excluded':len(excluded),'exclusion_reasons':pd.Series([x['reason'] for x in excluded]).value_counts().to_dict()}),flush=True)


if __name__=='__main__':main()
