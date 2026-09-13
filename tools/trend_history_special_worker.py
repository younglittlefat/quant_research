"""Original option/routing funded books, with partial source failures preserved."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import time
import traceback

import pandas as pd

from quant_research.adapters.storage import read_json, write_json, json_value
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from trend_funded_packages import BookWriter
from trend_history_targets import cohort_targets
from trend_history_worker import central_operation
from trend_option_cash import OptionAccountBlocked
from trend_option_account import replay as option_replay, audit as option_audit
from trend_routed_account import replay as route_replay, audit as route_audit
from trend_review import attribute

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'


def calculate(request, contract, workload):
    started = time.perf_counter(); specification = request['specification']
    runtime = read_json(verify_ref(workload['runtime_ref'], ROOT)); calendar = pd.DatetimeIndex(runtime['dates'])
    symbols = specification['symbol_order']
    quotes = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT))
    quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(symbols)].copy()
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    events = [e for e in read_json(verify_ref(runtime['sources']['events'], ROOT)) if e['symbol'] in symbols]
    options = pd.read_parquet(verify_ref(contract['option_quotes_ref'], ROOT)) if specification['kind'] == 'option' else None
    identity = dict(schema='special_funded_books.v1', contract_ref=request['contract_ref'],
        core_runtime_hash=request['core_runtime_hash'], specification=specification, kind=request['kind'], initial_cash=100000.)
    writer = BookWriter(request['package_path'], identity); results = []; count = 0

    def preserve_block(cid, role, variant, exc):
        reason = str(exc)
        category = ('audit_blocked' if isinstance(exc, AssertionError) else
                    'execution_error_blocked' if not isinstance(exc, OptionAccountBlocked) else
                    'control_prerequisite_blocked' if reason=='normal_route_audit_unavailable' else
                    'funding_execution_blocked' if reason.startswith('unfunded_') else
                    'execution_model_blocked' if any(s in reason for s in ['requires_separate_admission','not_reached_by_cash_roll','auto_release_not_covered'])
                    else 'source_blocked')
        if not isinstance(exc, OptionAccountBlocked):reason=category+': '+traceback.format_exc()
        payload = dict(type=type(exc).__name__, reason=reason, partial_evidence=getattr(exc, 'partial_evidence', None),
                       full_cohort_return=None, economic_failure=False, failure_category=category)
        raw = json.dumps(json_value(payload), ensure_ascii=False, sort_keys=True).encode('utf-8')
        name = 'blocked/'+cid+'/'+role+'__'+variant+'.json'
        writer.archive.writestr(name, raw); writer.manifest['files'][name] = sha256(raw).hexdigest()
        return dict(status='blocked_execution_or_source', reason=reason, failure_category=category, evidence_member=name, metrics=None)

    try:
        for scope in specification['cohorts']:
            cohort = scope['cohort']; cid = cohort['window_id']
            if scope['status'] == 'source_blocked':
                results.append(dict(cohort=cohort, status='source_blocked', reason=scope['reason'], roles={}))
                continue
            dates = calendar[(calendar >= cohort['formation_start']) & (calendar <= cohort['end_date'])]
            require(len(dates) == cohort['expected_return_sessions']+1, 'Special cohort calendar differs')
            context = pd.read_pickle(verify_ref(scope['context_ref'], ROOT))
            if request['kind'] == 'transport':
                weights = pd.DataFrame(0., index=dates[::20], columns=symbols)
                require('159901.SZ' in symbols, 'Engineering funding symbol must belong to the frozen parent pool')
                weights['159901.SZ'] = .5
                weights = weights.loc[weights.index < dates[-1]]
            else:
                record = dict(workload['original_parent_record'], targets_ref=scope['targets_ref'], source_end=cohort['end_date'])
                daily, decisions = cohort_targets(record, cohort, calendar, ROOT)
                weights = daily.loc[decisions].reindex(columns=symbols)
            roles = ['candidate', *specification['controls']]; row = dict(cohort=cohort, status='completed_with_per_path_audit', roles={})
            normal_routes = None; routing_map = None
            for role in roles:
                if role == 'route_permutation':
                    if normal_routes is None:
                        row['roles'][role]={v:preserve_block(cid,role,v,OptionAccountBlocked('normal_route_audit_unavailable')) for v in ['normal','cost','delay']}
                        continue
                    from scripts.research.trend_following.trend_iter29_execution_routing_engine import build_permuted_control_routes
                    if normal_routes.empty:
                        routing_map, permutation = {}, pd.DataFrame()
                    else:
                        routing_map, permutation = build_permuted_control_routes(normal_routes, parent_item_id=specification['definition_id'])
                row['roles'][role] = {}
                for variant, cost, delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                    item = specification.get('strategy_id', specification['definition_id']) if role == 'candidate' else role
                    try:
                        if specification['kind'] == 'option':
                            tables, raw_checked = option_replay(quotes, events, dates, weights, options, item,
                                cost=cost, delay=delay, initial_cash=100000., symbol_order=symbols)
                        else:
                            item = specification.get('strategy_id', specification['definition_id'])
                            tables, raw_checked = route_replay(quotes, events, dates, weights, context, item,
                                cost=cost, delay=delay, initial_cash=100000., control_routes=routing_map if role != 'candidate' else None)
                            if role == 'candidate' and variant == 'normal': normal_routes = tables['route_audit'].copy()
                            if role == 'route_permutation': tables['route_permutation_evidence'] = permutation.copy()
                        checked = {'status':'passed', **raw_checked}
                        account_identity = dict(package_identity=canonical_hash(identity), cohort=cohort, role=role, variant=variant,
                            targets_sha256=sha256(weights.to_csv().encode('utf-8')).hexdigest(), initial_cash=100000.,
                            cost=cost, delay=delay, initialization='Independent empty cash account')
                        book_variant = variant if role == 'candidate' else role+'__'+variant
                        restored = writer.add(cid, book_variant, tables, account_identity, checked)
                        rechecked = option_audit(restored,quotes,events,options) if specification['kind'] == 'option' else route_audit(restored,quotes,events)
                        require({'status':'passed', **rechecked} == checked, 'Serialized special account source audit differs')
                        attrs, pnl = attribute(restored)
                        years = pd.to_datetime(pnl.index).year
                        row['roles'][role][variant] = dict(status='completed_and_audited', book_variant=book_variant,
                            metrics=metrics(restored['daily_equity'].set_index('trade_date').daily_return.iloc[1:]),
                            fees_cny=float(restored['fills'].cost.sum()), audit=checked, attribution=attrs,
                            calendar_year_attribution={str(y):pnl[years == y].sum().to_dict() for y in sorted(set(years))})
                        count += 1
                    except Exception as exc:
                        # A rejected path is N/A with its traceback; it never
                        # becomes a completed return or an accepted audit.
                        if request['kind'] == 'transport': raise
                        row['roles'][role][variant] = preserve_block(cid,role,variant,exc)
                        if role=='candidate' and variant=='normal':normal_routes=None
            results.append(row)
            print(specification['definition_id']+' '+cid+' processed', flush=True)
        summary = dict(status='completed_with_explicit_path_blocks', specification=specification, cohorts=results,
            accounts=count, initial_cash=100000., kind=specification['kind'], identity=identity)
        package = writer.finish(summary)
        return dict(package_ref=package, summary=summary, seconds=time.perf_counter()-started)
    except BaseException:
        writer.archive.close(); raise


def main(path):
    request = read_json(path); ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = central_operation(ledger.status)['state']; trial = state['trials'][request['trial_id']]
    require(state['lease'] and state['lease']['token'] == request['token'] and trial['status'] == 'running',
            'Special worker lacks an active registered lease')
    contract = read_json(verify_ref(request['contract_ref'], ROOT))
    require(request['contract_ref'] in trial['data_refs'], 'Special contract not registered')
    require(request['core_runtime_hash'] == canonical_hash(runtime_identity()), 'Frozen core runtime changed')
    for reference in contract['implementation_refs']: verify_ref(reference, ROOT)
    workload = read_json(verify_ref(contract['workload_ref'], ROOT))
    if request['kind'] == 'policy':
        gate = read_json(verify_ref(contract['execution_admission_ref'], ROOT))
        require(trial['stage'] == 'legacy_capital_validation' and trial['legacy_retest_ref'] == request['contract_ref'],
                'Special research trial differs')
        require(gate['status'] == 'passed' and gate['workload_ref'] == contract['workload_ref'], 'Special execution/source gate differs')
        require(request['specification'] in workload['records'] and request['specification']['kind'] != 'zero_contract_alias',
                'Unregistered or non-executing special specification')
    else:
        require(trial['stage'] == 'base_reconciliation' and request['specification'] in contract['engineering_specs'],
                'Transport scope not registered')
    destination = Path(request['package_path']).resolve()
    require(destination.is_relative_to(OUT.resolve()), 'Special output leaves owned artifact directory')
    result = calculate(request, contract, workload)
    write_json(request['result_path'], result)
    print(json.dumps(dict(accounts=result['summary']['accounts'], seconds=result['seconds'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--request', required=True)
    main(parser.parse_args().request)
