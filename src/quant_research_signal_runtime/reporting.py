"""Research facts recomputed from registered, saved native accounts."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, read_json
from quant_research.continuity.account_summary import summarize_account, compare_summaries
from quant_research.continuity.campaign_delivery import final_result
from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.period_coverage import analyze
from quant_research.core.evaluation import paired_metrics
from quant_research.runner import daily
from quant_research.runner import frame_identity
from quant_research_signal_runtime.provider import reference


def source_observation(prepared):
    adapter = prepared['adapter']
    require(len(adapter.keys) == 1, 'source observation needs one candidate')
    key = adapter.keys[0]
    trace = adapter.bundles[key].details['candidate']['trace']
    valid = trace[trace['qualified'] & trace.score.notna()]
    source_formations = int(valid.groupby('formation_date').score.nunique().gt(1).sum())
    candidate = prepared['targets'].pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
    control, _ = adapter.output(key, 'control')
    control = control.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
    return {
        'returns_observed': False,
        'full_history_finite_source_rows': len(valid),
        'full_history_distinct_nonconstant_source_formations': source_formations,
        'cohort_target_interventions': int(candidate.sub(control, fill_value=0).abs().sum(axis=1).gt(1e-8).sum()),
        'source_unit': 'Observed nonconstant finite monthly stock-score cross-sections, not independent news/events or statistical power',
        'targets_sha256': frame_identity(prepared['targets']),
        'preparation': prepared['signal_preparation'], 'dependency_receipt': prepared['_dependency_receipt'],
    }


def account_metrics(book, identity):
    orders = book['trade_ledger']
    fills = orders[orders.fill_quantity.ne(0)].copy()
    valid = fills.adv20.notna() & fills.adv20.gt(0)
    participation = fills.loc[valid].fill_notional.abs()/fills.loc[valid].adv20
    grouped = fills.assign(absolute_fill=lambda frame: frame.fill_notional.abs()).groupby(
        ['trade_date', 'ts_code']).agg(
            notional=('absolute_fill', 'sum'), adv20=('adv20', 'first'),
            adv_versions=('adv20', 'nunique'))
    require(grouped.adv_versions.le(1).all(), 'conflicting same-day ADV observations')
    daily_participation = grouped.notional/grouped.adv20.where(grouped.adv20.gt(0))
    return {
        'summary': summarize_account(book, identity),
        'total_cost_cny': float(orders.cost.sum()), 'filled_rows': len(fills),
        'adv_coverage': float(valid.mean()) if len(fills) else None,
        'max_adv_participation': float(participation.max()) if len(participation) else None,
        'max_daily_adv_participation': float(daily_participation.max()) if daily_participation.notna().any() else None,
        'days_with_fills': int(fills.trade_date.nunique()),
        'qualified_formations': int(book['formation_receipt'].source_qualified.gt(0).sum()),
        'formation_count': len(book['formation_receipt']),
    }


def _at(value, *keys):
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def review_facts(metrics, *, ranked=3):
    """Project the collected figures researchers read for each review.

    Original units and names are kept; this adds no metric or threshold. Period
    rows are overlapping descriptive windows. Missing parts stay None.
    """
    if 'service_result' in metrics or metrics.get('evaluator') in (
            'aer_descriptive_v1', 'fire_household_v1', 'benchmark_trial_v1', 'campaign_v1'):
        # These evaluators already return the lane's own economic units and names.
        return {k: v for k, v in metrics.items() if k not in ('result_ref', 'comparison_id')}
    normal = metrics.get('normal', {})
    candidate = _at(metrics, 'accounts', 'candidate') or {}
    control = _at(metrics, 'accounts', 'control') or {}
    facts = {'window': metrics.get('window'), 'sessions': metrics.get('sessions'), 'normal': normal,
             'annual_return_gap': {'normal': normal.get('annual_return_gap'),
                                   **{name: _at(row, 'annual_return_gap')
                                      for name, row in metrics.get('scenario_base_comparisons', {}).items()}},
             'control_annual_return_gap': {role: _at(row, 'annual_return_gap')
                                           for role, row in metrics.get('controls', {}).items()},
             'total_cost_cny': {'candidate': candidate.get('total_cost_cny'), 'control': control.get('total_cost_cny')},
             'candidate_adv': {'max_daily_participation': candidate.get('max_daily_adv_participation'),
                               'coverage': candidate.get('adv_coverage')},
             'activity': metrics.get('activity'), 'inference': metrics.get('inference'),
             'base_beta_descriptive': metrics.get('base_beta_descriptive'),
             'mean_cash_weight_gap': _at(metrics, 'exposure_difference', 'full_cohort', 'mean_cash_weight_gap'),
             'first_execution': metrics.get('first_execution'),
             'new_rule': {'annual_return_gap': _at(metrics, 'new_rule_comparison', 'annual_return_gap'),
                          'exposure_status': _at(metrics, 'exposure_difference', 'new_rule', 'status')},
             'recent_2y_annual_return_gap': _at(metrics, 'recent_2y', 'annual_return_gap'),
             'fixed_original_splits_annual_return_gap': {
                 name: _at(row, 'annual_return_gap') for name, row in (metrics.get('fixed_original_splits') or {}).items()}}
    periods = {role: _at(metrics, 'period_analysis', role, 'periods') or {} for role in ('candidate', 'control')}
    differences = {name: periods['candidate'][name]['metrics']['annual_return'] -
                   periods['control'][name]['metrics']['annual_return']
                   for name in periods['candidate'] if name in periods['control'] and
                   _at(periods['candidate'][name], 'metrics', 'annual_return') is not None and
                   _at(periods['control'][name], 'metrics', 'annual_return') is not None}
    facts['period_annual_return_difference'] = {}
    for prefix in ('regime_', 'rolling_12m_', 'rolling_36m_'):
        rows = {name: value for name, value in differences.items() if name.startswith(prefix)}
        if rows:
            low, high = min(rows, key=rows.get), max(rows, key=rows.get)
            facts['period_annual_return_difference'][prefix.rstrip('_')] = {
                'windows': len(rows), 'candidate_higher': sum(value > 0 for value in rows.values()),
                'lowest': {low: rows[low]}, 'highest': {high: rows[high]},
                **({'all': rows} if prefix == 'regime_' else {})}
    pnl = metrics.get('pnl_difference_cny') or {}
    ordered = sorted(pnl.items(), key=lambda pair: pair[1])
    assets = {role: _at(periods[role], 'continuous', 'asset_pnl_cny') or {} for role in periods}
    def rows(pairs):
        return [{'asset': key, 'difference': value, 'candidate': assets['candidate'].get(key),
                 'control': assets['control'].get(key)} for key, value in pairs]
    facts['continuous_pnl_difference_cny'] = {'net': sum(pnl.values()) if pnl else None,
                                              'largest_shortfalls': rows(ordered[:ranked]),
                                              'largest_gains': rows(ordered[::-1][:ranked])}
    return facts


def collect_attempt(spec, deliveries, period, workspace):
    """Keep original failed or superseded attempts visible with their saved books."""
    from quant_research.continuity.delivery import inspect_accounts

    refs = [row['result_ref'] for row in deliveries if row.get('comparison_id') == spec['comparison_id']]
    require(refs, 'attempt has no registered delivery evidence')
    for ref in refs:
        result = read_json(verify_ref(ref, workspace))
        require(result.get('delivery_comparison_id') == spec['comparison_id'], 'attempt delivery identity differs')
    completed = Path(spec['result_path']).is_file()
    if completed:
        final_result(spec, workspace)
    return {'comparison_id': spec['comparison_id'], 'item_id': spec['item_id'], 'window': spec['window'],
            'recovery_of': spec.get('recovery_of'), 'delivery_refs': refs,
            'status': 'completed' if completed else 'blocked',
            'observed': inspect_accounts(spec, workspace=workspace, period_plan=period)}


def current_comparison(body, spec, store, *, cohort):
    """Read a session's active signed result while keeping the frozen comparison address intact."""
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.historical_replacement import read_active_replacement

    slots = body.get('service_supersessions', {})
    require(isinstance(slots, dict), 'invalid service supersession map')
    comparison_id = spec['comparison_id']
    delivery = [row for row in body['deliveries'] if row.get('comparison_id') == comparison_id
                and row['status'] == 'completed']
    if comparison_id not in slots:
        if store is not None:
            published = Path(store.archive_root) / 'quant_research' / 'research' / 'service-results'
            require(not any(Path((row.get('result_ref') or {}).get('path') or '.').is_relative_to(published)
                            for row in delivery), 'service result lacks active supersession')
        return None
    require(store is not None, 'service supersession requires the production archive')
    pointer = slots[comparison_id]
    require(delivery and isinstance(pointer, dict)
            and all(row.get('result_ref') == pointer.get('result_ref') for row in delivery),
            'active service result differs from completed deliveries')
    review = next((row['economic_review_ref'] for row in delivery if row.get('economic_review_ref')), None)
    result, current = read_active_replacement(
        pointer, result_ref=delivery[0]['result_ref'], comparison_id=comparison_id, lane=body['lane'],
        task_id=body['run_id'], original_plan_ref=spec['plan_ref'], original_review_ref=review, store=store)
    layer = result['service_supersession']
    span = {**spec['window'], 'initial_cash': spec['initial_cash'], 'sessions': len(spec['sessions'])}
    require(layer['original_comparison_sha256'] == canonical_hash(spec) and current['cohort'] == cohort
            and all(row == span for row in layer['cohorts'].values()),
            'active service result differs from the frozen comparison or cohort')
    return result, current


def collect_current_comparison(spec, result, current, pointer):
    """Expose signed role comparisons and the archive references for every current book."""
    layer, manifest = result['service_supersession'], current['manifest']
    return {'window': spec['window'], 'sessions': len(spec['sessions']), 'comparison_id': spec['comparison_id'],
            'result_ref': pointer['result_ref'], 'comparisons': manifest['evaluation']['comparisons'],
            'accounts': {name: {key: account[key] for key in (
                'account_id', 'original_account_id', 'role', 'scenario', 'manifest_ref', 'tables', 'verification_ref')}
                         for name, account in current['accounts'].items()},
            'qualification': current['qualification'], 'deployment_allowed': False,
            'original_qualification': layer['original_qualification'],
            'service_result': {'run_id': manifest['run_id'], 'environment': manifest['environment'],
                               'plan_sha256': manifest['plan_sha256'], 'artifact_ref': manifest['artifact_ref'],
                               'original_result_ref': current['original_result_ref'],
                               'qualification_source': current['qualification_source']}}


def _replacement_books(current):
    accounts = current['accounts']
    books = {}
    for role, account in accounts.items():
        book = {}
        for name, ref in account['tables'].items():
            raw = Path(ref['path']).read_bytes()
            require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
                    'signed replacement account table changed', role=role, table=name)
            frame = pd.read_parquet(BytesIO(raw))
            schema = account['table_schemas'][name]
            require(len(frame) == schema['rows'] and list(frame.columns) == schema['columns'],
                    'signed replacement account table schema differs', role=role, table=name)
            book[name] = frame
        books[role] = book
    return accounts, books


def collect_benchmark(spec, result, workspace):
    """A benchmark_trial_v1 campaign result, recomputed from its registered saved accounts.

    Every account's manifest and audit are checked, every comparison of the candidate with each
    benchmark and control, and with each actual Base account, is recomputed from the saved daily
    books and must equal the saved result. The facts keep the result's own names and units."""
    from quant_research.core.evaluation import session_returns
    refs = final_result(spec, workspace, result=result)
    require(set(refs) == set(spec['accounts']), 'saved result role inventory differs')
    cache = RunStore(Path(spec['account_root']))
    sessions = pd.DatetimeIndex(spec['sessions'])
    daily = {}
    for role, ref in refs.items():
        require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                ref['identity'] == spec['accounts'][role]['identity'], 'saved account identity differs')
        book, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        require(file_hash(cache.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'] and
                manifest['audit']['status'] == 'passed', 'saved account manifest or audit differs')
        daily[role] = session_returns(book['daily_equity'], sessions)
    variants = sorted({name.rsplit(':', 1)[1] for name in result['accounts'] if name.startswith('candidate:')})
    comparisons = {role: {variant: paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
                          for variant in variants}
                   for role in result['comparisons']}
    require(comparisons == result['comparisons'], 'saved benchmark comparisons differ from the saved accounts')
    base = {name: paired_metrics(daily[name.removeprefix('base:')], daily[name]) for name in result['base_accounts']}
    require(base == result['base_comparisons'], 'saved actual Base comparisons differ from the saved accounts')
    return {'window': spec['window'], 'sessions': len(sessions), 'comparison_id': spec['comparison_id'],
            'result_ref': reference(spec['result_path']), 'evaluator': 'benchmark_trial_v1',
            'judgment': result['judgment'], 'failed_checks': sorted(k for k, v in result['checks'].items() if not v),
            'annual_return_gap': {role: {variant: row['annual_return_gap'] for variant, row in rows.items()}
                                  for role, rows in comparisons.items()},
            'base_annual_return_gap': {name: row['annual_return_gap'] for name, row in base.items()},
            'inference': result['inference'], 'qualification_checks': result['qualification'].get('checks', {}),
            'evidence_gate': result.get('evidence_gate'), 'interventions': result['interventions']}


def collect_comparison(spec, period, workspace, *, cohort):
    """Resolve through the registered comparison, including reviewed recovery paths."""
    result_path = Path(spec['result_path'])
    result = read_json(result_path)
    plan = read_json(verify_ref(spec['plan_ref'], workspace))
    evaluator = plan.get('evaluation_spec', {}).get('evaluator')
    if evaluator in ('aer_descriptive_v1', 'fire_household_v1') or (
            evaluator == 'campaign_v1' and 'candidate:normal' in result['accounts']):
        return collect_provider_comparison(spec, result, plan, workspace)
    if 'judgment' in result:
        return collect_benchmark(spec, result, workspace)  # the benchmark_trial_v1 evaluator (skeleton 3b-3)
    refs = final_result(spec, workspace, result=result)
    require(set(refs) == set(spec['accounts']), 'saved result role inventory differs')
    cache = RunStore(Path(spec['account_root']))
    tables, manifests = {}, {}
    selected = {'candidate', 'control', 'reverse', 'random', 'financial', 'bank', 'direct_parent'}
    for role, ref in refs.items():
        require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                ref['identity'] == spec['accounts'][role]['identity'], 'saved account identity differs')
        book, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        manifest_path = cache.root/'accounts'/ref['account_id']/'manifest.json'
        require(file_hash(manifest_path) == ref['manifest_sha256'] and
                manifest['audit']['status'] == 'passed', 'saved account manifest or audit differs')
        if role in selected:
            tables[role], manifests[role] = book, manifest
    candidate, control = daily(tables['candidate']), daily(tables['control'])
    normal = paired_metrics(candidate, control)
    require(normal == result['comparison'], 'saved comparison metrics differ')
    source_card = read_json(Path(spec['plan_ref']['path']).parent.parent/'feasibility.json')
    data = {
        'window': spec['window'], 'sessions': len(candidate),
        'comparison_id': spec['comparison_id'], 'result_ref': reference(result_path),
        'normal': normal, 'scenario_base_comparisons': result['base_comparisons'],
        'controls': {role: paired_metrics(candidate, daily(book)) for role, book in tables.items()
                     if role not in ('candidate', 'control')},
        'interventions': result['interventions'], 'inference': result['inference'],
        'accounts': {}, 'period_analysis': {},
    }
    for role in ('candidate', 'control'):
        book, identity = tables[role], refs[role]['identity']
        data['accounts'][role] = {
            **account_metrics(book, identity),
            'full_N_status': manifests[role]['audit']['status'],
            'actual_implementation': manifests[role]['audit'].get('implementation'),
        }
        data['period_analysis'][role] = analyze(book, identity, period)
    data['activity'] = {
        'observed_nonconstant_score_cross_sections_full_history': source_card['effective_events'],
        'source_unit': source_card['publication_frequency'],
        'cohort_target_interventions': result['interventions'],
        'candidate_fills': data['accounts']['candidate']['filled_rows'],
        'candidate_fill_days': data['accounts']['candidate']['days_with_fills'],
        'nonzero_return_difference_days': int(candidate.ne(control).sum()),
        'return_difference_count_rule': 'Exact stored daily-return inequality, diagnostic only; not independent events or a power test',
        'power': 'not computed',
    }
    data['exposure_difference'] = compare_summaries(
        data['accounts']['candidate']['summary'], data['accounts']['control']['summary'])
    candidate_pnl = data['period_analysis']['candidate']['periods']['continuous']['asset_pnl_cny']
    control_pnl = data['period_analysis']['control']['periods']['continuous']['asset_pnl_cny']
    data['pnl_difference_cny'] = {key: candidate_pnl.get(key, 0.)-control_pnl.get(key, 0.)
                                  for key in sorted(set(candidate_pnl) | set(control_pnl))}
    data['pnl_reconciliation'] = 'existing period_coverage.analyze verifies per-day original NAV including noncash transfers and segregated claims; differences are descriptive, not causal estimates'
    first = refs['candidate']['audit']['implementation']['first_execution']
    mask = candidate.index >= pd.Timestamp(first)
    data['new_rule_comparison'] = paired_metrics(candidate[mask], control[mask])
    data['first_execution'] = first
    variance = np.var(control, ddof=1)
    data['base_beta_descriptive'] = float(np.cov(candidate, control, ddof=1)[0, 1]/variance) if variance > 0 else None
    if cohort == 'continuous':
        cut = candidate.index[-1]-pd.DateOffset(years=2)
        mask = candidate.index >= cut
        data['recent_2y'] = paired_metrics(candidate[mask], control[mask])
        data['recent_2y_start'] = str(candidate[mask].index[0].date())
        data['fixed_original_splits'] = {}
        splits = [('2017_2019', candidate.index.year <= 2019),
                  ('2020_2022', (candidate.index.year >= 2020) & (candidate.index.year <= 2022)),
                  ('2023_end', candidate.index.year >= 2023)]
        for name, mask in splits:
            data['fixed_original_splits'][name] = paired_metrics(candidate[mask], control[mask]) if mask.sum() >= 2 else {
                'status': 'unavailable', 'annual_return_gap': None,
                'reason': 'No original2017-2019 book in this frozen2020+cohort; never replace missing history by zero.'}
    return data


def saved_books(spec, workspace, *, result=None):
    """Verify every role and all its tables before exposing evidence to a collector."""
    refs = final_result(spec, workspace, result=result)
    require(set(refs) == set(spec['accounts']), 'saved result role inventory differs')
    cache = RunStore(Path(spec['account_root']))
    books = {}
    for role, ref in refs.items():
        require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                ref['identity'] == spec['accounts'][role]['identity'], 'saved account identity differs')
        books[role], manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        require(file_hash(cache.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'] and
                manifest['audit']['status'] == 'passed', 'saved account manifest or audit differs')
    return refs, books


def collect_provider_comparison(spec, result, plan, workspace):
    """Re-run the declared pure evaluator on verified books; never replay an account."""
    from quant_research.adapters.storage import json_value
    from quant_research.continuity.provider_campaign import ProviderCampaign
    from quant_research.core.evaluation import CAMPAIGN_EVALUATORS

    refs, books = saved_books(spec, workspace, result=result)
    frozen = read_json(Path(spec['plan_ref']['path']).parent.parent/'request.json')
    adapter = ProviderCampaign(frozen['providers'], frozen['request'], workspace,
        evaluation_spec=plan['evaluation_spec'], trial_kind=plan['evaluation_inputs']['trial_kind'])
    require(json_value(adapter.evaluation_identity) == plan['evaluation_inputs'],
            'collection providers differ from the registered evaluation inputs')
    actual = CAMPAIGN_EVALUATORS[plan['evaluation_spec']['evaluator']]({
        'accounts': {role: books[role] for role in result['accounts']},
        'interventions': result['interventions'], 'comparison_protocol': plan.get('comparison_protocol'),
        'implementation_check': adapter.prepared['candidate']['details'].get('_implementation_check', {}),
        'stateful': False, 'fire': adapter.is_fire,
        'base_daily': {role: books[role] for role in result['base_accounts']},
        'context': adapter.evaluation_context(refs, spec['account_root'])})
    require(all(json_value(value) == result.get(key) for key, value in actual.items()),
            'saved lane evaluation differs from verified accounts and frozen request')
    return {'window': spec['window'], 'sessions': len(spec['sessions']),
            'comparison_id': spec['comparison_id'], 'result_ref': reference(spec['result_path']),
            'evaluator': plan['evaluation_spec']['evaluator'], 'interventions': result['interventions'],
            'evidence_gate': result.get('evidence_gate'), **json_value(actual)}


def collect_annual_evidence(rows, workspace, *, current_comparisons=None):
    """The frozen annual rule judges verified books, alongside the descriptive cohort facts."""
    from quant_research.core.cohort_evaluation import annual_benchmark_v1
    from quant_research.core.evaluation import session_returns
    from quant_research.core.experiment import canonical_hash
    output = {}
    for (item, cohort), spec in rows.items():
        plan = read_json(verify_ref(spec['plan_ref'], workspace))
        config = plan.get('delivery_contract', {}).get('base_provider', {}).get('config', {})
        if 'manifest_ref' not in config:
            continue
        manifest = read_json(verify_ref(config['manifest_ref'], workspace))
        rule = manifest['items'][item].get('pooled_evaluation')
        if not rule:
            continue
        group = output.setdefault(item, {'rule': rule, 'cohorts': {}, 'qualifications': {},
                                       'mandate': None, 'variants': None, 'roles': None,
                                       'normal_books': {}, 'audits': {}, 'initial_cash': None})
        require(group['rule'] == rule, 'annual evaluation changed across cohorts')
        frozen = read_json(Path(spec['plan_ref']['path']).parent.parent/'request.json')
        mandate = frozen['request']['mandate']
        require(canonical_hash(mandate) == plan['evaluation_inputs']['mandate_sha256'] and
                frozen['request']['experiment'] in plan['experiments'] and
                frozen['request']['window'] == spec['window'] and
                {role: canonical_hash(provider) for role, provider in frozen['providers'].items()} ==
                plan['evaluation_inputs']['providers'], 'annual request differs from its registered evaluation identity')
        # Provider refs vary by cohort; financial policy must not.
        policy = {k: mandate[k] for k in ('statistics', 'criteria')}
        require(group['mandate'] is None or group['mandate'] == policy,
                'annual financial policy changed across cohorts')
        group['mandate'] = policy
        capital = frozen['request']['execution']['initial_cash']
        require(group['initial_cash'] is None or group['initial_cash'] == capital, 'annual capital changed')
        group['initial_cash'] = capital
        for key in ('variants', 'roles'):
            value = plan['evaluation_inputs'][key]
            require(group[key] is None or group[key] == value, 'annual role/scenario matrix changed')
            group[key] = value
        current = (current_comparisons or {}).get((item, cohort))
        if current is None:
            result = read_json(spec['result_path'])
            refs, books = saved_books(spec, workspace, result=result)
        else:
            _, signed = current
            result = signed['original']
            refs, books = _replacement_books(signed)
        sessions = pd.DatetimeIndex(spec['sessions'])
        group['cohorts'][cohort] = {role: session_returns(book['daily_equity'], sessions)
                                    for role, book in books.items()}
        group['qualifications'][cohort] = result['qualification']
        group['normal_books'][cohort] = {role: book for role, book in books.items()
                                         if role.endswith(':normal') and not role.startswith('base:')}
        group['audits'][cohort] = {role: ref['audit'] for role, ref in refs.items()}
    from .trend_qualification import qualify_annual
    results = {}
    for item, row in output.items():
        results[item] = annual_benchmark_v1(row['cohorts'], annual_names=row['rule']['annual_cohorts'],
            continuous_name=row['rule']['continuous_cohort'], mandate=row['mandate'], variants=row['variants'],
            roles=row['roles'], qualifications=row['qualifications'],
            qualify=lambda comparisons: qualify_annual(
                {name: row['normal_books'][name] for name in
                 (*row['rule']['annual_cohorts'], row['rule']['continuous_cohort'])}, mandate=row['mandate'],
                comparisons=comparisons, audits_by_cohort={name: row['audits'][name] for name in
                    (*row['rule']['annual_cohorts'], row['rule']['continuous_cohort'])}, initial_cash=row['initial_cash'],
                continuous_name=row['rule']['continuous_cohort']))
    return results
