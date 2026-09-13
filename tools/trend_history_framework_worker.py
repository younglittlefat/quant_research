"""One scoped T42 policy book, using existing funded ZIP and central contracts."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.markets.etf_account import DIVIDEND_COLUMNS
from trend_framework_account import market_inputs, replay, audit
from trend_funded_packages import BookWriter
from trend_history_inventory import ref
from trend_history_worker import central_operation

ROOT = Path(__file__).resolve().parents[1]


def cohort_targets(formations, dates):
    """Seed from the last known formation, without filling missing source rows."""
    prior = formations.index[formations.index <= dates[0]]
    require(len(prior), 'cohort lacks a preceding original formation')
    required = formations.loc[(formations.index >= prior[-1]) & (formations.index < dates[-1])]
    require(np.isfinite(required.to_numpy(dtype=float)).all(), 'cohort includes a source-unqualified original formation')
    events = required.copy()
    events = events.rename(index={prior[-1]: dates[0]})
    require(events.index.is_unique and events.index.isin(dates).all(), 'cohort event dates leave execution calendar')
    daily = events.reindex(dates).ffill()
    require(np.isfinite(daily.to_numpy(dtype=float)).all(), 'cohort target initialization incomplete')
    return daily, pd.DatetimeIndex(events.index)


def scoped_actions(actions, symbols, dates):
    cash = pd.DataFrame(actions['dividends'], columns=DIVIDEND_COLUMNS)
    cash = cash[cash.ts_code.isin(symbols) & pd.to_datetime(cash.record_date).isin(dates)].copy()
    splits = [e for e in actions['splits'] if e['ts_code'] in symbols
              and pd.Timestamp(e['record_date']) in dates and pd.Timestamp(e['effective_date']) in dates]
    basis = {key: value for key, value in actions['dividend_share_actions'].items() if key in set(cash.event_id)}
    return dict(dividends=cash.to_dict('records'), splits=splits, dividend_share_actions=basis)


def scoped_source(source, symbols, dates, workload):
    """A scoped projection never rewrites the parent's global admission flag."""
    parent = read_json(verify_ref(workload['parent_admission_ref'], ROOT))
    gate = read_json(verify_ref(parent['source_admission_ref'], ROOT))
    conditional = gate['conditional_symbol']
    require(conditional['symbol'] == '510190.SH' and conditional['missing_dates'] == ['2022-03-02'], 'conditional source identity changed')
    prepared = read_json(verify_ref(gate['preparations'][0], ROOT))
    proof = next(r for r in prepared['reports'] if r['symbol'] == '510190.SH')
    require(proof['missing_dates'] == conditional['missing_dates'] and proof['prior_blockers'] == ['unexplained_missing_daily_quotes'],
            'conditional source has additional unresolved blockers')
    output, receipts = [], []
    for symbol in symbols:
        all_rows = source[source.ts_code.eq(symbol)].copy()
        listings = pd.to_datetime(all_rows.listed_date).dropna().unique()
        require(len(listings) == 1, 'source listing identity differs')
        required = dates[dates >= listings[0]]
        rows = all_rows[all_rows.trade_date.isin(required)].copy()
        require(pd.DatetimeIndex(rows.trade_date.sort_values()).equals(required), 'scoped post-listing observations incomplete')
        require(np.isfinite(rows[['open', 'close', 'pre_close']].to_numpy(dtype=float)).all()
                and rows[['open', 'close', 'pre_close']].gt(0).all().all(), 'source valuation invalid')
        require(rows[['opening_halt', 'full_session_halt', 'source_checks_passed']].notna().all().all(), 'source eligibility flags missing')
        if symbol == conditional['symbol']:
            require(not required.isin(pd.to_datetime(conditional['missing_dates'])).any(), 'conditional missing date lies in requested cohort')
            # Private cohort projection following the explicit parent rule;
            # source_admitted remains False and its original bytes are kept.
            rows['source_checks_passed'] = True
        else:
            require(symbol in parent['ready_symbols'] and rows.source_checks_passed.eq(True).all(), 'source is not admitted')
        output.append(rows)
        receipts.append(dict(symbol=symbol, formation_start=str(dates[0].date()), end_date=str(dates[-1].date()),
            source_scope='explicit_complete_cohort_projection' if symbol == conditional['symbol'] else 'parent_admitted_source',
            original_global_admission=symbol in parent['ready_symbols'], excluded_missing_dates=json.dumps(conditional['missing_dates']) if symbol == conditional['symbol'] else '[]',
            source_gate_sha256=parent['source_admission_ref']['sha256'], source_quote_sha256=workload['quote_ref']['sha256']))
    return pd.concat(output, ignore_index=True), pd.DataFrame(receipts)


def calculate(request, contract, workload):
    source = pd.read_parquet(verify_ref(workload['quote_ref'], ROOT))
    source.trade_date = pd.to_datetime(source.trade_date)
    actions = read_json(verify_ref(workload['actions_ref'], ROOT))
    calendar = pd.DatetimeIndex(read_json(verify_ref(workload['runtime_ref'], ROOT))['dates'])
    specification = request['specification']
    if request['kind'] == 'policy':
        require(specification in workload['records'], 'original framework policy changed')
        formations = pd.read_parquet(verify_ref(specification['targets_ref'], ROOT)).set_index('formation_date')
        symbols = list(formations.columns)
    else:
        require(request['kind'] == 'transport' and specification in contract['transports'], 'unregistered source transport')
        symbols = [specification['symbol']]
        formations = None
    source = source[source.ts_code.isin(symbols)].copy()
    identity = dict(schema='funded_framework_book.v1', kind=request['kind'], specification=specification,
        workload_ref=contract['workload_ref'], implementation_refs=contract['implementation_refs'], cohorts=request['cohorts'])
    writer = BookWriter(request['package_path'], identity)
    started, results = time.perf_counter(), []
    try:
        for cohort in request['cohorts']:
            if formations is not None:
                scope = next(c for c in specification['cohorts'] if c['window_id'] == cohort['window_id'])
                require(scope['status'] == 'prepared_not_admitted', 'blocked T42 source/cohort cannot execute')
            dates = calendar[(calendar >= cohort['formation_start']) & (calendar <= cohort['end_date'])]
            require(len(dates) == cohort['expected_return_sessions'] + 1 and str(dates[1].date()) == cohort['start_date'], 'cohort calendar changed')
            projection, scope_receipt = scoped_source(source, symbols, dates, workload)
            quotes, session = market_inputs(projection, dates, symbols)
            if formations is None:
                listed = pd.Timestamp(source.listed_date.iloc[0])
                first = dates[dates >= listed][0]
                event_dates = dates[dates >= first][::20]
                event_dates = event_dates[event_dates < dates[-1]]
                target = pd.DataFrame(1., index=event_dates, columns=symbols).reindex(dates).ffill().fillna(0.)
            else:
                target, event_dates = cohort_targets(formations, dates)
            event_actions = scoped_actions(actions, symbols, dates)
            row = dict(cohort=cohort, variants={})
            for variant, cost, delay in [('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2)]:
                account_identity = dict(package_identity=canonical_hash(identity), cohort=cohort, variant=variant,
                    initial_cash=100000., cost=cost, delay=delay, target_hash=sha256(target.to_csv().encode('utf-8')).hexdigest(),
                    decision_dates=event_dates.strftime('%Y-%m-%d').tolist(), initialization='Independent empty CNY100000 account',
                    terminal_policy='Final raw close mark; terminal formation cannot execute within the cohort')
                tables, checked = replay(target, quotes, session, event_actions,
                    item_id=specification.get('definition_id', 'engineering-' + symbols[0]), decisions=event_dates, cost=cost, delay=delay)
                tables['execution_source_scope'] = scope_receipt.copy()
                restored = writer.add(cohort['window_id'], variant, tables, account_identity, checked)
                rechecked = audit(restored, quotes, session, pd.DataFrame(event_actions['dividends'], columns=DIVIDEND_COLUMNS),
                    event_actions['splits'], event_actions['dividend_share_actions'], cost=cost, delay=delay, initial_cash=100000.)
                require(rechecked == checked, 'restored framework account audit changed')
                row['variants'][variant] = dict(identity_sha256=canonical_hash(account_identity), audit=checked,
                    metrics=metrics(restored['daily_equity'].set_index('trade_date').daily_return.iloc[1:]),
                    total_fees_cny=float(restored['fills'].cost.sum()), total_slippage_cny=float(restored['fills'].slippage_cost.sum()),
                    filled_orders=int(restored['fills'].fill_quantity.ne(0).sum()), known_forbidden_opening_fills=0)
            results.append(row)
        summary = dict(status='completed_and_audited', accounts=3 * len(results), cohorts=results,
                       specification=specification, kind=request['kind'], seconds=time.perf_counter() - started)
        package = writer.finish(summary)
        return dict(package_ref=package, summary=summary, seconds=time.perf_counter() - started)
    except BaseException:
        writer.archive.close()
        raise


def main(path):
    request = read_json(path)
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = central_operation(ledger.status)['state']
    lease, trial = state['lease'], state['trials'][request['trial_id']]
    require(lease and lease['token'] == request['token'] and lease['trial_id'] == request['trial_id']
            and trial['status'] == 'running', 'framework worker lacks its active registered lease')
    contract = read_json(verify_ref(request['contract_ref'], ROOT))
    require(request['contract_ref'] in trial['data_refs'], 'framework contract is not registered')
    require(request['core_runtime_hash'] == canonical_hash(runtime_identity()), 'core runtime changed')
    for reference in contract['implementation_refs']:
        verify_ref(reference, ROOT)
    workload = read_json(verify_ref(contract['workload_ref'], ROOT))
    if request['kind'] == 'policy':
        require(trial['stage'] == 'legacy_capital_validation' and trial['legacy_retest_ref'] == request['contract_ref'], 'framework research contract changed')
        gate = read_json(verify_ref(contract['execution_admission_ref'], ROOT))
        require(gate['status'] == 'passed' and gate['framework_funded_interface_status'] == 'passed', 'framework interface not admitted')
        require(request['cohorts'] == [c for c in contract['cohorts'] if c['window_id'] in
            gate['ready_policy_cohorts'][request['specification']['definition_id'] + '/' + request['specification']['role']]], 'framework cohort admission changed')
    else:
        require(trial['stage'] == 'base_reconciliation', 'transport must be registered engineering admission')
        require(request['cohorts'] == request['specification']['cohorts'], 'engineering transport scope changed')
    destination = Path(request['package_path']).resolve()
    require(destination.is_relative_to((ROOT / 'artifacts/trend-history-capital-v1').resolve()), 'framework book leaves task output')
    result = calculate(request, contract, workload)
    write_json(Path(request['result_path']), result)
    print(json.dumps(dict(accounts=result['summary']['accounts'], seconds=result['seconds'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    main(Path(parser.parse_args().request))
