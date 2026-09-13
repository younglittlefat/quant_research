"""Registered native funded-interface admission, before original early returns."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref,runtime_identity
from quant_research.core.experiment import canonical_hash
from trend_early_definitions import read_reference,file_ref
from trend_early_account import audit_native
from trend_funded_packages import BookWriter,load_book,aggregate_books,audit_aggregate
from trend_history_early_worker import calculate,package_identity,sleeve_identity
from trend_history_worker import central_operation

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
NATIVE='D:/miniconda3/envs/backtesting/python.exe'
WORKLOAD=OUT/'input-preparation-final/early-funded-workload-v5/preparation.json'
FLOW=OUT/'input-preparation-final/family-flow-scopes-v1/preparation.json'
NATIVE_FIXTURE=OUT/'input-preparation-final/early-native-fixtures-v4.json'
FAMILY_FIXTURE=OUT/'input-preparation-final/family-cash-fixture-v4/fixture.json'
FILES=['trend_history_early_admission.py','trend_history_early_batch.py','trend_history_early_worker.py',
    'trend_history_early_portfolios.py','trend_funded_packages.py','trend_early_account.py','trend_early_definitions.py',
    'trend_family_cash.py','trend_family_audit.py','trend_review.py','trend_account.py','trend_history_batch.py','trend_history_worker.py']


def implementations():
    from web_api.research_platform.family_mix_execution import allocation
    return [*[file_ref(ROOT/'tools'/name) for name in FILES],file_ref(allocation.__file__)]


def guarded_request(path):
    request=read_json(path);ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    state=central_operation(ledger.status)['state'];lease=state['lease'];trial=state['trials'][request['trial_id']]
    require(lease and lease['token']==request['token'] and lease['trial_id']==request['trial_id'] and
        trial['status']=='running' and trial['stage']=='base_reconciliation','No funded engineering admission lease')
    require(request['contract_ref'] in trial['data_refs'],'Admission request not registered')
    contract=read_reference(request['contract_ref'])
    for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
    require(canonical_hash(runtime_identity())==request['core_runtime_hash'],'Admission core changed')
    workload=read_reference(contract['workload_ref'])
    return request,contract,workload


def probe(path):
    request,contract,workload=guarded_request(path)
    source=next(s for s in workload['sources'] if s['symbol']==request['source']['symbol'])
    require(source==request['source'],'Source transport declaration changed')
    require(request['cohorts']==contract['transport_cohorts'] and request['specification']['initial_cash']==37113.,'Probe capital/calendar differs')
    require(request['kind']=='hold' and request['specification']['symbol']==source['symbol'],'Probe policy changed')
    value=calculate(request,source,request['cohorts'],package_path=request['package_path'])
    require(all(v['filled_orders']>0 for r in value['summary']['cohorts'] for v in r['variants'].values()),'Full-source transport has no fill')
    write_json(Path(request['result_path']),value)
    print(json.dumps(dict(symbol=source['symbol'],accounts=value['summary']['accounts'],seconds=value['seconds'])),flush=True)


def independent(root):
    request,contract,workload=guarded_request(Path(root)/'request.json')
    index=read_json(Path(root)/'transport-package-index.json');source_map={s['symbol']:s for s in workload['sources']}
    event_list=read_reference(workload['events_ref']);records=[];books=[]
    for symbol,result in index.items():
        path=verify_ref(result['archived_package_ref'],ROOT);source=source_map[symbol]
        q=pd.read_parquet(verify_ref(source['quotes_ref'],ROOT));signal=pd.read_parquet(verify_ref(source['signal_ref'],ROOT))
        events=[e for e in event_list if e['symbol']==symbol]
        with zipfile.ZipFile(path) as archive:
            manifest=json.loads(archive.read('manifest.json'))
            assert manifest['identity']['specification']['initial_cash']==37113.
            for cohort in contract['transport_cohorts']:
                for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                    row_request=dict(request,kind='hold',specification=manifest['identity']['specification'])
                    identity=sleeve_identity(row_request,source,cohort,variant,cost,delay)
                    tables,entry=load_book(archive,cohort['window_id'],variant,expected_identity=identity)
                    checked=audit_native(tables,q,events,signal);assert checked==entry['audit']
                    fills=tables['fills'][tables['fills'].fill_quantity.ne(0)]
                    flags=q.set_index(q.trade_date.dt.strftime('%Y-%m-%d')).loc[fills.trade_date]
                    assert not flags.opening_halt.fillna(False).any() and not flags.full_session_halt.fillna(False).any()
                    records.append(dict(symbol=symbol,variant=variant,audit=checked,tables=len(tables),package_ref=result['archived_package_ref'],known_forbidden_opening_fills=0))
                    if variant=='normal' and symbol in sorted(index)[:2]:books.append((symbol,tables))
    require(len(records)==58*3 and len(books)==2,'Native NAS transport coverage changed')
    tables,checked=aggregate_books(books,initial_cash=74226.)
    writer=BookWriter(Path(root)/'nas-derived-aggregate.zip',dict(purpose='engineering_transport',children=[r['package_ref'] for r in records[:6]]))
    restored=writer.add('engineering_full','normal',tables,dict(initial_cash=74226.),checked)
    require(audit_aggregate(restored,books,initial_cash=74226.)==checked,'NAS currency aggregation failed')
    reference=writer.finish(dict(status='passed',accounts=1,initial_cash=74226.))
    write_json(Path(root)/'independent-nas-audit.json',dict(status='passed',native_accounts=len(records),native_tables=sum(r['tables'] for r in records),
        aggregate_accounts=1,aggregate_audit=checked,aggregate_ref=reference,records=records,candidate_returns_computed=0))
    print('All174 native source-transport accounts restored from NAS and independently audited; CNY aggregation passed.',flush=True)


def main(trial,repair_ref=None):
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state']
    require(state['lease'] is None and trial not in state['trials'],'Inspect active or prior admission before dispatch')
    mandate=deepcopy(ledger.mandate(state));workload=read_reference(file_ref(WORKLOAD));flow=read_reference(file_ref(FLOW))
    require(workload['counts']['definitions']==130 and workload['counts']['symbols']==58,'Early workload changed')
    require(workload['source_admission_ref']==mandate['data_admission_ref'],'Early workload uses a different parent source')
    native_fixture=read_reference(file_ref(NATIVE_FIXTURE));family_fixture=read_reference(file_ref(FAMILY_FIXTURE))
    require(native_fixture['status']=='passed' and native_fixture['unique_parameter_sets']==63,'Native parameter/prefix fixture missing')
    require(native_fixture['account_code_ref']==file_ref(ROOT/'tools/trend_early_account.py'),'Native fixture code changed')
    require(family_fixture['passed']==38,'Dynamic funded fixture coverage changed')
    for reference in family_fixture['code_refs']:verify_ref(reference,ROOT)
    for reference in workload['code_refs']:verify_ref(reference,ROOT)
    repair=read_reference(file_ref(repair_ref)) if repair_ref else None
    if repair:
        prior=state['trials'][repair['failed_trial']]
        require(prior['status']=='blocked' and not prior['reflection'].get('pending'),'Failed admission must be reflected first')
        require(repair['status']=='passed' and repair['candidate_returns_computed']==0,'Repair evidence is not engineering only')
        verify_ref(repair['repaired_code_ref'],ROOT)
    runtime=read_reference(workload['runtime_ref']);dates=runtime['dates']
    cohort=dict(window_id='engineering_full',cohort='source_transport',formation_start=dates[0],start_date=dates[1],end_date=dates[-1],expected_return_sessions=len(dates)-1)
    code=implementations();contract=dict(schema='early_native_admission_contract.v1',workload_ref=file_ref(WORKLOAD),
        flow_scopes_ref=file_ref(FLOW),native_fixture_ref=file_ref(NATIVE_FIXTURE),family_fixture_ref=file_ref(FAMILY_FIXTURE),
        implementation_refs=code,parent_execution_admission_ref=mandate['data_admission_ref'],transport_cohorts=[cohort],
        source_transport_policy='174 hold transports,58 admitted ETF/LOF symbols,37113CNY per independent probe,three fixed paths. Not an original selected candidate definition.',
        validation='Every probe package is read from NAS and independently reaudited in a new process. Sum two persisted CNY child accounts and re-audit its serialization.',
        candidate_returns_computed=0,initial_cash_for_later_research=100000.,
        prior_failed_admission_repair_ref=file_ref(repair_ref) if repair_ref else None)
    path=OUT/(trial+'-contract.json');require(not path.exists(),'Admission contract already exists');write_json(path,contract)
    response=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','native funded interface','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    search=OUT/(trial+'-history.json');write_json(search,json.loads(response.stdout));direction='trend-original-early-native-interface-'+trial.lower()
    ledger.direction(dict(direction_id=direction,mechanism='Native funded early strategy interface',
        difference='Engineering admission of original CLI effective parameters, native trade lifecycle, separately funded sleeves, actual family transfers and immutable CNY books.',
        scope=dict(assets=mandate['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),
        data_status='available',first_falsifier='A source gap, prohibited opening fill, cash/share mismatch, changed native parameter code or failed NAS restoration blocks admission.',
        priority_reason='Necessary execution boundary for130 already-selected early definitions.',memory_query='native funded interface',
        memory_application='Preserve old pooled averages, incorrect requested-versus-effective CLI flags, missing historical native hashes and flow-disclosure source blocks.',
        history_refs=[file_ref(search),file_ref(path),workload['selection_ref'],mandate['data_admission_ref']],
        reopening=dict(reason='Complete the original early native execution interface before funded candidates; any prior failed admission and its consumption remain unchanged.',
            evidence_refs=[file_ref(path),file_ref(WORKLOAD),*([file_ref(repair_ref)] if repair_ref else [])])))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Admit the source/native accounting interface before early candidate execution.',
        next_action='Verify58 real source transports,63 native parameter sets,38 family checks and NAS reconstruction; preserve cohort-specific flow blocks.'))
    ledger.plan(dict(trial_id=trial,direction_id=direction,kind='diagnostic',stage='base_reconciliation',diagnostic_code_ref=file_ref(__file__),
        window=dict(start=dates[0],end=dates[-1]),data_refs=[file_ref(path),file_ref(WORKLOAD),file_ref(FLOW),file_ref(NATIVE_FIXTURE),file_ref(FAMILY_FIXTURE),*code,*([file_ref(repair_ref)] if repair_ref else [])],
        diagnostic_question='Does the fixed native interface execute and independently reconstruct admitted ETF/LOF sources and funded CNY portfolio books before original early candidates?',
        resources=dict(seconds=5400.,data_calls=0,storage_bytes=2147483648),
        expected='Native fixtures and174 source transports restore from NAS without a prohibited buy/sell or cash/share mismatch; flow scopes remain10 ready and7 blocked.',
        falsifier='A formula/prefix, source, native order, aggregate accounting or restored evidence mismatch blocks admission.',
        memory_application='Engineering only. No original selected candidate return, new economic mechanism, sample or threshold. Preserve all previously consumed budget and failures.'))
    lease=ledger.claim(trial,owner='trend-continuous',lease_seconds=3600);token=lease['token'];root=OUT/trial/token;root.mkdir(parents=True)
    started=time.perf_counter();active=[];last_beat=started;written=0
    request=dict(trial_id=trial,token=token,contract_ref=file_ref(path),core_runtime_hash=canonical_hash(runtime_identity()),
        native_code_identity=canonical_hash(workload['code_refs']),computation_identity=canonical_hash(code),dates=dates,events_ref=workload['events_ref'])
    write_json(root/'request.json',request)
    try:
        preparation_bundles=[ledger.store.freeze_tree(WORKLOAD.parent),ledger.store.freeze_tree(FLOW.parent),ledger.store.freeze_tree(FAMILY_FIXTURE.parent)]
        preparation_bytes=sum(p.stat().st_size for folder in [WORKLOAD.parent,FLOW.parent,FAMILY_FIXTURE.parent] for p in folder.rglob('*') if p.is_file())+NATIVE_FIXTURE.stat().st_size
        pending=list(workload['sources']);results={}
        while pending or active:
            require(time.perf_counter()-started<5100,'Native admission exceeded declared runtime')
            while pending and len(active)<4:
                source=pending.pop(0);symbol=source['symbol'];spec=dict(sleeve_key='engineering-'+symbol,symbol=symbol,initial_cash=37113.,policy='Engineering full-source buy hold transport')
                child=dict(request,source=source,kind='hold',specification=spec,cohorts=[cohort],
                    package_path=str(root/'transports'/(symbol+'.zip')),result_path=str(root/'transports'/(symbol+'.result.json')))
                child_path=root/'requests'/(symbol+'.json');write_json(child_path,child)
                log_path=root/'logs'/(symbol+'.log');log_path.parent.mkdir(parents=True,exist_ok=True);log=log_path.open('w',encoding='utf-8')
                process=subprocess.Popen([NATIVE,'-B',str(Path(__file__)),'--probe',str(child_path)],cwd=ROOT,
                    stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                active.append((symbol,process,log,Path(child['result_path']),log_path))
            finished=[a for a in active if a[1].poll() is not None]
            for job in finished:
                active.remove(job);symbol,process,log,result_path,log_path=job;log.close()
                require(process.returncode==0,'Native source transport failed',symbol=symbol,log=str(log_path))
                value=read_json(result_path);obj=ledger.store.stage_object(verify_ref(value['package_ref'],ROOT))
                obj['sources']=['quant-research:trend-history-capital-v1/native-admission/'+trial+'/'+symbol+'.zip']
                central_operation(lambda:ledger.store.register_objects([obj]))
                value['archived_package_ref']=dict(path=str(ledger.store.resolve(obj['sha256'])),sha256=obj['sha256'],uri=obj['uri'])
                results[symbol]=value;write_json(result_path,value);written+=Path(value['package_ref']['path']).stat().st_size
                write_json(root/'progress.json',dict(completed_sources=len(results),total_sources=58,accounts=len(results)*3,seconds=time.perf_counter()-started))
                print(f'Native source transport {symbol}: {len(results)}/58',flush=True)
            if time.perf_counter()-last_beat>30:
                central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600));last_beat=time.perf_counter()
            if not finished:time.sleep(2)
        write_json(root/'transport-package-index.json',results)
        log=(root/'independent-nas-audit.log').open('w',encoding='utf-8')
        process=subprocess.Popen([NATIVE,'-B',str(Path(__file__)),'--verify',str(root)],cwd=ROOT,
            stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        active.append(('verify',process,log,None,root/'independent-nas-audit.log'))
        while process.poll() is None:
            central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600));require(time.perf_counter()-started<5250,'NAS audit time limit');time.sleep(15)
        active.clear();log.close();require(process.returncode==0,'Independent NAS funded audit failed')
        audit=read_json(root/'independent-nas-audit.json');require(audit['status']=='passed','NAS reconstruction not passed')
        ready={};blocked={};flow_map={r['cohort']['window_id']:r for r in flow['records']}
        for record in workload['records']:
            did=record['definition_id'];flow_policy=record['allocation_policy'] and record['allocation_policy']['policy_type']=='northbound_flow_regime_switch'
            ready[did]=[c['window_id'] for c in workload['cohorts'] if not flow_policy or flow_map[c['window_id']]['status']=='prepared_for_scoped_admission']
            blocked[did]=[dict(cohort=c,reasons=flow_map[c['window_id']]['reasons']) for c in workload['cohorts'] if c['window_id'] not in ready[did]]
        require(sum(len(v) for v in blocked.values())==28,'Expected four flow definitions with seven source-blocked cohorts')
        for reference in [*code,*workload['code_refs']]:verify_ref(reference,ROOT)
        require(request['core_runtime_hash']==canonical_hash(runtime_identity()),'Core changed during native admission')
        gate=dict(schema='early_native_funded_admission.v1',status='passed',native_funded_interface_status='passed',initial_cash=100000.,
            parent_execution_admission_ref=contract['parent_execution_admission_ref'],selection_ref=workload['selection_ref'],workload_ref=file_ref(WORKLOAD),
            family_flow_scopes_ref=file_ref(FLOW),ready_definition_ids=sorted(ready),ready_definition_cohorts=ready,blocked_definition_cohorts=blocked,
            execution_implementation_refs=code,native_code_refs=workload['code_refs'],preparation_bundles=preparation_bundles,
            native_fixture_ref=file_ref(NATIVE_FIXTURE),family_fixture_ref=file_ref(FAMILY_FIXTURE),
            independent_nas_audit_ref=file_ref(root/'independent-nas-audit.json'),candidate_returns_computed=0,
            source_boundary='Admitted source/accounting interface with original CLI definitions. Historical per-strategy code hashes, first-release vintage and blocked net-flow semantics remain unqualified.')
        gate_path=root/'admission.json';write_json(gate_path,gate)
        finding=dict(status='passed',admission_ref=file_ref(gate_path),native_source_accounts=174,native_source_tables=audit['native_tables'],
            ready_definitions=130,source_blocked_definition_cohorts=28,native_parameter_sets=63,family_fixture_checks=38,candidate_returns_computed=0)
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(token,outcome=dict(finding=finding,evidence_refs=[bundle,*preparation_bundles]),
            usage=dict(seconds=time.perf_counter()-started,data_calls=0,storage_bytes=preparation_bytes+written+sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(observed='174 admitted ETF/LOF native funded source transports restored from NAS and independently audited;63 parameter/prefix sets and38 family fixtures passed.',
                explanation='Actual CNY broker and aggregated books retain lot/fee, native lifecycle, entitlements, listing and known-halt restrictions. Four flow definitions remain blocked in seven cohorts.',
                next_action='Execute the original130 early funded definitions and matched controls within these admitted source scopes.',
                memory_application='No selected candidate return or strategy promotion; preserve old pooled metrics, current-only native code identity and all source-semantic blocks.'))
        current=deepcopy(ledger.mandate(ledger.status()['state']));current['historical_early_admission_ref']=file_ref(gate_path)
        ledger.revise(dict(mandate=current,authorization_ref=current['requirements_ref'],
            reason='Record the separately admitted original early native funded interface after source transports, fixtures and independent NAS audits. The shared correctedBase/source identity,130 definitions,17 cohorts,thresholds and all resource usage remain unchanged;28 source-blocked definition/cohorts stay N/A.'))
        write_json(OUT/'early-admission-latest.json',dict(root=str(root),bundle=bundle,finding=finding,admission_ref=file_ref(gate_path)))
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        for _,process,log,_,_ in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',dict(type=type(exc).__name__,reason=str(exc),candidate_returns_computed=0));ledger.store.freeze_tree(root)
        state=ledger.status()['state']
        if state['lease'] and state['lease']['token']==token:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--trial');group.add_argument('--probe');group.add_argument('--verify')
    parser.add_argument('--repair-ref');args=parser.parse_args()
    if args.probe:probe(args.probe)
    elif args.verify:independent(args.verify)
    else:main(args.trial,args.repair_ref)
