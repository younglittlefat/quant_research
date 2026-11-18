"""Read the deployed Source85 routing contract as data, without executing its old providers.

Every leaf's Base is its admitted, independent cash-start account. Source85's
prediction-source revisions change provenance and guards, while execution quotes
and the admitted Base books retain their original identity.
"""
import json

import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.delivery import candidate_identity
from quant_research.core.experiment import canonical_hash


SOURCE85 = '8eedaa10a2caec790c9af169fd9de99b066d4e91cb0138fabae48c4ee49e628e'
SOURCE83 = 'd7845807791fb09d5936996fa6f5582b340732b054cd02e152c96026411e8053'
SOURCE_ROUTER = '06a8652272ac1f327fe6a7b08ee635b10e26b517638eeadd077eece6f91f794c'
ANNUAL = '29ac8fbb46e86e91ad28737f7346f76a35ed95927cb3a8ec40078c473882925d'
NATIVE_SIGNAL = '19e1af7124986970edca7474b3e6e6ea6a79c1c0806d6f2d4d41f22a05fa3969'
GAP = '57803f6c1f041a834d1d894985683b5c07e0ca7c1704f882d61cd1fbd2ab46ad'
INTRADAY = '4da7063c97923f76ca4ac0bcb09a7a68285e91e0a7eaba1262b4e082277e6d8d'
DISPATCH = '1697d556528914da76f4483772611238d744b7d522ff0d5b0ab18481e9536752'
FORMATS = {'admission': {'format': 'json'}, 'runtime': {'format': 'json'}, 'quotes': {'format': 'parquet'},
           'events': {'format': 'json'}, 'calendar': {'format': 'json'}, 'event_proofs': {'format': 'json'}}


class _Reader:
    def __init__(self, workspace):
        self.workspace = workspace
        self.references = []

    def path(self, ref):
        path = verify_ref(ref, self.workspace)
        require('bytes' not in ref or ref['bytes'] == path.stat().st_size, 'Source85 reference bytes changed')
        self.references.append(ref)
        return path

    def read(self, ref):
        return json.loads(self.path(ref).read_bytes())

    def provider(self, ref, digest):
        provider = self.read(ref)
        self.code(provider, digest)
        return provider

    def code(self, provider, digest):
        require(provider['function'] == 'prepare' and provider['entrypoint']['sha256'] == digest,
                'unsupported deployed trend routing contract')
        self.path(provider['entrypoint'])  # provenance bytes are verified, never imported
        for ref in provider['dependencies']:
            self.path(ref)


def _cohort(catalog, window):
    matches = [name for name, row in catalog['cohorts'].items() if row['window'] == window]
    require(len(matches) == 1, 'Source85 Base has no unique admitted cohort for this window', window=window)
    return matches[0]


def _prediction(reader, config, proposal, route):
    """Original parent SOURCE checks and source-qualified receipt additions."""
    admission_ref = config.get('parent_source_admission_ref')
    require(admission_ref, 'Source85 prediction route requires its parent source admission')
    admission = reader.read(admission_ref)
    require(admission['task'] == ('C315' if route == 'gap_2024' else 'C292')
            and admission['status'] == ('passed_source_only' if route == 'gap_2024' else 'passed'),
            'Source85 parent source admission failed')
    for key in ('execution_quote_ref', 'prediction_quote_ref', 'original_run', 'original_started_at'):
        require(admission[key] == proposal[key], 'Source85 prediction source identity changed', field=key)
    require(admission['proposal_ref'] == config['proposal_ref'], 'Source85 parent proposal differs')
    if route == 'gap_2024':
        protocol = reader.read(config['source_protocol_ref'])
        require(all(proposal[key] == value for key, value in protocol.items()), 'Source85 GAP protocol differs')
        archive = reader.read(config['parent_source_archive_ref'])
        require(archive['status'] == 'passed' and admission['source_archive_ref'] == config['parent_source_archive_ref']
                and admission['source_archive_proof_ref'] == archive['proof_ref'], 'Source85 GAP archive differs')
        reader.path(archive['proof_ref'])
        require(admission['scope'] == {'item': proposal['item'], 'cohort': proposal['cohort'], 'window': proposal['window']}
                and admission['carrier_ref']['sha256'] == GAP
                and admission['source_protocol_ref'] == config['source_protocol_ref']
                and all(admission[key] is True for key in ('manual_formula_vendor_review',
                    'current_vintage_not_first_publication', 'observed_first_trade_not_0930_quote')),
                'Source85 GAP source scope differs')
        receipt = {'c315_carrier_sha256': GAP, 'c315_config_sha256': canonical_hash(config),
                   'c315_parent_SOURCE_sha256': admission_ref['sha256'], 'source_qualified': 1,
                   'c315_source_status': 'parent_SOURCE_adopted'}
        sources = {'c315_carrier': GAP, 'c315_proposal': config['proposal_ref']['sha256'],
                   'c315_protocol': config['source_protocol_ref']['sha256'],
                   'c315_parent_SOURCE': admission_ref['sha256']}
        preflight = {'c315_parent_SOURCE_admitted': True}
    else:
        receipt = {'c292_config_sha256': canonical_hash(config), 'c292_proposal_sha256': config['proposal_ref']['sha256'],
                   'c292_carrier_sha256': INTRADAY, 'c292_parent_source_admission_sha256': admission_ref['sha256'],
                   'prediction_source_status': 'parent_source_adopted', 'source_qualified': 1}
        sources = {'c292_carrier': INTRADAY, 'c292_projection': config['proposal_ref']['sha256'],
                   'prediction_scope': proposal['original_pending_scope_ref']['sha256'],
                   'c292_parent_source_admission': admission_ref['sha256']}
        preflight = {'c292_parent_prediction_SOURCE_admitted': True,
                     'c292_execution_quote_ref': proposal['execution_quote_ref'],
                     'c292_prediction_quote_ref': proposal['prediction_quote_ref']}
    sources['prediction_quotes'] = proposal['prediction_quote_ref']['sha256']
    return receipt, sources, preflight


def resolve(provider, experiment, window, workspace):
    """Select every original CID/window branch and bind the resulting data graph.

    The original complete-Experiment check applies to imported and legacy
    fallback definitions. Names and role labels never determine a route.
    """
    if provider.get('schema') == 'trend_deployed_base_v1':
        return _native_binding(provider, experiment, window, workspace)
    reader = _Reader(workspace)
    reader.code(provider, SOURCE85)
    cfg = provider['config']
    annual = reader.read(cfg['annual_record_ref'])
    cid = candidate_identity(experiment)
    receipt, sources, preflight = {}, {}, {}
    prediction = None
    if annual['candidate_id'] == cid and annual['job']['window'] == window:
        selected = reader.provider(cfg['annual_provider_ref'], ANNUAL)
        require(selected['config']['annual_record_ref'] == cfg['annual_record_ref'], 'Source85 annual binding differs')
        catalog_ref, route = annual['catalog_ref'], 'annual_2021'
        sources.update(annual_2021_catalog=catalog_ref['sha256'], annual_2021_callback=ANNUAL)
    else:
        source83 = reader.provider(cfg['old_provider_ref'], SOURCE83)
        cfg83 = source83['config']
        baseline = reader.read(cfg83['source83_binding_ref'])
        jobs = reader.read(cfg83['selected_jobs_ref'])['jobs']
        require(len(jobs) == 6, 'Source85 fixed native signal cells changed')
        matched = [job for job in jobs if job['candidate_id'] == cid and job['window'] == window]
        require(len(matched) <= 1, 'Source85 fixed native signal cells overlap')
        if matched:
            selected = reader.provider(cfg83['c477_provider_ref'], NATIVE_SIGNAL)
            catalog_ref, route = selected['config']['catalog_ref'], 'native_signal'
        else:
            source = baseline['original_deployed_provider']
            reader.code(source, SOURCE_ROUTER)
            config = source['config']
            gap = reader.provider(config['gap_provider_ref'], GAP)
            proposal = reader.read(gap['config']['proposal_ref'])
            catalog = reader.read(proposal['original_catalog_ref'])
            cohort = _cohort(catalog, window)
            if cid == candidate_identity(proposal['original_experiment']) and cohort == 'cash_start_2024':
                selected, route, prediction = gap, 'gap_2024', proposal
                catalog_ref = proposal['original_catalog_ref']
                sources['c336_router'] = SOURCE_ROUTER
            else:
                intraday = reader.provider(config['c292_provider_ref'], INTRADAY)
                intraday_proposal = reader.read(intraday['config']['proposal_ref'])
                if cid in intraday_proposal['candidate_ids'].values() and cohort in ('cash_start_2024', 'continuous'):
                    selected, route, prediction = intraday, 'intraday', intraday_proposal
                    catalog_ref = intraday_proposal['original_catalog_ref']
                else:
                    selected = reader.read(config['fallback_provider_ref'])
                    reader.code(selected, DISPATCH)
                    fallback = selected['config']
                    route = next((kind for kind in ('legacy', 'imported') if cid in fallback[kind+'_design_hashes']), 'native')
                    if route != 'native':
                        require(canonical_hash(experiment) == fallback[route+'_design_hashes'][cid],
                                'historical Base requires the complete frozen recovered Experiment', kind=route)
                    catalog_ref = fallback[route]['catalog_ref']
    catalog = reader.read(catalog_ref)
    cohort = _cohort(catalog, window)
    period = catalog['cohorts'][cohort]
    gate = reader.read(period['admission_ref'])
    runtime = reader.read(gate['runtime_ref'])
    require(any(ref['sha256'] == catalog['account_code_ref']['sha256'] for ref in gate['account_code_refs']),
            'Source85 account code was not admitted')
    references = {'admission': period['admission_ref'], 'runtime': gate['runtime_ref'],
                  **{key: runtime['sources'][key] for key in ('quotes', 'events', 'calendar', 'event_proofs')}}
    # InputView requires byte sizes, including references created before that field existed.
    references = {key: {**ref, 'bytes': reader.path(ref).stat().st_size} for key, ref in references.items()}
    if prediction is not None:
        receipt, additions, preflight = _prediction(reader, selected['config'], prediction, route)
        sources.update(additions)
        require(runtime['sources']['quotes']['sha256'] == prediction['execution_quote_ref']['sha256'],
                'Source85 execution quotes changed to a prediction source')
        prediction_path = reader.path(prediction['prediction_quote_ref'])
        prediction = {'path': str(prediction_path), 'sha256': prediction['prediction_quote_ref']['sha256']}
    if route in ('annual_2021', 'native_signal'):
        protocol = reader.read(catalog['signal_native_protocol_ref'])
        require(protocol['signal_ref'] == catalog['signal_native_projection_ref'], 'Source85 native signal projection differs')
        for key in ('signal_ref', 'execution_ref', 'actions_ref'):
            reader.path(protocol[key])
        sources.update(signal_native_projection=protocol['signal_ref']['sha256'],
                       signal_native_protocol=catalog['signal_native_protocol_ref']['sha256'],
                       signal_native_callback=NATIVE_SIGNAL)
    if route == 'legacy':
        reader.read(catalog['policies_ref'])
        sources['legacy_policy_catalog'] = catalog['policies_ref']['sha256']
    reader.path(catalog['base_protocol_ref'])
    tables = {variant: {name: {**ref, 'bytes': reader.path(ref).stat().st_size} for name, ref in refs.items()}
              for variant, refs in period['base_accounts'].items()}
    return {'schema': 'source85_base_v1', 'route': route, 'cohort': cohort, 'window': window,
            'experiment_sha256': canonical_hash(experiment), 'catalog_ref': catalog_ref,
            'references': references, 'base_accounts': tables, 'assets': gate['ready_symbols'],
            'base_protocol_sha256': catalog['base_protocol_ref']['sha256'], 'receipt_fields': receipt,
            'sources': sources, 'preflight_fields': preflight, 'prediction': prediction,
            'provenance_refs': reader.references}


def prepare(binding, scope, workspace, *, account_type):
    """Build the existing src adapter on the selected Base leaf's own admission."""
    from quant_research_signal_runtime import adapter
    view = adapter.read_inputs(binding['references'], FORMATS, tuple(scope['limitations']))
    name = binding['cohort']
    frozen = {'roles': {'base': {'preparation_parameters': {'assets': binding['assets'], 'window': binding['window']}}},
              'references': binding['references'], 'base_accounts': binding['base_accounts']}
    account = account_type({'scope': scope, 'cohorts': {name: frozen}}, name, view, {'role': 'base'}, workspace)
    # A native deployed Base reads its validated manifest, never the candidate
    # formula. Legacy Source85 routes actually use the experiment to select a leaf.
    route_fields = ('route', 'catalog_ref', 'experiment_sha256', 'window')
    if binding.get('schema') == 'trend_deployed_base_v1' and binding['route'] == 'native_deployed':
        route_fields = ('route', 'catalog_ref', 'cohort', 'window')
    account.sources.update(binding['sources'], source85_route=canonical_hash(
        {key: binding[key] for key in route_fields}))
    if binding.get('native_decision') is not None:
        account.native_decision = binding['native_decision']
    account.base_preflight_fields = binding['preflight_fields']
    if binding['prediction'] is not None:
        account.base_execution_quotes = account.quotes.copy(deep=True)
        predicted = pd.read_parquet(verify_ref(binding['prediction'], workspace))
        predicted = predicted[predicted.source_admitted & predicted.ts_code.isin(account.assets)].copy()
        predicted.trade_date = pd.to_datetime(predicted.trade_date)
        old, new = account.quotes.reset_index(drop=True), predicted.reset_index(drop=True)
        pd.testing.assert_frame_equal(old.drop(columns='open'), new.drop(columns='open'), check_exact=True)
        allowed = old.ts_code.eq('513520.SH') & old.valuation_only & old.trade_date.dt.year.eq(2024) & old.observed_open.notna()
        require(old.loc[~allowed, 'open'].equals(new.loc[~allowed, 'open'])
                and new.loc[allowed, 'open'].equals(old.loc[allowed, 'observed_open']), 'Source85 prediction repair differs')
    targets = pd.DataFrame(index=account.sessions)
    mode = 'stateful_native'
    receipt = pd.DataFrame({'formation_date': account.sessions, 'decision_mode': mode, 'source_qualified': 1,
                            'base_protocol_sha256': binding['base_protocol_sha256']})
    for key, value in binding['receipt_fields'].items():
        receipt[key] = value
    details = {'decisions': account.sessions[:-1], 'decision_mode': mode, 'receipt': receipt}
    return {'adapter': account, 'targets': targets, 'details': details, 'sessions': account.sessions,
            'source85_route': {key: binding[key] for key in ('route', 'catalog_ref', 'cohort', 'experiment_sha256')}}


def native_modules():
    """The concrete deployed decision implementation, separate from candidate code."""
    from quant_research_signal_runtime import trend_deployed
    from quant_research_signals import trend_deployed as formula, trend_components, trend_orders
    return {module.__name__: module for module in (trend_deployed, formula, trend_components, trend_orders)}


def _native_binding(provider, experiment, window, workspace):
    from quant_research.adapters.storage import file_hash
    reader = _Reader(workspace)
    manifest_ref = provider['manifest_ref']
    manifest = reader.read(manifest_ref)
    require(manifest.get('schema') == 'trend_deployed_base_v1'
            and manifest.get('strategy_id') == 'trend_current_default_family_mix',
            'unknown native trend deployed Base')
    actual_code = {name: file_hash(module.__file__) for name, module in native_modules().items()}
    require(manifest['code_files'] == actual_code, 'native trend decision source identity changed')
    config_ref = manifest['config_ref']
    config = reader.read(config_ref)
    from quant_research_signal_runtime.trend_deployed import effective_config
    effective_config(config)
    validation = reader.read(manifest['validation_ref'])
    require(validation.get('status') == 'passed' and validation.get('code_files') == actual_code
            and validation.get('config_sha256') == config_ref['sha256']
            and validation.get('symbols') == manifest['symbols'],
            'native trend decision lacks exact implementation validation')
    cohort = _cohort(manifest, window)
    selected = manifest['cohorts'][cohort]
    references = {key: {**ref, 'bytes': reader.path(ref).stat().st_size}
                  for key, ref in selected['references'].items()}
    require(set(references) == set(FORMATS), 'native trend Base source view differs')
    gate, runtime = reader.read(references['admission']), reader.read(references['runtime'])
    # Older admissions predate reference byte counts.  Both references are
    # verified above/by the reader; compare content identity, not optional metadata.
    def same_ref(first, second):
        return first['sha256'] == second['sha256'] and reader.path(first) == reader.path(second)
    require(gate.get('status') == 'passed' and same_ref(gate['runtime_ref'], references['runtime'])
            and all(same_ref(runtime['sources'][key], references[key])
                    for key in ('quotes', 'events', 'calendar', 'event_proofs')),
            'native trend Base admission and source identities differ')
    require(selected['assets'] == gate['ready_symbols'], 'native trend pool differs from admission')
    require(manifest['symbols'] and len(set(manifest['symbols'])) == len(manifest['symbols'])
            and set(manifest['symbols']) <= set(selected['assets']), 'native trend strategy pool is not admitted')
    require({'start': runtime['dates'][0], 'end': runtime['dates'][-1]} == window,
            'native trend Base calendar differs from requested cohort')
    return {'schema': 'trend_deployed_base_v1', 'route': 'native_deployed', 'cohort': cohort,
            'window': window, 'experiment_sha256': canonical_hash(experiment), 'catalog_ref': manifest_ref,
            'references': references, 'base_accounts': {}, 'assets': manifest['symbols'],
            'base_protocol_sha256': config_ref['sha256'], 'receipt_fields': {},
            'sources': {'native_deployed_config': config_ref['sha256'],
                        'native_deployed_code': canonical_hash(actual_code)},
            'preflight_fields': {'native_deployed_base': True}, 'prediction': None,
            'native_decision': {'config': config, 'config_ref': config_ref, 'code_files': actual_code,
                                'symbols': manifest['symbols']},
            'provenance_refs': reader.references}
