"""Public FSTA batch operations over the existing research task and native runner."""
from copy import deepcopy
from pathlib import Path
import gc
import sys
import time

from quant_research.adapters.storage import RunStore, file_hash, read_json
from quant_research.continuity import session
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.continuity.execution import prepare
from quant_research.continuity.period_coverage import cohorts, load_plan
from quant_research.runner import run_campaign
from quant_research_signal_runtime.provider import LANE, reference
from quant_research_signal_runtime.reporting import source_observation


def task(ledger, run_id):
    if getattr(ledger, 'store', None):
        body, _ = ledger.store.get('research_session', ledger.central_lane+'/'+run_id)
    else:
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
    require(body['run_id'] == run_id and body['lane'] == LANE, 'batch task identity differs')
    return session.materialize_session_body(body, ledger.workspace)


def period_windows(body, workspace):
    period, _ = load_plan(body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
    windows = {name: {'start': days[0], 'end': days[-1]} for name, days in cohorts(period).items()}
    return period, windows


def _research_paths(ledger, body, paths):
    if getattr(ledger, 'store', None):
        from quant_research.core.nas_paths import resolved_nas_unc
        root = resolved_nas_unc(ledger.store.archive_root/'quant_research'/'research'/body['run_id'])
        require(root is not None, 'research archive must resolve to NAS')
        for value in paths:
            path = resolved_nas_unc(value)
            require(path is not None and path != root and path.is_relative_to(root),
                    'batch output must belong to its NAS research task')


def _verify_task_release(ledger):
    if getattr(ledger, 'store', None):
        from quant_research_signal_runtime.release import verify_release, runtime_paths
        mandate = ledger.mandate(ledger.status()['state'])
        provider = mandate['benchmarks'][mandate['target']]
        packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
        return verify_release(packet.get('source_release', {}), ledger.workspace,
                              required_paths=runtime_paths(ledger.workspace),
                              entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))


def comparisons(body, windows, item_ids):
    """One registered terminal attempt per item/window, following recovery links."""
    rows = [row for row in body.get('comparisons', []) if row.get('item_id') in item_ids]
    replaced = {row['recovery_of'] for row in rows if row.get('recovery_of')}
    result = {}
    for item in item_ids:
        for cohort, window in windows.items():
            attempts = [row for row in rows if row['item_id'] == item and row['window'] == window]
            leaves = [row for row in attempts if row['comparison_id'] not in replaced]
            require(len(leaves) <= 1, 'ambiguous registered cohort attempts', item=item, cohort=cohort)
            result[item, cohort] = leaves[0] if leaves else None
    require(all(row['window'] in windows.values() for row in rows), 'comparison outside frozen period matrix')
    return result


def _completed(spec, workspace):
    if spec is None or not Path(spec['result_path']).is_file():
        return False
    from quant_research.continuity.campaign_delivery import final_result
    refs = final_result(spec, workspace)
    require(set(refs) == set(spec['accounts']), 'completed campaign role inventory differs')
    cache = RunStore(Path(spec['account_root']))
    for role, ref in refs.items():
        require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                ref['identity'] == spec['accounts'][role]['identity'], 'completed account identity differs')
        _, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        require(file_hash(cache.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'] and
                manifest['audit']['status'] == 'passed', 'completed account audit or manifest changed')
    return True


def inspect_batch(ledger, *, run_id, item_ids=None):
    body = task(ledger, run_id)
    period, windows = period_windows(body, ledger.workspace)
    items = item_ids or period.get('strategy_ids') or list(dict.fromkeys(
        row['item_id'] for row in body.get('comparisons', []) if row.get('kind') == 'campaign'))
    require(items and len(set(items)) == len(items), 'distinct batch items required')
    rows, accounts = [], set()
    for (item, cohort), spec in comparisons(body, windows, items).items():
        completed = _completed(spec, ledger.workspace)
        ids = {role: row['account_id'] for role, row in spec['accounts'].items()} if spec else {}
        accounts.update(ids.values())
        rows.append({'item_id': item, 'cohort': cohort, 'window': windows[cohort],
                     'status': 'completed' if completed else 'pending',
                     'comparison_id': spec['comparison_id'] if spec else None,
                     'result_ref': reference(spec['result_path']) if completed else None,
                     'account_ids': ids,
                     'recovery_of': spec.get('recovery_of') if spec else None})
    return {'run_id': run_id, 'task_status': body['status'], 'period_plan_ref': body['period_plan_ref'],
            'rows': rows, 'unique_accounts': len(accounts), 'account_replays': 0}


def assemble_batch_market(ledger, *, run_id, input_ref, output):
    """Materialize an explicitly reviewed source scope before freezing its provider."""
    from quant_research_signal_runtime.market import assemble_market
    from quant_research_signal_runtime.release import freeze_release, runtime_paths

    body = task(ledger, run_id)
    require(body['status'] == 'active', 'source assembly needs an active task')
    _research_paths(ledger, body, [output])
    release = freeze_release(ledger.workspace, runtime_paths(ledger.workspace))
    result = assemble_market(read_json(verify_ref(input_ref, ledger.workspace)), output)
    RunStore(Path(output)).freeze('source-release.json', release)
    return result


def freeze_batch(ledger, *, run_id, input_ref, destination):
    """Freeze declarative specs and committed dependencies before generating targets."""
    from quant_research_signal_runtime import adapter, provider
    from quant_research_signal_runtime.release import freeze_release, runtime_paths
    from quant_research_signals.model import SignalSpec
    import sys

    body = task(ledger, run_id)
    require(body['status'] == 'active', 'freeze a batch in its active research task')
    config = read_json(verify_ref(input_ref, ledger.workspace))
    require(set(config['base_metadata']) <= {'strategy_id', 'reference_refs'},
            'Base metadata cannot override frozen executable dependencies')
    require(set(config['base_config']) <= {'item_id', 'role', 'match_experiment'} and
            config['base_config'].get('role') == 'control' and config['base_config'].get('match_experiment') is True,
            'Base configuration must bind the actual control and candidate Source')
    _research_paths(ledger, body, [destination, config['output_root'], config['account_cache']])
    period, windows = period_windows(body, ledger.workspace)
    selected = config['item_ids']
    require(selected and len(selected) == len(set(selected)) and
            (not period.get('strategy_ids') or set(selected) == set(period['strategy_ids'])),
            'batch items differ from frozen period denominator')
    from quant_research.adapters.admission import assess_feasibility
    for item in selected:
        card = read_json(verify_ref(config['feasibility_refs'][item], ledger.workspace))
        checking = dict(card)
        if checking.get('decision') == 'proceed_historical' and checking.get('effective_events') is None:
            checking['decision'] = 'bounded_probe'
        assess_feasibility(checking, workspace=ledger.workspace)
    view = adapter.read_inputs(config['references'], config['formats'], config['limitations'])
    binding = adapter.specification_identity(view, shared_preparation=True)
    specs = []
    for declaration in config['specifications']:
        declaration = dict(declaration)
        declaration['mechanism'] = provider._function(declaration['mechanism'])
        declaration['preparation'] = provider._function(declaration.get('preparation'))
        specs.append(SignalSpec(**declaration, **binding))
    require(set(selected) <= {spec.definition['item_id'] for spec in specs}, 'missing candidate specification')
    paths = runtime_paths(ledger.workspace) | {Path(sys.modules[name].__file__) for name in binding['code_files']}
    release = freeze_release(ledger.workspace, paths)
    root = Path(destination)
    require(not root.exists(), 'batch destination already exists')
    market_ref = config.get('market_ref')
    if market_ref is not None and 'bytes' not in market_ref:
        market_ref = provider.reference(verify_ref(market_ref, ledger.workspace))
    frozen = provider.freeze(specs, view, snapshot_root=config['snapshot_root'], scope=config['scope'],
                             destination=root/'provider', source_refs=config['source_refs'],
                             cohorts=windows, required_instruments=config.get('required_instruments', ()),
                             market_ref=market_ref, source_release=release)
    frozen['config'].update(config['base_config'])
    frozen.update(config['base_metadata'])
    store = RunStore(root)
    store.freeze('provider.json', frozen)
    plan = {'run_id': run_id, 'lane': LANE, 'item_ids': selected,
            'provider_ref': reference(root/'provider.json'), 'period_plan_ref': body['period_plan_ref'],
            'input_ref': input_ref, 'source_release': release,
            'feasibility_refs': config['feasibility_refs'],
            'output_root': config['output_root'], 'account_cache': config['account_cache']}
    store.freeze('batch.json', plan)
    return {'plan_ref': reference(root/'batch.json'), 'provider_ref': reference(root/'provider.json')}


def validate_batch(ledger, *, plan_ref, request_ref, output, reference_root, reference_account, cost=1., delay=1):
    """Validate the frozen Base through the existing seven-step account delivery."""
    from quant_research.continuity.representative import validate_delivery
    from quant_research.core.experiment import canonical_hash
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    from quant_research_signal_runtime.observation import Guard

    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    body = task(ledger, plan['run_id'])
    _research_paths(ledger, body, [output])
    require(body['status'] == 'active' or (Path(output)/'representative.json').is_file(),
            'closed task cannot acquire a new representative account')
    provider = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    request = read_json(verify_ref(request_ref, ledger.workspace))
    require(provider['config']['role'] == 'control', 'representative must use the frozen Base')
    require(reference_account['identity'].get('account_window') == request['window'] and
            reference_account['identity']['initial_cash'] == request['execution']['initial_cash'],
            'representative reference cohort or capital differs from the request')
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    market = read_json(verify_ref(packet['market_ref'], ledger.workspace))
    item = request.get('experiment', {}).get('item_id', provider['config'].get('item_id'))
    matches = [row for row in market['cohorts'].values() if row['window'] == request['window']]
    require(len(matches) == 1 and item in matches[0]['locked_source_refs'],
            'representative definition lacks its exact market scope')
    require(reference_account['identity']['sources']['locked_valuation_source'] ==
            matches[0]['locked_source_refs'][item]['sha256'],
            'representative reference uses a different definition-scoped source')
    verify_release(plan['source_release'], ledger.workspace, required_paths=runtime_paths(ledger.workspace),
                   entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
    Guard(provider).install()
    with session.session_scope(ledger):
        return validate_delivery(lambda: prepare(provider, request, ledger.workspace, role='base'),
            root=output, reference_root=reference_root, reference_account=reference_account,
            cost=cost, delay=delay, store=ledger.store,
            computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
            bindings={'provider': plan['provider_ref'], 'request': request_ref})


def run_batch(ledger, *, plan_ref, item_ids=None):
    """Continue registered native campaigns and preserve their success records."""
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    from quant_research_signal_runtime.observation import Guard, observe_process
    import uuid

    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    body = task(ledger, plan['run_id'])
    _research_paths(ledger, body, [plan['output_root'], plan['account_cache']])
    _, windows = period_windows(body, ledger.workspace)
    require(plan['period_plan_ref'] == body['period_plan_ref'], 'batch period identity differs')
    selected = item_ids or plan['item_ids']
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(plan['item_ids']),
            'unknown or repeated batch selection')
    provider = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    require(packet['cohorts'] == windows, 'provider lacks the complete frozen cohorts')
    definitions = {entry['definition']['item_id']: entry['definition'] for entry in packet['specifications']}
    require(set(plan['item_ids']) <= set(definitions), 'batch candidate missing from provider')
    matrix = comparisons(body, windows, selected)
    pending, registered = [], 0
    delivered = {row['item_id']: row for row in body.get('deliveries', [])}
    for key, spec in matrix.items():
        if spec is not None:
            original_plan = read_json(verify_ref(spec['plan_ref'], ledger.workspace))
            original_definitions = {row['item_id']: row for row in original_plan['experiments']}
            require(original_definitions.get(key[0]) == definitions[key[0]],
                    'registered batch definition differs from requested definition', item=key[0])
            require(original_plan['delivery_contract']['base_provider'] == provider,
                    'registered batch provider differs from requested provider', item=key[0])
        if not _completed(spec, ledger.workspace):
            pending.append(key)
            continue
        prior = delivered.get(spec['comparison_id'])
        if prior is not None:
            require(prior['status'] == 'completed' and
                    prior['result_ref']['sha256'] == file_hash(spec['result_path']),
                    'registered campaign delivery differs from saved result')
            continue
        require(body['status'] == 'active', 'closed task lacks its campaign delivery')
        verify_release(plan['source_release'], ledger.workspace, required_paths=runtime_paths(ledger.workspace),
                       entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
        original_plan = read_json(verify_ref(spec['plan_ref'], ledger.workspace))
        classification = original_plan['feasibility'][key[0]]['classification']
        session.record_delivery(ledger, item_id=spec['comparison_id'], comparison_id=spec['comparison_id'],
                                classification=classification, status='completed',
                                result_ref=reference(spec['result_path']))
        registered += 1
    if not pending:
        return {'run_id': body['run_id'], 'status': 'completed', 'dispatched_cohorts': 0,
                'registered_cohorts': registered}
    require(body['status'] == 'active', 'closed task has incomplete batch accounts')
    state = ledger.status()['state']
    ledger._preflight(state)
    mandate = ledger.mandate(state)
    require(mandate['benchmarks'][mandate['target']] == provider, 'batch provider differs from true Base')
    guard = Guard(provider)
    guard.install()
    observation_path = Path(plan['output_root'])/'observations'/(uuid.uuid4().hex+'.json')
    with session.session_scope(ledger), observe_process(output=observation_path) as measured:
        for item, cohort in pending:
            verify_release(plan['source_release'], ledger.workspace, required_paths=runtime_paths(ledger.workspace),
                           entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
            spec = matrix[item, cohort]
            root = Path(spec['plan_ref']['path']).parent.parent if spec else Path(plan['output_root'])/item/cohort
            candidate = deepcopy(provider)
            candidate['config'].update(item_id=item, role='candidate', cohort=cohort)
            candidate['config'].pop('match_experiment', None)
            request = {'lane': LANE, 'window': windows[cohort], 'execution': mandate['execution'],
                       'constraints': mandate['constraints'], 'mandate': mandate, 'runtime': runtime_identity(),
                       'experiment': definitions[item], 'implementation_checks': True,
                       'require_dependency_modules': True}
            card = read_json(verify_ref(plan['feasibility_refs'][item], ledger.workspace))
            store = RunStore(root)
            store.freeze('request.json', {'provider': candidate, 'request': request})
            prepared = prepare(candidate, request, ledger.workspace, role='candidate')
            observation = source_observation(prepared)
            events = observation['full_history_distinct_nonconstant_source_formations']
            require(card.get('effective_events') in (None, events), 'declared source observation count differs')
            card = {**card, 'effective_events': events}
            # Preparation times vary across retries. Keep each probe as separate evidence.
            store.freeze('probe-'+uuid.uuid4().hex+'.json', observation)
            store.freeze('feasibility.json', card)
            original_plan = read_json(verify_ref(spec['plan_ref'], ledger.workspace)) if spec else {}
            recovery = original_plan.get('execution_recovery_ref')
            recovery_options = {'execution_recovery_ref': recovery} if recovery else {}
            run_campaign(prepared['adapter'], root, feasibility={item: card},
                         account_cache=plan['account_cache'], **recovery_options)
            require(not measured['observation_errors'] and
                    measured['peak_process_tree_rss_bytes'] <= packet['scope']['process_tree_rss_bytes'],
                    'batch process tree exceeded frozen resource budget')
            del prepared
            gc.collect()
    return {'run_id': body['run_id'], 'status': 'completed', 'dispatched_cohorts': len(pending),
            'measurement': measured, 'old_tools_executions': len(guard.rejected)}


def collect_batch(ledger, *, run_id, output, item_ids=None):
    from quant_research_signal_runtime.reporting import collect_comparison, collect_attempt

    body = task(ledger, run_id)
    if getattr(ledger, 'store', None):
        from quant_research.core.nas_paths import resolved_nas_unc
        destination = resolved_nas_unc(output)
        archive = resolved_nas_unc(ledger.store.archive_root/'quant_research')
        require(destination is not None and archive is not None, 'metric output must resolve to NAS')
        if destination.is_relative_to(archive/'research'/run_id):
            _verify_task_release(ledger)
        else:
            require(destination.is_relative_to(archive/'tests'), 'metric output leaves research and engineering roots')
    period, windows = period_windows(body, ledger.workspace)
    known = period.get('strategy_ids') or list(dict.fromkeys(
        row['item_id'] for row in body.get('comparisons', []) if row.get('kind') == 'campaign'))
    selected = item_ids or known
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(known),
            'unknown or repeated metric selection')
    rows = comparisons(body, windows, selected)
    result = {'run_id': run_id, 'period_plan_ref': body['period_plan_ref'], 'items': {}, 'prior_attempts': []}
    started = time.perf_counter()
    for (item, cohort), spec in rows.items():
        require(spec is not None, 'cannot collect missing cohort', item=item, cohort=cohort)
        if Path(spec['result_path']).is_file():
            metrics = collect_comparison(spec, period, ledger.workspace, cohort=cohort)
        else:
            metrics = collect_attempt(spec, body['deliveries'], period, ledger.workspace)
        result['items'].setdefault(item, {})[cohort] = metrics
    terminal_ids = {spec['comparison_id'] for spec in rows.values()}
    for spec in body.get('comparisons', []):
        if spec.get('item_id') in selected and spec['comparison_id'] not in terminal_ids:
            result['prior_attempts'].append(collect_attempt(spec, body['deliveries'], period, ledger.workspace))
    seconds = time.perf_counter()-started
    path = Path(output)
    reused = path.is_file()
    if reused:
        previous = read_json(path)
        expected = {key: value for key, value in previous.items() if key != 'seconds'}
        # Older collections had no superseded-attempt inventory.
        expected.setdefault('prior_attempts', [])
        require(expected == result, 'saved batch collection differs from current evidence')
        return {'result_ref': reference(path), 'items': len(selected), 'cohorts': len(rows),
                'seconds': seconds, 'reused': True}
    result['seconds'] = seconds
    RunStore(path.parent).freeze(path.name, result)
    return {'result_ref': reference(path), 'items': len(selected), 'cohorts': len(rows),
            'seconds': seconds, 'reused': False}


def _review_delivery_id(entry):
    status = entry.get('status', 'completed')
    require(status in ('completed', 'blocked'), 'invalid review delivery status')
    suffix = ':blocked' if status == 'blocked' else ''
    return entry['comparison_id']+':economic-review'+suffix


def register_reviews(ledger, *, run_id, input_ref):
    """Register researcher-written analyses through the original economic review API."""
    body = task(ledger, run_id)
    request = read_json(verify_ref(input_ref, ledger.workspace))
    require(request['run_id'] == run_id, 'review input belongs to another task')
    require(request['reviews'] and len({_review_delivery_id(row) for row in request['reviews']}) == len(request['reviews']),
            'review selection must contain distinct comparison statuses')
    registered = {row['item_id']: row for row in body.get('deliveries', [])}
    if any(_review_delivery_id(entry) not in registered for entry in request['reviews']):
        _research_paths(ledger, body, [entry['output'] for entry in request['reviews']])
        _verify_task_release(ledger)
    if request.get('report_path'):
        lines = ['# '+request['title'], '', request['introduction'], '']
        for entry in request['reviews']:
            lines.extend(['## '+entry['label'], ''])
            for field, value in entry['analysis'].items():
                lines.extend(['### '+field, '', value, ''])
            lines.extend(['账户结果 SHA '+entry['result_ref']['sha256'], ''])
        text = '\n'.join(lines)
        report = Path(request['report_path'])
        if report.exists():
            require(report.read_text(encoding='utf-8') == text, 'frozen research report changed')
        else:
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(text, encoding='utf-8')
        for entry in request['reviews']:
            require('report_ref' not in entry, 'choose one explicit report source')
            entry['report_ref'] = reference(report)
    proposals = []
    for entry in request['reviews']:
        identifier = _review_delivery_id(entry)
        status = entry.get('status', 'completed')
        previous = registered.get(identifier)
        if previous:
            require(previous['result_ref'] == entry['result_ref'] and
                    previous['classification'] == entry['classification'] and previous['status'] == status,
                    'reviewed delivery input changed')
            old_review = read_json(verify_ref(previous['economic_review_ref'], ledger.workspace))
            require(old_review['analysis'] == entry['analysis'] and old_review['report_ref'] == entry['report_ref'] and
                    old_review['evidence_refs'] == entry['evidence_refs'],
                    'registered economic review changed')
            continue
        require(body['status'] == 'active', 'completed task cannot acquire new reviews')
        review = session.economic_review(
            ledger, comparison_id=entry['comparison_id'], report_ref=entry['report_ref'],
            analysis=entry['analysis'], evidence_refs=entry['evidence_refs'], output=entry['output'])
        proposals.append({'item_id': identifier, 'comparison_id': entry['comparison_id'],
                          'classification': entry['classification'], 'status': status,
                          'result_ref': entry['result_ref'], 'economic_review_ref': review})
    rows = session.record_deliveries(ledger, deliveries=proposals) if proposals else []
    return {'run_id': run_id, 'registered': len(rows), 'reused': len(request['reviews'])-len(rows)}


def review_template(ledger, *, run_id, collection_ref, output_root, destination, item_ids=None, report_path=None):
    """Write a batch-review draft from registered results; researchers write every analysis section.

    Identities, classifications, result and evidence references come from the
    task and the saved collection. Analysis stays empty, so batch-review rejects
    an unedited draft. Superseded attempts are counted for a separate blocked review.
    """
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.delivery import ANALYSIS_FIELDS

    body = task(ledger, run_id)
    _research_paths(ledger, body, [output_root, destination])
    _, windows = period_windows(body, ledger.workspace)
    collection = read_json(verify_ref(collection_ref, ledger.workspace))
    require(collection['run_id'] == run_id and collection['period_plan_ref'] == body['period_plan_ref'],
            'collection belongs to another task or period plan')
    selected = item_ids or list(collection['items'])
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(collection['items']),
            'review draft items must be distinct collected items')
    delivered = {row['item_id']: row for row in body.get('deliveries', [])}
    reviews = []
    for (item, cohort), spec in comparisons(body, windows, selected).items():
        require(spec is not None and Path(spec['result_path']).is_file(),
                'cannot draft a review for a missing or incomplete cohort', item=item, cohort=cohort)
        metrics = collection['items'][item].get(cohort)
        require(metrics is not None and metrics['comparison_id'] == spec['comparison_id'],
                'collection lacks the registered comparison', item=item, cohort=cohort)
        result_ref = reference(spec['result_path'])
        require(metrics['result_ref'] == result_ref, 'collected result differs from the saved result', item=item, cohort=cohort)
        campaign = delivered.get(spec['comparison_id'])
        require(campaign is not None and campaign['status'] == 'completed' and
                campaign['result_ref']['sha256'] == result_ref['sha256'],
                'register the completed campaign with batch-run before drafting its review', item=item, cohort=cohort)
        reviews.append({'label': f'{item} {cohort}', 'comparison_id': spec['comparison_id'], 'status': 'completed',
                        'classification': campaign['classification'], 'result_ref': result_ref,
                        'analysis': {field: '' for field in ANALYSIS_FIELDS}, 'evidence_refs': [collection_ref],
                        'output': str(Path(output_root)/item/cohort/'economic-review.json'),
                        'facts': {'window': metrics['window'], 'sessions': metrics['sessions'],
                                  'normal': metrics['normal']}})
    draft = {'run_id': run_id, 'reviews': reviews}
    if report_path is not None:
        draft.update(report_path=str(report_path), title='', introduction='')
    path = Path(destination)
    require(not path.exists(), 'review draft already exists; keep the researcher-edited file')
    write_json(path, draft)
    prior = [row for row in collection.get('prior_attempts', []) if row]
    return {'draft_ref': reference(path), 'reviews': len(reviews),
            'sections_to_write': len(reviews)*len(ANALYSIS_FIELDS), 'superseded_attempts': len(prior)}
