from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.adapters.storage import read_json
from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.historical_trend_legacy import _replay_deployed, _stage, supports_legacy_trend_carrier
from quant_research_backtest_service.historical_trend_signals import _period_signal_module


def test_imported_trend_changes_only_original_targets_window(tmp_path):
    source = tmp_path / 'original-etf.py'
    source.write_text(
        "def targets():\n    return ('2021-07-01', 63, '2026-07-16')\n"
        "def original_reference():\n    return ('2021-07-01', '2026-07-16')\n",
        encoding='utf-8',
    )
    module = _period_signal_module(source, {'start': '2024-01-02', 'end': '2024-12-31'})
    assert module.targets() == ('2024-01-02', 63, '2024-12-31')
    assert module.original_reference() == ('2021-07-01', '2026-07-16')
    source.write_text("def targets():\n    return ('2026-07-16', '2021-07-01')\n", encoding='utf-8')
    with pytest.raises(EvidenceError, match='original|boundaries'):
        _period_signal_module(source, {'start': '2024-01-02', 'end': '2024-12-31'})


def test_native_trend_replays_each_accounts_actual_state_without_saved_books(tmp_path):
    portfolios = []
    runtime = {'frozen': 'fixture'}

    def native(*, config_path, as_of_date, portfolio_snapshot, dry_run, strategy_id):
        assert Path(config_path).name == 'config.json'
        assert dry_run and strategy_id == 'deployed_fixture'
        portfolios.append((as_of_date, read_json(portfolio_snapshot)))
        return {'result': {'orders': [], 'cash_observed': portfolios[-1][1]['cash']}}

    def funded_book(quotes, events, dates, decide, *, initial_cash, cost, delay):
        assert quotes == 'raw-quotes' and events == 'raw-events'
        assert (initial_cash, cost, delay) == (100_000, 2., 1)
        first = decide(dates[0], {'cash': initial_cash, 'holdings': {}})
        second = decide(dates[1], {'cash': 87_600, 'holdings': {'ETF': 1_000}})
        return {'decisions': [first, second]}, {}

    boundary = SimpleNamespace(load_engine=lambda restored: native if restored is runtime else None,
        config_for=lambda runtime, scratch, vintage: scratch / 'config.json',
        normalize=lambda result: result, STRATEGY='deployed_fixture', cached_scans=lambda *args: nullcontext())
    adapter = SimpleNamespace(replay_inputs=(runtime, boundary, 'raw-quotes', 'raw-events', ['day-1', 'day-2']),
        replay_scratch=tmp_path, engine=SimpleNamespace(replay=funded_book), initial_cash=100_000,
        audit=lambda tables, targets, cost: {'observed': tables['decisions'][1]['cash_observed']})
    for _ in range(2):
        _, audit = _replay_deployed(adapter, None, None, cost=2., delay=1, withdrawal=False, account_id='retry')
        assert audit == {'observed': 87_600}
    assert len(list(tmp_path.iterdir())) == 2
    assert portfolios[1] == ('day-2', {'cash': 87_600, 'holdings': {'ETF': 1_000}})


def test_historical_staging_keeps_wrong_bytes_out_of_reusable_input_root(tmp_path):
    original = tmp_path / 'archived'
    planned = tmp_path / 'inputs' / 'engine'
    digest = sha256(b'original').hexdigest()
    original.write_bytes(b'changed')
    with pytest.raises(EvidenceError, match='archived trend input differs'):
        _stage(original, planned, digest)
    assert not list(planned.parent.iterdir())
    original.write_bytes(b'original')
    assert _stage(original, planned, digest) == planned
    assert _stage(None, planned, digest) == planned


@pytest.mark.parametrize(('engine', 'name', 'receipt'), [
    ('PeriodTrend', 'runtime_carrier.py', '4da7063c97923f76ca4ac0bcb09a7a68285e91e0a7eaba1262b4e082277e6d8d'),
    ('ImportedPeriodTrend', 'source_router.py', 'd7845807791fb09d5936996fa6f5582b340732b054cd02e152c96026411e8053'),
    ('ImportedPeriodTrend', 'source_router.py', '8eedaa10a2caec790c9af169fd9de99b066d4e91cb0138fabae48c4ee49e628e'),
    ('Gap2024', 'source_router.py', '06a8652272ac1f327fe6a7b08ee635b10e26b517638eeadd077eece6f91f794c'),
])
def test_legacy_router_admission_is_bound_to_the_archived_callback(engine, name, receipt):
    assert supports_legacy_trend_carrier(engine, {'entrypoint': {'path': name, 'sha256': receipt}})
    assert not supports_legacy_trend_carrier(engine, {'entrypoint': {'path': name, 'sha256': '0' * 64}})
