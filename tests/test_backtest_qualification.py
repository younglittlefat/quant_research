import pytest

from quant_research.markets.weight_integrity import canonical_payload_hash
from quant_research_backtest_service.qualification import historical_qualification
from quant_research_backtest_service.t43_reconstruction import DEFINITION, ENGINE_SHA256, ITEM, TREND58_DEFINITION, TREND58_ITEM


TREND = 'trend_following'
FSTA = 'financial_sector_tactical_allocation'
AER = 'adaptive_etf_rotation'
EMN = 'equity_market_neutral'
TREND_SOURCE = 'd5a5961ccb365d54d5bed71e719c03db3dbdf4d810260f7c0306752597e8394f'
AER_SOURCE = 'e808721d5d238612b9863f79fef44af419163a5ae57f472ad5471d6b3be97453'
C5_SOURCE = '3ad9d1814564103ab5940aecb281cf2083cc079e88c926266c983553650e0d0b'
C5_PROVIDER = '0d20c302d2ad1d7b88cdd401e374c8f891458793b733833c41e9a449c4afd353'


def original(engine, sources=None, audit=None):
    return {'identity': {'engine': engine, 'computation_files': sources or {}}, 'audit': audit or {}}


def test_exact_reproduction_only_for_historical_cash_account_without_specific_proof():
    assert historical_qualification({'lane': 'bank_fire_cashflow'}, [original('SignalFire')]) == {
        'schema': 'qr-backtest-qualification-v1', 'basis': 'historical_exact_reproduction',
        'live_opening_tradability_certified': False, 'production_adoption_certified': False,
        'reproduced': ['original_account_tables', 'original_economic_evaluation'],
        'original_accounts_checked': 1, 'limitations': {},
    }


def test_trend_open_lookahead_requires_observed_source_in_matching_carrier():
    accounts = [original('SignalTrend', {'markets/trend_account.py': source}) for source in (TREND_SOURCE, '1' * 64)]
    accounts.append(original('OtherTrend', {'markets/trend_account.py': TREND_SOURCE}))
    qualifier = historical_qualification({'lane': TREND}, accounts)
    assert qualifier['limitations']['opening_full_session_bar_lookahead'] == {
        'status': 'confirmed', 'original_accounts_proven': 1, 'original_accounts_unproven': 2,
        'proof_sha256': [TREND_SOURCE],
    }
    assert qualifier['live_opening_tradability_certified'] is False


@pytest.mark.parametrize('definitions, expected', [
    ({ITEM: DEFINITION}, 'confirmed'),
    ({TREND58_ITEM: TREND58_DEFINITION}, 'confirmed'),
    ({TREND58_ITEM: DEFINITION}, 'unknown'),
    ({ITEM: DEFINITION, TREND58_ITEM: TREND58_DEFINITION}, 'unknown'),
])
def test_original_period_trend_opening_limitation_requires_one_admitted_definition(definitions, expected):
    plan = {'lane': TREND, 'historical_supplement': {'definitions': definitions},
            'source_identities': {'original_account': ENGINE_SHA256}}
    account = original('PeriodTrend')
    account['identity']['sources'] = {'original_account': ENGINE_SHA256}
    limitation = historical_qualification(plan, [account], original_t43=True)['limitations']
    assert limitation['opening_full_session_bar_lookahead']['status'] == expected


@pytest.mark.parametrize('changed', ('contract_hash', 'schema_version', 'lane_id', None))
def test_fsta_fractional_and_adjusted_units_require_verified_original_contract(changed):
    contract = dict(schema_version='execution_contract.v1', lane_id=FSTA, lot_policy='fractional_compatibility',
                    corporate_action_policy='adjusted_total_return_units; documented suspension marks')
    if changed in ('schema_version', 'lane_id'):
        contract[changed] = 'other'
    contract['contract_hash'] = '1' * 64 if changed == 'contract_hash' else canonical_payload_hash(contract)
    proof = original('PeriodFSTA', audit={'engine_integrity': {'status': 'passed', 'execution_contract': contract}})
    limitations = historical_qualification({'lane': FSTA}, [proof])['limitations']
    assert set(limitations) == {'fractional_compatibility_units', 'adjusted_total_return_units'}
    assert all(item == {'status': 'unknown' if changed else 'confirmed',
                        'original_accounts_proven': 0 if changed else 1, 'original_accounts_unproven': 1 if changed else 0,
                        'proof_sha256': [] if changed else [contract['contract_hash']]} for item in limitations.values())


def test_aer_daily_adv_does_not_certify_opening_and_needs_known_audit():
    files = {'lanes/aer_actual.py': AER_SOURCE}
    scope = 'prior signal-day observed 20-session amount; opening auction depth remains unobserved'
    markets = [original('ActualDailyETF', files, {'capacity': dict(scope=scope, daily_adv_passed=True,
                                                                 opening_tradability_certified=status)})
               for status in (False, True, 'false', None)]
    result = historical_qualification({'lane': AER}, markets)
    assert result['limitations']['daily_adv_without_opening_depth'] == {
        'status': 'confirmed', 'original_accounts_proven': 1, 'original_accounts_unproven': 3,
        'proof_sha256': [AER_SOURCE],
    }
    assert result['live_opening_tradability_certified'] is False


def test_emn_c5_long_only_proof_requires_pinned_cash_engine_and_carrier():
    accounts = [original(engine, {'markets/cash_account.py': C5_SOURCE}) for engine in ('C5PeriodEMN', 'PeriodEMN')]
    key = 'c5_long_only_cash_without_financing_or_shorting'
    assert historical_qualification({'lane': EMN}, accounts)['limitations'][key]['status'] == 'unknown'
    plan = {'lane': EMN, 'delivery_contract': {'base_provider': {'entrypoint': {'sha256': C5_PROVIDER}}}}
    assert historical_qualification(plan, accounts)['limitations'][key] == {
        'status': 'confirmed', 'original_accounts_proven': 1, 'original_accounts_unproven': 1,
        'proof_sha256': [C5_PROVIDER, C5_SOURCE],
    }
