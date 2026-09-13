"""Register T42 source transports and restore their books from NAS before use."""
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
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.markets.etf_account import DIVIDEND_COLUMNS
from trend_framework_account import audit, market_inputs
from trend_funded_packages import load_book
from trend_history_framework_worker import scoped_source, scoped_actions
from trend_history_inventory import ref
from trend_history_worker import central_operation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
WORKLOAD = OUT / 'input-preparation-final/framework-funded-workload-v1/preparation.json'
FIXTURE = OUT / 'input-preparation-final/framework-account-fixture-v1/fixture.json'
PREFLIGHT = OUT / 'input-preparation-final/framework-cohort-input-preflight-v1/preflight.json'


def verify(root):
    request = read_json(root / 'request.json')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = central_operation(ledger.status)['state']
    require(state['lease'] and state['lease']['token'] == request['token'], 'framework restore lacks active admission lease')
    trial = state['trials'][request['trial_id']]
    require(trial['stage'] == 'base_reconciliation' and request['contract_ref'] in trial['data_refs'], 'restore contract not registered')
    contract = read_json(verify_ref(request['contract_ref'], ROOT))
    for reference in contract['implementation_refs']:
        verify_ref(reference, ROOT)
    require(request['core_runtime_hash'] == canonical_hash(runtime_identity()), 'restore core changed')
    workload = read_json(verify_ref(contract['workload_ref'], ROOT))
    source = pd.read_parquet(verify_ref(workload['quote_ref'], ROOT))
    source.trade_date = pd.to_datetime(source.trade_date)
    actions = read_json(verify_ref(workload['actions_ref'], ROOT))
    calendar = pd.DatetimeIndex(read_json(verify_ref(workload['runtime_ref'], ROOT))['dates'])
    index = read_json(root / 'package-index.json')
    require(set(index) == {r['symbol'] for r in contract['transports']}, 'transport source inventory differs')
    records = []
    for specification in contract['transports']:
        package = index[specification['symbol']]
        with zipfile.ZipFile(verify_ref(package['archived_package_ref'], ROOT)) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            expected = dict(schema='funded_framework_book.v1', kind='transport', specification=specification,
                workload_ref=contract['workload_ref'], implementation_refs=contract['implementation_refs'], cohorts=specification['cohorts'])
            require(manifest['identity'] == expected, 'NAS package identity differs')
            for cohort in specification['cohorts']:
                dates = calendar[(calendar >= cohort['formation_start']) & (calendar <= cohort['end_date'])]
                projection, receipt = scoped_source(source, [specification['symbol']], dates, workload)
                quotes, session = market_inputs(projection, dates, [specification['symbol']])
                events = scoped_actions(actions, [specification['symbol']], dates)
                for variant, cost, delay in [('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2)]:
                    tables, entry = load_book(archive, cohort['window_id'], variant)
                    require(entry['identity']['package_identity'] == canonical_hash(expected), 'NAS account parent identity differs')
                    pd.testing.assert_frame_equal(tables['execution_source_scope'], receipt)
                    checked = audit(tables, quotes, session, pd.DataFrame(events['dividends'], columns=DIVIDEND_COLUMNS),
                        events['splits'], events['dividend_share_actions'], cost=cost, delay=delay, initial_cash=100000.)
                    require(checked == entry['audit'] and tables['fills'].fill_quantity.ne(0).any(), 'NAS source transport differs or never filled')
                    records.append(dict(symbol=specification['symbol'], cohort=cohort['window_id'], variant=variant,
                        audit=checked, tables=len(tables), package_ref=package['archived_package_ref']))
    require(len(records) == 129, 'expected43 independent source scopes across three paths')
    write_json(root / 'independent-nas-audit.json', dict(status='passed', accounts=len(records),
        tables=sum(r['tables'] for r in records), records=records, candidate_returns_computed=0))
    print('All129 framework source transports restored and independently audited from NAS.', flush=True)


def main(trial_id,repair_ref=None):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and trial_id not in state['trials'], 'inspect active or previous trial before admission')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'prior reflection pending')
    mandate = deepcopy(ledger.mandate(state))
    repair=read_json(verify_ref(ref(repair_ref),ROOT)) if repair_ref else None
    fixture_path=verify_ref(repair['fixture_ref'],ROOT) if repair else FIXTURE
    if repair:
        require(repair['status']=='passed' and state['trials'][repair['failed_trial']]['outcome']['status']=='infrastructure_failure','Repair needs verified infrastructure evidence')
        require(repair['workload_ref']==ref(WORKLOAD),'Repair changed the frozen T42 workload')
    workload, fixture, preflight = read_json(WORKLOAD), read_json(fixture_path), read_json(PREFLIGHT)
    require(workload['definitions'] == 15 and workload['policies'] == 45 and fixture['status'] == 'passed', 'framework preparation incomplete')
    require(workload['parent_admission_ref'] == mandate['data_admission_ref'], 'framework parent source changed')
    require(preflight['workload_ref'] == ref(WORKLOAD) and len(preflight['records']) == 621,
            'framework target and source scope preflight changed')
    for reference in fixture['code_refs'] + workload['code_refs'] + preflight['code_refs']:
        current=ref(reference['path'])
        if current!=reference:
            require(repair and any(r['prior_ref']==reference and r['current_ref']==current for r in repair['code_replacements']), 'Unverified preparation code change')
        else:verify_ref(reference, ROOT)
    implementation_refs = [*fixture['code_refs'], ref(__file__), ref(ROOT / 'tools/trend_history_framework_worker.py')]
    source = pd.read_parquet(verify_ref(workload['quote_ref'], ROOT))
    calendar = pd.DatetimeIndex(read_json(verify_ref(workload['runtime_ref'], ROOT))['dates'])
    def cohort(dates, key):
        return dict(window_id=key, cohort='engineering_source_transport', formation_start=str(dates[0].date()),
            start_date=str(dates[1].date()), end_date=str(dates[-1].date()), expected_return_sessions=len(dates) - 1)
    transports = []
    for symbol in sorted(source.ts_code.unique()):
        scopes = [cohort(calendar, 'engineering_full')] if symbol != '510190.SH' else [
            cohort(calendar[calendar < '2022-03-02'], 'engineering_before_missing'),
            cohort(calendar[calendar > '2022-03-02'], 'engineering_after_missing')]
        for scope in scopes:
            dates = calendar[(calendar >= scope['formation_start']) & (calendar <= scope['end_date'])]
            scoped_source(source, [symbol], dates, workload)
        transports.append(dict(symbol=symbol, cohorts=scopes, initial_cash=100000.,
            policy='Engineering single-source full-weight intent every20 sessions after listing; independently initialized source scopes'))
    require(len(transports) == 42 and sum(len(r['cohorts']) for r in transports) == 43, 'framework source transport count changed')
    contract = dict(schema='framework_funded_admission_contract.v1', workload_ref=ref(WORKLOAD), fixture_ref=ref(fixture_path),
        source_target_preflight_ref=ref(PREFLIGHT),
        implementation_refs=implementation_refs, parent_execution_admission_ref=mandate['data_admission_ref'], transports=transports,
        candidate_returns_computed=0, initial_cash_for_research=100000.,repair_ref=ref(repair_ref) if repair else None,
        boundary='Original T42 sizing/order policy/pay-close dividend clocks with exact common costs.510190 remains globally unadmitted; transport scopes and later cohorts exclude its actual missing date. No strategy returns or formal source/PIT promotion.')
    path = OUT / (trial_id + '-contract.json')
    require(not path.exists(), 'framework admission contract already exists')
    write_json(path, contract)
    result = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'trend_following',
        '--query', 'framework funded source', '--limit', '4'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    history = OUT / (trial_id + '-history.json')
    write_json(history, json.loads(result.stdout))
    direction = 'trend-original-framework-funded-interface'+('-'+trial_id if repair else '')
    ledger.direction(dict(direction_id=direction, mechanism='Source and funded account admission for original T42 feature policies',
        difference='Preserve original45 intention paths and order policy; normalize CNY100000 funding and exact common costs.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='available', first_falsifier='A source gap, prohibited opening fill, cash/share error or NAS mismatch blocks execution.',
        priority_reason='Complete the15 already selected native framework definitions.', memory_query='framework funded source',
        memory_application='Preserve original closures,510190 missing-date blocks, feature gaps, pay-close timing and original retrospective sources.',
        history_refs=[ref(history), ref(path), workload['selection_ref'], mandate['data_admission_ref']],
        reopening=dict(reason='Separate original framework funded interface requires explicit admission.', evidence_refs=[ref(path), ref(WORKLOAD)])))
    ledger.decide(dict(mode='focused', direction_id=direction, reason='Admit T42 sources and common costs before original candidate accounts.',
        next_action='Complete129 source transports and independent NAS reconstruction, retaining per-window source blocks.'))
    ledger.plan(dict(trial_id=trial_id, direction_id=direction, kind='diagnostic', stage='base_reconciliation',
        **(dict(repair_of=repair['failed_trial'],repair_reason=repair['reason'],repair_refs=[ref(repair_ref)]) if repair else {}),
        diagnostic_code_ref=ref(__file__), window=dict(start=str(calendar[0].date()), end=str(calendar[-1].date())),
        data_refs=[ref(path), ref(WORKLOAD), ref(fixture_path), ref(PREFLIGHT), *implementation_refs],
        diagnostic_question='Does the original T42 daily execution policy reconcile corrected sources and exact common cash costs after NAS restoration?',
        resources=dict(seconds=3600., data_calls=0, storage_bytes=2147483648),
        expected='129 real-source engineering transports restore and reconcile; missing-date/feature scopes stay blocked.',
        falsifier='Any actual source, share, cash, fee, event clock or archive mismatch prevents funded admission.',
        memory_application='Engineering only. No selected candidate returns, new mechanism, threshold or source-semantic substitution.'))
    lease = ledger.claim(trial_id, owner='trend-continuous', lease_seconds=3600)
    root = OUT / trial_id / lease['token']
    root.mkdir(parents=True)
    request = dict(trial_id=trial_id, token=lease['token'], contract_ref=ref(path), kind='transport',
                   core_runtime_hash=canonical_hash(runtime_identity()))
    write_json(root / 'request.json', request)
    started, last_beat, active, index = time.perf_counter(), time.perf_counter(), [], {}
    try:
        prep_bundles = [ledger.store.freeze_tree(folder) for folder in [WORKLOAD.parent, fixture_path.parent, PREFLIGHT.parent]]
        pending = list(transports)
        while pending or active:
            require(time.perf_counter() - started < 3000, 'framework transport time bound reached')
            while pending and len(active) < 4:
                specification = pending.pop(0)
                symbol = specification['symbol']
                child = dict(request, specification=specification, cohorts=specification['cohorts'],
                    package_path=str(root / 'packages' / (symbol + '.zip')), result_path=str(root / 'results' / (symbol + '.json')))
                child_path = root / 'requests' / (symbol + '.json')
                write_json(child_path, child)
                log_path = root / 'logs' / (symbol + '.log')
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log = log_path.open('w', encoding='utf-8')
                process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'tools/trend_history_framework_worker.py'), '--request', str(child_path)],
                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                active.append((symbol, process, log, child))
            finished = [job for job in active if job[1].poll() is not None]
            for job in finished:
                active.remove(job)
                symbol, process, log, child = job
                log.close()
                require(process.returncode == 0, 'framework source transport failed: ' + symbol)
                value = read_json(child['result_path'])
                obj = ledger.store.stage_object(verify_ref(value['package_ref'], ROOT))
                obj['sources'] = ['quant-research:trend-history-capital-v1/framework-admission/' + trial_id + '/' + symbol + '.zip']
                central_operation(lambda: ledger.store.register_objects([obj]))
                value['archived_package_ref'] = dict(path=str(ledger.store.resolve(obj['sha256'])), sha256=obj['sha256'], uri=obj['uri'])
                index[symbol] = value
                write_json(root / 'package-index.json', index)
                write_json(root / 'progress.json', dict(completed_sources=len(index), total_sources=42, seconds=time.perf_counter() - started))
                print(f'Framework source transport: {len(index)}/42', flush=True)
            if time.perf_counter() - last_beat > 30:
                central_operation(lambda: ledger.heartbeat(lease['token'], lease_seconds=3600))
                last_beat = time.perf_counter()
            if not finished:
                time.sleep(2)
        log = (root / 'independent-nas-audit.log').open('w', encoding='utf-8')
        process = subprocess.Popen([sys.executable, '-B', str(Path(__file__)), '--verify', str(root)], cwd=ROOT,
            stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        active.append(('verify', process, log, None))
        while process.poll() is None:
            require(time.perf_counter() - started < 3500, 'framework NAS audit time bound reached')
            central_operation(lambda: ledger.heartbeat(lease['token'], lease_seconds=3600))
            time.sleep(15)
        active.clear()
        log.close()
        require(process.returncode == 0, 'framework independent NAS audit failed')
        checked = read_json(root / 'independent-nas-audit.json')
        ready = {r['definition_id'] + '/' + r['role']: [c['window_id'] for c in r['cohorts'] if c['status'] == 'prepared_not_admitted'] for r in workload['records']}
        blocked = {r['definition_id'] + '/' + r['role']: [c for c in r['cohorts'] if c['status'] != 'prepared_not_admitted'] for r in workload['records']}
        for reference in implementation_refs:
            verify_ref(reference, ROOT)
        gate = dict(status='passed', framework_funded_interface_status='passed', initial_cash=100000.,
            ready_definition_ids=sorted({r['definition_id'] for r in workload['records']}),
            workload_ref=ref(WORKLOAD), selection_ref=workload['selection_ref'], parent_execution_admission_ref=mandate['data_admission_ref'],
            execution_implementation_refs=implementation_refs, ready_policy_cohorts=ready, blocked_policy_cohorts=blocked,
            independent_nas_audit_ref=ref(root / 'independent-nas-audit.json'), candidate_returns_computed=0, boundary=contract['boundary'])
        write_json(root / 'admission.json', gate)
        finding = dict(status='passed', admission_ref=ref(root / 'admission.json'), source_accounts=129, source_tables=checked['tables'],
            ready_policy_cohorts=sum(map(len, ready.values())), blocked_policy_cohorts=sum(map(len, blocked.values())), candidate_returns_computed=0)
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        byte_count = sum(p.stat().st_size for folder in [root, WORKLOAD.parent, fixture_path.parent, PREFLIGHT.parent] for p in folder.rglob('*') if p.is_file())
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, *prep_bundles]),
            usage=dict(seconds=time.perf_counter() - started + fixture['seconds'] + workload['seconds'] + preflight['seconds'], data_calls=0, storage_bytes=byte_count),
            reflection=dict(observed='129 real-source framework transports restored from NAS and independently audited.',
                explanation='Original sizing/policy/pay-close clocks with common CNY100000 costs; exact source scopes retain missing-date and feature blocks.',
                next_action='Execute the15 original selected framework definitions and their two original controls in the admitted cohorts.',
                memory_application='No candidate efficacy or formal publication/deployment qualification. Original closures and source limitations remain.'))
        current = deepcopy(ledger.mandate(ledger.status()['state']))
        current['historical_framework_admission_ref'] = ref(root / 'admission.json')
        ledger.revise(dict(mandate=current, authorization_ref=current['requirements_ref'],
            reason='Record the original framework funded interface after129 real-source transports and independent NAS reconstruction, preserving original selected definitions, cohorts, rules and all resource consumption.'))
        write_json(OUT / 'framework-admission-latest.json', dict(root=str(root), bundle=bundle, finding=finding, admission_ref=ref(root / 'admission.json')))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, log, _ in active:
            if process.poll() is None:
                process.kill()
                process.wait()
            log.close()
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), candidate_returns_computed=0))
        ledger.store.freeze_tree(root)
        active_lease = ledger.status()['state']['lease']
        if active_lease and active_lease['token'] == lease['token']:
            ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--trial')
    group.add_argument('--verify')
    parser.add_argument('--repair-ref')
    args = parser.parse_args()
    if args.verify:
        verify(Path(args.verify))
    else:
        main(args.trial,args.repair_ref)
