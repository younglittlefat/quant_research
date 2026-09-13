"""Run one registered exact native or hold sleeve on independent cohorts."""
from pathlib import Path
import argparse
import json
import time

import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref,runtime_identity,require
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from trend_early_account import replay_native,audit_native
from trend_early_definitions import file_ref,read_reference
from trend_funded_packages import BookWriter
from trend_history_worker import central_operation
from trend_review import attribute

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'


def sleeve_identity(request,source,cohort,variant,cost,delay):
    return dict(schema='funded_native_sleeve_identity.v1',kind=request['kind'],specification=request['specification'],
        source_refs=dict(quotes=source['quotes_ref'],signal=source['signal_ref'],events=request['events_ref']),
        native_code_identity=request['native_code_identity'],computation_identity=request['computation_identity'],
        cohort=cohort,variant=variant,cost=cost,delay=delay,
        initialization='Empty independently funded sleeve; native warmup restarts on cohort observed bars.',
        terminal_policy='Final raw close mark; no same-bar liquidation')


def package_identity(request,source,cohorts):
    return dict(schema='funded_native_sleeve_package.v1',kind=request['kind'],
        specification=request['specification'],source=source,events_ref=request['events_ref'],cohorts=cohorts,
        native_code_identity=request['native_code_identity'],computation_identity=request['computation_identity'])


def calculate(request,source,cohorts,*,package_path):
    from strategies.catalog import load_strategy_class
    spec=request['specification']
    for reference in [source['quotes_ref'],source['signal_ref'],request['events_ref']]:
        assert file_ref(reference['path'])==reference
    quotes=pd.read_parquet(source['quotes_ref']['path'])
    signal=pd.read_parquet(source['signal_ref']['path'])
    assert quotes.source_admitted.eq(True).all()
    assert quotes.loc[quotes.opening_halt.fillna(False)|quotes.full_session_halt.fillna(False),'valuation_only'].eq(True).all()
    events=[e for e in read_reference(request['events_ref']) if e['symbol']==spec['symbol']]
    calendar=pd.DatetimeIndex(request['dates'])
    cls=load_strategy_class(spec['strategy']) if request['kind']=='native' else None
    writer=BookWriter(package_path,package_identity(request,source,cohorts))
    started=time.perf_counter();results=[]
    try:
        for cohort in cohorts:
            dates=calendar[(calendar>=pd.Timestamp(cohort['formation_start']))&(calendar<=pd.Timestamp(cohort['end_date']))]
            assert len(dates)==cohort['expected_return_sessions']+1 and str(dates[1].date())==cohort['start_date']
            row=dict(cohort=cohort,variants={})
            for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                identity=sleeve_identity(request,source,cohort,variant,cost,delay)
                tables,checked=replay_native(cls,spec.get('parameters',{}),signal,quotes,events,dates,
                    initial_cash=spec['initial_cash'],cost=cost,delay=delay,
                    exclusive_orders=spec.get('exclusive_orders',True),
                    policy_kind='native' if request['kind']=='native' else 'buy_hold')
                restored=writer.add(cohort['window_id'],variant,tables,identity,checked)
                audit=audit_native(restored,quotes,events,signal)
                assert audit==checked
                # Inspect both signed buy and sell quantities against the
                # independent source flags, rather than counting positive fills.
                filled=restored['fills'][restored['fills'].fill_quantity.ne(0)].copy()
                source_flags=quotes.set_index(quotes.trade_date.dt.strftime('%Y-%m-%d'))
                if len(filled):
                    observed=source_flags.loc[filled.trade_date]
                    assert not observed.opening_halt.fillna(False).any()
                    assert not observed.full_session_halt.fillna(False).any()
                attributes,_=attribute(restored)
                equity=restored['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
                row['variants'][variant]=dict(identity_sha256=canonical_hash(identity),audit=audit,
                    metrics=metrics(equity),attribution=attributes,
                    total_fees_cny=float(restored['fills'].cost.sum()),
                    turnover_cny=float(restored['fills'].fill_notional.abs().sum()),
                    attempted_orders=len(restored['fills']),filled_orders=len(filled),
                    known_forbidden_opening_fills=0)
            results.append(row)
        summary=dict(status='completed_and_audited',specification=spec,kind=request['kind'],
            accounts=len(cohorts)*3,cohorts=results,seconds=time.perf_counter()-started,
            scope='Post-selection historical funded sleeve; requires CNY aggregation and matched portfolio comparisons.')
        reference=writer.finish(summary)
    except BaseException:
        writer.archive.close()
        raise
    return dict(package_ref=reference,summary=summary,seconds=time.perf_counter()-started)


def admitted_request(request):
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=central_operation(ledger.status)['state']
    lease=state['lease'];trial=state['trials'][request['trial_id']]
    require(lease and lease['token']==request['token'] and lease['trial_id']==request['trial_id']
        and trial['status']=='running' and trial['stage']=='legacy_capital_validation','No registered native sleeve research lease')
    require(trial['legacy_retest_ref']==request['contract_ref'],'Native worker contract differs')
    contract=read_json(verify_ref(request['contract_ref'],ROOT))
    for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
    require(canonical_hash(runtime_identity())==request['core_runtime_hash'],'Frozen core changed')
    gate=read_json(verify_ref(contract['execution_admission_ref'],ROOT))
    require(gate['status']=='passed' and gate['native_funded_interface_status']=='passed','Native interface not admitted')
    workload=read_reference(contract['workload_ref'])
    require(request['cohorts']==contract['cohorts'],'Native worker cohort scope changed')
    require(request['dates']==read_reference(workload['runtime_ref'])['dates'],'Worker calendar changed')
    require(request['events_ref']==workload['events_ref'],'Worker corporate actions changed')
    require(request['native_code_identity']==canonical_hash(workload['code_refs']),'Native code declaration changed')
    for reference in workload['code_refs']:verify_ref(reference,ROOT)
    require(request['computation_identity']==canonical_hash(contract['implementation_refs']),'Worker implementation identity changed')
    destination=Path(request['package_path']).resolve()
    require(destination.is_relative_to((OUT/'packages').resolve()),'Native package leaves owned output directory')
    return contract,gate,workload


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--request',required=True);args=parser.parse_args()
    request=read_json(args.request)
    _,_,workload=admitted_request(request)
    require(request['kind'] in ['native','hold'],'Unknown funded sleeve kind')
    allowed=workload['unique_native_sleeves' if request['kind']=='native' else 'unique_buy_hold_sleeves']
    require(request['specification'] in allowed,'Unregistered effective funded sleeve')
    source=next(s for s in workload['sources'] if s['symbol']==request['specification']['symbol'])
    destination=Path(request['package_path']).resolve()
    result=calculate(request,source,request['cohorts'],package_path=destination)
    write_json(Path(request['result_path']),result)
    print(json.dumps(dict(sleeve=request['specification']['sleeve_key'],accounts=result['summary']['accounts'],seconds=result['seconds'])),flush=True)


if __name__=='__main__':main()
