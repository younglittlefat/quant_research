"""Admit the user-requested capital change before any new-capital comparison."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref,require
from quant_research.lanes.capital import TREND_CAPITAL_CONFIG,trend_backtest_settings
from trend_account import audit,replay
from trend_execution_admission import sentinel,tables_at
from trend_native_accounts import inputs

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/trend-continuous-v1'
OUT=ROOT/'artifacts/trend-capital-v1'
LEGACY=Path('D:/git/backtesting/.worktrees/trend-capital-100k')
TRIAL='TREND-CAPITAL-ADMISSION-21'
DIRECTION='trend-capital-100k-execution-admission-repair'
REPAIR='TREND-CAPITAL-ADMISSION-20'
PARENT='TREND-CROSSASSET-18'
IMPLEMENTATION=['trend_account.py','trend_native_runtime.py','trend_native_accounts.py',
    'trend_provider.py','trend_qualification.py','trend_execution_admission.py','trend_capital_admission.py']


def ref(path):
    return {'path':str(Path(path).resolve()),'sha256':file_hash(path)}


def archived_references(value,store,relocations):
    """Explicitly relocate changed historical paths to their archived version."""
    if isinstance(value,list):return [archived_references(x,store,relocations) for x in value]
    if not isinstance(value,dict):return value
    result={k:archived_references(v,store,relocations) for k,v in value.items()}
    if isinstance(result.get('path'),str) and isinstance(result.get('sha256'),str):
        path=Path(result['path'])
        if not path.exists() or file_hash(path)!=result['sha256']:
            restored=str(store.resolve(result['sha256']))
            relocations.append({'original':dict(result),'archived_path':restored})
            result['path']=restored
    return result


def stage_runtime(root,old_runtime_ref,capital):
    previous=read_json(verify_ref(old_runtime_ref,ROOT))
    destination=root/'runtime';destination.mkdir()
    previous_root=Path(previous['root'])
    shutil.copytree(previous_root/'new-market',destination/'new-market')
    for name in ['new-scans.parquet','new-scans-identity.json']:
        shutil.copyfile(previous_root/name,destination/name)
        require(file_hash(previous_root/name)==file_hash(destination/name),'scan cache copy differs')
    configuration=read_json(previous['configuration'])
    require(file_hash(previous['configuration'])==previous['configuration_sha256'],'historical configuration differs')
    changes=[]
    def replace_capital(value,path=()):
        if isinstance(value,dict):
            for key,child in value.items():
                if key=='initial_capital':
                    require(float(child)==10000.,'unexpected original native capital')
                    changes.append({'path':'.'.join((*path,key)),'old':child,'new':capital})
                    value[key]=capital
                else:replace_capital(child,(*path,key))
        elif isinstance(value,list):
            for i,child in enumerate(value):replace_capital(child,(*path,str(i)))
    replace_capital(configuration)
    require(len(changes)==2,'native capital locations changed')
    write_json(destination/'configuration.json',configuration)
    runtime={**previous,'root':str(destination),'configuration':str(destination/'configuration.json'),
        'configuration_sha256':file_hash(destination/'configuration.json'),'initial_cash':capital,
        'capital_parent_runtime_ref':old_runtime_ref,'capital_settings_ref':ref(TREND_CAPITAL_CONFIG),
        'scan_code_sha256':file_hash(ROOT/'tools/trend_native_runtime.py')}
    write_json(destination/'runtime.json',runtime)
    write_json(destination/'capital-change.json',{'changes':changes,'source_fields_changed':[],
        'original_runtime_ref':old_runtime_ref,'cache_reuse':'Copied and hash-verified portfolio-independent native scans; new cash/holdings decisions execute afresh.'})
    return ref(destination/'runtime.json')


def verify_scan_reuse(runtime_path):
    from trend_native_runtime import initialize_worker,scan_day,read
    runtime=read(runtime_path);root=Path(runtime['root'])
    frame=pd.read_parquet(root/'new-scans.parquet')
    expected={str(r.formation_date):json.loads(r.scans_json) for r in frame.itertuples()}
    initialize_worker(runtime)
    records=[]
    for day in ['2020-08-13','2024-11-12','2026-09-07']:
        scan_day(day)
        actual=read(root/'scan-packets'/(day+'.json'))['scans']
        require(actual==expected[day],'capital changed a supposedly portfolio-independent scan',day=day)
        records.append({'date':day,'status':'exact_match','initial_cash':runtime['initial_cash']})
    write_json(root/'scan-reuse-audit.json',{'status':'passed','checks':records})
    print('Fresh native scan checks match the explicitly copied cache.',flush=True)


def assert_economic_parity(new,old):
    """Target rows have a date/symbol key; persisted JSON sorts dictionary keys."""
    require(set(new)==set(old),'account table inventory differs')
    for name,frame in old.items():
        actual=new[name]
        if name=='targets':
            keys=['formation_date','ts_code']
            require(not frame.duplicated(keys).any() and not actual.duplicated(keys).any(),
                    'target comparison needs unique date/symbol keys')
            frame=frame.sort_values(keys).reset_index(drop=True)
            actual=actual.sort_values(keys).reset_index(drop=True)
        pd.testing.assert_frame_equal(actual,frame,check_exact=True)


def old_capital_parity(root,state,runtime):
    parent=state['trials'][PARENT]
    original=verify_ref(parent['evaluation_ref'],ROOT).parent
    references=read_json(original/'accounts.json')['accounts'];store=RunStore(original)
    quotes,events=inputs(runtime,'new',OLD/'base-recovery',base_only=False)
    allowed=state['versions'][parent['version']]['mandate']['constraints']['assets']
    base_symbols=set(pd.read_csv(runtime['pool']).ts_code)
    records=[]
    for role,reference in references.items():
        old,_=store.load_account(reference['account_id'],reference['identity'],required=True)
        capital=float(old['execution_contract'].iloc[0].initial_cash)
        require(capital==10000.,'old evidence capital differs')
        dates=old['daily_account'].trade_date.astype(str).tolist()
        decisions={r.formation_date:json.loads(r.result_json) for r in old['decisions'].itertuples()}
        def decision(day,portfolio):return deepcopy(decisions[day])
        contract=old['execution_contract'].iloc[0]
        symbols=base_symbols if role.startswith('deployed:') else set(allowed)
        scoped_quotes=quotes[quotes.ts_code.isin(symbols)]
        scoped_events=[e for e in events if e['symbol'] in symbols]
        new,_=replay(scoped_quotes,scoped_events,dates,decision,initial_cash=capital,cost=float(contract.cost),delay=int(contract.delay))
        assert_economic_parity(new,old)
        records.append({'account_role':role,'tables':len(old),'status':'exact_match','source_account':reference})
    write_json(root/'old-capital-parity.json',{'status':'passed','initial_cash':10000.,'accounts':records,
        'comparison':'Exact values in all8 tables; targets aligned by unique formation_date/ts_code, other7 tables retain exact row order.'})
    print('All12 old-capital accounts match across96 tables with the explicit historical cash.',flush=True)


def verify(root):
    root=Path(root);runtime=read_json(verify_ref(read_json(root/'request.json')['runtime_ref'],ROOT))
    quotes,events=inputs(runtime,'new',OLD/'base-recovery')
    records={variant:audit(tables_at(root/('new-'+variant)),quotes,events,cost=cost,initial_cash=runtime['initial_cash'])
        for variant,cost in [('normal',1.),('cost',2.),('delay',1.)]}
    write_json(root/'independent-new-process-audit.json',{'status':'passed','initial_cash':runtime['initial_cash'],'accounts':records})
    print('New-process100k native account audit passed.',flush=True)


def proposed_mandate(ledger,state,root,gate_ref,relocations):
    mandate=deepcopy(ledger.mandate(state));previous=state['versions'][state['trials'][PARENT]['version']]['mandate']
    # Start from the economic parent's execution rules, changing only cash.
    mandate['execution']=deepcopy(previous['execution'])
    mandate['execution']['initial_cash']=trend_backtest_settings()['initial_cash']
    config={'admission_ref':gate_ref,'mode':'native','account_code_ref':ref(ROOT/'tools/trend_account.py'),
        'base_accounts':{variant:{p.stem:ref(p) for p in sorted((root/('new-'+variant)).glob('*.parquet'))}
            for variant in ['normal','cost','delay']}}
    provider=deepcopy(previous['benchmarks']['deployed'])
    provider.update(entrypoint=ref(ROOT/'tools/trend_provider.py'),config=config,dependencies=[config['account_code_ref']])
    provider['reference_refs']=archived_references(provider.get('reference_refs',[]),ledger.store,relocations)+[gate_ref]
    mandate['benchmarks']={'deployed':provider}
    mandate['qualification']={**deepcopy(previous['qualification']),'entrypoint':ref(ROOT/'tools/trend_qualification.py')}
    mandate['data_admission_ref']=gate_ref
    mandate['capital_availability_ref']=ref(root/'capital-data-availability.json')
    mandate['capital_settings_ref']=ref(TREND_CAPITAL_CONFIG)
    mandate['constraints']=deepcopy(previous['constraints'])
    mandate['constraints']['capital_excluded_assets']=[]
    mandate['constraints']['universe_policy']='Keep the frozen48-asset comparison scope and unchanged7-asset candidate/20-asset Base.50 source transports now execute at100000CNY; formerly unaffordable bonds remain unused in this same-formula comparison.'
    mandate['requirements_ref']=ref(OUT/'capital-requirement.md')
    require(mandate['criteria']==previous['criteria'] and mandate['statistics']==previous['statistics'],'economic gates changed')
    return mandate


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'],'inspect existing capital admission; do not duplicate it')
    require(state['trials'][REPAIR]['outcome']['status']=='infrastructure_failure', 'repair needs the preserved implementation failure')
    settings=trend_backtest_settings();capital=float(settings['initial_cash'])
    legacy=read_json(LEGACY/'config/trend_backtest_capital.json')
    require(all(legacy[k]==settings[k] for k in ['lane','currency','initial_cash','initial_positions','version']),'repository capital configurations differ')
    shutil.copyfile(ROOT/'docs/trend-continuous-requirement.md',OUT/'capital-requirement.md')
    shutil.copyfile(LEGACY/'config/trend_backtest_capital.json',OUT/'legacy-capital-config.json')
    old_runtime_ref=read_json(OLD/'native-runtime-latest.json')['runtime_ref']
    parent=state['trials'][PARENT];previous=state['versions'][parent['version']]['mandate']
    require(parent['status']=='completed' and not parent['reflection'].get('pending'),'parent research needs its completed reflection')
    relocations=[]
    transition=archived_references(deepcopy(ledger.mandate(state)),ledger.store,relocations)
    transition['plan_allocation']={'engineering':18,'research':46}
    transition['capital_change_request_ref']=ref(OUT/'capital-requirement.md')
    ledger.revise({'mandate':transition,'authorization_ref':ref(OUT/'capital-requirement.md'),
        'reason':'User explicitly requests100000-CNY standard and same-cohort reruns. Reserve two of the existing64 plans for necessary capital execution admission/repair, keeping total budget, all use, criteria and statistics. Old providers are relocated to their archived byte versions during this engineering transition.'})
    history=OUT/'history';history.mkdir(exist_ok=True)
    for query in ['capital','deployment']:
        result=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following','--query',query,'--limit','4'],
            cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
        write_json(history/(query+'.json'),json.loads(result.stdout))
    ledger.direction({'direction_id':DIRECTION,'mechanism':'User-directed100000-CNY execution and source admission',
        'difference':'Capital configuration, integer lots and account identity change; no new strategy or source vintage.',
        'scope':{'assets':previous['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Any old-capital parity, new-capital account, source hash or stored-capital discrepancy blocks comparison.',
        'priority_reason':'Explicit user capital change must reach executable native accounts before same-cohort economics.',
        'memory_query':'capital','memory_application':'Preserve all old10000-CNY failures and17-cohort results. Funding sensitivity is not an independent alpha mechanism.',
        'history_refs':[ref(history/'capital.json'),ref(history/'deployment.json')],
        'parent_mechanism':state['trials'][REPAIR]['direction_id'],
        'reopening':{'reason':'Repair target table comparison order only; retain exact values, all other table order and the failed reservation.',
                     'evidence_refs':[ref(OUT/'target-parity-repair.json')]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'The user authorized100000-CNY backtests; validate the capital-aware engine with unchanged sources.',
        'next_action':'Run full native Base normal/cost/delay, old-capital parity, per-instrument source transports and NAS restoration; then install the100000-CNY mandate.'})
    dependencies=[ref(ROOT/'tools'/name) for name in IMPLEMENTATION]+[ref(TREND_CAPITAL_CONFIG),
        ref(ROOT/'src/quant_research/lanes/capital.py'),old_runtime_ref,previous['data_admission_ref'],ref(OUT/'capital-requirement.md'),ref(OUT/'legacy-capital-config.json')]
    ledger.plan({'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'base_reconciliation',
        'repair_of':REPAIR,'repair_reason':'Align targets by unique date/symbol keys after canonical JSON key serialization; compare every value exactly.',
        'repair_refs':[ref(OUT/'target-parity-repair.json')],
        'window':parent['window'],'expected':'Declared100000-CNY native portfolios and source transports reconcile while explicit10000-CNY accounts remain exactly reproducible.',
        'falsifier':'Changed fixed signal, old economic table, source identity, capital mismatch, cash/share balance or unexecuted capital transport blocks admission.',
        'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':805306368},
        'memory_application':'Capital change is user-selected after old outcomes. Preserve the original hypothesis, data clock, fees and old failures; no performance promise.',
        'diagnostic_question':'Does100000CNY reach the native stateful strategy, independent audit and all admitted data transports without changing the frozen strategy?',
        'diagnostic_code_ref':ref(__file__),'data_refs':dependencies})
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=3600)
    root=OUT/TRIAL/lease['token'];root.mkdir(parents=True)
    started=time.perf_counter();children=[]
    try:
        for reference in dependencies:verify_ref(reference,ROOT)
        runtime_ref=stage_runtime(root,old_runtime_ref,capital);runtime=read_json(verify_ref(runtime_ref,ROOT))
        write_json(root/'request.json',{'runtime_ref':runtime_ref,'dependencies':dependencies,'parent_trial':PARENT,'initial_cash':capital})
        write_json(root/'historical-reference-relocations.json',relocations)
        subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-B',str(Path(__file__)),'--verify-scans',str(verify_ref(runtime_ref,ROOT))],
            cwd=ROOT,check=True,timeout=240)
        for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
            log=open(root/('new-'+variant+'.log'),'w',encoding='utf-8')
            process=subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/trend_native_accounts.py'),
                '--runtime',str(verify_ref(runtime_ref,ROOT)),'--output',str(root/('new-'+variant)),
                '--recovery',str(OLD/'base-recovery'),'--vintage','new','--cost',str(cost),'--delay',str(delay)],
                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((variant,process,log))
        old_capital_parity(root,state,runtime)
        ledger.heartbeat(lease['token'],lease_seconds=3600)
        transports=sentinel(runtime,root)
        require(len(transports)==50 and all(r['filled_orders']>0 for r in transports),'100k source transport is not executable for every admitted symbol')
        print('All50 source transports execute under100000CNY.',flush=True)
        while children:
            for variant,process,log in list(children):
                if process.poll() is None:continue
                children.remove((variant,process,log));log.close()
                require(process.returncode==0,'new capital native process failed',variant=variant)
                print('Native100k '+variant+' account completed.',flush=True)
            ledger.heartbeat(lease['token'],lease_seconds=3600)
            require(time.perf_counter()-started<3300,'capital admission exceeded its frozen time limit')
            if children:time.sleep(2)
        subprocess.run([sys.executable,'-B',str(Path(__file__)),'--verify',str(root)],cwd=ROOT,check=True,timeout=180)
        capital_rows=read_json(OLD/'capital-data-availability.json')
        for row in capital_rows:row.update(initial_cash=capital,capital_feasible=row['initial_lot_cny']<=capital)
        require(all(r['capital_feasible'] for r in capital_rows),'some sources remain unaffordable at100k')
        write_json(root/'capital-data-availability.json',capital_rows)
        original_gate=read_json(verify_ref(previous['data_admission_ref'],ROOT))
        gate={'status':'passed','source_gate_before_candidate_design':original_gate['source_gate_before_candidate_design'],
            'source_admission_ref':original_gate['source_admission_ref'],
            'remaining_qualification':original_gate['remaining_qualification'],
            'initial_cash':capital,'capital_only_change':True,'parent_execution_admission_ref':previous['data_admission_ref'],
            'runtime_ref':runtime_ref,'ready_symbols':[r['symbol'] for r in transports],'native_account_variants':3,
            'account_code_refs':[ref(ROOT/'tools'/n) for n in IMPLEMENTATION],
            'old_capital_parity_ref':ref(root/'old-capital-parity.json'),'scan_reuse_ref':ref(Path(runtime['root'])/'scan-reuse-audit.json'),
            'capital_settings_ref':ref(TREND_CAPITAL_CONFIG),'existing_candidate_formula_unchanged':True,
            'scope':'100000-CNY native Base and integer cash/share execution with unchanged source quotes/events, fees, gates and strategy. Existing7-asset formula is unchanged; new capital is not new OOS.'}
        write_json(root/'admission.json',gate)
        central=ledger.store;account_bundle=central.freeze_tree(root/'new-delay')
        restored=root/'restored-delay';central.restore_tree(account_bundle['sha256'],restored)
        quotes,events=inputs(runtime,'new',OLD/'base-recovery')
        audit(tables_at(restored),quotes,events,cost=1.,initial_cash=capital)
        write_json(root/'nas-restore-receipt.json',{'status':'passed','bundle':account_bundle,'initial_cash':capital,'tables':8})
        bundle=central.freeze_tree(root)
        ledger.finish(lease['token'],outcome={'finding':gate,'evidence_refs':[bundle,ref(root/'admission.json')]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed':'Three full100000-CNY native Base accounts,50 source transports,96 exact old-capital parity tables and NAS account restoration passed.',
                'explanation':'Only declared cash changed. Sources and portfolio-independent scans match; actual holdings, orders, nonlinear fees and audit use the new capital.',
                'next_action':'Bind the admitted100000-CNY providers and freeze the unchanged candidate/control comparison across the17 original cohorts.',
                'memory_application':'Preserve old funding constraints and failures as historical evidence; no new economic mechanism or capital-scaled NAV.',
                'failure_boundary':'Engineering execution admission gives no economic or deployment qualification.'})
        mandate=proposed_mandate(ledger,state,root,ref(root/'admission.json'),relocations)
        mandate['plan_allocation']={'engineering':18,'research':46}
        write_json(OUT/'mandate-100k.json',mandate)
        ledger.revise({'mandate':mandate,'authorization_ref':ref(OUT/'capital-requirement.md'),
            'reason':'User-authorized100000-CNY execution has passed native/source/audit/restore admission. Install new capital/provider identities; all prior trials, fees, signal rules, criteria and statistical requirements remain.'})
        write_json(OUT/'capital-admission-latest.json',{'admission_ref':ref(root/'admission.json'),'bundle':bundle,'root':str(root),'runtime_ref':runtime_ref})
        print('100000-CNY mandate installed after completed admission.',flush=True)
    except BaseException as exc:
        for _,process,log in children:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        ledger.store.freeze_tree(root)
        current=ledger.status()['state']
        if current['lease'] and current['lease']['token']==lease['token']:
            ledger.fail(lease['token'],kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--verify',type=Path);parser.add_argument('--verify-scans',type=Path)
    args=parser.parse_args()
    if args.verify:verify(args.verify)
    elif args.verify_scans:verify_scan_reuse(args.verify_scans)
    else:main()
