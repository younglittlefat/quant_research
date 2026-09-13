"""Bounded registered risk-budget screen and fresh recent cash accounts."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref,runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics,paired_metrics,block_evidence
from trend_history_inventory import ref
from trend_history_targets import cohort_targets,equal_gross_targets,formation_availability
from trend_history_worker import HistoricalWeightAccount
from trend_account import audit
from trend_funded_packages import BookWriter,load_book
from trend_review import attribute

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/trend-history-capital-v1'
OUT=ROOT/'artifacts/trend-risk-recent-v1'
REPORT=ROOT/'reports/trend-risk-recent-v1'
TRIAL='TREND-RISK-RECENT-54'
VARIANTS=[('normal',1.,1),('cost',2.,1),('delay',1.,2)]
FILES=['trend_risk_recent.py','trend_history_inventory.py','trend_history_targets.py','trend_history_worker.py',
    'trend_account.py','trend_funded_packages.py','trend_early_definitions.py','trend_review.py',
    'trend_cohort_native.py','trend_native_accounts.py','trend_native_runtime.py']


def prepare(request):
    """Diagnostic batch provider: immutable algorithm/input manifest, not a qualification provider."""
    return read_json(verify_ref(request['config']['contract_ref'],ROOT))


def freeze_plan(ledger,repair_ref=None):
    s=ledger.status()['state'];require(s['lease'] is None and TRIAL not in s['trials'],'Inspect active or existing trial')
    require(not any(t.get('reflection',{}).get('pending') for t in s['trials'].values()),'Prior reflection pending')
    old=read_json(OLD/'batch-corrected-latest.json');recent=read_json(OLD/'batch-recent-latest.json')
    oc=read_json(verify_ref(old['contract_ref'],ROOT));rc=read_json(verify_ref(recent['contract_ref'],ROOT))
    og=read_json(verify_ref(oc['execution_admission_ref'],ROOT));rg=read_json(verify_ref(rc['execution_admission_ref'],ROOT))
    definitions=read_json(ROOT/'reports/trend-history-capital-v1/definition-index.json')
    eligible=sorted(d['definition_id'] for d in definitions if d['category']=='frozen_etf_target_policy' and d['execution_counts'].get('completed_and_audited')==51)
    require(len(eligible)==209,'Eligible scope changed')
    runtime=read_json(verify_ref(rc['runtime_ref'],ROOT));dates=pd.DatetimeIndex(runtime['dates']);cohorts=[]
    for name,start in [('recent_2y','2024-09-09'),('recent_1y','2025-09-09')]:
        first=dates[dates>=start][0];formation=dates[dates.get_loc(first)-1];scope=dates[(dates>=formation)&(dates<='2026-09-08')]
        cohorts.append(dict(window_id=name,formation_start=str(formation.date()),start_date=str(first.date()),end_date=str(scope[-1].date()),expected_return_sessions=len(scope)-1))
    m=deepcopy(ledger.mandate(s));prior_requirements=m['requirements_ref'];m['requirements_ref']=ref(ROOT/'docs/trend-risk-recent-requirement.md')
    m.setdefault('historical_capital_requirements_ref',prior_requirements)
    m['history_note']+='; User authorized bounded risk screen and recent1y/2y validation, then pause; all earlier failures remain.'
    before=deepcopy(s['used']);ledger.revise(dict(mandate=m,authorization_ref=m['requirements_ref'],reason='Resume only authorized risk screening and recent independent accounts within existing remaining budgets.'))
    require(ledger.status()['state']['used']==before,'Mandate revision changed usage')
    contract=dict(requirement_ref=m['requirements_ref'],history_ref=ref(OUT/'history-search.json'),eligible_ids=eligible,
        old_results_ref=old['finding']['results_ref'],old_policies_ref=og['policy_manifest_ref'],recent_policies_ref=rg['policy_manifest_ref'],
        old_source_gate_ref=oc['execution_admission_ref'],recent_source_gate_ref=rc['execution_admission_ref'],runtime_ref=rc['runtime_ref'],
        base_calibration_returns_ref=m['benchmarks']['deployed']['config']['base_accounts']['normal']['daily_equity'],
        definition_index_ref=ref(ROOT/'reports/trend-history-capital-v1/definition-index.json'),calibration_start='2020-08-14',calibration_end='2024-09-06',
        scaling='min(1, sample_std(Base normal daily returns)/sample_std(candidate normal daily returns)); fixed before both test windows',
        selection='Rank scaled-return calibration annual gap descending, Sharpe descending, ID ascending; first3 distinct ID prefixes.',
        cohorts=cohorts,initial_cash=100000.,roles=['raw','scaled','equal_raw','equal_scaled'],criteria=m['criteria'],statistics=m['statistics'],
        sample_status='post_selection_historical_development',formal_eligible=False,implementation_refs=[ref(ROOT/'tools'/n) for n in FILES],
        core_runtime=runtime_identity(),boundary='Cash-scaled archived returns are a screening approximation only. Actual scaled weights use unchanged integer-lot and minimum-fee accounts. Known original source clocks and prior failures remain; no new independent OOS or automatic replacement.')
    repair={};evidence=read_json(repair_ref) if repair_ref else None
    if evidence:
        repair=dict(repair_of=evidence['failed_trial'],repair_reason=evidence['reason'],repair_refs=[ref(repair_ref)])
        contract['repair_evidence_ref']=ref(repair_ref);contract['reused_screening_ref']=evidence['screening_ref']
    direction='trend-risk-budget-recent-review-'+TRIAL
    contract['direction_id']=direction
    write_json(OUT/(TRIAL+'-contract.json'),contract);contract_ref=ref(OUT/(TRIAL+'-contract.json'))
    ledger.direction(dict(direction_id=direction,mechanism='Historical candidate risk-budget normalization before recent-window comparison',
        difference='New authorized fixed pre-window volatility scaling diagnosis; original economic policies and historical failures remain.',
        scope=dict(assets=m['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),data_status='available',
        first_falsifier='Calibration edge disappears after risk normalization or actual recent risk/return/control gates fail.',
        priority_reason='Answer the user risk-comparable replacement question with a bounded existing-source screen.',memory_query='risk matched volatility scaling',
        memory_application='T42 related evidence does not transfer qualification; no risk improvement claim from raw return alone.',
        history_refs=[contract_ref,contract['history_ref'],m['historical_capital_final_review_ref']],
        **(dict(reopening=dict(reason=evidence['reason'],evidence_refs=[ref(repair_ref)])) if evidence else {})))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Execute only the authorized two-step review.',next_action='Screen209 fixed policies, validate three representatives, archive and pause.'))
    provider=dict(entrypoint=ref(__file__),function='prepare',config=dict(contract_ref=contract_ref),dependencies=contract['implementation_refs'])
    card=dict(history_refs=[contract_ref,contract['history_ref'],m['historical_capital_final_review_ref']],history_application=contract['boundary'],
        mechanism_difference='Risk normalization diagnostic; the three representatives are not claimed as three new independent mechanisms.',
        data_availability=dict(status='existing_sources_admitted',refs=[contract['old_source_gate_ref'],contract['recent_source_gate_ref']]),
        matched_controls=dict(provider=provider,roles=['actual Base','cash','same-gross equal-weight','unscaled parent']),
        observations=dict(calibration=['2020-08-14','2024-09-06'],cohorts=cohorts,exposure=contract['sample_status']),
        active_risk_assumptions='Fixed pre-window k can miss realized test risk; report failures without retuning.',effect_threshold=m['criteria']['min_annual_return_gap'],
        power_method='Historical descriptive screening; record paired block uncertainty for selected results, no fresh OOS claim.',
        falsifier='No scaled representative passes both recent windows and all fixed risk/return/control criteria.',stop_condition='Three representatives, two windows, three execution paths, then archive and pause.')
    number=s['trials'][evidence['failed_trial']]['experiment']['round_number'] if evidence else ledger.status()['state']['last_round']+1
    experiment=dict(item_id='TREND-RISK-BUDGET-RECENT',lane='trend_following',round_number=number,
        mechanism=direction,hypothesis='Some historical full-cash excess return survives fixed pre-window risk normalization and recent independent starts.',
        falsifier=card['falsifier'],formula='k_i=min(1,std(r_Base_train)/std(r_i_train)); rank CAGR(k_i*r_i_train)-CAGR(r_Base_train); top3 distinct families; targets_test=k_i*w_i',
        formula_key='trend_fixed_pre20240909_risk_budget_recent_v1',sources=tuple(r['sha256'] for r in [contract['old_source_gate_ref'],contract['recent_source_gate_ref']]),
        timing='Calibration ends2024-09-06; known close targets execute at next raw open or T+2.',universe='209 original complete frozen ETF policies',
        comparison='Actual Base, cash, unscaled parent and same-gross equal-weight controls at100000CNY',historical_delta=contract['boundary'],
        holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.,evidence_stage='exploratory')
    ledger.plan(dict(trial_id=TRIAL,direction_id=direction,kind='diagnostic',stage='development',experiment=experiment,candidate=provider,**repair,
        controls=dict(frozen_batch_controls=provider),selection_card=card,window=dict(start='2020-08-13',end='2026-09-08'),
        data_refs=[contract_ref,contract['old_results_ref'],contract['old_policies_ref'],contract['recent_policies_ref'],contract['runtime_ref'],*contract['implementation_refs']],
        resources=dict(seconds=5400.,data_calls=0,storage_bytes=209715200 if repair else 734003200),expected='Risk-normalized historical gains may not survive real costs or recent risk.',
        falsifier=card['falsifier'],memory_application=contract['boundary']))
    return contract,contract_ref


def screen(contract,root):
    base=pd.read_parquet(verify_ref(contract['base_calibration_returns_ref'],ROOT)).set_index('trade_date').daily_return
    base.index=pd.to_datetime(base.index);base=base.loc[contract['calibration_start']:contract['calibration_end']]
    bm=metrics(base);rows=read_json(verify_ref(contract['old_results_ref'],ROOT));result=[]
    for row in rows:
        did=row['definition_id']
        if did not in contract['eligible_ids']:continue
        with zipfile.ZipFile(verify_ref(row['package_ref'],ROOT)) as z:
            summary=json.loads(z.read('summary.json'));scope=next(c for c in summary['cohorts'] if c['cohort']['window_id']=='full_supported')
            f=pd.read_parquet(BytesIO(z.read(scope['returns_file']))).set_index('trade_date');f.index=pd.to_datetime(f.index)
            curve=f.normal.reindex(base.index);require(curve.notna().all(),'Calibration dates missing',definition=did)
        sd=float(curve.std(ddof=1));k=min(1.,float(base.std(ddof=1))/sd) if sd>0 else None
        raw=metrics(curve);scaled=metrics(k*curve) if k is not None else None
        result.append(dict(definition_id=did,family=did.split('-')[0],k=k,calibration_sessions=len(curve),raw=raw,scaled_proxy=scaled,
            scaled_annual_gap=scaled['annual_return']-bm['annual_return'] if scaled else None,source_package_ref=row['package_ref']))
    require(len(result)==209,'Screening population differs')
    ranked=sorted((r for r in result if r['k'] is not None),key=lambda r:(-r['scaled_annual_gap'],-(r['scaled_proxy']['sharpe'] or -1e9),r['definition_id']))
    chosen=[];families=set()
    for row in ranked:
        if row['family'] in families:continue
        chosen.append(row);families.add(row['family'])
        if len(chosen)==3:break
    write_json(root/'screening.json',dict(base=bm,records=ranked,selected=chosen,boundary=contract['boundary']))
    pd.DataFrame([dict(definition_id=r['definition_id'],family=r['family'],k=r['k'],raw_annual=r['raw']['annual_return'],
        scaled_proxy_annual=r['scaled_proxy']['annual_return'],scaled_annual_gap=r['scaled_annual_gap'],scaled_proxy_sharpe=r['scaled_proxy']['sharpe'],
        selected=r in chosen) for r in ranked]).to_csv(root/'screening.csv',index=False,encoding='utf-8')
    print('SELECTED '+json.dumps([(r['definition_id'],r['k']) for r in chosen]),flush=True)
    return chosen


def describe(tables):
    curve=tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:];curve.index=pd.to_datetime(curve.index)
    attrs,pnl=attribute(tables);years=pd.to_datetime(pnl.index).year
    return dict(metrics=metrics(curve),fees_cny=float(tables['fills'].cost.sum()),turnover_cny=float(tables['fills'].fill_notional.abs().sum()),
        attribution=attrs,calendar_year_attribution={str(y):pnl[years==y].sum().to_dict() for y in sorted(set(years))}),curve


def execute(contract,contract_ref,selected,ledger,lease,root):
    runtime=read_json(verify_ref(contract['runtime_ref'],ROOT));calendar=pd.DatetimeIndex(runtime['dates'])
    records=read_json(verify_ref(contract['recent_policies_ref'],ROOT))['records']
    chosen={r['definition_id']:next(v for v in records if v['definition_id']==r['definition_id'] and v['role']=='candidate') for r in selected}
    old_records=read_json(verify_ref(contract['old_policies_ref'],ROOT))['records']
    differences=[]
    for did,record in chosen.items():
        old=next(v for v in old_records if v['definition_id']==did and v['role']=='candidate')
        a=pd.read_parquet(verify_ref(old['targets_ref'],ROOT)).set_index('formation_date');b=pd.read_parquet(verify_ref(record['targets_ref'],ROOT)).set_index('formation_date')
        aligned=b.reindex(index=a.index,columns=a.columns);require(aligned.notna().all().all(),'Selected original target cells missing')
        delta=(a-aligned).abs();differences.append(dict(definition_id=did,old_ref=old['targets_ref'],extended_ref=record['targets_ref'],
            changed_cells=int((delta>0).sum().sum()),max_abs_delta=float(delta.max().max())))
    if contract.get('repair_evidence_ref'):
        evidence=read_json(verify_ref(contract['repair_evidence_ref'],ROOT));expected=read_json(verify_ref(evidence['differences_ref'],ROOT))
        for value,prior in zip(differences,expected):
            require(all(value[k]==prior[k] for k in value),'Measured target encoding difference changed')
    else:require(all(v['changed_cells']==0 for v in differences),'Inspect target encoding differences')
    write_json(root/'selected-inputs.json',dict(records=chosen,old_prefix_differences=differences,scales={r['definition_id']:r['k'] for r in selected},
        boundary='Actual accounts use the admitted extended encoding. No byte-exact old/new prefix or zero economic effect is asserted. No target value or audit tolerance is changed.'))
    native=[];env=dict(os.environ);env['PYTHONIOENCODING']='utf-8';env['PYTHONWARNINGS']='ignore::FutureWarning'
    for c in contract['cohorts']:
        folder=root/'base'/c['window_id'];folder.mkdir(parents=True)
        scoped=dict(runtime,dates=[d for d in runtime['dates'] if c['formation_start']<=d<=c['end_date']],parent_runtime_ref=contract['runtime_ref'])
        write_json(folder/'runtime.json',scoped);log=(folder/'native.log').open('w',encoding='utf-8')
        p=subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/trend_cohort_native.py'),
            '--runtime',str(folder/'runtime.json'),'--output',str(folder/'accounts'),'--recovery',str(ROOT/'artifacts/trend-continuous-v1/base-recovery')],
            cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        native.append((p,log,c))
    while any(p.poll() is None for p,_,_ in native):
        ledger.heartbeat(lease['token'],lease_seconds=3600);time.sleep(10)
    for p,log,c in native:log.close();require(p.returncode==0,'Native Base failed',window=c['window_id'])
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT));quotes=quotes[quotes.source_admitted].copy();quotes.trade_date=pd.to_datetime(quotes.trade_date)
    events=read_json(verify_ref(runtime['sources']['events'],ROOT));available=formation_availability(quotes)
    writer=BookWriter(root/'accounts.zip',dict(contract_ref=contract_ref,selected_inputs_ref=ref(root/'selected-inputs.json')))
    details={};curves={};checks=[];symbolsets={}
    def persist(cid,role,variant,tables,symbols,account_identity,cost):
        q=quotes[quotes.ts_code.isin(symbols)];e=[v for v in events if v['symbol'] in symbols]
        checked=audit(tables,q,e,cost=cost,initial_cash=100000.)
        restored=writer.add(cid,role+'__'+variant,tables,account_identity,{'status':'passed',**checked})
        require(audit(restored,q,e,cost=cost,initial_cash=100000.)==checked,'Roundtrip source audit differs')
        description,curve=describe(restored);key=cid+'/'+role+'/'+variant
        details[key]=description;curves[key]=curve;symbolsets[cid+'/'+role+'__'+variant]=symbols
    for c in contract['cohorts']:
        cid=c['window_id']
        for v,cost,delay in VARIANTS:
            folder=root/'base'/cid/'accounts'/v;tables={p.stem:pd.read_parquet(p) for p in folder.glob('*.parquet')}
            symbols=pd.read_csv(runtime['pool']).ts_code.tolist()
            persist(cid,'base',v,tables,symbols,dict(cohort=c,role='base',cost=cost,delay=delay,initial_cash=100000.),cost)
        for selected_row in selected:
            did=selected_row['definition_id'];record=chosen[did];symbols=record['execution_policy']['symbol_order'];weights,decisions=cohort_targets(record,c,calendar,ROOT)
            q=quotes[quotes.ts_code.isin(symbols)];e=[v for v in events if v['symbol'] in symbols]
            equal=equal_gross_targets(weights,available)
            for mode,factor,targets in [('raw',1.,weights),('scaled',selected_row['k'],weights*selected_row['k']),
                ('equal_raw',1.,equal),('equal_scaled',selected_row['k'],equal*selected_row['k'])]:
                role=did+'__'+mode;adapter=HistoricalWeightAccount(q,e,weights.index,record['execution_policy'],{k:v['sha256'] for k,v in runtime['sources'].items()})
                for variant,cost,delay in VARIANTS:
                    tables,checked=adapter.replay(targets,{'decisions':decisions},cost=cost,delay=delay,withdrawal=False,account_id=role)
                    persist(cid,role,variant,tables,symbols,dict(cohort=c,role=role,scale=factor,targets_sha256=canonical_hash(targets.to_json()),
                        record_ref=ref(root/'selected-inputs.json'),cost=cost,delay=delay,initial_cash=100000.),cost)
                print(cid+' '+role+' audited',flush=True);ledger.heartbeat(lease['token'],lease_seconds=3600)
        # Explicit cash books use the same account engine and same source pool.
        zero=weights*0.;adapter=HistoricalWeightAccount(q,e,weights.index,record['execution_policy'],{k:v['sha256'] for k,v in runtime['sources'].items()})
        for v,cost,delay in VARIANTS:
            tables,_=adapter.replay(zero,{'decisions':pd.DatetimeIndex([weights.index[0]])},cost=cost,delay=delay,withdrawal=False,account_id='cash')
            persist(cid,'cash',v,tables,symbols,dict(cohort=c,role='cash',cost=cost,delay=delay,initial_cash=100000.),cost)
    package=writer.finish(dict(accounts=len(details),details=details,symbolsets=symbolsets));write_json(root/'account-results.json',details)
    for c in contract['cohorts']:
        cid=c['window_id']
        for item in selected:
            did=item['definition_id']
            for mode in ['raw','scaled']:
                role=did+'__'+mode
                for variant,_,_ in VARIANTS:
                    key=cid+'/'+role+'/'+variant;a=curves[key];b=curves[cid+'/base/'+variant];paired=paired_metrics(a,b)
                    control=curves[cid+'/'+did+'__equal_'+mode+'/'+variant];control_pair=paired_metrics(a,control)
                    es=lambda s:float(-s[s<=s.quantile(.05)].mean())
                    crit=contract['criteria'];pm=paired['candidate'];bm=paired['control']
                    gates=dict(return_gap=paired['annual_return_gap']>=crit['min_annual_return_gap' if variant=='normal' else 'min_stress_return_gap'],
                        volatility=paired['volatility_increment']<=crit['max_volatility_increment'],drawdown=paired['drawdown_increment']<=crit['max_drawdown_increment'],
                        sharpe=(pm['sharpe'] is not None and bm['sharpe'] is not None and pm['sharpe']-bm['sharpe']>=crit['min_sharpe_gap']) if variant=='normal' else True,
                        cash=pm['total_return']>0,equal_gross=control_pair['annual_return_gap']>0,es95=es(a)<=1.05*es(b))
                    checks.append(dict(definition_id=did,mode=mode,window_id=cid,variant=variant,initial_cash=100000.,scale=item['k'] if mode=='scaled' else 1.,
                        **pm,base_total_return=bm['total_return'],base_annual_return=bm['annual_return'],base_volatility=bm['annual_volatility'],base_drawdown=bm['max_drawdown'],
                        annual_return_gap=paired['annual_return_gap'],volatility_increment=paired['volatility_increment'],drawdown_increment=paired['drawdown_increment'],
                        equal_gross_annual_gap=control_pair['annual_return_gap'],candidate_es95=es(a),base_es95=es(b),fees_cny=details[key]['fees_cny'],
                        gates=gates,all_tested_gates_pass=all(gates.values()),formal_eligible=False,
                        paired_block_evidence=block_evidence(a-b,block=contract['statistics']['block_sessions'],draws=contract['statistics']['bootstrap_draws'],seed=731) if variant=='normal' else None))
    write_json(root/'comparisons.json',checks)
    pd.DataFrame([{**{k:v for k,v in r.items() if k!='gates'},'failed_gates':','.join(k for k,v in r['gates'].items() if not v)} for r in checks]).to_csv(root/'comparisons.csv',index=False,encoding='utf-8')
    # Restore all84 relatively small books from the archived package; no candidate rerun.
    obj=ledger.store.stage_object(verify_ref(package,ROOT));ledger.store.register_objects([obj]);restored=ledger.store.resolve(obj['sha256']);audits=[]
    with zipfile.ZipFile(restored) as z:
        for key,record in writer.manifest['accounts'].items():
            cid,variant=key.split('/',1);tables,entry=load_book(z,cid,variant);symbols=symbolsets[key];cost=float(tables['execution_contract'].iloc[0].cost)
            checked=audit(tables,quotes[quotes.ts_code.isin(symbols)],[e for e in events if e['symbol'] in symbols],cost=cost,initial_cash=100000.)
            require({'status':'passed',**checked}==entry['audit'],'NAS account audit differs');audits.append(dict(key=key,audit=checked))
    write_json(root/'nas-audit.json',dict(status='passed',accounts=len(audits),package_ref=package,records=audits))
    return checks,details,package


def main(repair_ref=None):
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);contract,contract_ref=freeze_plan(ledger,repair_ref)
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=3600);root=OUT/TRIAL/lease['token'];root.mkdir(parents=True);started=time.perf_counter()
    try:
        shutil.copyfile(__file__,root/Path(__file__).name);write_json(root/'contract.json',contract)
        if repair_ref:
            evidence=read_json(repair_ref);shutil.copyfile(verify_ref(evidence['screening_ref'],ROOT),root/'screening.json')
            shutil.copyfile(verify_ref(evidence['screening_csv_ref'],ROOT),root/'screening.csv');selected=read_json(root/'screening.json')['selected']
            print('REUSED FROZEN SHORTLIST '+json.dumps([(r['definition_id'],r['k']) for r in selected]),flush=True)
        else:selected=screen(contract,root)
        # Freeze selection and k before any new test-window account is run.
        ledger.store.register_objects([ledger.store.stage_object(root/'screening.json'),ledger.store.stage_object(root/'contract.json')])
        checks,details,package=execute(contract,contract_ref,selected,ledger,lease,root)
        summary=dict(status='inconclusive',screened=209,selected=[r['definition_id'] for r in selected],accounts=len(details),
            comparisons=len(checks),scaled_tested_gates_pass=sum(r['all_tested_gates_pass'] for r in checks if r['mode']=='scaled'),
            complete_scaled_representatives_pass=sum(all(r['all_tested_gates_pass'] for r in checks if r['definition_id']==s['definition_id'] and r['mode']=='scaled') for s in selected),
            formal_eligible=0,contract_ref=contract_ref,screening_ref=ref(root/'screening.json'),comparisons_ref=ref(root/'comparisons.json'),
            accounts_ref=package,nas_audit_ref=ref(root/'nas-audit.json'),boundary=contract['boundary'],
            unverified_qualification='Switching-cost hurdle, effective intervention power, prospective evidence, shadow execution and formal replacement review are not certified.')
        write_json(root/'summary.json',summary);bundle=ledger.store.freeze_tree(root)
        reflection=dict(observed=json.dumps(summary),explanation='Historical calibration selects fixed risk budgets; actual independent cash accounts determine recent performance. No tuning after observation.',
            next_action='Archive the report and pause for user instruction.',memory_application=contract['boundary'],failure_boundary=summary['unverified_qualification'],
            asset_attribution=dict(ref=ref(root/'account-results.json')),regime_attribution=dict(ref=ref(root/'account-results.json')),
            bad_windows=dict(ref=ref(root/'comparisons.json')),concentration=dict(ref=ref(root/'account-results.json')),information_clock=contract['boundary'],
            control_findings=dict(ref=ref(root/'comparisons.json')))
        ledger.finish(lease['token'],outcome=dict(finding=summary,evidence_refs=[bundle]),usage=dict(seconds=time.perf_counter()-started,data_calls=0,
            storage_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),reflection=reflection)
        ledger.converge(dict(direction_id=contract['direction_id'],verdict='inconclusive',reason='Bounded review complete; no formal replacement is certified.',
            failure_boundary=reflection['failure_boundary'],reopen_condition='Explicit user instruction after this report; preserve all old and new evidence.',next_action='Pause after report archival.'))
        write_json(OUT/'latest.json',dict(root=str(root),summary=summary,bundle=bundle))
        ledger.decide(dict(mode='paused',reason='User-authorized risk/recent review complete.',next_action='Wait for user instruction.',resume_condition='Explicit user instruction.'))
        write_json(OUT/'handoff.json',ledger.handoff(compact=True));print(json.dumps(summary),flush=True)
    except BaseException as exc:
        write_json(root/'failure.json',dict(type=type(exc).__name__,reason=str(exc)));ledger.store.freeze_tree(root)
        state=ledger.status()['state']
        if state['lease'] and state['lease']['token']==lease['token']:ledger.fail(lease['token'],kind='implementation',reason=str(exc))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--trial',default=TRIAL);parser.add_argument('--repair-ref');args=parser.parse_args()
    TRIAL=args.trial;main(args.repair_ref)
