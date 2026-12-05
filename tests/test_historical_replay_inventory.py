from hashlib import sha256

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replay import (
    LEGACY_SCHEMA, _frozen_frame, logical_account, replay_historical,
)
from quant_research_backtest_service import historical_replay
from quant_research_backtest_service.historical_replay_inventory import (
    ANNUAL_WINDOWS, _periods, select_chat_inventory,
)
from quant_research_backtest_service.historical_replay_index import (
    freeze_operator_snapshot, historical_census_check, operator_index,
)
from quant_research_backtest_service.historical_replay_catalog import freeze_historical_catalog, historical_catalog_scope
from quant_research_backtest_service.historical_replay_cache import VerifiedBooks
from quant_research.adapters.central import resolve_evidence
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json


def _comparison(cohort, window, capital, attempt='1'):
    return {'cohort': cohort, 'start': window[0], 'end': window[1], 'initial_cash': capital,
            'started_at': f'2026-11-17T00:0{attempt}:00+00:00', 'comparison_id': attempt}


def test_standard_periods_keep_continuous_cutoff_and_cohort_capital():
    rows = [_comparison(name, dates, 50_000) for name, dates in ANNUAL_WINDOWS.items()]
    rows.extend([
        _comparison('continuous', ('2020-01-02', '2026-09-30'), 50_000),
        _comparison('continuous', ('2020-01-02', '2026-11-17'), 50_000, '2'),
        _comparison('cash_start_2026', ('2026-01-05', '2026-09-30'), 50_000),
        _comparison('cash_start_2026', ('2026-01-05', '2026-11-17'), 100_000, '2'),
    ])
    assert _periods(rows)['continuous']['end'] == '2026-09-30'
    rows.append(_comparison('cash_start_2026', ('2026-01-05', '2026-11-17'), 50_000, '2'))
    selected = _periods(rows)
    assert selected['continuous']['end'] == selected['cash_start_2026']['end'] == '2026-11-17'
    assert set(row['initial_cash'] for row in selected.values()) == {50_000}


def test_chat_scope_excludes_full_definitions_absent_from_thread():
    def item(name, run):
        return {'scope': 'additional_registered_full_periods', 'lane': 'equity_market_neutral',
                'item_id': name, 'candidate_id': name, 'cutoff': '2026-09-30',
                'periods': [{'item_id': name, 'run_id': run}]}

    data = {'definitions': [item('E53-01', 'research-period-emn-20261006'),
                            item('E53-09', 'research-period-emn-20261006')],
            'partial': [{'item_id': 'EMN42-B1'}]}
    pinned = select_chat_inventory(data)
    assert [row['item_id'] for row in pinned['definitions']] == ['E53-01']
    assert [row['item_id'] for row in pinned['registered_only']] == ['E53-09']
    assert pinned['partial'][0]['source_turn']


def test_operator_index_preserves_original_gap_and_recovery(tmp_path):
    scope = {'item_id': 'FSTA10-02', 'lane': 'financial_sector_tactical_allocation', 'source_turn': 'historical-turn',
             'scope': 'attributed_partial', 'missing': ['continuous']}
    original = {'item_id': scope['item_id'], 'lane': scope['lane'], 'cohort': 'cash_start_2020', 'run_id': 'original',
                'comparison_id': 'comparison', 'candidate_id': 'candidate', 'revision': 'rev', 'trial_id': None,
                'start': '2020-01-02', 'end': '2020-12-31', 'started_at': '2026-11-17T00:00:00+00:00',
                'kind': 'campaign', 'initial_cash': 50_000, 'result_ref': {'path': 'result.json', 'sha256': 'a' * 64}}
    write_json(tmp_path / 'conversation-attributed.json', {'source_chat': 'chat', 'partial': []})
    write_json(tmp_path / 'conversation-partial-supplement.json', {'source_chat': 'chat',
               'partial': [{**scope, 'periods': [original]}]})
    write_json(tmp_path / 'admitted/case.json', {'rows': [{**original, 'state': 'metadata_blocked'}]})
    repaired = tmp_path / 'admitted/case-recovery.json'
    recovered = {**original, 'state': 'descriptor_ready', 'execution': {'run_id': 'original'},
                 'matrix': {'role': 'candidate'}, 'result_ref': {**original['result_ref'], 'bytes': 1024}}
    write_json(repaired, {'rows': [recovered]})
    output = tmp_path / 'index.json'
    assert operator_index(tmp_path, output) == {'descriptor_ready': 1, 'original_gap': 1}
    index = read_json(output)
    ready, gap = index['rows']
    assert ready['descriptor']['file'] == 'admitted/case-recovery.json'
    assert ready['previous_descriptors'][0]['state'] == 'metadata_blocked'
    assert index['descriptor_files'][ready['descriptor']['file']]['sha256'] == file_hash(repaired)
    assert gap['cohort'] == 'continuous' and 'descriptor' not in gap
    frozen = freeze_operator_snapshot(output)
    assert freeze_operator_snapshot(output) == frozen
    frozen_path = output.with_name(f"index-{frozen['sha256']}.json")
    assert frozen_path.read_bytes() == output.read_bytes()
    census = historical_census_check(frozen_path, completed_count=1, missing_count=1)
    assert census['verified_scope_cells'] == 2 and census['status_counts'] == index['counts']
    with pytest.raises(EvidenceError, match='scope counts differ'):
        historical_census_check(frozen_path, completed_count=2, missing_count=1)
    write_json(repaired, {'rows': [{**recovered, 'result_ref': {'path': 'result.json', 'sha256': 'b' * 64}}]})
    with pytest.raises(EvidenceError, match='misses the original cell identity'):
        operator_index(tmp_path, output)


def test_logical_accounts_keep_controls_and_scenarios():
    plan = {'account_jobs': [('candidate', 'candidate', 1, 1, False),
                             ('candidate_cost5', 'candidate', 5, 1, False),
                             ('control:cash:delay', 'control:cash', 1, 2, False)]}
    assert logical_account('candidate', plan) == ('candidate', 'normal')
    assert logical_account('base:candidate_cost5', plan) == ('base:candidate', 'cost5')
    assert logical_account('control:cash:delay', plan) == ('control:cash', 'delay')


@pytest.mark.parametrize(('lane', 'engine', 'legacy', 'expected'), [
    ('adaptive_etf_rotation', 'ActualDailyETF', True, ('frozen_provider', 'original_provider_preparation')),
    ('adaptive_etf_rotation', 'PeriodAER', True, ('frozen_formation', 'archived_provider_formations')),
    ('adaptive_etf_rotation', 'ActualDailyETF', False, ('frozen_formation', 'original_account_formation_tables')),
    ('trend_following', 'SignalTrend', True, ('frozen_provider', 'regenerated_signals_and_native_deployed_base')),
    ('financial_sector_tactical_allocation', 'SignalFSTA', True, ('frozen_provider', 'regenerated_provider_signals')),
])
def test_historical_formation_scope_uses_actual_packet_and_provider_boundary(monkeypatch, lane, engine, legacy, expected):
    providers = {} if legacy else {'candidate': {'config': {'packet_ref': {'sha256': 'a' * 64}}}}
    accounts = {'candidate': {'identity': {'engine': engine}}}
    monkeypatch.setattr(historical_replay, '_load', lambda _: (
        None, {'lane': lane}, {}, providers, accounts, {}, {}, None, {}))
    workload = historical_replay._Accounts({'schema': LEGACY_SCHEMA if legacy else 'historical_campaign_replay_v1'})
    assert workload.formation_scope() == expected
    if legacy:
        assert not workload.aer_packet and not workload.trend_packet


def test_frozen_input_read_uses_verified_bytes(tmp_path):
    file = tmp_path / 'frozen_targets.parquet'
    original = pd.DataFrame({'target_weight': [0.1, 0.4]})
    original.to_parquet(file)
    manifest = {'tables': {'frozen_targets': {'file': file.name, 'sha256': sha256(file.read_bytes()).hexdigest(),
                                             'columns': ['target_weight'], 'rows': 2}}}
    pd.testing.assert_frame_equal(_frozen_frame(tmp_path, manifest, 'frozen_targets', tmp_path), original)
    pd.DataFrame({'target_weight': [0.2, 0.3]}).to_parquet(file)
    with pytest.raises(EvidenceError, match='frozen table bytes changed'):
        _frozen_frame(tmp_path, manifest, 'frozen_targets', tmp_path)


def test_offline_child_resolves_only_admitted_objects(tmp_path, monkeypatch):
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    class ReadCatalog:
        def object_path(self, digest):
            return tmp_path / 'objects' / digest[:2] / digest[2:4] / digest

        def resolve_many(self, digests):
            return {digest: self.object_path(digest) for digest in digests}

    store = ReadCatalog()
    data = b'true financial reproduction input'
    digest = sha256(data).hexdigest()
    source = store.object_path(digest)
    source.parent.mkdir(parents=True)
    source.write_bytes(data)
    frozen = {'path': str(tmp_path / 'former-source.parquet'), 'sha256': digest}
    review = tmp_path / 'review.json'
    write_json(review, {'account_refs': [frozen]})
    review_data = review.read_bytes()
    execution = {'workspace': str(tmp_path), 'economic_review_ref': {'path': str(review),
                 'sha256': sha256(review_data).hexdigest(), 'bytes': len(review_data)}}
    reference = freeze_historical_catalog(execution, [], tmp_path / 'catalog.json', store=store)
    with historical_catalog_scope({**execution, 'archive_catalog_ref': reference}):
        assert resolve_evidence(frozen, tmp_path) == source
        with pytest.raises(EvidenceError, match='absent from the admitted read-only catalog'):
            resolve_evidence({**frozen, 'sha256': '0' * 64}, tmp_path)
        source.write_bytes(b'corrupt')
        with pytest.raises(EvidenceError, match='differs from the admitted catalog'):
            resolve_evidence(frozen, tmp_path)


def test_historical_read_accepts_only_exact_restored_original_bytes(tmp_path, monkeypatch):
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    data = b'original valuation authority bytes'
    digest = sha256(data).hexdigest()
    restored = tmp_path / digest
    restored.write_bytes(data)
    original = {'path': str(tmp_path / 'original-not-physically-present.json'), 'sha256': digest}
    binding = {'restored_source_refs': {digest: {'path': str(restored), 'bytes': len(data), 'sha256': digest}}}
    with historical_catalog_scope(binding):
        assert resolve_evidence(original, tmp_path) == restored
        restored.write_bytes(b'changed original valuation bytes!!')
        with pytest.raises(EvidenceError, match='restored original evidence bytes differ'):
            resolve_evidence(original, tmp_path)


def test_legacy_local_cache_configuration_cannot_enable_book_reuse(tmp_path):
    attempts, cache = tmp_path / 'attempts', tmp_path / 'reuse'
    source, target = attempts / 'prior', attempts / 'next'
    original = tmp_path / 'original'
    for folder in (source, target, cache, original):
        folder.mkdir(parents=True, exist_ok=True)
    config = {'root': str(cache), 'attempts': str(attempts)}
    identity = {'initial_cash': 50_000, 'cohort': 'cash_start_2020', 'input_sha256': 'a' * 64}
    aid = canonical_hash(identity)
    tables = {'daily_equity': pd.DataFrame({'nav': [50_000.0, 50_001.0]})}
    RunStore(source).save_account(aid, tables, identity, {'status': 'passed'})
    prior = source / 'accounts' / aid
    write_json(prior / 'verification.json', {'new_account_id': aid, 'independent_audit': {'status': 'passed'},
                                           'exact_table_comparison': {'status': 'passed'}})
    with pytest.raises(ValueError, match='invalid_historical_cache_trust'):
        VerifiedBooks(config, target, original)


def test_direct_replay_rejects_wrong_original_fee_or_clock_before_writing(tmp_path):
    original = tmp_path / 'original'
    original.mkdir()

    def ref(name, content):
        path = tmp_path / name
        write_json(path, content)
        return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}

    plan = {'lane': 'bank_fire_cashflow', 'initial_cash': 50_000,
            'experiments': [{'item_id': 'frozen'}],
            'delivery_contract': {'sessions': ['2020-01-02', '2020-01-03']},
            'account_jobs': [['candidate', 'candidate', 1, 1, False]]}
    pid = canonical_hash(plan)
    identity = {'initial_cash': 50_000, 'cost': 2, 'delay': 2, 'withdrawal': False}
    account = {'identity': identity, 'account_id': canonical_hash(identity), 'audit': {'status': 'passed'}}
    comparison = f'campaign:{pid}:frozen'
    workload = {'item_id': 'frozen', 'plan_id': pid, 'native_accounts': {'candidate': account},
                'base_accounts': {'base:candidate': account}, 'base_equivalences': {}}
    result = {'item_id': 'frozen', 'plan_id': pid, 'status': 'completed', 'delivery_comparison_id': comparison,
              'accounts': workload['native_accounts'], 'base_accounts': workload['base_accounts'],
              'base_equivalences': {}}
    execution = {'schema': LEGACY_SCHEMA, 'workspace': str(tmp_path), 'original_account_root': str(original),
                 'comparison_id': comparison, 'plan_ref': ref('plan.json', plan),
                 'workload_ref': ref('workload.json', workload), 'result_ref': ref('result.json', result)}
    output = tmp_path / 'attempt'
    with pytest.raises(EvidenceError, match='differs from its planned role'):
        replay_historical(execution, output)
    assert not output.exists()


def test_fsta_persisted_audit_and_engine_only_receipt_are_both_checked():
    from quant_research.markets.weight_integrity import canonical_payload_hash, validate_execution_contract_hash

    contract = {'execution_clock': 'next_open'}
    contract['contract_hash'] = canonical_payload_hash(contract)
    integrity = {'status': 'passed', 'blockers': [], 'execution_contract': contract,
                 'checks': {'execution_contract_hash': validate_execution_contract_hash(contract)}}
    readback = {'status': 'passed', 'max_cash_error_cny': 0.0}
    full = {**readback, 'engine_integrity': integrity}
    check = historical_replay._checked_account_audit
    lane = 'financial_sector_tactical_allocation'
    assert check(lane, readback, full, full.copy(), 'bank') == {'in_flight_fsta_integrity_sha256': canonical_hash(integrity)}
    with pytest.raises(EvidenceError, match='persisted account audit differs'):
        check(lane, {**readback, 'max_cash_error_cny': 1.0}, full, full, 'bank')
    with pytest.raises(EvidenceError, match='replay audit differs'):
        check(lane, readback, {**full, 'engine_integrity': {}}, full, 'bank')
    with pytest.raises(EvidenceError, match='independent account audit differs'):
        check('bank_fire_cashflow', readback, full, full, 'bank')


def test_fsta_original_audit_preflight_checks_each_book_before_any_replay(tmp_path, monkeypatch):
    roles = []
    workload = historical_replay._Accounts.__new__(historical_replay._Accounts)
    workload.plan = {'lane': 'financial_sector_tactical_allocation'}
    workload.source_root = tmp_path / 'original'
    workload.gold = {
        'candidate': {'account_id': 'one'},
        'alias': {'account_id': 'one'},
        'control': {'account_id': 'two'},
    }

    def original_manifest(name):
        roles.append(name)
        if name == 'control':
            raise EvidenceError('continuity', 'original frozen audit differs')

    workload.original_manifest = original_manifest
    monkeypatch.setattr(historical_replay, '_Accounts', lambda *args, **kwargs: workload)
    monkeypatch.setattr(historical_replay, '_original_execution', lambda *args: {})
    output = tmp_path / 'attempt'

    with pytest.raises(EvidenceError, match='original frozen audit differs'):
        historical_replay._replay_historical({}, output)

    assert roles == ['candidate', 'control']
    assert not output.exists()
