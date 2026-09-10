"""Fixed native-account evaluation of the actual daily Base by Cohort.

This is Base reconstruction, not an economic candidate or a live PnL claim.
"""
from collections import defaultdict
from pathlib import Path
import json
import shutil
import subprocess
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants
from quant_research.continuity.contracts import runtime_identity
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account
from closeout import account_pnl,exposure_review,lifecycle_summary

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-base-accounts-v2'
FULL=ROOT/'artifacts/aer-full-prefix-v1'


def ref(path):
    return {'path':str(path.resolve()),'sha256':file_hash(path)}


def cohort_inventory(rows):
    grouped=defaultdict(list)
    for row in rows: grouped[row['comparability_cohort_id']].append(row)
    out=[]
    for key,values in grouped.items():
        complete=[v for v in values if v['normalization_status']=='complete']
        definitions=sorted({(v['sample_start'],v['sample_end'],v['execution_lag_days'],v['cost_bps']) for v in complete})
        supported=[]
        for start,end,lag,cost in definitions:
            if start and end and lag==1 and float(cost or 0)==5 and start>='2021-07-01' and end<='2026-07-16':
                supported.append(start+'_'+end)
        out.append({'legacy_cohort_id':key,'contract_rows':len(values),'complete_rows':len(complete),
            'partial_rows':len(values)-len(complete),'current_rule_account_windows':supported,
            'status':'current_rule_standardized_reassessment' if supported else 'missing_legacy_conditions',
            'boundary':'Original historical live PnL is unproven. Capital, minimum commission and initial positions use the explicit new frozen contract; old normalized complete alone does not certify them.',
            'run_ids':[r['run_id'] for r in values]})
    return out


def capture_live_evidence(central,out):
    """Allowlisted, read-only records; missing fills are not inferred executions."""
    queries={
        'snapshots':('daily_signal_portfolio_snapshot','snapshot_id,as_of_date,cash,total_value,initial_capital,ledger_trade_count,source,source_path,payload_sha256,is_current,created_at'),
        'holdings':('daily_signal_portfolio_holding','snapshot_id,symbol,shares,cost_basis,market_value,entry_date'),
        'orders':('daily_signal_auto_trade_order','auto_trade_order_id,auto_trade_run_id,symbol,action,planned_shares,filled_shares,avg_fill_price,execution_status,created_at'),
        'execution_results':('daily_signal_auto_trade_strategy_result','result_id,signal_run_id,status,execution_attempted,order_count,created_at')}
    records={}
    with central.connection() as con,con.cursor() as cursor:
        for key,(table,columns) in queries.items():
            cursor.execute('SELECT '+columns+' FROM '+table+' WHERE strategy_id=%s ORDER BY id',('adaptive_etf_rotation_top1',))
            records[key]=[dict(zip(columns.split(','),row)) for row in cursor.fetchall()]
    records=json.loads(json.dumps(records,default=str))
    write_json(out/'live-records-projection.json',records)
    byday=defaultdict(set)
    for row in records['snapshots']: byday[row['as_of_date']].add(row['total_value'])
    findings={'snapshots':len(records['snapshots']),'snapshot_dates':len(byday),
        'test_path_snapshots':sum('pytest' in str(r['source_path']).lower() for r in records['snapshots']),
        'dates_with_multiple_valuations':sum(len(v)>1 for v in byday.values()),
        'order_records':len(records['orders']),
        'orders_with_reported_fills':sum(r['filled_shares'] is not None and float(r['filled_shares'])!=0 for r in records['orders']),
        'execution_attempted_results':sum(bool(r['execution_attempted']) for r in records['execution_results']),
        'interpretation':'This registry does not establish broker executions, external cash flows or a unique closing-price portfolio history. Test-source rows remain visible but are not accepted as live evidence; absence of a fill here does not prove absence of manual trades elsewhere.'}
    write_json(out/'live-evidence-audit.json',findings)
    return findings


def observed_portfolio_account(central,out):
    """Reconcile the lane's imported fills; do not infer orders from signals.

    Scoped to the actually observed single-carrier ledger, rejecting a changed
    assignment. This is a statement-derived holding cohort, not a backtest.
    """
    with central.connection() as con,con.cursor() as cursor:
        cursor.execute('SELECT cash,total_value,metadata_json,payload_sha256 FROM daily_signal_portfolio_snapshot WHERE strategy_id=%s AND as_of_date=%s ORDER BY updated_at DESC,id DESC LIMIT 1',('adaptive_etf_rotation_top1','2026-09-10'))
        rows=cursor.fetchall(); assert len(rows)==1
        cash_end,nav_end,metadata,source_hash=rows[0]; metadata=json.loads(metadata)
        assert metadata['ledger_traded_symbols']==['511260.SH'] and metadata['ledger_buy_count']==1 and metadata['ledger_sell_count']==0
        start,end=metadata['trade_history_start_date'],metadata['trade_history_end_date']
        cursor.execute('SELECT trade_date,trade_time,symbol,action,shares,price,amount,fees,stamp_tax,transfer_fee,raw_json,source FROM ths_trade_history WHERE symbol=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date,trade_time',('511260.SH',start,end))
        names=[d[0] for d in cursor.description]; imported=[]
        for values in cursor.fetchall():
            row=dict(zip(names,values)); raw=json.loads(row.pop('raw_json'))
            row['statement']={k:raw.get(k) for k in ['操作','真实操作','发生金额','手续费','印花税','过户费','清算费','成交均价','成交数量']}
            imported.append(json.loads(json.dumps(row,default=str)))
    assert len(imported)==2 and {r['statement']['操作'] for r in imported}=={'证券买入','红股派息'}
    assert abs(sum(r['statement']['发生金额'] for r in imported)-metadata['ledger_cash_delta'])<1e-8
    write_json(out/'observed-trades.json',{'records':imported,'snapshot_sha256':source_hash,
        'metadata':{k:v for k,v in metadata.items() if k.startswith('ledger_') or k in ['initial_capital','trade_history_start_date','trade_history_end_date']}})
    capture=ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment'
    source=next(c for c in read_json(capture/'read_calls.json') if c['name']=='fetch_daily' and c['code']=='511260.SH')
    quotes=pd.read_parquet(capture/source['file']).set_index('trade_date')
    calendar_rows=read_json(ROOT/'artifacts/aer-continuous-v1/official_calendar_raw.json')['rows']
    calendar=pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in calendar_rows if r['is_open'] and pd.Timestamp(start)<=pd.Timestamp(r['cal_date'])<=pd.Timestamp(end)}))
    assert calendar.isin(quotes.index).all()
    dividend=next(e for e in read_json(ROOT/'artifacts/snapshots-v3/etf/base_cash_events.json') if e['event_id']=='511260.SH_20260625_cash')
    payment=next(r for r in imported if r['statement']['操作']=='红股派息')
    assert abs(float(payment['amount'])-300*dividend['cash_per_share'])<1e-8
    curves={}
    for scenario in ['statement_posting','issuer_payment_date']:
        cash=float(metadata['initial_capital']); prior=cash; shares=0; receivable=0.; equity=[]
        pay_day=pd.Timestamp(payment['trade_date'] if scenario=='statement_posting' else dividend['pay_date'])
        for day in calendar:
            if day==pd.Timestamp(dividend['ex_date']): receivable+=shares*dividend['cash_per_share']
            for trade in imported:
                if trade['statement']['操作']=='证券买入' and day==pd.Timestamp(trade['trade_date']):
                    shares+=int(trade['shares']); cash+=float(trade['statement']['发生金额'])
            if day==pay_day:
                cash+=float(payment['amount']); receivable-=float(payment['amount'])
            assert receivable>=-1e-8 and cash>=-1e-8
            close=float(quotes.at[day,'signal_close']); nav=cash+receivable+shares*close
            equity.append({'trade_date':day,'cash_cny':cash,'receivable_cny':receivable,'shares':shares,
                'raw_close':close,'nav_cny':nav,'daily_return':nav/prior-1})
            prior=nav
        frame=pd.DataFrame(equity); frame.to_parquet(out/('observed-equity-'+scenario+'.parquet'),index=False); curves[scenario]=frame
    actual=curves['statement_posting']
    assert abs(actual.iloc[-1].cash_cny-float(cash_end))<1e-8
    assert abs(actual.iloc[-1].nav_cny-float(nav_end))<1e-8
    assert np.allclose(actual.nav_cny,curves['issuer_payment_date'].nav_cny,atol=1e-8,rtol=0)
    result={'source_class':'imported Tonghuashun trades and current frozen closing quotes; no new broker verification or order placement',
        'window':{'start':start,'end':end},'initial_cash':float(metadata['initial_capital']),
        'net_pnl_cny':float(actual.iloc[-1].nav_cny-metadata['initial_capital']),
        'ending_nav_cny':float(actual.iloc[-1].nav_cny),'fees_as_reported':float(metadata['ledger_fees']),
        'cash_dividend_cny':float(payment['amount']),'metrics':metrics(actual.daily_return),
        'ending_snapshot_parity':'passed','statement_pay_date':payment['trade_date'],'issuer_pay_date':dividend['pay_date'],
        'payment_timing_nav_impact_cny':float((actual.nav_cny-curves['issuer_payment_date'].nav_cny).abs().max()),
        'explanation':'Cash/receivable timing differs for one day; no further buy uses it, so total wealth and returns coincide. A daily closing curve is not intraday risk.',
        'comparison_boundary':'Observed one-buy holding cohort has reported zero fees and an intraday actual fill; it is not interchangeable with 5bps next-open historical empty-start strategy accounts.',
        'source_refs':[ref(capture/source['file']),ref(ROOT/'artifacts/snapshots-v3/etf/base_cash_events.json')]}
    write_json(out/'observed-portfolio-result.json',result)
    return result


def summarize(tables,account_id,out):
    daily=tables['daily_equity'].set_index('trade_date')
    exposure,pnl=exposure_review(tables)
    pnl.to_parquet(out/(account_id+'-attribution.parquet'),index=False)
    lifecycle=lifecycle_summary(pnl)
    lifecycle.to_parquet(out/(account_id+'-lifecycles.parquet'),index=False)
    previous=daily.nav_cny.shift(1).fillna(50000.)
    byday=pnl.pivot(index='trade_date',columns='ts_code',values='pnl_contribution_cny').reindex(daily.index).fillna(0.)
    components=byday.div(previous,axis=0)
    assert np.allclose(components.sum(axis=1),daily.daily_return,atol=1e-12,rtol=0)
    variance=daily.daily_return.var(ddof=1)
    assets=[{'code':c,'net_pnl_cny':float(byday[c].sum()),
        'contribution_to_total_variance':float(components[c].cov(daily.daily_return)/variance) if variance>1e-20 else None}
        for c in byday]
    score=np.expm1(np.log1p(daily.daily_return).rolling(20).sum()).dropna()
    windows=[]
    if len(score):
        for label,end in [('worst_20_sessions',score.idxmin()),('best_20_sessions',score.idxmax()),
                          ('ordinary_20_sessions',(score-score.median()).abs().idxmin())]:
            i=daily.index.get_loc(end); start=daily.index[i-19]
            selected=daily.loc[start:end]
            windows.append({'label':label,'start':str(start.date()),'end':str(end.date()),
                'return':float(np.prod(1+selected.daily_return)-1),
                'net_pnl_cny':float(selected.nav_cny.iloc[-1]-previous.loc[start]),
                'asset_contributions':byday.loc[start:end].sum().sort_values().to_dict(),
                'selection':'ex-post fixed Base diagnostic; no parameter fitting'})
    stats=metrics(daily.daily_return)
    stats.update(net_pnl_cny=float(daily.nav_cny.iloc[-1]-50000.),ending_nav_cny=float(daily.nav_cny.iloc[-1]),
        exposure=exposure,asset_contributions=assets,windows=windows,
        largest_lifecycles=lifecycle.sort_values('pnl_cny',ascending=False).head(5).to_dict('records'),
        smallest_lifecycles=lifecycle.sort_values('pnl_cny').head(5).to_dict('records'))
    return stats,pnl


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state']; trial_id='AER-REALBASE-COHORTS-10R1'
    assert state['lease'] is None and trial_id not in state['trials'] and not OUT.exists(), 'recover existing trial or wait for active prefix worker'
    assert read_json(FULL/'result.json')['complete']
    m=ledger.mandate(state)
    if state['versions'][state['active_version']]['runtime']!=runtime_identity():
        ledger.revise({'mandate':m,'reason':'Native actual daily provider and correlation diagnostic modules added; explicitly freeze new runtime with identical mandate, criteria, statistics and total budget. Prior unexecuted COHORTS-10 claim rejection remains archived.',
            'authorization_ref':ref(ROOT/'docs/adaptive-etf-cohort-reconstruction.md')})
        ledger.direction({'direction_id':'cohort-account-admission','mechanism':'Actual daily-code Cohort account reconstruction and source-boundary diagnosis',
            'difference':'Accounting admission only after full 1262 physical prefixes; not an independent alpha hypothesis.',
            'scope':{'assets':m['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
            'data_status':'available','first_falsifier':'Native ledger, actual imported account or instrumented decision parity fails.',
            'priority_reason':'Required actual Base comparison before any candidate returns.',
            'memory_query':'adaptive_etf_rotation','memory_application':'All proxy, vintage, old quota and unused confirmation limits retained.'})
        ledger.decide({'mode':'focused','direction_id':'cohort-account-admission','reason':'Explicitly frozen expanded runtime, no changed scientific contract.',
            'next_action':'Repeat unexecuted COHORTS-10 design with linked rejection evidence.'})
        state=ledger.status()['state']
    snapshot=Snapshot(ROOT/'artifacts/snapshots-v3/etf')
    provider={'entrypoint':ref(ROOT/'src/quant_research/lanes/aer_actual.py'),'function':'prepare','dependencies':[],
        'config':{'snapshot_root':'artifacts/snapshots-v3/etf','snapshot_identity':snapshot.identity,
            'decisions_ref':ref(FULL/'prefix/decisions.jsonl'),'batch_result_ref':ref(FULL/'result.json'),
            'calendar_ref':ref(ROOT/'artifacts/aer-continuous-v1/official_calendar_raw.json')},
        'strategy_id':'adaptive_etf_rotation_top1/current_rule_daily_prefix',
        'reference_refs':[ref(FULL/'artifact_bundle.json')]}
    inventory=cohort_inventory(read_json(ROOT/'artifacts/aer-cohorts-v1/cohort-contracts.json'))
    window_keys={w for c in inventory for w in c['current_rule_account_windows']}
    window_keys.update({f'{year}-01-01_{year}-12-31' for year in range(2022,2026)})
    window_keys.update({'2021-07-01_2021-12-31','2026-01-01_2026-07-16','2026-07-09_2026-07-16'})
    OUT.mkdir(); write_json(OUT/'provider.json',provider)
    full_rows=[json.loads(line) for line in (FULL/'prefix/decisions.jsonl').read_text(encoding='utf-8').splitlines()]
    stale=sorted(full_rows,key=lambda r:((pd.Timestamp(r['as_of_date'])-pd.Timestamp(r['decision']['metadata']['latest_decision_basis_date'])).days,r['as_of_date']),reverse=True)
    extra=[r['as_of_date'] for r in stale[:5] if r['as_of_date']!=r['decision']['metadata']['latest_decision_basis_date']]
    probe_dates=sorted(set(read_json(ROOT/'artifacts/aer-cohorts-v1/probe-dates.json')['dates']+extra))
    write_json(OUT/'label-probe-dates.json',{'dates':probe_dates,'selection':'Eight declared boundary dates plus five largest basis-date lags, selected by input availability only, never returns.'})
    write_json(OUT/'cohort-inventory.json',inventory)
    design={'windows':sorted(window_keys),'capital':50000,'initial_positions':{},
        'variants':variants(m['execution']),'continuous_slices':'calendar years from the full 2021-07-01 start account; retain entering positions and NAV',
        'independent_starts':'empty cash per window; first formation cannot execute until next session',
        'evidence_class':'current-rule retrospective; no historical live or prospective confirmation claim',
        'metrics':'fixed evaluator on native daily returns; exact asset PnL identity; variance contributions; 20-session bad/good/ordinary windows',
        'ranking':'no ranking or weaker proxy promotion; every old Cohort maps explicitly or retains missing conditions',
        'observed_holding_cohort':'Separately reconstruct the two imported 511260 trades from 2026-06-10 through 2026-09-10; accrue issuer dividend on ex-date and compare statement/issuer cash dates; reject changed assignment or snapshot mismatch.',
        'signal_quality_audit':'Observe true label endpoints and synthetic overrides without changing function outputs; eight boundaries plus five worst input-date lags.'}
    write_json(OUT/'design.json',design)
    ledger.plan({'trial_id':trial_id,'direction_id':state['current_direction'],'kind':'diagnostic',
        'window':{'start':'2021-07-01','end':'2026-09-10'},
        'expected':'Actual daily model differs materially from historical four-signal proxy; all supported native accounts reconcile.',
        'falsifier':'Any missing signal/session, unpriced positive target, mismatched trade/source price, unreconciled asset PnL, or unknown capacity promoted to pass.',
        'resources':{'seconds':900.,'data_calls':0,'storage_bytes':100663296},
        'memory_application':'39 old Cohort identities and missing conditions retained. Current-rule Base cannot rewrite legacy results or historic live evidence. Prior COHORTS-10 claim failed before execution; plan and evidence retained, this is the same accounting design.',
        'diagnostic_question':'What are the actual current-rule Base net income, risk, costs and exposure by supported cohort and account start?',
        'diagnostic_code_ref':ref(Path(__file__)),
        'data_refs':[ref(OUT/'design.json'),ref(OUT/'provider.json'),ref(OUT/'cohort-inventory.json'),ref(ROOT/'tools/closeout.py'),ref(FULL/'artifact_bundle.json'),
            ref(ROOT/'tools/aer_audit_prefix_labels.py'),ref(ROOT/'tools/aer_replay_daily_prefix.py'),ref(OUT/'label-probe-dates.json'),ref(ROOT/'artifacts/aer-base-accounts-v1/artifact_bundle.json')]})
    token=ledger.claim(trial_id,owner='primary-agent',lease_seconds=1000)['token']; started=time.perf_counter()
    try:
        prep=ROOT/'artifacts/aer-research-prep-v1'
        if prep.exists(): shutil.copytree(prep,OUT/'preparation')
        capture=ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment'
        label_process=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_audit_prefix_labels.py'),
            '--capture',str(capture),'--environment',str(ROOT/'artifacts/aer-continuous-v1/legacy-environment-observed.json'),
            '--dates',str(OUT/'label-probe-dates.json'),'--out',str(OUT/'label-probe'),'--max-seconds','120'],
            cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf-8',timeout=150)
        (OUT/'label-probe-process.log').write_text(label_process.stdout+'\n'+label_process.stderr,encoding='utf-8')
        assert label_process.returncode==0,'label observer failed; registered process log retained'
        original=[r['decision'] for r in full_rows if r['as_of_date'] in probe_dates]
        observed_decisions=[r['decision'] for r in map(json.loads,(OUT/'label-probe/decisions.jsonl').read_text(encoding='utf-8').splitlines())]
        assert original==observed_decisions,'label instrumentation changed actual decisions'
        labels=read_json(OUT/'label-probe/label-endpoints.json')
        overrides=read_json(OUT/'label-probe/synthetic-overrides.json')
        signal_audit={'instrumented_dates':len(probe_dates),'unchanged_decision_parity':True,
            'dates_with_synthetic_future_labels':sorted({r['as_of_date'] for r in labels if r['synthetic_future_endpoint_labels']}),
            'synthetic_real_bar_overrides':len(overrides),
            'dates_with_real_bar_overrides':sorted({r['as_of_date'] for r in overrides}),
            'scope':'Purposive source-boundary diagnostic, not a random frequency estimate. Synthetic endpoints are not real future observations; current code behavior is preserved.'}
        write_json(OUT/'signal-quality-audit.json',signal_audit)
        live_evidence=capture_live_evidence(CentralStore(),OUT)
        observed=observed_portfolio_account(CentralStore(),OUT)
        store=RunStore(OUT/'run'); refs={}; statistics={}; slices=[]; prepared={}
        detail=OUT/'detail'; detail.mkdir()
        for key in sorted(window_keys):
            start,end=key.split('_'); request={'lane':state['lane'],'window':{'start':start,'end':end},
                'execution':m['execution'],'constraints':m['constraints'],'data_refs':[],'experiment':{}}
            p=prepare(provider,request,ROOT); prepared[key]=p
            for variant,(cost,delay) in variants(m['execution']).items():
                name=key+':'+variant
                identity=account_identity(p['adapter'],p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
                account=canonical_hash(identity)
                _,refs[name]=execute_account(p['adapter'],store,store,account,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
                tables,_=store.load_account(account,identity,required=True)
                statistics[name],pnl=summarize(tables,account,detail)
                if key=='2021-07-01_2026-07-16':
                    daily=tables['daily_equity'].set_index('trade_date'); previous=daily.nav_cny.shift(1).fillna(50000.)
                    for year,g in daily.groupby(daily.index.year):
                        entering=tables['holding_ledger'][tables['holding_ledger'].trade_date.lt(g.index[0])]
                        if len(entering): entering=entering[entering.trade_date.eq(entering.trade_date.max())]
                        slices.append({'year':int(year),'variant':variant,'start':str(g.index[0].date()),'end':str(g.index[-1].date()),
                            'starting_nav_cny':float(previous.loc[g.index[0]]),'ending_nav_cny':float(g.nav_cny.iloc[-1]),
                            'net_pnl_cny':float(g.nav_cny.iloc[-1]-previous.loc[g.index[0]]),'fee_cny':float(g.commission_cny.sum()),
                            'entering_positions':entering[['ts_code','shares','market_value_cny']].to_dict('records'),
                            'metrics':metrics(g.daily_return),'account_id':account,'account_start':'continuous from 2021-07-01'})
            print(json.dumps({'cohort_complete':key,'seconds':time.perf_counter()-started}),flush=True)
        write_json(OUT/'accounts.json',refs); write_json(OUT/'statistics.json',statistics); write_json(OUT/'continuous-year-slices.json',slices)
        for row in inventory:
            row['current_rule_metrics']={key:statistics[key+':normal'] for key in row['current_rule_account_windows']}
        write_json(OUT/'cohort-results.json',inventory)
        rows=[{'window':key.split(':')[0],'variant':key.split(':')[1],**{k:v for k,v in stats.items() if k not in ['exposure','asset_contributions','windows','largest_lifecycles','smallest_lifecycles']},
               'fee_cny':stats['exposure']['cost_cny'],'average_invested_weight':stats['exposure']['average_invested_weight']}
              for key,stats in statistics.items()]
        pd.DataFrame(rows).to_csv(OUT/'cohort-metrics.csv',index=False,encoding='utf-8')
        official=read_json(ROOT/'artifacts/aer-continuous-v1/AER-BASE-IDENTITY-04/official_signal_projection.json')
        current={r['as_of_date']:r['decision'] for r in map(json.loads,(FULL/'prefix/decisions.jsonl').read_text(encoding='utf-8').splitlines())}
        comparisons=[]
        for row in official:
            day=row['as_of_date']; replay=current.get(day)
            if replay is None: continue
            codes=set(row['target_weights'])|set(replay['target_weights'])
            comparisons.append({'as_of_date':day,'run_id':row['run_id'],'target_l1':sum(abs(row['target_weights'].get(c,0)-replay['target_weights'].get(c,0)) for c in codes),
                'recorded_score':row['metadata'].get('model_score'),'current_rule_score':replay['metadata']['model_score'],
                'scope':'Current-rule/current-vintage comparison, not attribution to code versus data.'})
        write_json(OUT/'official-record-comparison.json',comparisons)
        qualifications={'audited_accounts':len(refs),'capacity_daily_adv_passed_accounts':sum(r['audit']['capacity']['daily_adv_passed'] for r in refs.values()),
            'opening_tradability_certified':False,'historical_first_vintage_certified':False,
            'current_rule_input_prefix_and_identity':'passed','native_ledger_and_source_audit':'passed',
            'promotion_admission':False}
        write_json(OUT/'qualification.json',qualifications)
        result={'status':'actual_current_rule_base_cohorts_reconstructed','accounts':len(refs),
            'legacy_cohorts':len(inventory),'mapped_cohorts':sum(bool(r['current_rule_account_windows']) for r in inventory),
            'native_metrics':{k:statistics[k] for k in statistics if k.startswith('2021-07-01_2026-07-16')},
            'qualification':qualifications,'signal_quality':signal_audit,'live_evidence':live_evidence,'observed_holding_cohort':observed,'candidate_result':None,'economic_round_advanced':False,
            'next_action':'Review Base attribution and source/qualification gaps, then freeze an admissible same-condition economic falsifier; no historical live or deployment claim.'}
        write_json(OUT/'result.json',result)
        bundle=CentralStore().freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':read_json(OUT/'result.json'),'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started+120.,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f"{len(refs)} actual-code Base accounts reconciled; {result['mapped_cohorts']}/{len(inventory)} old cohort identities mapped under explicit current-rule conditions.",
                'explanation':'Native cash, holdings, dividends, fees and asset PnL close exactly; original partial contracts and historical vintage gaps remain independent boundaries.',
                'next_action':result['next_action'],'memory_application':'Replace the proxy as current-rule comparator only. Preserve old returns, incomplete quotas and historical status.'})
        print(json.dumps({'status':result['status'],'accounts':len(refs),'mapped_cohorts':result['mapped_cohorts'],'qualification':qualifications,'seconds':time.perf_counter()-started},ensure_ascii=False))
    except Exception as exc:
        ledger.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc)); raise


if __name__=='__main__':
    main()
