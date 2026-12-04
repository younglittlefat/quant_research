"""Operator setup checks that do not install releases or start financial jobs."""

import pytest

from ops.backtest_service.admit_trend_suite import COHORT_ORDER, _retain, transport_manifest
from quant_research.continuity.provider_binding import reference
from quant_research.core.experiment import canonical_hash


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
