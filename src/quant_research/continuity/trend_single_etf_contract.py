"""Frozen source-domain proof for the optional single-ETF trend extension."""

from pathlib import Path

from .contracts import require, verify_ref
from ..adapters.storage import read_json
from ..core.experiment import canonical_hash


def _strategy_matches(plan, definition, definition_ref, runtime_ref, workspace):
    suite = plan['signed_suite']
    if suite['definition_sha256'] == definition_ref['sha256']:
        return True

    from quant_research_backtest_service.trend_order_contract import financial_execution, strategy_digest
    from .provider_binding import _signed_read

    # The study's transport locates the receipt plan. The campaign's frozen
    # digest authenticates the plan independently of that locator.
    transport = Path(workspace) / Path(definition_ref['path']).with_name('service-transport-v1.json')
    refs = [ref for ref in read_json(transport)['plan_refs'].values()
            if ref['sha256'] == suite['plan_sha256']]
    if len(refs) != 1:
        return False
    service = _signed_read(refs[0], workspace)
    if (service.get('runner') != 'historical' or canonical_hash(service) != suite['plan_sha256'] or
            service['task_id'] != definition['task_id'] or service['lane'] != plan['lane'] or
            any(service[key] != suite[key] for key in ('trial_id', 'definition_sha256', 'build_sha256'))):
        return False
    execution = financial_execution(service)
    return (strategy_digest(service) == definition_ref['sha256'] and
            all(execution[key] == {name: ref[name] for name in ('sha256', 'bytes')}
                for key, ref in (('definition_ref', definition_ref), ('runtime_ref', runtime_ref))))


def execution_sources(spec, conditions, workspace):
    """Bind a mixed-domain trend comparison to its frozen, signed source domains."""
    if spec.get('kind') != 'campaign' or not spec.get('plan_ref'):
        return None
    plan = read_json(verify_ref(spec['plan_ref'], workspace or '.'))
    if not (plan.get('signed_suite') and plan.get('role_source_identities')):
        return None
    config = plan.get('delivery_contract', {}).get('base_provider', {}).get('config', {})
    runtime_ref, definition_ref = config.get('runtime_ref'), config.get('definition_ref')
    if config.get('role') != 'family_mix' or not runtime_ref or not definition_ref:
        return None

    def frozen_json(ref):
        path = verify_ref(ref, workspace or '.')
        require(ref.get('bytes') == path.stat().st_size, 'single-ETF frozen reference size differs')
        return read_json(path)

    runtime = frozen_json(runtime_ref)
    if 'eight_asset_extension' not in runtime:
        return None
    definition = frozen_json(definition_ref)
    from quant_research_signal_runtime.trend_spiral import (
        EIGHT_RULES, INDUSTRY_REFERENCES, INDUSTRY_RULES, LISTED_DOMAIN_RULES,
        MECHANISMS, is_industry_pool)
    from quant_research_signals.trend_conditional_confirmation import OPEN_RULES
    from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
    from quant_research_signal_runtime import trend_growth_sources, trend_mature_sources
    from quant_research_signals.trend_mature_industries import MATURE_RULES
    from quant_research_signals.trend_growth import GROWTH_RULES
    from quant_research_signals.trend_macro_offense import MACRO_RULES
    growth_refs = trend_growth_sources.source_refs(runtime, definition)
    industry = is_industry_pool(definition, runtime)
    require(canonical_hash(plan) == spec.get('campaign_id') and
            _strategy_matches(plan, definition, definition_ref, runtime_ref, workspace or '.') and
            plan['delivery_contract']['mandate_sha256'] == spec.get('mandate_sha256') and
            definition.get('runtime_ref') == {k: runtime_ref[k] for k in ('sha256', 'bytes')} and
            definition.get('source_identity') == canonical_hash(runtime) and
            definition.get('initial_cash') == runtime.get('initial_cash') == plan.get('initial_cash') and
            (industry or bool(growth_refs) or definition.get('symbols') == list(EIGHT_SYMBOLS)),
            'single-ETF frozen plan, runtime or definition differs')
    extension = runtime['eight_asset_extension']
    require(set(runtime['sources']) == {'quotes', 'events', 'calendar', 'event_proofs'} and
            set(extension) == {'symbol', 'manifest_ref', 'old_prefix_quotes_ref',
                               'full_calendar_ref', 'sources'} and
            extension['symbol'] == '513500.SH' and
            set(extension['sources']) == set(runtime['sources']),
            'single-ETF source extension domain differs')
    original = {name: ref['sha256'] for name, ref in runtime['sources'].items()}
    extended = {**original, 'eight_manifest': extension['manifest_ref']['sha256'],
                'eight_old_prefix_quotes': extension['old_prefix_quotes_ref']['sha256'],
                'eight_full_calendar': extension['full_calendar_ref']['sha256'],
                **{'eight_' + name: ref['sha256'] for name, ref in extension['sources'].items()}}
    extended.update({name: ref['sha256'] for name, ref in growth_refs.items()})
    family = {**extended, 'native_config': canonical_hash(runtime['configuration'])}
    item = spec['item_id']
    common = {'cash', 'family_mix', 'passive', 'passive8', 't43', 'trend58'}
    # Match the native runtime market domains by registered function identity.
    extended_functions = (*EIGHT_RULES, *(INDUSTRY_RULES if industry else GROWTH_RULES if growth_refs else ()))
    if growth_refs and definition.get('macro_source_contract'):
        extended_functions += MACRO_RULES
    references = INDUSTRY_REFERENCES if industry else (trend_growth_sources.REFERENCES if growth_refs else {})
    sector_references = trend_mature_sources.references(definition)
    if sector_references:
        extended_functions += MATURE_RULES
        if definition.get('suite_pool') == trend_mature_sources.LISTED_POOL:
            # The opening-only projection uses the same listed market sources.
            extended_functions += (*LISTED_DOMAIN_RULES, *OPEN_RULES)
        references = {**references, **sector_references}
    if references:
        common.update(references)
        require(all(definition['roles'].get(role) == {'mechanism': mechanism, 'parameters': {}}
                    for role, mechanism in references.items()),
                'industry suite comparator mechanism differs')
    controls = set(definition['controls'][item])
    require(len(controls) == len(definition['controls'][item]) and
            definition['candidates'][item] == plan['signed_suite']['candidate_role'] and
            len(plan['experiments']) == 1 and plan['experiments'][0]['item_id'] == item and
            definition['roles']['family_mix']['mechanism'] == 'family_mix' and
            definition['roles']['passive8']['mechanism'] == 'passive_eight' and
            definition['roles'][definition['candidates'][item]]['mechanism'] ==
                plan['strategy_keys'][item] and
            set(definition['roles']) == common | set(definition['candidates'].values()) |
                                        {role for roles in definition['controls'].values() for role in roles} and
            not (set(definition['candidates'].values()) & common) and
            not (controls & (common | set(definition['candidates'].values()))),
            'single-ETF role domain differs from frozen definition')
    jobs = {name: target for name, target, *_ in plan['account_jobs']}
    expected_bases = {'base:' + name for name, target in jobs.items() if target == 'candidate'}
    require(len(jobs) == len(plan['account_jobs']) and set(plan['roles']) == set(jobs) and
            set(jobs.values()) == common | controls | {'candidate'} and
            set(plan['role_source_identities']) == common | controls and
            set(conditions) == set(jobs) | expected_bases and
            plan['source_identities'] == extended and
            plan['role_source_identities']['family_mix'] == family and
            plan['role_source_identities']['passive8'] == extended and
            all(plan['role_source_identities'][role] == extended for role in references) and
            all(plan['role_source_identities'][role] == original
                for role in ('cash', 'passive', 't43', 'trend58')) and
            all(definition['roles'][role]['mechanism'] in MECHANISMS and
                plan['role_source_identities'][role] ==
                (extended if MECHANISMS[definition['roles'][role]['mechanism']] in extended_functions
                 else original) for role in controls),
            'single-ETF role sources differ from frozen runtime')
    expected = {}
    for name, identity in conditions.items():
        target = jobs.get(name)
        declared = (plan['source_identities'] if target == 'candidate' else
                    plan['role_source_identities'][target] if target else family)
        execution = original if declared == original else extended
        require((target is not None or name in expected_bases) and
                identity.get('sources') == declared and
                identity.get('execution_sources') == execution,
                'single-ETF account differs from its frozen role sources', role=name)
        expected[name] = execution
    return expected
