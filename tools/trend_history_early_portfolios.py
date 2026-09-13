"""Aggregate frozen funded sleeves, or replay admitted dynamic cash transfers."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import json
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.contracts import require,verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from trend_early_definitions import read_reference,file_ref
from trend_funded_packages import BookWriter,load_book,aggregate_books,audit_aggregate
from trend_history_early_worker import admitted_request,sleeve_identity,ROOT
from trend_review import attribute


def describe(tables,audit):
    attribution,pnl=attribute(tables)
    curve=tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
    nav=tables['daily_account'].set_index('trade_date').reported_nav
    periods=[]
    for year,part in pnl.groupby(pd.to_datetime(pnl.index).year):
        periods.append(dict(year=int(year),sessions=len(part),asset_pnl_cny=part.sum().to_dict()))
    return dict(audit=audit,metrics=metrics(curve),attribution=attribution,calendar_year_attribution=periods,
        total_fees_cny=float(tables['fills'].cost.sum()),
        turnover_cny=float(tables['fills'].fill_notional.abs().sum()),
        filled_orders=int(tables['fills'].fill_quantity.ne(0).sum()),
        maximum_cash_fraction=float((tables['daily_account'].cash_after.to_numpy()/nav.to_numpy()).max()),
        known_forbidden_opening_fills=0)


def child_key(mapping,role):
    return mapping['buy_hold_sleeve_key' if role in ['buy_hold','funding_matched_hold'] else 'sleeve_key']


def funded_mappings(record,role):
    return record['pool_buy_hold_sleeves'] if role=='buy_hold' else record['sleeves']


def portfolio_identity(request,gate=None):
    if request['portfolio_role']=='dynamic_native':
        return dict(schema='early_funded_dynamic_portfolio.v1',record=request['record'],cohorts=request['cohorts'],
            workload_ref=request['workload_ref'],flow_scopes_ref=gate['family_flow_scopes_ref'],
            native_code_identity=request['native_code_identity'],computation_identity=request['computation_identity'])
    return dict(schema='early_funded_portfolio.v1',record=request['record'],role=request['portfolio_role'],
        cohorts=request['cohorts'],children=request['children'],native_code_identity=request['native_code_identity'],
        computation_identity=request['computation_identity'])


def aggregate(request,workload,*,package_path):
    """Alias only exact funded child identities; sum each allocated sleeve once."""
    record=request['record'];role=request['portfolio_role']
    assert role in ['static_native','static_allocation_control','buy_hold','funding_matched_hold']
    assert role!='static_native' or not record['allocation_policy']
    assert role!='static_allocation_control' or record['allocation_policy']
    child_kind='hold' if role in ['buy_hold','funding_matched_hold'] else 'native'
    allowed={r['sleeve_key']:r for r in workload['unique_buy_hold_sleeves' if child_kind=='hold' else 'unique_native_sleeves']}
    source_map={s['symbol']:s for s in workload['sources']}
    mappings=funded_mappings(record,role);expected={child_key(m,role) for m in mappings}
    assert set(request['children'])==expected
    package_identity=portfolio_identity(request)
    writer=BookWriter(package_path,package_identity);results=[];started=time.perf_counter()
    try:
        with ExitStack() as stack:
            archives={key:stack.enter_context(zipfile.ZipFile(verify_ref(reference,ROOT)))
                for key,reference in request['children'].items()}
            child_versions={key:json.loads(archive.read('manifest.json'))['identity']['computation_identity']
                for key,archive in archives.items()}
            assert all(v in request.get('admitted_child_computation_identities',[request['computation_identity']])
                for v in child_versions.values()),'Child computation was not admitted for reuse'
            for cohort in request['cohorts']:
                row=dict(cohort=cohort,variants={})
                for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                    books=[];evidence=[]
                    # Keep distinct allocation aliases even when two original
                    # family components happen to share the exact computation.
                    for mapping in mappings:
                        key=child_key(mapping,role);spec=allowed[key]
                        assert spec['symbol']==mapping['symbol'] and spec['initial_cash']==mapping['initial_cash']
                        native_request=dict(request,kind=child_kind,specification=spec,computation_identity=child_versions[key])
                        identity=sleeve_identity(native_request,source_map[spec['symbol']],cohort,variant,cost,delay)
                        tables,manifest=load_book(archives[key],cohort['window_id'],variant,expected_identity=identity)
                        sid=mapping['component_id']+'|'+mapping['symbol']
                        books.append((sid,tables));evidence.append(dict(sleeve_id=sid,package_ref=request['children'][key],
                            account_identity_sha256=manifest['identity_sha256']))
                    tables,checked=aggregate_books(books)
                    identity=dict(package_identity_sha256=canonical_hash(package_identity),cohort=cohort,variant=variant,
                        initial_cash=100000.,children=evidence)
                    restored=writer.add(cohort['window_id'],variant,tables,identity,checked)
                    assert audit_aggregate(restored,books)==checked
                    row['variants'][variant]=dict(identity_sha256=canonical_hash(identity),**describe(restored,checked))
                results.append(row)
        summary=dict(status='completed_and_audited',definition_id=record['definition_id'],role=role,
            accounts=len(results)*3,cohorts=results,initial_cash=100000.,seconds=time.perf_counter()-started,
            formal_eligible=False,source_boundary='Original historical strategy code hashes and first-release vintages remain unqualified.')
        reference=writer.finish(summary)
    except BaseException:
        writer.archive.close();raise
    return dict(package_ref=reference,summary=summary,seconds=time.perf_counter()-started)


def native_specs(record,workload):
    from strategies.catalog import load_strategy_class
    native={s['sleeve_key']:s for s in workload['unique_native_sleeves']}
    sources={s['symbol']:s for s in workload['sources']};events=read_reference(workload['events_ref']);specs=[]
    for mapping in record['sleeves']:
        spec=native[mapping['sleeve_key']];source=sources[spec['symbol']]
        for reference in [source['quotes_ref'],source['signal_ref']]:assert file_ref(reference['path'])==reference
        quotes=pd.read_parquet(source['quotes_ref']['path'])
        assert quotes.source_admitted.eq(True).all()
        assert quotes.loc[quotes.opening_halt.fillna(False)|quotes.full_session_halt.fillna(False),'valuation_only'].eq(True).all()
        specs.append(dict(sleeve_id=mapping['component_id']+'|'+mapping['symbol'],component_id=mapping['component_id'],
            initial_cash=mapping['initial_cash'],strategy_class=load_strategy_class(spec['strategy']),parameters=spec['parameters'],
            quotes=quotes,signal_bars=pd.read_parquet(source['signal_ref']['path']),
            events=[e for e in events if e['symbol']==mapping['symbol']]))
    return specs


def dynamic(request,workload,gate,*,package_path):
    from trend_family_cash import replay_family
    from trend_family_audit import audit_family
    record=request['record'];assert record['allocation_policy']
    assert request['portfolio_role']=='dynamic_native'
    specs=native_specs(record,workload);base={c['component_id']:c['weight'] for c in record['components']}
    calendar=pd.DatetimeIndex(request['dates']);scopes=read_reference(gate['family_flow_scopes_ref'])
    flow_map={r['cohort']['window_id']:r for r in scopes['records']}
    package_identity=portfolio_identity(request,gate)
    writer=BookWriter(package_path,package_identity);results=[];started=time.perf_counter()
    admitted=set(gate['ready_definition_cohorts'][record['definition_id']])
    try:
        for cohort in request['cohorts']:
            cid=cohort['window_id'];scope=flow_map[cid];flow=None
            if cid not in admitted:
                assert record['allocation_policy']['policy_type']=='northbound_flow_regime_switch'
                assert scope['status']=='blocked_source_semantics' and scope['reasons']
                results.append(dict(cohort=cohort,status='blocked_source_semantics',reasons=scope['reasons'],variants={}))
                continue
            if record['allocation_policy']['policy_type']=='northbound_flow_regime_switch':
                assert scope['status']=='prepared_for_scoped_admission'
                assert file_ref(scope['state_ref']['path'])==scope['state_ref']
                flow=pd.read_parquet(scope['state_ref']['path'])
                if 'trade_date' in flow:flow=flow.set_index('trade_date')
                flow.index=pd.to_datetime(flow.index).strftime('%Y-%m-%d')
            dates=calendar[(calendar>=pd.Timestamp(cohort['formation_start']))&(calendar<=pd.Timestamp(cohort['end_date']))]
            assert len(dates)==cohort['expected_return_sessions']+1
            row=dict(cohort=cohort,status='completed_and_audited',variants={})
            for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                tables=replay_family(specs,dates,base,record['allocation_policy'],delay=delay,cost=cost,flow_state=flow)
                checked=audit_family(tables,specs,flow_state=flow)
                filled=tables['fills'][tables['fills'].fill_quantity.ne(0)]
                for spec in specs:
                    quotes=spec['quotes'].set_index(spec['quotes'].trade_date.dt.strftime('%Y-%m-%d'))
                    selected=filled[filled.sleeve_id.eq(spec['sleeve_id'])]
                    flags=quotes.loc[selected.trade_date]
                    assert not flags.opening_halt.fillna(False).any() and not flags.full_session_halt.fillna(False).any()
                identity=dict(package_identity_sha256=canonical_hash(package_identity),cohort=cohort,variant=variant,
                    initial_cash=100000.,cost=cost,delay=delay)
                restored=writer.add(cid,variant,tables,identity,checked)
                assert audit_family(restored,specs,flow_state=flow)==checked
                row['variants'][variant]=dict(identity_sha256=canonical_hash(identity),**describe(restored,checked))
            results.append(row)
        summary=dict(status='completed_with_explicit_source_blocks' if any(not r['variants'] for r in results) else 'completed_and_audited',
            definition_id=record['definition_id'],role='dynamic_native',accounts=sum(len(r['variants']) for r in results),
            blocked_accounts=sum(not r['variants'] for r in results)*3,cohorts=results,initial_cash=100000.,
            seconds=time.perf_counter()-started,formal_eligible=False,
            source_boundary='Historical code and vintages unqualified; post-disclosure net-flow semantics are explicitly blocked.')
        reference=writer.finish(summary)
    except BaseException:
        writer.archive.close();raise
    return dict(package_ref=reference,summary=summary,seconds=time.perf_counter()-started)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--request',required=True);args=parser.parse_args()
    request=read_json(args.request);contract,gate,workload=admitted_request(request)
    require(request['record'] in workload['records'],'Unregistered original funded portfolio')
    require(request['record']['definition_id'] in contract['definition_ids'],'Definition absent from contract')
    require(request['workload_ref']==contract['workload_ref'],'Portfolio workload changed')
    request['admitted_child_computation_identities']=[request['computation_identity']]
    if contract.get('serialization_repair_reuse'):
        request['admitted_child_computation_identities'].append(contract['serialization_repair_reuse']['prior_computation_identity'])
    result=(dynamic(request,workload,gate,package_path=request['package_path']) if request['portfolio_role']=='dynamic_native' else
        aggregate(request,workload,package_path=request['package_path']))
    write_json(Path(request['result_path']),result)
    print(json.dumps(dict(definition=request['record']['definition_id'],role=request['portfolio_role'],
        accounts=result['summary']['accounts'],seconds=result['seconds'])),flush=True)


if __name__=='__main__':main()
