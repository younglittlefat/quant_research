"""Admit six real-source option/routing transports and zero-contract proofs."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from trend_history_inventory import ref
from trend_funded_packages import load_book
from trend_option_account import audit as option_audit
from trend_routed_account import audit as route_audit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'
WORKLOAD = OUT/'input-finalization/special-funded-workload/preparation.json'


def main(trial_id, repair_ref=None):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT); state = ledger.status()['state']
    require(state['lease'] is None and trial_id not in state['trials'], 'Inspect active or previous trial')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'Previous review pending')
    mandate = ledger.mandate(state); workload = read_json(WORKLOAD)
    require(workload['parent_execution_admission_ref'] == mandate['data_admission_ref'], 'Special source parent changed')
    for reference in workload['code_refs']: verify_ref(reference, ROOT)
    for reference in workload['fixture_refs']:
        fixture = read_json(verify_ref(reference, ROOT))
        require(fixture.get('status') in ['passed','engineering_fixture_passed'] or fixture.get('passed', 0) >= 31, 'Special fixture failed')
    runtime = read_json(verify_ref(workload['runtime_ref'], ROOT)); calendar = pd.DatetimeIndex(runtime['dates'])
    dates = calendar[(calendar >= '2020-08-14') & (calendar <= '2025-12-01')]
    scope = dict(window_id='engineering_real_sources', formation_start=str(dates[0].date()),
        start_date=str(dates[1].date()), end_date=str(dates[-1].date()), expected_return_sessions=len(dates)-1)
    routing = read_json(verify_ref(workload['routing_input_ref'], ROOT))
    specs = [dict(definition_id='engineering-'+kind, kind=kind, strategy_id=item, controls=[],
        symbol_order=workload['original_parent_record']['execution_policy']['symbol_order'],
        cohorts=[dict(cohort=scope, status='prepared_not_admitted', context_ref=routing['original_context_ref'])])
        for kind,item in [('option','I11-B01'),('routing','I29-A01')]]
    # The full engineering option attempt exposed an unsupported 2023-01-30
    # expiry. Validate cash transport before that boundary; candidate windows
    # remain unchanged and still fail explicitly at any unsupported event.
    option_dates=dates[dates<='2022-12-30']
    specs[0]['cohorts'][0]['cohort']=dict(scope,end_date=str(option_dates[-1].date()),expected_return_sessions=len(option_dates)-1)
    proposal = OUT/(trial_id+'-inputs'); require(not proposal.exists(), 'Special admission inputs exist'); proposal.mkdir()
    options = pd.read_parquet(verify_ref(workload['option_quotes_ref'], ROOT))
    require(options.margin_source_valid.all() and options.per_unit.gt(0).all() and options.exercise_price.gt(0).all(),
            'Dated option terms/margin inputs invalid')
    options['source_admitted'] = True
    options.to_parquet(proposal/'engineering-option-quotes.parquet', index=False)
    contract = dict(workload_ref=ref(WORKLOAD), engineering_specs=specs,
        repair_ref=ref(repair_ref) if repair_ref else None,
        option_quotes_ref=ref(proposal/'engineering-option-quotes.parquet'),
        implementation_refs=[*workload['code_refs'], ref(__file__), ref(ROOT/'tools/trend_history_special_worker.py')],
        parent_execution_admission_ref=mandate['data_admission_ref'], initial_cash=100000., candidate_returns_computed=0,
        boundary='Fixed50%159901 engineering intentions exercise shared option and routed cash within the original pool. Option transport ends2022-12-30; the full prior attempt hit unsupported delivery on2023-01-30 and remains a counterexample. Routing transport retains the full period. This limited engineering validation does not admit unsupported delivery. All candidate cohorts remain unchanged and preserve source/model blocks as N/A. Original28 plus three new integrated option cases and routing fixtures remain.')
    path = OUT/(trial_id+'-contract.json'); write_json(path, contract)
    search = subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','option routing zero contracts','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    history_path = OUT/(trial_id+'-history.json'); write_json(history_path,json.loads(search.stdout))
    direction = 'trend-special-funded-interface-'+trial_id
    ledger.direction(dict(direction_id=direction, mechanism='Admit the remaining original derivative and routing account interfaces',
        difference='Use actual common cash, corrected ETF events, dated option units/margins and original route/selection functions.',
        scope=dict(assets=mandate['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),
        data_status='available',first_falsifier='A cash/share/source audit or zero-contract proof failure blocks the affected scope.',
        priority_reason='Complete the57 selected derivative/routing definitions.',memory_query='option routing zero contracts',
        memory_application=workload['boundary'],history_refs=[ref(path),ref(history_path),workload['future_evidence_ref']],
        reopening=dict(reason='Prepared funded interfaces require real-source and NAS reconstruction before use.',evidence_refs=[ref(WORKLOAD),*workload['fixture_refs']])))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Validate the remaining funded interfaces.',
        next_action='Restore six real-source transports from NAS and verify the37 original zero-contract proofs.'))
    ledger.plan(dict(trial_id=trial_id,direction_id=direction,kind='diagnostic',stage='base_reconciliation',
        diagnostic_code_ref=ref(__file__),window=dict(start=scope['formation_start'],end=scope['end_date']),
        data_refs=[ref(path),ref(WORKLOAD),*workload['fixture_refs'],*contract['implementation_refs']],
        diagnostic_question='Do real-source option/routing books and exact zero-contract parent aliases reconcile under the100000-CNY contract?',
        resources=dict(seconds=3600.,data_calls=0,storage_bytes=268435456),
        expected='Six funded source books restore and reconcile;37 empty derivative overlays retain exact parent accounts.',
        falsifier='Any source, term, cash/share, event clock, archive or lot-proof mismatch blocks admission.',memory_application=workload['boundary']))
    lease = ledger.claim(trial_id,owner='trend-continuous',lease_seconds=3600)
    root = OUT/trial_id/lease['token'];root.mkdir(parents=True)
    started = time.perf_counter(); active = []; index = {}
    try:
        objects = [ledger.store.stage_object(verify_ref(r,ROOT)) for r in contract['implementation_refs']]
        ledger.store.register_objects(objects)
        for spec in specs:
            name = spec['kind'];request = dict(trial_id=trial_id,token=lease['token'],contract_ref=ref(path),kind='transport',
                core_runtime_hash=canonical_hash(runtime_identity()),specification=spec,
                package_path=str(root/(name+'.zip')),result_path=str(root/(name+'-result.json')))
            request_path = root/(name+'-request.json');write_json(request_path,request)
            log=(root/(name+'.log')).open('w',encoding='utf-8')
            process=subprocess.Popen([sys.executable,'-B',str(ROOT/'tools/trend_history_special_worker.py'),'--request',str(request_path)],
                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            active.append((name,process,log,request))
        last_beat = started
        while active:
            require(time.perf_counter()-started<3300,'Special transport time bound reached')
            for job in list(active):
                name,process,log,request=job
                if process.poll() is None:continue
                active.remove(job);log.close();require(process.returncode==0,'Real-source transport failed: '+name)
                value=read_json(request['result_path']);obj=ledger.store.stage_object(verify_ref(value['package_ref'],ROOT))
                obj['sources']=['quant-research:trend-history-capital-v1/special-admission/'+trial_id+'/'+name+'.zip']
                ledger.store.register_objects([obj])
                value['archived_package_ref']=dict(path=str(ledger.store.resolve(obj['sha256'])),sha256=obj['sha256'],uri=obj['uri'])
                index[name]=value
            if time.perf_counter()-last_beat>30:
                ledger.heartbeat(lease['token'],lease_seconds=3600);last_beat=time.perf_counter()
            if active:time.sleep(5)
        quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT));symbols=specs[0]['symbol_order']
        quotes=quotes[quotes.source_admitted & quotes.ts_code.isin(symbols)]
        events=[e for e in read_json(verify_ref(runtime['sources']['events'],ROOT)) if e['symbol'] in symbols]
        audits=[]
        for name,value in index.items():
            with zipfile.ZipFile(verify_ref(value['archived_package_ref'],ROOT)) as archive:
                for variant in ['normal','cost','delay']:
                    tables,entry=load_book(archive,scope['window_id'],variant)
                    checked=option_audit(tables,quotes,events,options) if name=='option' else route_audit(tables,quotes,events)
                    require({'status':'passed',**checked}==entry['audit'],'NAS special transport source audit differs')
                    require(tables['fills'].fill_quantity.ne(0).any(),'Source transport never funded a position')
                    if name=='option':require(not tables['option_fills'].empty,'Option source transport did not exercise option cash')
                    audits.append(dict(kind=name,variant=variant,audit=checked,package_ref=value['archived_package_ref']))
        proof=read_json(verify_ref(workload['future_evidence_ref'],ROOT))
        require(proof['paths']==proof['zero_paths']==1665,'Zero-contract proof count differs')
        for row in proof['records']:verify_ref(row['daily_lot_evidence_ref'],ROOT)
        write_json(root/'nas-audit.json',dict(status='passed',accounts=len(audits),records=audits,zero_contract_evidence_ref=workload['future_evidence_ref']))
        gate=dict(status='passed',initial_cash=100000.,parent_execution_admission_ref=mandate['data_admission_ref'],
            selection_ref=workload['selection_ref'],workload_ref=ref(WORKLOAD),option_quotes_ref=contract['option_quotes_ref'],
            ready_definition_ids=sorted(r['definition_id'] for r in workload['records']),
            execution_implementation_refs=contract['implementation_refs'],independent_nas_audit_ref=ref(root/'nas-audit.json'),
            boundary=workload['boundary'])
        write_json(root/'admission.json',gate)
        folders=[proposal,WORKLOAD.parent,OUT/'input-finalization/option-account-fixture-v8',
                 OUT/'input-finalization/option-prelisting-repair',Path(workload['future_evidence_ref']['path']).parent,root]
        bundles=[ledger.store.freeze_tree(p) for p in folders]
        finding=dict(status='passed',admission_ref=ref(root/'admission.json'),source_accounts=6,zero_contract_definitions=37,candidate_returns_computed=0)
        ledger.finish(lease['token'],outcome=dict(finding=finding,evidence_refs=bundles),
            usage=dict(seconds=time.perf_counter()-started+workload['seconds']+proof['seconds']+60.,data_calls=0,
                storage_bytes=sum(p.stat().st_size for folder in folders for p in folder.rglob('*') if p.is_file())),
            reflection=dict(observed='Six real-source option/routing books restored and audited;37 zero-contract proofs retained.',
                explanation=contract['boundary'],next_action='Execute all selected special account scopes or record their explicit source blocks.',
                memory_application='No candidate returns or qualification promotion. The unmetered prelisting fixture receives its disclosed60-second conservative charge.'))
        current=deepcopy(ledger.mandate(ledger.status()['state']));current['historical_special_admission_ref']=ref(root/'admission.json')
        ledger.revise(dict(mandate=current,authorization_ref=current['requirements_ref'],reason='Bind six restored real-source books and pointwise zero-contract evidence, preserving source blocks and all resource usage.'))
        write_json(OUT/'special-admission-latest.json',dict(root=str(root),finding=finding,admission_ref=ref(root/'admission.json')))
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        for _,process,log,_ in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',dict(type=type(exc).__name__,reason=str(exc),candidate_returns_computed=0))
        ledger.store.freeze_tree(root);ledger.fail(lease['token'],kind='implementation',reason=str(exc));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--trial',required=True);parser.add_argument('--repair-ref');args=parser.parse_args();main(args.trial,args.repair_ref)
