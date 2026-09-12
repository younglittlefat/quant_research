"""Admit frozen legacy target sizing and existing100k Base before new returns."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_account import audit, replay
from trend_capital_admission import archived_references, assert_economic_parity
from trend_history_inventory import ref
from trend_history_targets import prepare_primary,cohort_targets,formation_availability

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
TRIAL='TREND-HISTORY-ADMISSION-31'
DIRECTION='trend-native-historical-target-account-admission-base-scope-repair'
REPAIR=OUT/'admission-30-reflection.json'
TABLES=['daily_account','fills','positions','corporate_actions','targets','decisions','execution_contract','daily_equity']


def market(runtime):
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT))
    quotes=quotes[quotes.source_admitted].copy();quotes.trade_date=pd.to_datetime(quotes.trade_date)
    events=read_json(verify_ref(runtime['sources']['events'],ROOT))
    return quotes,events


def verify_base(ledger,mandate,quotes,events,root,token):
    old=read_json(ROOT/'artifacts/trend-capital-v1/cohort-validation-latest.json')
    oldroot=Path(old['root']);results=read_json(oldroot/'cohort-results.json');receipts=[]
    start=time.perf_counter()
    for result in results:
        cohort=result['cohort'];folder=oldroot/cohort['window_id']/'evaluated';store=RunStore(folder)
        accounts=read_json(folder/'accounts.json')['accounts']
        for variant in ['normal','cost','delay']:
            record=accounts['deployed:'+variant];tables,_=store.load_account(record['account_id'],record['identity'],required=True)
            symbols=set().union(*(set(t.ts_code) for t in tables.values() if 'ts_code' in t.columns))
            q=quotes[quotes.ts_code.isin(symbols)];e=[v for v in events if v['symbol'] in symbols]
            cost=float(tables['execution_contract'].iloc[0].cost)
            checked=audit(tables,q,e,cost=cost,initial_cash=100000.)
            if cohort['window_id']=='full_supported' and variant=='normal':
                saved={r.formation_date:json.loads(r.result_json) for r in tables['decisions'].itertuples()}
                def decision(day,portfolio):return deepcopy(saved[day])
                rebuilt,_=replay(q,e,tables['daily_account'].trade_date.astype(str).tolist(),decision,initial_cash=100000.)
                assert_economic_parity(rebuilt,tables)
                write_json(root/'base-parity.json',{'status':'passed','cohort':cohort['window_id'],'variant':variant,
                    'tables':len(TABLES),'comparison':'All8 tables exactly match the archived100000-CNY deployed Base; target rows aligned by their unique date/symbol keys.',
                    'source_account_ref':ref(folder/'accounts'/record['account_id']/'manifest.json')})
            receipts.append({'cohort_id':cohort['window_id'],'variant':variant,'audit':checked,
                'source_account_ref':ref(folder/'accounts'/record['account_id']/'manifest.json')})
        ledger.heartbeat(token,lease_seconds=3600)
        print('Existing100k deployed Base audited: '+cohort['window_id'],flush=True)
    write_json(root/'base-audits.json',{'status':'passed','accounts':receipts,'previous_bundle':old['bundle'],'seconds':time.perf_counter()-start})


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'],'inspect previous admission; do not repeat')
    mandate=deepcopy(ledger.mandate(state));relocations=[]
    mandate=archived_references(mandate,ledger.store,relocations)
    selection_ref=ref(OUT/'selection-contract.json');selection=read_json(OUT/'selection-contract.json')
    require(selection['selected_total']==678,'historical selection changed')
    mandate['historical_capital_selection_ref']=selection_ref
    mandate['plan_allocation']={'engineering':32,'research':32}
    mandate['budget']['storage_bytes']=34359738368
    write_json(OUT/'admission-reference-relocations.json',relocations)
    ledger.revise({'mandate':mandate,'authorization_ref':mandate['requirements_ref'],
        'reason':'Freeze678 historical definitions. Preserve64 total plans,80 attempts,86400 seconds and600 data calls; allocate32/32 engineering/research and extend evidence storage to32GiB for approximately25000 independent accounts plus source and derivative/proxy recovery. Every previous failure and spent resource remains charged. Pin changed historical code paths to their archived bytes while the new interface is admitted.'})
    searched=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following','--query','capital','--limit','4'],
        cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    write_json(OUT/'admission-history-search.json',json.loads(searched.stdout))
    ledger.direction({'direction_id':DIRECTION,'mechanism':'Admit native historical target-weight execution at100000CNY',
        'difference':'OldETF policies determine integer quantities at execution open with a1000-CNY ticket and declared symbol priority; a close-quantity adapter would change the strategy. Validate that interface and unchanged deployedBase.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Any target/source mismatch, oldBase parity failure or independent cash/share audit blocks candidate execution.',
        'priority_reason':'Native frozen target policies must be executable before capital comparison.',
        'memory_query':'capital','memory_application':'Keep all678 selected identities, source gaps and failed recovery attempts. Do not reinterpret old curve proxies as funded accounts.',
        'history_refs':[ref(OUT/'admission-history-search.json'),selection_ref],
        'parent_mechanism':'trend-native-historical-target-account-admission',
        'reopening':{'reason':'Include archived position and corporate-action symbols when loading the existingBase audit sources; preserve frozen candidate weights and source-clock defects.','evidence_refs':[ref(REPAIR)]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Validate the native sizing clock and recovered target sources before new candidate returns.',
        'next_action':'Admit restoredETF target policies, audit51 archived100k Base accounts, replay oneBase exactly and validate three uninformative execution sentinels.'})
    implementation=[ref(ROOT/'tools'/n) for n in ['trend_history_admission.py','trend_history_targets.py','trend_account.py','trend_provider.py']]
    ledger.plan({'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'base_reconciliation',
        'window':{'start':'2020-08-13','end':'2026-09-08'},'diagnostic_code_ref':ref(__file__),
        'diagnostic_question':'Can original historicalETF weight sizing and every existing100k Base cohort be independently audited on the admitted sources?',
        'data_refs':[selection_ref,mandate['data_admission_ref'],*implementation],
        'resources':{'seconds':1800.,'data_calls':0,'storage_bytes':1073741824},
        'expected':'Existing Base values are unchanged; native open-target sizing preserves source order/minimum tickets and correct official corporate actions.',
        'falsifier':'A new historical candidate account cannot run until the corresponding source/target contract and execution audit pass.',
        'memory_application':'Execution preparation does not count as a new mechanism, candidate result or removal of earlier failures.',
        'repair_of':'TREND-HISTORY-ADMISSION-30','repair_reason':'The Base audit needs source quotes for all persisted ledger symbols, including zero-position corporate-action rows; a target-only symbol subset is incomplete.','repair_refs':[ref(REPAIR)]})
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=3600);root=OUT/TRIAL/lease['token'];root.mkdir(parents=True)
    started=time.perf_counter()
    try:
        runtime_ref=read_json(ROOT/'artifacts/trend-capital-v1/capital-admission-latest.json')['runtime_ref']
        runtime=read_json(verify_ref(runtime_ref,ROOT));quotes,events=market(runtime)
        records,blocked=prepare_primary(selection,root,ROOT,quotes)
        sessions=pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
        source_end=pd.Timestamp('2025-12-01')
        ready=[];coverage=[]
        available=set(zip(quotes.trade_date,quotes.ts_code))
        for record in records:
            weights=pd.read_parquet(verify_ref(record['targets_ref'],ROOT)).set_index('formation_date')
            require(set(weights.index)<=set(sessions),'formation leaves admitted calendar',item=record['definition_id'])
            dates=sessions[sessions<=source_end]
            full=weights.reindex(weights.index.union(dates)).sort_index().ffill().reindex(dates).fillna(0.)
            active=full.stack();positive=active[active>0]
            missing=sorted(set(positive.index)-available)
            clock_defects=[{'formation_date':str(d.date()),'symbol':s} for d,s in missing]
            for delay in [1,2]:
                shifted=full.shift(delay).fillna(0.).stack()
                require(set(shifted[shifted>0].index)<=available,'positive delayed target has no execution/valuation quote',item=record['definition_id'],delay=delay)
            record['original_information_clock_defects']=clock_defects
            record['information_clock_judgment']='Historical diagnostic only. Original future-open availability masks and first-vintage uncertainty remain unqualified; no formal replacement eligibility.'
            if record['role']=='candidate':ready.append(record['definition_id'])
            coverage.append({'definition_id':record['definition_id'],'positive_cells':len(positive),'status':'passed_execution_coverage',
                'original_information_clock_defects':clock_defects})
        manifest=read_json(root/'primary-policies.json');manifest['records']=records
        write_json(root/'primary-policies.json',manifest)
        write_json(root/'source-coverage.json',coverage)
        print(f'Restored and source-checked {len(ready)} candidate policies; {len(blocked)} original-source blocks retained.',flush=True)
        verify_base(ledger,mandate,quotes,events,root,lease['token'])
        # A fixed broad equal-weight execution sentinel carries no tested alpha.
        symbols=records[0]['execution_policy']['symbol_order'];q=quotes[quotes.ts_code.isin(symbols)];e=[v for v in events if v['symbol'] in symbols]
        dates=sessions[sessions<=source_end].strftime('%Y-%m-%d').tolist();decisions=set(dates[::5])
        available=formation_availability(q).reindex(columns=symbols,fill_value=False)
        def sentinel(day,portfolio):
            known=available.loc[pd.Timestamp(day)];count=int(known.sum())
            return {'orders':[],'rebalance':day in decisions,'target_portfolio':{'target_positions':{s:{'target_weight':float(known[s])/count if count else 0.} for s in symbols}}}
        sentinels={};performance=[]
        for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
            tick=time.perf_counter()
            tables,checked=replay(q,e,dates,sentinel,cost=cost,delay=delay,initial_cash=100000.,open_target_policy=records[0]['execution_policy'])
            folder=root/'sentinels'/variant;folder.mkdir(parents=True)
            for name,table in tables.items():table.to_parquet(folder/(name+'.parquet'),index=False)
            reopened={name:pd.read_parquet(folder/(name+'.parquet')) for name in TABLES}
            independent=audit(reopened,q,e,cost=cost,initial_cash=100000.)
            require(set(tables['fills'].query('fill_quantity > 0').ts_code)==set(symbols),'sentinel cannot trade every historicalETF')
            sentinels[variant]={'audit':checked,'reopened_audit':independent,'tables':len(tables)}
            performance.append({'variant':variant,'sessions':len(dates),'seconds':time.perf_counter()-tick,
                'bytes':sum(p.stat().st_size for p in folder.glob('*.parquet'))})
            print('Native target execution sentinel passed: '+variant,flush=True)
            ledger.heartbeat(lease['token'],lease_seconds=3600)
        write_json(root/'sentinel-audits.json',sentinels);write_json(root/'execution-cost-estimate.json',performance)
        gate=deepcopy(read_json(verify_ref(mandate['data_admission_ref'],ROOT)))
        gate.update(status='passed',initial_cash=100000.,parent_execution_admission_ref=mandate['data_admission_ref'],
            capital_only_change=False,purpose='historical_target_capital_retest',ready_definition_ids=ready,
            selection_ref=selection_ref,policy_manifest_ref=ref(root/'primary-policies.json'),
            native_target_execution={'minimum_order_notional':1000.,'sizing_clock':'execution open after dated weight intent',
                'order_priority':'original source symbol order, sells before buys','corporate_actions':'official entitlement and split terms'},
            source_normalization='Old frozen weights retained; corrected raw quotes, official corporate actions and coherent cash/share ledger are explicit additional differences from old native results.',
            account_code_refs=[*gate['account_code_refs'],*implementation],base_parity_ref=ref(root/'base-parity.json'),
            base_audit_ref=ref(root/'base-audits.json'),sentinel_audit_ref=ref(root/'sentinel-audits.json'),
            ready_cohorts=[w['window_id'] for w in selection['cohorts'] if w['end_date']<='2025-12-01'],
            excluded_definitions=blocked)
        write_json(root/'admission.json',gate);gate_ref=ref(root/'admission.json')
        finding={'status':'passed','ready_definitions':len(ready),'selected_total':678,'original_source_blocks':blocked,
            'ready_cohorts':gate['ready_cohorts'],'base_audited_accounts':51,'parity_tables':8,'sentinel_accounts':3,
            'candidate_returns_computed':0,'admission_ref':gate_ref,'policy_manifest_ref':gate['policy_manifest_ref'],
            'execution_cost_estimate_ref':ref(root/'execution-cost-estimate.json')}
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(lease['token'],outcome={'finding':finding,'evidence_refs':[bundle,gate_ref]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed':f'{len(ready)} frozenETF policies admitted; all51 existing100k Base accounts audited,8-table fullBase parity and three execution sentinels passed.',
                'explanation':'Old native target sizing is preserved explicitly. Same integer cash/share accounting handles official events and independent cohorts.',
                'next_action':'Execute the frozen15 historical cohorts for admitted policies under a research allocation; continue restoring selected early, derivative and recent definitions.',
                'memory_application':'Retain678 selection entries, source gaps, native accounting differences and failed recovery attempts. No candidate returns or promotion from admission.',
                'failure_boundary':'This admission covers restoredETF intentions through2025-12-01; it does not certify derivatives, early equity proxies or recent target extension.'})
        current=deepcopy(ledger.mandate(ledger.status()['state']))
        base=current['benchmarks']['deployed'];base['config']['admission_ref']=gate_ref;base['config']['account_code_ref']=ref(ROOT/'tools/trend_account.py')
        base['dependencies']=[ref(ROOT/'tools/trend_provider.py'),ref(ROOT/'tools/trend_account.py')]
        current['data_admission_ref']=gate_ref;current['historical_capital_admission_ref']=gate_ref
        current['constraints']['assets']=gate['ready_symbols']
        ledger.revise({'mandate':current,'authorization_ref':current['requirements_ref'],
            'reason':'Activate the independently checked historical target account interface and unchanged100k deployedBase. Sources and51 Base accounts retain their identities; new native execution intent is explicit. All50 previously admitted instruments are eligible; prior trials and gates stay frozen.'})
        write_json(OUT/'admission-latest.json',{'root':str(root),'bundle':bundle,'finding':finding,'admission_ref':gate_ref})
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        ledger.store.freeze_tree(root)
        if ledger.status()['state']['lease']:ledger.fail(lease['token'],kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()
