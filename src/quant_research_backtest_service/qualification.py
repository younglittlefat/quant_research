"""Describe what the verified account evidence supports in a signed evaluation."""

SCHEMA = 'qr-backtest-qualification-v1'

_TREND_FULL_SESSION_BAR = 'd5a5961ccb365d54d5bed71e719c03db3dbdf4d810260f7c0306752597e8394f'
_T43_ACCOUNT_FULL_SESSION_BAR = '89659f2e93f29ff95d0178038ba9615981602357d112fec789c2860245862d86'
_AER_DAILY_CAPACITY = 'e808721d5d238612b9863f79fef44af419163a5ae57f472ad5471d6b3be97453'
_C5_BASE = '0d20c302d2ad1d7b88cdd401e374c8f891458793b733833c41e9a449c4afd353'
_C5_CASH = '3ad9d1814564103ab5940aecb281cf2083cc079e88c926266c983553650e0d0b'

_HISTORICAL_LIMITATIONS = {
    'trend_following': ('opening_full_session_bar_lookahead',),
    'financial_sector_tactical_allocation': ('fractional_compatibility_units', 'adjusted_total_return_units'),
    'adaptive_etf_rotation': ('daily_adv_without_opening_depth',),
    'equity_market_neutral': ('c5_long_only_cash_without_financing_or_shorting',),
}


def _scope(basis):
    return {'schema': SCHEMA, 'basis': basis, 'live_opening_tradability_certified': False,
            'production_adoption_certified': False}


def _historical_proofs(lane, plan, manifest, *, original_t43):
    identity, audit = manifest['identity'], manifest['audit']
    sources = identity.get('computation_files', {})
    if (lane == 'trend_following' and identity.get('engine') == 'SignalTrend'
            and sources.get('markets/trend_account.py') == _TREND_FULL_SESSION_BAR):
        # This exact implementation uses full-session high, low and volume at simulated open.
        return {'opening_full_session_bar_lookahead': [_TREND_FULL_SESSION_BAR]}
    if original_t43 and lane == 'trend_following' and identity.get('engine') == 'PeriodTrend':
        from .t43_reconstruction import DEFINITIONS

        definitions = plan.get('historical_supplement', {}).get('definitions', {})
        if (definitions in ({item: digest} for item, digest in DEFINITIONS.items())
                and plan.get('source_identities', {}).get('original_account') == _T43_ACCOUNT_FULL_SESSION_BAR
                and identity.get('sources', {}).get('original_account') == _T43_ACCOUNT_FULL_SESSION_BAR):
            return {'opening_full_session_bar_lookahead': [_T43_ACCOUNT_FULL_SESSION_BAR]}
    if lane == 'adaptive_etf_rotation' and sources.get('lanes/aer_actual.py') == _AER_DAILY_CAPACITY:
        capacity = audit.get('capacity', {})
        if (isinstance(capacity, dict) and capacity.get('opening_tradability_certified') is False
                and capacity.get('scope') == 'prior signal-day observed 20-session amount; opening auction depth remains unobserved'):
            return {'daily_adv_without_opening_depth': [_AER_DAILY_CAPACITY]}
    if lane == 'equity_market_neutral' and identity.get('engine') == 'C5PeriodEMN':
        base = plan.get('delivery_contract', {}).get('base_provider', {}).get('entrypoint', {})
        if base.get('sha256') == _C5_BASE and sources.get('markets/cash_account.py') == _C5_CASH:
            return {'c5_long_only_cash_without_financing_or_shorting': [_C5_BASE, _C5_CASH]}
    if lane == 'financial_sector_tactical_allocation':
        from quant_research.markets.weight_integrity import validate_execution_contract_hash

        engine = audit.get('engine_integrity', {})
        contract = engine.get('execution_contract', {}) if isinstance(engine, dict) else {}
        if (isinstance(contract, dict) and contract.get('schema_version') == 'execution_contract.v1'
                and engine.get('status') == 'passed'
                and contract.get('lane_id') == lane and validate_execution_contract_hash(contract)['status'] == 'passed'):
            known = {}
            if contract.get('lot_policy') == 'fractional_compatibility':
                known['fractional_compatibility_units'] = [contract['contract_hash']]
            actions = contract.get('corporate_action_policy')
            if isinstance(actions, str) and actions.partition(';')[0] == 'adjusted_total_return_units':
                known['adjusted_total_return_units'] = [contract['contract_hash']]
            return known
    return {}


def historical_qualification(plan, verified_originals, *, original_t43=False):
    """Consume original identity and audit already matched to SHA-verified manifests."""
    lane = plan['lane']
    limitations = {name: [] for name in _HISTORICAL_LIMITATIONS.get(lane, ())}
    for manifest in verified_originals:
        for name, digests in _historical_proofs(lane, plan, manifest, original_t43=original_t43).items():
            limitations[name].append(digests)
    total = len(verified_originals)
    return {**_scope('historical_exact_reproduction'),
            'reproduced': ['original_account_tables', 'original_economic_evaluation'],
            'original_accounts_checked': total,
            'limitations': {name: {'status': 'confirmed' if proofs else 'unknown',
                                   'original_accounts_proven': len(proofs),
                                   'original_accounts_unproven': total - len(proofs),
                                   'proof_sha256': sorted({digest for proof in proofs for digest in proof})}
                            for name, proofs in limitations.items()}}


def listed_cash_qualification(source_accounts, *, native):
    """Bound engineering evidence to the verified inputs and cash profiles."""
    return {**_scope('listed_cash_engineering'),
            'source_evidence': {
                'signal_basis': ('reformed_from_operator_frozen_definition_and_history' if native
                                 else 'operator_frozen_targets'),
                'accounts': source_accounts,
            },
            'market_evidence': {'scope': 'operator_frozen_engineering_inputs',
                                'exchange_or_broker_records_verified': False}}
