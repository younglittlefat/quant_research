"""Select the historical cohorts from the same projection used in the prior chat."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.ledger import _event_hash
from quant_research.core.experiment import canonical_hash

from .historical_replay import LEGACY_SCHEMA, SCHEMA, _load, logical_account


PRIOR_CHAT = '01a1800d-c6c2-7da0-b6d8-221ab52bcb1a'
PRIOR_SNAPSHOT = datetime.fromtimestamp(1795065153.149, timezone.utc)
PRIMARY_COUNTS = {'adaptive_etf_rotation': 11, 'bank_fire_cashflow': 52, 'trend_following': 42}
PRIMARY_CUTOFF_COUNTS = {'2026-09-30': 84, '2026-11-13': 3, '2026-11-16': 3, '2026-11-17': 15}
COHORTS = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
ANNUAL_WINDOWS = {
    'cash_start_2020': ('2020-01-02', '2020-12-31'),
    'cash_start_2021': ('2021-01-04', '2021-12-31'),
    'cash_start_2022': ('2022-01-04', '2022-12-30'),
    'cash_start_2023': ('2023-01-03', '2023-12-29'),
    'cash_start_2024': ('2024-01-02', '2024-12-31'),
    'cash_start_2025': ('2025-01-02', '2025-12-31'),
}
NAMED_ENGINEERING_ITEMS = {
    *(f'E53-{n:02}' for n in (1, 2, 3, 4, 5, 6, 7, 8, 13, 15)),
    *(f'FSTA02-{n:02}' for n in (1, 2, 3, 4, 6, 8, 10, 11, 13, 15)),
    *(f'FSTA{round_no:02}-{n:02}' for round_no in (5, 8, 9) for n in range(1, 6)),
}
SELECTED_AER_GAPS = {
    'AER245-05': {'cash_start_2020': 'original_required_candidate_inputs_unavailable'},
    'AER254-03': {'cash_start_2020': 'original_required_candidate_inputs_unavailable'},
    'AER253-04': {'cash_start_2020': 'original_required_candidate_inputs_unavailable',
                  'cash_start_2023': 'original_required_gold_participation_failed'},
}


def _periods(rows):
    continuous = sorted((row for row in rows if row['cohort'] == 'continuous' and row['start'] == '2020-01-02'),
                        key=lambda row: (row['end'], row['started_at'], row['comparison_id']), reverse=True)
    for whole in continuous:
        required = {**ANNUAL_WINDOWS, 'cash_start_2026': ('2026-01-05', whole['end'])}
        cycles = {'continuous': whole}
        for cohort, (start, end) in required.items():
            matches = [row for row in rows if row['cohort'] == cohort and (row['start'], row['end']) == (start, end)
                       and row['initial_cash'] == whole['initial_cash']]
            if matches:
                cycles[cohort] = max(matches, key=lambda row: (row['started_at'], row['comparison_id']))
        if set(cycles) == set(COHORTS):
            return cycles
    return {}


def _cell(row):
    keys = ('lane', 'run_id', 'started_at', 'record_key', 'revision', 'candidate_id', 'item_id', 'trial_id',
            'comparison_id', 'kind', 'cohort', 'start', 'end', 'initial_cash', 'account_root',
            'plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref')
    return {key: row.get(key) for key in keys}


def build_historical_inventory(snapshot, *, require_prior_counts=True):
    """Freeze one coherent eight-period set per economic definition and retain prior partial results."""
    require(not snapshot['source']['errors'], 'historical authority projection has source errors')
    by_strategy = defaultdict(list)
    for row in snapshot['comparisons']:
        if (row['cohort'] in COHORTS and row['status'] == 'completed' and row['economic_review']
                and row['started_at'] and datetime.fromisoformat(row['started_at']) <= PRIOR_SNAPSHOT
                and row['end'] <= '2026-11-17'):
            by_strategy[row['lane'], row['candidate_id']].append(row)
    definitions, partial = [], []
    for strategy in snapshot['strategies']:
        key = strategy['lane'], strategy['id']
        rows = by_strategy[key]
        periods = _periods(rows) if strategy['full_period_coverage'] else {}
        if periods:
            definitions.append({'lane': key[0], 'candidate_id': key[1], 'item_id': strategy['item_id'],
                'scope': 'prior_three_lane_census' if key[0] in PRIMARY_COUNTS else 'additional_registered_full_periods',
                'cutoff': periods['continuous']['end'], 'periods': [_cell(periods[cohort]) for cohort in COHORTS]})
        elif 'EMN42-B1' in strategy.get('aliases', []) or any(row['item_id'] == 'EMN42-B1' for row in rows):
            annual = [row for row in rows if row['run_id'] == 'research-legacy-top10-emn-20261115'
                      and row['cohort'] != 'continuous' and row['start'] >= '2020-01-02']
            if annual:
                partial.append({'lane': key[0], 'candidate_id': key[1], 'item_id': 'EMN42-B1',
                    'scope': 'prior_chat_reported_partial', 'missing': sorted(set(COHORTS) - {r['cohort'] for r in annual}),
                    'periods': [_cell(row) for row in sorted(annual, key=lambda row: row['cohort'])]})
    primary = [item for item in definitions if item['scope'] == 'prior_three_lane_census']
    if require_prior_counts:
        require(Counter(item['lane'] for item in primary) == PRIMARY_COUNTS
                and Counter(item['cutoff'] for item in primary) == PRIMARY_CUTOFF_COUNTS,
                'historical projection differs from the prior chat census')
    return {'schema': 'historical_standard_period_inventory_v1', 'source_chat': PRIOR_CHAT,
            'source_projection_revision': snapshot['source_revision'], 'source_snapshot_at': snapshot['generated_at'],
            'definitions': sorted(definitions, key=lambda item: (item['lane'], item['item_id'], item['candidate_id'])),
            'partial': partial}


def select_chat_inventory(inventory):
    """Select the archival census and the additional strategies named in the source conversation."""
    scoped, registered_only = [], []
    for item in inventory['definitions']:
        ids = {cell['item_id'] for cell in item['periods']}
        runs = {cell['run_id'] for cell in item['periods']}
        if item['scope'] == 'prior_three_lane_census':
            evidence = '01a1f237-ab8e-7e33-bcf2-a89944f6bdaa'
        elif item['item_id'] in NAMED_ENGINEERING_ITEMS:
            evidence = '01a19f3d-b5bf-7d83-b362-6366e6845825'
        elif ids and all(name.startswith('FSTA10-') for name in ids) and runs == {'research-fsta-signal-20261105'}:
            evidence = '01a1aeca-e588-7983-baa1-718c7a56dc34'
        elif ids and all(name.startswith('FSTA11-') for name in ids) and runs == {'research-fsta-workflow-20261106'}:
            evidence = '01a1aed9-4b94-7e11-bba7-a2e1a3e8604c'
        else:
            registered_only.append(item)
            continue
        scoped.append({**item, 'source_turn': evidence})
    partial = [{**item, 'source_turn': '01a1de8c-c377-7182-94f7-a9e10044a014'} for item in inventory['partial']]
    return {**inventory, 'definitions': scoped, 'partial': partial,
            'registered_only': [{k: item[k] for k in ('lane','item_id','candidate_id','cutoff')} for item in registered_only]}


def additional_chat_partials(snapshot, selected):
    """Retrieve the completed periods of separately reported partial strategies."""
    cutoff = '2026-09-30'
    windows = {**ANNUAL_WINDOWS, 'continuous': ('2020-01-02', cutoff), 'cash_start_2026': ('2026-01-05', cutoff)}
    enrolled = {(item['lane'], item['candidate_id']) for item in [*selected['definitions'], *selected['partial']]}
    rows = defaultdict(list)
    for row in snapshot['comparisons']:
        if (row['status'] == 'completed' and row['economic_review'] and row['cohort'] in windows
                and (row['start'], row['end']) == windows[row['cohort']]
                and row['started_at'] and datetime.fromisoformat(row['started_at']) <= PRIOR_SNAPSHOT):
            rows[row['lane'], row['candidate_id']].append(row)
    results = []
    for item in snapshot['strategies']:
        key = item['lane'], item['id']
        if key in enrolled:
            continue
        aliases = {item['item_id'], *item.get('aliases', [])}
        aer = aliases & SELECTED_AER_GAPS.keys()
        trend = {alias for alias in aliases if alias.startswith(('TREND60-', 'TREND61-'))
                 and '-REPAIR' not in alias} if item['lane'] == 'trend_following' else set()
        # Indicate all reported failures even when an older result reached a compute stage.
        if len(aer) == 1:
            name = aer.pop()
            gaps = SELECTED_AER_GAPS[name]
            turn = '01a1dd61-307c-7a72-b88f-fdbaf20e7f3c'
        elif trend and rows[key]:
            name = min(trend)
            gaps = {'cash_start_2020': 'original_required_63_session_source_history_unavailable',
                    'continuous': 'original_required_63_session_source_history_unavailable'}
            turn = '01a1cd64-3df0-7ee0-9aab-2c3be77beac6'
        else:
            continue
        periods = []
        for cohort in COHORTS:
            if cohort in gaps:
                continue
            candidates = [row for row in rows[key] if row['cohort'] == cohort]
            require(candidates, 'separately reported historical period was not recovered', item=name, cohort=cohort)
            periods.append(_cell(max(candidates, key=lambda row: (row['started_at'], row['comparison_id']))))
        require(len({row['initial_cash'] for row in periods}) == 1, 'partial strategy mixes historical funding', item=name)
        results.append({'lane': key[0], 'candidate_id': key[1], 'item_id': name, 'cutoff': cutoff,
            'scope': 'separately_reported_partial', 'source_turn': turn, 'missing': sorted(gaps),
            'gap_status': gaps, 'periods': periods})
    require({item['item_id'] for item in results if item['lane'] == 'adaptive_etf_rotation'} == set(SELECTED_AER_GAPS),
            'prior selected AER scope was not recovered')
    return sorted(results, key=lambda item: (item['lane'], item['item_id']))


def _ref(path):
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _complete_ref(ref, workspace):
    path = verify_ref(ref, workspace)
    size = path.stat().st_size
    require(ref.get('bytes', size) == size, 'registered historical reference size changed')
    return {**ref, 'bytes': size}


def classify_historical_cell(cell, workspace):
    """Resolve each registered comparison and produce an operator inventory, including legacy shapes."""
    workspace = Path(workspace).resolve(strict=True)
    refs = {key: _complete_ref(cell[key], workspace) for key in
            ('plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref')}
    plan, workload, result = (read_json(verify_ref(refs[key], workspace)) for key in
                              ('plan_ref', 'workload_ref', 'result_ref'))
    require(canonical_hash(plan) == workload['plan_id'] == result['plan_id']
            and cell['comparison_id'] == result['delivery_comparison_id']
            and cell['item_id'] == workload['item_id'] == result['item_id'],
            'registered historical comparison identity changed')
    native, base = workload['native_accounts'], workload['base_accounts']
    gold = {**result['accounts'], **result['base_accounts']}
    accounts = {**native, **base}
    jobs = {name: [role, cost, delay, withdrawal] for name, role, cost, delay, withdrawal in plan['account_jobs']}
    require(set(accounts) == set(gold) and set(jobs) == set(native), 'historical role and account inventory changed')
    rows = []
    for name, ref in accounts.items():
        expected = gold[name]
        aid, identity = ref['account_id'], ref['identity']
        require(canonical_hash(identity) == aid == expected['account_id'] and identity == expected['identity'],
                'historical account inventory address changed', role=name)
        target, cost, delay, withdrawal = jobs[name.removeprefix('base:')]
        require((cost, delay, withdrawal) == (identity['cost'], identity['delay'], identity['withdrawal']),
                'historical account scenario changed', role=name)
        manifest = Path(cell['account_root']) / 'accounts' / aid / 'manifest.json'
        rows.append({'name': name, 'target': target, 'cost': cost, 'delay': delay, 'withdrawal': withdrawal,
                     'account_id': aid, 'engine': identity['engine'],
                     'manifest_ref': {'path': str(manifest), 'sha256': expected['manifest_sha256']}})
    request = Path(refs['plan_ref']['path']).parent.parent / 'request.json'
    if 'evaluation_inputs' in plan and request.is_file():
        prepared = campaign_execution(cell, workspace)
        return {'state': 'descriptor_ready', **cell, 'account_inventory': rows, **prepared}
    binding = plan['delivery_contract']
    return {'state': 'legacy_recipe', **cell, **refs, 'account_inventory': rows,
            'original_base_provider': binding['base_provider'],
            'native_code_files': workload['computation_files'], 'sources': plan.get('source_identities', {}),
            'required_tables': binding['required_tables'],
            'reason': 'The original campaign uses the era-specific runner and has no role-provider request at its plan location.'}


def campaign_execution(cell, workspace):
    """Pin an operator-supplied inventory cell before admission to the replay service."""
    workspace = Path(workspace).resolve(strict=True)
    require(cell['kind'] == 'campaign' and cell['plan_ref'] and cell['workload_ref'] and cell['account_root'],
            'historical comparison has no role campaign plan and account root')
    plan_ref = _complete_ref(cell['plan_ref'], workspace)
    request_path = Path(plan_ref['path']).parent.parent / 'request.json'
    require(request_path.is_file(), 'historical campaign has no frozen role-provider request')
    execution = {'schema': SCHEMA, 'workspace': str(workspace), 'cohort': cell['cohort'],
        'run_id': cell['run_id'], 'comparison_id': cell['comparison_id'], 'plan_ref': plan_ref,
        'request_ref': _ref(request_path), 'workload_ref': _complete_ref(cell['workload_ref'], workspace),
        'result_ref': _complete_ref(cell['result_ref'], workspace),
        'economic_review_ref': _complete_ref(cell['economic_review_ref'], workspace),
        'original_account_root': cell['account_root']}
    _, plan, request, providers, accounts, _, _, _, _ = _load(execution)
    require(request['lane'] == cell['lane'] and request['window'] == {'start': cell['start'], 'end': cell['end']}
            and plan['initial_cash'] == cell['initial_cash'], 'registered historical scope differs from the campaign')
    environment = {}
    packet = providers['candidate']['config'].get('packet_ref')
    if packet:
        environment = read_json(verify_ref(packet, workspace)).get('environment', {})
    matrix = []
    for name, ref in accounts.items():
        role, scenario = logical_account(name, plan)
        matrix.append({'role': role, 'cohort': cell['cohort'], 'scenario': scenario,
                       'original_computation_id': ref['account_id']})
    return {'execution': execution, 'matrix': matrix, 'environment': environment,
            'financial_runtime_sha256': canonical_hash(request['runtime'])}


def legacy_campaign_execution(cell, workspace, *, mandate_ref=None, fsta_market_inputs_ref=None,
                              aer_inputs_ref=None, c5_inputs_ref=None):
    """Construct a runnable plan only for a pinned native carrier with complete role support."""
    from .historical_replay_legacy import NATIVE_CARRIERS

    workspace = Path(workspace).resolve(strict=True)
    recipe = cell if cell.get('state') == 'legacy_recipe' else classify_historical_cell(cell, workspace)
    require(recipe['state'] == 'legacy_recipe', 'historical cell is not a legacy native recipe')
    provider = recipe['original_base_provider']
    engines = {row['engine'] for row in recipe['account_inventory']}
    require(len(engines) == 1, 'historical native comparison uses mixed unsupported adapters', engines=sorted(engines))
    engine = next(iter(engines))
    basename = Path(provider['entrypoint']['path']).name
    supported = basename in NATIVE_CARRIERS.get(engine, ())
    if cell['lane'] == 'trend_following':
        from .historical_trend_legacy import supports_legacy_trend_carrier

        supported = supports_legacy_trend_carrier(engine, provider)
    elif cell['lane'] == 'adaptive_etf_rotation':
        from .historical_aer import supports_aer_carrier

        supported = supports_aer_carrier(engine, provider)
    elif engine == 'C5PeriodEMN':
        from .historical_emn_c5 import supports_c5_carrier

        supported = supports_c5_carrier(engine, provider)
    require(supported, 'historical native providers have no verified compatible adapter', engine=engine)
    execution = {'schema': LEGACY_SCHEMA, 'workspace': str(workspace), 'cohort': cell['cohort'],
        'run_id': cell['run_id'], 'comparison_id': cell['comparison_id'],
        'original_account_root': cell['account_root'],
        **{key: recipe[key] for key in ('plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref')},
        **({'mandate_ref': mandate_ref} if mandate_ref else {}),
        **({'fsta_market_inputs_ref': fsta_market_inputs_ref} if fsta_market_inputs_ref else {}),
        **({'aer_inputs_ref': aer_inputs_ref} if aer_inputs_ref else {}),
        **({'c5_inputs_ref': c5_inputs_ref} if c5_inputs_ref else {})}
    _, plan, _, _, accounts, _, _, _, _ = _load(execution)
    matrix = []
    for name, ref in accounts.items():
        role, scenario = logical_account(name, plan)
        matrix.append({'role': role, 'cohort': cell['cohort'], 'scenario': scenario,
                       'original_computation_id': ref['account_id']})
    environment = {}
    if packet := provider['config'].get('packet_ref'):
        environment = read_json(verify_ref(packet, workspace)).get('environment', {})
    missing = []
    if engine == 'SignalFSTA':
        if not mandate_ref:
            missing.append('mandate_ref')
        if not fsta_market_inputs_ref:
            missing.append('fsta_market_inputs_ref')
    if cell['lane'] == 'adaptive_etf_rotation':
        hashes = {row['identity']['computation_files']['lanes/aer_actual.py'] for row in accounts.values()}
        require(len(hashes) == 1, 'historical AER comparison mixes account source versions')
        execution['aer_account_source_sha256'] = hashes.pop()
        if not aer_inputs_ref:
            missing.append('aer_inputs_ref')
    if engine == 'C5PeriodEMN' and not c5_inputs_ref:
        missing.append('c5_inputs_ref')
    return {'execution': execution, 'matrix': matrix, 'environment': environment,
            'preflight_missing': missing}


def freeze_fsta_market_inputs(cell, workspace, *, store):
    """Pin the changed market reader to the original frozen FSTA signal definition."""
    provider = cell['original_base_provider']
    packet = read_json(verify_ref(provider['config']['packet_ref'], workspace))
    definitions = [item for item in packet['specifications'] if item['definition']['item_id'] == cell['item_id']]
    require(len(definitions) == 1, 'historical FSTA signal is absent from the frozen packet')
    digest = definitions[0]['code_files']['quant_research.adapters.market_inputs']
    source = store.resolve(digest)
    require(file_hash(source) == digest, 'historical FSTA market input source changed')
    return _ref(source)


def freeze_original_mandate(execution, destination, *, store):
    """Export the original immutable mandate version for its historically authorized input policy."""
    workspace = Path(execution['workspace'])
    plan = read_json(verify_ref(execution['plan_ref'], workspace))
    expected = plan['delivery_contract']['mandate_sha256']
    stream = 'lane:' + plan['lane']
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cursor.execute(f"SELECT seq,body,sha256 FROM {store.prefix}event WHERE stream_key=%s "
            "AND JSON_UNQUOTE(JSON_EXTRACT(body,'$.operation')) IN ('create','revise') "
            "AND JSON_SEARCH(body,'one',%s,NULL,'$.changes[*].extend[*].sha256',"
            "'$.changes[*].value.versions[*].sha256') IS NOT NULL ORDER BY seq", (stream, expected))
        events = cursor.fetchall()
    matches = []
    for seq, raw, digest in events:
        event = json.loads(raw)
        require(event['sequence'] == seq and _event_hash(event) == digest, 'historical mandate event hash changed')
        number = next((change.get('value') for change in event['changes'] if change['path'] == ['active_version']), None)
        for change in event['changes']:
            versions = change.get('extend', []) if change['path'] == ['versions'] else []
            selected_number = number
            if not change['path'] and isinstance(change.get('value'), dict):
                versions = change['value'].get('versions', [])
                selected_number = 0
            for index, version in enumerate(versions):
                if version.get('sha256') == expected:
                    require(canonical_hash(version['mandate']) == expected,
                            'historical mandate body differs from the registered digest')
                    matches.append({'stream': stream, 'event_sequence': seq, 'event_sha256': digest,
                                    'version': version,
                                    'version_number': selected_number + index if selected_number is not None else None})
    require(matches and all(row['version']['mandate'] == matches[0]['version']['mandate'] for row in matches),
            'original mandate could not be recovered from its exact ledger digest')
    destination = Path(destination)
    require(not destination.exists(), 'historical mandate destination already exists')
    write_json(destination, {'schema': 'backtest_historical_mandate_v1', 'alternatives': matches})
    return _ref(destination)


def direct_native_operator_cell(recipe, workspace, preparation_root, *, store, capture_reads=False):
    """Bind exact original code and a bounded read-only input closure for a native cell."""
    from .historical_native_sources import freeze_native_provider_files, native_target_source_refs
    from .historical_replay_catalog import freeze_historical_catalog, observe_operator_lookups

    prep = Path(preparation_root)
    provider = recipe['original_base_provider']
    plan = read_json(verify_ref(recipe['plan_ref'], workspace))
    layout = prep / 'native-code' / canonical_hash(provider)
    manifest = layout / 'provider-layout.json'
    provider_refs = [provider['entrypoint'], *provider['dependencies']]
    code_ref = None
    if manifest.is_file():
        code_ref = _ref(manifest)
    elif any(not (source := Path(ref['path'])).is_file() or file_hash(source) != ref['sha256'] for ref in provider_refs):
        code_ref = freeze_native_provider_files(recipe, layout, store=store)
    descriptor = legacy_campaign_execution(recipe, workspace)
    execution = descriptor['execution']
    if code_ref:
        execution['native_source_layout_ref'] = code_ref
    if recipe['lane'] == 'financial_sector_tactical_allocation':
        from .historical_replay_fsta import SCOPED_FSTA_CARRIERS, freeze_scoped_fsta_models

        if Path(provider['entrypoint']['path']).name in SCOPED_FSTA_CARRIERS:
            execution['fsta_runtime_refs'] = freeze_scoped_fsta_models(recipe['native_code_files'], prep, store)
            original = recipe['sources']['locked_valuation_source']
            restored = prep / 'original-byte-restorations' / original
            if restored.is_file():
                restored_ref = _ref(restored)
                require(restored_ref['sha256'] == original, 'historical restored source differs from the original account')
                execution['restored_source_refs'] = {original: restored_ref}
    binding = plan['delivery_contract']
    path = prep / 'authorizations' / (binding['mandate_sha256'] + '.json')
    if path.is_file():
        mandate_ref = _ref(path)
        recorded = read_json(mandate_ref['path'])
        matches = [row for row in recorded['alternatives'] if row.get('version_number') == binding['version']]
        if len(matches) == 1:
            descriptor['environment'] = matches[0]['version']['environment']
        execution['mandate_ref'] = mandate_ref
    if not descriptor['environment']:
        descriptor['runtime_evidence_gap'] = 'Archived native process settings were not recorded in the available case documents.'
    process = descriptor['environment'].get('process')
    if process:
        execution['process_environment'] = {'PYTHONHASHSEED': process['python_hash_seed'], **process['numeric_threads']}
    native_refs = native_target_source_refs(recipe, workspace)
    if plan.get('execution_recovery_ref'):
        native_refs.append(plan['execution_recovery_ref'])
    audited = {}
    lookups = set()
    if capture_reads:
        from .historical_replay import _Accounts

        with observe_operator_lookups(store, execution.get('restored_source_refs')) as lookups:
            accounts = _Accounts(execution)
            checked = set()
            for name in accounts.accounts:
                role = accounts.role_inputs[name]
                needs_coverage = 'fsta_runtime_refs' not in execution or role not in checked
                accounts.by_name(name, check_target_coverage=needs_coverage)
                checked.add(role)
        audited = {'matched_original_identities': len(accounts.accounts), 'original_funded_replays': 0}
    digest = canonical_hash({'execution': execution, 'native_source_refs': native_refs, 'observed': sorted(lookups)})
    object_catalog = prep / 'authorized-objects' / (digest + '.json')
    execution['archive_catalog_ref'] = _ref(object_catalog) if object_catalog.is_file() else freeze_historical_catalog(
        execution, recipe['account_inventory'], object_catalog, store=store, register_only=True, source_graph=False,
        source_refs=native_refs, observed_digests=lookups)
    return {**recipe, **descriptor, **audited, 'state': 'descriptor_ready'}


def trend_native_operator_cell(recipe, workspace, preparation_root, *, store):
    """Bind the actual source lookups used by the archived trend preparation without funding accounts."""
    from .historical_replay import _Accounts
    from .historical_replay_catalog import freeze_historical_catalog, observe_operator_lookups

    prep = Path(preparation_root)
    descriptor = legacy_campaign_execution(recipe, workspace)
    execution = descriptor['execution']
    stage = prep / 'trend-operator-stage' / canonical_hash(recipe['original_base_provider']) / 'preflight'
    with observe_operator_lookups(store) as accessed:
        workload = _Accounts(execution, stage)
        for name in workload.accounts:
            workload.by_name(name)
        require(workload.legacy.base is not None, 'historical trend Base was not prepared')
        runtime = workload.legacy.base[0].replay_inputs[0]
        # Multiple operator checks can share the same immutable staged runtime.
        # Bind its entire used input set even if staging had no cache miss.
        archived_runtime = {runtime[key + '_sha256'] for key in ('engine', 'pool', 'configuration')}
        archived_runtime.update(runtime['support_identity'].values())
        archived_runtime.update(runtime['new_market_identity'].values())
        archived_runtime.update(workload.legacy.protocol[key]['sha256'] for key in ('scans_ref', 'scan_identity_ref'))
    catalog = prep / 'authorized-objects' / (canonical_hash(execution) + '.json')
    execution['archive_catalog_ref'] = _ref(catalog) if catalog.is_file() else freeze_historical_catalog(
        execution, recipe['account_inventory'], catalog, store=store, register_only=True, source_graph=False,
        observed_digests=accessed | archived_runtime)
    return {**recipe, **descriptor, 'state': 'descriptor_ready',
            'matched_original_identities': len(workload.accounts), 'original_funded_replays': 0}


def trend_packet_operator_cell(recipe, preparation_root, *, store, representative_ref=None):
    """Prepare exact archived signal and deployed inputs for a trend role packet."""
    from .historical_replay import _Accounts, _document, _load
    from .historical_replay_catalog import freeze_historical_catalog, observe_operator_lookups
    from .historical_trend_packet_code import declared_trend_code, freeze_trend_code

    execution = {key: value for key, value in recipe['execution'].items() if key != 'archive_catalog_ref'}
    require(recipe['lane'] == 'trend_following' and execution['schema'] == SCHEMA,
            'historical trend input binding requires an original role packet')
    prep = Path(preparation_root)
    stage = prep / 'trend-operator-stage' / 'source85-role-packet' / 'preflight'
    with observe_operator_lookups(store) as accesses:
        workspace, _, _, providers, *_ = _load(execution)
        packet = _document(providers['candidate']['config']['packet_ref'], workspace)
        code = declared_trend_code(packet['cohorts'][recipe['cohort']])
        execution['trend_signal_code_refs'] = freeze_trend_code(code, store, prep / 'original-byte-restorations')
        if representative_ref is not None:
            return _trend_native_packet_closure(recipe, execution, packet, providers, prep, representative_ref,
                                                workspace=workspace, store=store, observed=accesses)
        workload = _Accounts(execution, stage)
        old_base = None
        for name in workload.accounts:
            adapter, *_ = workload.by_name(name)
            if getattr(adapter, 'mode', None) == 'native' and getattr(adapter, 'replay_inputs', None) is not None:
                old_base = adapter
        assets = set()
        if old_base is not None:
            runtime = old_base.replay_inputs[0]
            assets.update(runtime[key + '_sha256'] for key in ('engine', 'pool', 'configuration'))
            assets.update(runtime['support_identity'].values())
            assets.update(runtime['new_market_identity'].values())
            policy = workload.trend.window['base_policy']
            catalog = read_json(verify_ref(policy['catalog_ref'], workload.workspace))
            require(catalog['base_protocol_ref']['sha256'] == policy['base_protocol_sha256'],
                    'Source85 packet deployed protocol differs')
            record = read_json(verify_ref(catalog['base_protocol_ref'], workload.workspace))
            assets.update(record[key]['sha256'] for key in ('scans_ref', 'scan_identity_ref'))
    output = prep / 'authorized-objects' / (canonical_hash({'execution': execution, 'archived_packet': True}) + '.json')
    execution['archive_catalog_ref'] = _ref(output) if output.is_file() else freeze_historical_catalog(
        execution, recipe['account_inventory'], output, store=store, source_graph=False, register_only=True,
        observed_digests=accesses | assets)
    return {**recipe, 'execution': execution, 'state': 'descriptor_ready',
            'matched_original_identities': len(workload.accounts), 'original_funded_replays': 0}


def _trend_native_packet_closure(recipe, execution, packet, providers, prep, representative_ref, *, workspace, store, observed):
    from quant_research_signal_runtime.trend_provider import _cohort_sources
    from .historical_replay import _document
    from .historical_replay_catalog import _references, freeze_historical_catalog
    from .historical_trend_packet_code import declared_trend_code

    representative = _document(representative_ref, workspace)
    cohort = recipe['cohort']
    current = packet['cohorts'][cohort]
    require(representative['candidate_id'] == recipe['candidate_id'] and representative['run_id'] == recipe['run_id']
            and representative['matched_original_identities'] == len(representative['account_inventory'])
            and representative['execution']['trend_signal_code_refs'] == execution['trend_signal_code_refs']
            and current['base_policy'].get('native_decision'), 'historical trend representative leaves the native packet')
    checkpoint = _document(representative['execution']['request_ref'], workspace)
    anchor_provider = checkpoint['providers']['candidate']
    anchor_packet = _document(anchor_provider['config']['packet_ref'], workspace)
    anchor = anchor_packet['cohorts'][representative['cohort']]
    require(packet['deployed_base'] == anchor_packet['deployed_base']
            and set(current['roles']) == set(anchor['roles']) and declared_trend_code(current) == declared_trend_code(anchor)
            and all(current['roles'][role]['definition'] == anchor['roles'][role]['definition'] for role in current['roles']),
            'historical trend cohort changes a represented deployed or signal route')
    references = [*list(_cohort_sources(packet, cohort)), *current['base_policy']['provenance_refs'],
                  *list(_references(providers)), representative_ref]
    key = canonical_hash({'execution': execution, 'representative': representative_ref, 'closure': references})
    output = prep / 'authorized-objects' / (key + '.json')
    execution['archive_catalog_ref'] = _ref(output) if output.is_file() else freeze_historical_catalog(
        execution, recipe['account_inventory'], output, store=store, source_graph=False, register_only=True,
        source_refs=references, observed_digests=observed)
    return {**recipe, 'execution': execution, 'state': 'descriptor_ready', 'source_closure_representative': representative_ref,
            'original_funded_replays': 0}
