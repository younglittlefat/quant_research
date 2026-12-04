"""Operator setup checks that do not install releases or start financial jobs."""

import pytest

from ops.backtest_service.admit_trend_suite import COHORT_ORDER, _retain, _suite_cost_policy, transport_manifest
from quant_research.adapters.storage import write_json
from quant_research.continuity.provider_binding import reference
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import plan_filename
from quant_research_backtest_service.trend_round import LIVE_DAILY_COST


def test_transport_binds_exact_eight_plans_to_new_task_and_provider():
    settings = {'build_sha256': 'b' * 64, 'key_id': 'eng-key',
                'public_key_hex': 'c' * 64, 'store_prefix': 'qr_bt_eng_t43_salvage_',
                'archive_root': r'\\fnos\backtesting_archive\quant_research\tests\service'}
    prior = {**settings, 'schema': 'signed_service_batch_v1', 'task_id': 'old',
             'process_tree_rss_bytes': 4 << 30}
    provider = {'config': {'role': 'family_mix'}}
    plans = {cohort: {'sha256': str(index)} for index, cohort in enumerate(COHORT_ORDER)}
    result = transport_manifest('research-' + 'a' * 32, settings, provider, plans, prior)
    assert result['task_id'] == 'research-' + 'a' * 32
    assert result['base_provider_sha256'] == canonical_hash(provider)
    assert result['plan_refs'] == plans
    assert result['process_tree_rss_bytes'] == 4 << 30
    assert set(result) == {'schema', 'task_id', 'lane', 'environment', 'build_sha256',
                           'key_id', 'public_key_hex', 'plan_refs', 'base_provider_sha256',
                           'store_prefix', 'archive_root', 'concurrency', 'process_tree_rss_bytes'}
    with pytest.raises(ValueError, match='cohort'):
        transport_manifest('task', settings, provider, {'continuous': plans['continuous']})
    with pytest.raises(ValueError, match='authority'):
        transport_manifest('task', settings, provider, plans,
                           {**prior, 'public_key_hex': 'd' * 64})


def test_frozen_transport_retries_only_with_same_content(tmp_path):
    path = tmp_path / 'service-transport-v1.json'
    first = {'task_id': 'research-' + 'a' * 32}
    assert _retain(path, first) == reference(path)
    assert _retain(path, first) == reference(path)
    with pytest.raises(ValueError, match='frozen evidence differs'):
        _retain(path, {'task_id': 'research-' + 'b' * 32})


def test_suite_uses_live_cost_for_new_trials_and_preserves_frozen_legacy_cohorts(tmp_path):
    digest = '7' * 64
    assert _suite_cost_policy(tmp_path, 'R', digest, None, None) is True
    assert _suite_cost_policy(tmp_path, 'R', digest, False, None) is False
    assert _suite_cost_policy(tmp_path, 'R', digest, None, {'continuous': 'retained'}) is False
    with pytest.raises(ValueError, match='funded accounts'):
        _suite_cost_policy(tmp_path, 'R', digest, True, {'continuous': 'retained'})

    plans = tmp_path / 'plans'
    plans.mkdir()
    write_json(plans / plan_filename('R-continuous', digest), {'execution': {}})
    assert _suite_cost_policy(tmp_path, 'R', digest, None, None) is False
    with pytest.raises(ValueError, match='new suite trial prefix'):
        _suite_cost_policy(tmp_path, 'R', digest, True, None)

    write_json(plans / plan_filename('R-cash-start-2020', digest), {'execution': {'cost_policy': LIVE_DAILY_COST}})
    with pytest.raises(ValueError, match='different execution costs'):
        _suite_cost_policy(tmp_path, 'R', digest, None, None)
