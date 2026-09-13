"""Registered source/clock correction and full native Base execution admission."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from trend_account import audit
from trend_capital_admission import archived_references
from trend_execution_admission import sentinel, tables_at
from trend_history_inventory import ref
from trend_history_targets import prepare_primary, formation_availability
from trend_native_accounts import inputs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
OLD = ROOT / 'artifacts/trend-continuous-v1'
NATIVE = 'D:/miniconda3/envs/backtesting/python.exe'
TRIAL = 'TREND-HISTORY-CORRECTED-ADMISSION-37'
DIRECTION = 'trend-known-halt-native-admission'
PREPARATIONS = [OUT / 'input-preparation/etf-known-halt-quotes-v1/preparation.json',
                OUT / 'execution-updates-v1/early-33-quotes-v2/preparation.json']
FILES = ['trend_history_corrected_admission.py', 'trend_history_targets.py', 'trend_account.py',
         'trend_native_runtime.py', 'trend_native_accounts.py', 'trend_provider.py', 'trend_cohort_native.py',
         'trend_cohort_validation.py', 'trend_routed_account.py', 'trend_option_account.py',
         'trend_option_cash.py', 'trend_family_cash.py']


def stage_sources(root):
    prepared = [read_json(verify_ref(ref(p), ROOT)) for p in PREPARATIONS]
    sources = root / 'sources'
    sources.mkdir()
    frames = [pd.read_parquet(verify_ref(p['quotes_ref'], ROOT)) for p in prepared]
    q = pd.concat(frames, ignore_index=True)
    require(q.ts_code.nunique() == 95 and not q.duplicated(['trade_date', 'ts_code']).any(), 'merged source identity differs')
    q['source_admitted'] = q['source_checks_passed'].astype(bool)
    ready = sorted(q.loc[q.source_admitted, 'ts_code'].unique())
    require(len(ready) == 94 and sorted(q.loc[~q.source_admitted, 'ts_code'].unique()) == ['510190.SH'], 'unexpected unresolved sources')
    q.to_parquet(sources / 'quotes.parquet', index=False)
    events = [e for p in prepared for e in read_json(verify_ref(p['actions_ref'], ROOT))]
    require(len({(e['symbol'], e['kind'], e['ex_date']) for e in events}) == len(events), 'duplicated corporate action')
    write_json(sources / 'corporate-actions.json', events)
    prior_ref = read_json(ROOT / 'artifacts/trend-capital-v1/capital-admission-latest.json')['runtime_ref']
    prior = read_json(verify_ref(prior_ref, ROOT))
    shutil.copyfile(verify_ref(prior['sources']['calendar'], ROOT), sources / 'calendar.json')
    proofs = dict(preparations=[ref(p) for p in PREPARATIONS],
                  original_event_proofs=prior['sources']['event_proofs'],
                  new_issuer_event_proofs=prepared[1]['issuer_event_proofs'],
                  known_halt_events=prepared[0]['halt_events_ref'], added_halt_event=prepared[1]['added_halt_event'])
    write_json(sources / 'event-proof-index.json', proofs)
    refs = dict(quotes=ref(sources / 'quotes.parquet'), events=ref(sources / 'corporate-actions.json'),
                calendar=ref(sources / 'calendar.json'), event_proofs=ref(sources / 'event-proof-index.json'))
    source_gate = dict(status='prepared_for_registered_execution_admission', ready_symbols=ready,
                       conditional_symbol=dict(symbol='510190.SH', missing_dates=['2022-03-02'],
                           policy='Not globally admitted. Later source-complete cohorts require explicit scoped admission; never synthesize this quote.'),
                       preparations=[ref(p) for p in PREPARATIONS], data_refs=refs,
                       initial_cash=100000., candidate_returns_computed=0)
    write_json(sources / 'source-checks.json', source_gate)
    runtime_root = root / 'runtime'
    runtime_root.mkdir()
    shutil.copyfile(verify_ref(dict(path=prior['configuration'], sha256=prior['configuration_sha256']), ROOT), runtime_root / 'configuration.json')
    market = runtime_root / 'new-market/etf'
    market.mkdir(parents=True)
    observed_differences = []
    for code, rows in q[q.source_admitted].groupby('ts_code', sort=True):
        rows = rows[rows.observed_close.notna()].sort_values('trade_date').copy()
        for c in ['open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor']:
            rows[c] = rows['observed_' + c]
        rows['volume'], rows['amount'] = rows.vol * 100, rows.observed_amount * 1000
        for c in ['open', 'high', 'low', 'close']:
            rows['adj_' + c] = rows[c] * rows.adj_factor
        rows['trade_date'] = rows.trade_date.dt.strftime('%Y%m%d')
        rows.to_csv(market / (code + '.csv'), index=False, encoding='utf-8')
        previous_path = Path(prior['root']) / 'new-market/etf' / (code + '.csv')
        if previous_path.exists():
            previous = pd.read_csv(previous_path)
            observed_differences.append(dict(symbol=code, old_rows=len(previous), observed_rows=len(rows),
                removed_synthetic_dates=sorted(set(previous.trade_date.astype(str)) - set(rows.trade_date)),
                added_observed_dates=sorted(set(rows.trade_date) - set(previous.trade_date.astype(str)))))
    runtime = dict(prior, root=str(runtime_root), configuration=str(runtime_root / 'configuration.json'),
                   configuration_sha256=ref(runtime_root / 'configuration.json')['sha256'], sources=refs,
                   admission_sha256=ref(sources / 'source-checks.json')['sha256'],
                   new_market_identity={p.name: ref(p)['sha256'] for p in sorted(market.glob('*.csv'))},
                   scan_code_sha256=ref(ROOT / 'tools/trend_native_runtime.py')['sha256'],
                   corrected_source_parent_runtime_ref=prior_ref,
                   source_clock='Actual observed signal bars only; no full-halt synthetic observation. Account marks and issuer actions remain separate.')
    write_json(runtime_root / 'runtime.json', runtime)
    write_json(root / 'native-observation-differences.json', observed_differences)
    # The matched control uses information known at the close, including a real
    # close after an opening halt. A full halt has no observed positive volume.
    available = formation_availability(q)
    partial = q[q.opening_halt & ~q.full_session_halt & q.observed_vol.gt(0)]
    require(all(bool(available.at[r.trade_date, r.ts_code]) for r in partial.itertuples()), 'opening halt incorrectly removes a known close from control formation')
    full = q[q.full_session_halt]
    require(all(not bool(available.at[r.trade_date, r.ts_code]) for r in full.itertuples()), 'full halt entered a trading control')
    write_json(root / 'formation-clock-check.json', dict(status='passed', real_closes_after_opening_halts=len(partial), full_halts_excluded=len(full)))
    return runtime, ref(runtime_root / 'runtime.json'), source_gate


def independent(root):
    request = read_json(Path(root) / 'request.json')
    runtime = read_json(verify_ref(request['runtime_ref'], ROOT))
    q, events = inputs(runtime, 'new', OLD / 'base-recovery')
    records = []
    for variant, cost in [('normal', 1.), ('cost', 2.), ('delay', 1.)]:
        tables = tables_at(Path(root) / ('new-' + variant))
        checked = audit(tables, q, events, cost=cost, initial_cash=100000.)
        fills = tables['fills'].copy()
        fills.trade_date = pd.to_datetime(fills.trade_date)
        joined = fills.merge(q[['trade_date', 'ts_code', 'opening_halt', 'full_session_halt']], on=['trade_date', 'ts_code'], validate='many_to_one')
        require(len(joined) == len(fills), 'filled-order source coverage differs')
        forbidden = joined[joined.fill_quantity.ne(0) & (joined.opening_halt | joined.full_session_halt)]
        require(forbidden.empty, 'forbidden opening execution remains after correction')
        records.append(dict(variant=variant, audit=checked, forbidden_opening_fills=0))
    write_json(Path(root) / 'independent-new-process-audit.json', dict(status='passed', records=records))
    print('Corrected native Base independently audited with zero known forbidden opening fills.', flush=True)


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'], 'existing admission must be inspected')
    transition = deepcopy(ledger.mandate(state))
    relocations = []
    transition = archived_references(transition, ledger.store, relocations)
    if transition != ledger.mandate(state):
        ledger.revise(dict(mandate=transition, authorization_ref=transition['requirements_ref'],
                           reason='Relocate changed historical source/clock adapter references to their archived bytes before explicit corrected execution admission. Keep all budgets, prior evidence, definitions and thresholds.'))
    searched = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'halt source', '--limit', '4'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    write_json(OUT / 'corrected-admission37-history.json', json.loads(searched.stdout))
    previous_direction = state['directions']['trend-selected-historical-source-correction']
    direction = {k: deepcopy(previous_direction[k]) for k in ['mechanism', 'difference', 'scope', 'first_falsifier',
        'priority_reason', 'memory_query', 'memory_application']}
    direction.update(direction_id=DIRECTION, data_status='available',
        parent_mechanism='trend-selected-historical-source-correction',
        history_refs=[ref(OUT / 'corrected-admission37-history.json'), transition['historical_source_correction_ref']],
        reopening=dict(reason='Continue the same source correction after the signed-count report and code-reference mandate revision; now independently execute the prepared sources and original native Base.',
                       evidence_refs=[transition['historical_source_correction_ref'], *[ref(p) for p in PREPARATIONS]]))
    ledger.direction(direction)
    ledger.decide(dict(mode='focused', direction_id=DIRECTION,
                       reason='Continue authorized source correction with an explicit continuation after the prior mandate.',
                       next_action='Complete94 source transports and three full corrected native Base paths, then rebuild the common17-cohort comparison.'))
    implementation = [ref(ROOT / 'tools' / p) for p in FILES]
    dependencies = [*implementation, *[ref(p) for p in PREPARATIONS],
                    ref(OUT / 'execution-updates-v1/signed-fill-count-correction.json'),
                    ref(OUT / 'action-source36-latest.json')]
    ledger.plan(dict(trial_id=TRIAL, direction_id=DIRECTION, kind='diagnostic',
        stage='base_reconciliation', diagnostic_code_ref=ref(__file__),
        window=dict(start='2020-08-13', end='2026-09-08'),
        diagnostic_question='Do corrected known halt intervals, exact issuer actions and actual observed native bars yield coherent100000-CNY Base accounts before any further historical candidate execution?',
        expected='94 globally complete ETF/LOF sources pass mechanical transports; three full native Base paths have no known forbidden opening fills and restore from NAS; frozen historical target identities remain explicit.',
        falsifier='Missing or altered source cells, unsupported rights, a forbidden buy or sell, negative cash, native clock inconsistency or independent account mismatch blocks admission.',
        data_refs=dependencies, resources=dict(seconds=7200., data_calls=1, storage_bytes=2147483648),
        memory_application='Preserve the T34 source failure, all old source identities, signed sell-count error, missing510190 date and original strategy failures. This is source/engine admission, not new candidate efficacy.',
        source_correction_of=['TREND-HISTORY-ADMISSION-31', 'TREND-CAPITAL-VALIDATION-22', 'TREND-HISTORY-PILOT-33', 'TREND-HISTORY-REST-34'],
        source_correction_refs=[transition['historical_source_correction_ref'], *[ref(p) for p in PREPARATIONS]]))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    children = []
    try:
        preparation_bundle = ledger.store.freeze_tree(OUT / 'execution-updates-v1')
        preparation_bytes = sum(p.stat().st_size for p in (OUT / 'execution-updates-v1').rglob('*') if p.is_file())
        runtime, runtime_ref, source_gate = stage_sources(root)
        core_identity = canonical_hash(runtime_identity())
        write_json(root / 'request.json', dict(runtime_ref=runtime_ref, dependencies=dependencies,
            original_reference_relocations=relocations, runtime_hash=core_identity,
            execution_preparation_bundle=preparation_bundle,
            public_requests_charged=1, public_request_basis=ref(OUT / 'execution-updates-v1/515980-action-supplement-v1/capture.json')))
        q, events = inputs(runtime, 'new', OLD / 'base-recovery', base_only=False)
        selection_ref = ref(OUT / 'selection-contract.json')
        selection = read_json(selection_ref['path'])
        records, blocked = prepare_primary(selection, root, ROOT, q)
        old_gate = read_json(verify_ref(transition['historical_capital_admission_ref'], ROOT))
        old_records = read_json(verify_ref(old_gate['policy_manifest_ref'], ROOT))['records']
        old_candidates = {r['definition_id']: r['policy_hash'] for r in old_records if r['role'] == 'candidate'}
        require({r['definition_id']: r['policy_hash'] for r in records if r['role'] == 'candidate'} == old_candidates, 'corrected source changed an original candidate target')
        sessions = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
        coverage = []
        available = set(zip(q.trade_date, q.ts_code))
        for record in records:
            weights = pd.read_parquet(verify_ref(record['targets_ref'], ROOT)).set_index('formation_date')
            dates = sessions[sessions <= '2025-12-01']
            full = weights.reindex(weights.index.union(dates)).sort_index().ffill().reindex(dates).fillna(0.)
            for lag in [1, 2]:
                delayed = full.shift(lag).fillna(0.).stack()
                require(set(delayed[delayed > 0].index) <= available, 'positive target has missing execution quote', item=record['definition_id'], delay=lag)
            record['original_information_clock_defects'] = next((r.get('original_information_clock_defects', []) for r in old_records if r['definition_id'] == record['definition_id']), [])
            record['information_clock_judgment'] = 'Historical diagnostic only; original future-availability masks and first-publication limits remain unqualified.'
            coverage.append(dict(definition_id=record['definition_id'], status='passed_execution_coverage'))
        policies = read_json(root / 'primary-policies.json')
        policies['records'] = records
        write_json(root / 'primary-policies.json', policies)
        write_json(root / 'source-coverage.json', coverage)
        print('Corrected sources prepared; original473 candidate target hashes unchanged.', flush=True)
        transports = sentinel(runtime, root)
        require(len(transports) == 94 and all(r['filled_orders'] > 0 for r in transports), 'source transport failed')
        print('All94 source transports audited.', flush=True)
        log = open(root / 'scans.log', 'w', encoding='utf-8')
        process = subprocess.Popen([NATIVE, '-B', str(ROOT / 'tools/trend_native_runtime.py'), '--runtime', runtime_ref['path'], '--workers', '8'],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        children.append(('scans', process, log))
        while children:
            name, process, log = children[0]
            if process.poll() is None:
                ledger.heartbeat(lease['token'], lease_seconds=3600)
                require(time.perf_counter() - started < 6900, 'admission time limit')
                time.sleep(15)
                continue
            children.pop(0)
            log.close()
            require(process.returncode == 0, 'native scan process failed')
        print('Fresh observed-bar native scans completed.', flush=True)
        for variant, cost, delay in [('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2)]:
            log = open(root / ('new-' + variant + '.log'), 'w', encoding='utf-8')
            process = subprocess.Popen([NATIVE, '-B', str(ROOT / 'tools/trend_native_accounts.py'),
                '--runtime', runtime_ref['path'], '--output', str(root / ('new-' + variant)), '--recovery', str(OLD / 'base-recovery'),
                '--vintage', 'new', '--cost', str(cost), '--delay', str(delay)],
                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((variant, process, log))
        while children:
            for variant, process, log in list(children):
                if process.poll() is None:
                    continue
                children.remove((variant, process, log))
                log.close()
                require(process.returncode == 0, 'corrected native account failed', variant=variant)
                print('Corrected full native Base ' + variant + ' passed.', flush=True)
            ledger.heartbeat(lease['token'], lease_seconds=3600)
            require(time.perf_counter() - started < 6900, 'admission time limit')
            if children:
                time.sleep(15)
        subprocess.run([sys.executable, '-B', str(Path(__file__)), '--verify', str(root)], cwd=ROOT, check=True, timeout=180)
        changes = {}
        previous = read_json(ROOT / 'artifacts/trend-capital-v1/capital-admission-latest.json')
        for variant in ['normal', 'cost', 'delay']:
            old = tables_at(Path(previous['root']) / ('new-' + variant))
            new = tables_at(root / ('new-' + variant))
            changes[variant] = dict(old_tables_ref=ref(Path(previous['root']) / ('new-' + variant) / 'daily_account.parquet'),
                max_nav_difference=float((old['daily_account'].reported_nav - new['daily_account'].reported_nav).abs().max()),
                final_nav_difference=float(new['daily_account'].reported_nav.iloc[-1] - old['daily_account'].reported_nav.iloc[-1]),
                old_orders=len(old['fills']), new_orders=len(new['fills']), same_targets=old['targets'].equals(new['targets']))
        write_json(root / 'old-new-base-differences.json', changes)
        account_bundle = ledger.store.freeze_tree(root / 'new-delay')
        ledger.store.restore_tree(account_bundle['sha256'], root / 'restored-delay')
        base_q, base_events = inputs(runtime, 'new', OLD / 'base-recovery')
        audit(tables_at(root / 'restored-delay'), base_q, base_events, cost=1., initial_cash=100000.)
        require(canonical_hash(runtime_identity()) == core_identity, 'core runtime changed during admission')
        for reference in implementation:
            verify_ref(reference, ROOT)
        gate = dict(old_gate, status='passed', runtime_ref=runtime_ref, initial_cash=100000.,
            source_gate_before_candidate_design=True, ready_symbols=source_gate['ready_symbols'],
            source_admission_ref=ref(root / 'sources/source-checks.json'), source_correction_parent_admission_ref=transition['data_admission_ref'],
            account_code_refs=implementation, policy_manifest_ref=ref(root / 'primary-policies.json'),
            ready_definition_ids=sorted(old_candidates), excluded_definitions=blocked,
            selection_ref=selection_ref, source_coverage_ref=ref(root / 'source-coverage.json'),
            native_full_accounts=3, source_transports=94, independent_audit_ref=ref(root / 'independent-new-process-audit.json'),
            source_correction_ref=transition['historical_source_correction_ref'],
            execution_preparation_bundle=preparation_bundle,
            remaining_qualification=['historical original release vintage', 'exhaustive halt absence', 'opening depth and live capacity',
                'original definition-specific clocks/controls', 'future confirmation', 'paired shadow and switching review'],
            scope='Corrected daily opening ETF/LOF source and original stateful native Base. Route/derivative/family engines require their own admitted funded implementation before their real accounts; synthetic fixtures alone do not confer real-source qualification.',
            nas_restore=dict(status='passed', account_bundle=account_bundle, tables=8))
        for superseded in ['base_parity_ref', 'base_audit_ref', 'sentinel_audit_ref']:
            gate.pop(superseded, None)
        write_json(root / 'admission.json', gate)
        gate_ref = ref(root / 'admission.json')
        finding = dict(status='passed', ready_symbols=94, conditional_symbols=['510190.SH'],
            known_forbidden_opening_fills=0, native_accounts=3, source_transports=94,
            unchanged_candidate_targets=len(old_candidates), candidate_returns_computed=0,
            admission_ref=gate_ref, runtime_ref=runtime_ref, base_source_differences_ref=ref(root / 'old-new-base-differences.json'))
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, gate_ref]),
            usage=dict(seconds=time.perf_counter() - started, data_calls=1,
                       storage_bytes=preparation_bytes+sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(observed='94 source transports and3 full corrected native Base paths passed; all473 original candidate target hashes retained.',
                explanation='Actual native observations omit full-halt synthetic bars; account marks block known opening halts on buys and sells. Issuer share/cash events remain distinct from provider factors.',
                next_action='Rebuild the common17-cohort comparison and continue all678 selected definitions using the corrected source identity; formally admit each remaining execution interface before its accounts.',
                memory_application='Retain all old source numbers, T34 failure charges, signed-count error and original information/control failures. No new sample, formula tuning or candidate result in this admission.',
                failure_boundary='510190 remains globally unqualified for its one missing date. Successful source/account admission is not first-vintage, capacity, efficacy or deployment qualification.'))
        current = deepcopy(ledger.mandate(ledger.status()['state']))
        base = current['benchmarks']['deployed']
        base['entrypoint'] = ref(ROOT / 'tools/trend_provider.py')
        base['config']['admission_ref'] = gate_ref
        base['config']['account_code_ref'] = ref(ROOT / 'tools/trend_account.py')
        base['config']['base_accounts'] = {v: {p.stem: ref(p) for p in (root / ('new-' + v)).glob('*.parquet')} for v in ['normal', 'cost', 'delay']}
        base['dependencies'] = [ref(ROOT / 'tools/trend_provider.py'), ref(ROOT / 'tools/trend_account.py')]
        current['data_admission_ref'] = current['historical_capital_admission_ref'] = gate_ref
        current['historical_corrected_runtime_ref'] = runtime_ref
        current['constraints']['assets'] = sorted(set(current['constraints']['assets']) | set(source_gate['ready_symbols']))
        ledger.revise(dict(mandate=current, authorization_ref=current['requirements_ref'],
            reason='Activate corrected known-halt source and full native Base execution identity after independent audit and NAS restoration. Preserve original target definitions, every old outcome and all consumed resources; new common cohorts still require fresh independent accounts.'))
        write_json(OUT / 'corrected-admission37-latest.json', dict(root=str(root), bundle=bundle, finding=finding, admission_ref=gate_ref, runtime_ref=runtime_ref))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, log in children:
            if process.poll() is None:
                process.kill()
                process.wait()
            log.close()
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), candidate_returns_computed=0))
        ledger.store.freeze_tree(root)
        state = ledger.status()['state']
        if state['lease'] and state['lease']['token'] == lease['token']:
            ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    independent(args.verify) if args.verify else main()
