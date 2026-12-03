"""Bounded native market-statistics reuse against a signed production oracle."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.storage import collection_reuse
from quant_research.continuity.contracts import verify_ref
from quant_research_signal_runtime import trend_deployed as bridge
from quant_research_signals import trend_deployed as pure

INDEX = Path(r"\\FNOS\backtesting_archive\quant_research\tests\three-lane-input-readiness-20261113\trend\input-index-v4.json")
INDEX_SHA = "09bdddb573a24e8b5554950f15cc4173191d758b35ed7563c3787be6e078b95d"


@pytest.fixture(scope="module")
def oracle_case():
    assert hashlib.sha256(INDEX.read_bytes()).hexdigest() == INDEX_SHA
    index = json.loads(INDEX.read_bytes())
    archive = verify_ref(index["production_oracle"]["frozen_inputs_archive"], Path.cwd())
    with zipfile.ZipFile(archive) as frozen:
        quote_member = next(name for name in frozen.namelist()
                            if name.startswith("inputs/quotes/") and name.endswith(".parquet"))
        quotes = pd.read_parquet(io.BytesIO(frozen.read(quote_member)))
        example = next(name for name in sorted(frozen.namelist())
                       if name.startswith("production_bridge/") and name.endswith("result.original.json"))
        folder = example.rsplit("/", 1)[0]
        result = json.loads(frozen.read(example))
        portfolio = json.loads(frozen.read(f"{folder}/portfolio.input.json"))
        config = json.loads(frozen.read(f"{folder}/effective_config.original.json"))
        symbols = pd.read_csv(io.BytesIO(frozen.read(f"{folder}/compatible_pool.csv"))).ts_code.tolist()
    prepared = bridge.prepare_market(quotes, symbols)
    return result["as_of_date"], portfolio, config, symbols, prepared, result["result"]


def _exact(actual, expected):
    assert json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
        expected, sort_keys=True, allow_nan=False)


def test_frozen_market_reuses_facts_and_reprices_each_portfolio(oracle_case, monkeypatch):
    day, portfolio, config, symbols, prepared, original_decision = oracle_case
    monkeypatch.setattr(bridge, 'prepare_market', lambda quotes, pool: deepcopy(prepared))
    model = bridge.FrozenFamilyMix(None, symbols, config)
    first = model.decision(day, portfolio)
    _exact(first, original_decision)
    first['component_runs'][0]['signals'].clear()
    first['scores'].clear()
    _exact(model.decision(day, portfolio), original_decision)
    other = deepcopy(portfolio)
    other['cash'] = other['total_value'] = 200000.
    other['holdings'] = {}
    _exact(model.decision(day, other),
           bridge.decision(day, other, quotes=prepared, symbols=symbols, config=config))
    assert (model._daily.hits, model._daily.misses) == (2, 1)
    fresh = bridge.FrozenFamilyMix(None, symbols, config)
    assert fresh._daily.hits == fresh._daily.misses == 0


def test_worker_scopes_reuse_only_identical_market_facts(oracle_case, monkeypatch):
    day, portfolio, config, symbols, snapshot, expected = oracle_case
    prepared = deepcopy(snapshot)
    monkeypatch.setattr(bridge, 'prepare_market', lambda quotes, pool: deepcopy(prepared))
    with bridge.family_mix_market_scope('replay'):
        first = bridge.FrozenFamilyMix(None, symbols, config)
        _exact(first.decision(day, portfolio), expected)
    with bridge.family_mix_market_scope('verify'):
        audit = bridge.FrozenFamilyMix(None, symbols, config)
        assert audit._daily is not first._daily
        _exact(audit.decision(day, portfolio), expected)
    with bridge.family_mix_market_scope('replay'):
        second = bridge.FrozenFamilyMix(None, symbols, config)
        assert second._daily is first._daily
        hits = second._daily.hits
        _exact(second.decision(day, portfolio), expected)
        assert second._daily.hits == hits + 1
        symbol = next(iter(prepared.frames))
        prepared.frames[symbol].iloc[-1, 0] *= 1.001
        changed = bridge.FrozenFamilyMix(None, symbols, config)
        assert changed._source != second._source
        misses = changed._daily.misses
        changed.decision(day, portfolio)
        assert changed._daily.misses == misses + 1


def test_market_cache_source_and_scope(oracle_case, monkeypatch):
    day, portfolio, config, symbols, prepared, expected = oracle_case
    kwargs = dict(quotes=prepared, symbols=symbols, config=config)
    _exact(bridge.decision(day, portfolio, **kwargs), expected)
    with collection_reuse() as scope:
        cache = scope["market"]
        _exact(bridge.decision(day, portfolio, **kwargs), expected)
        assert (cache.hits, cache.misses) == (0, 1)
        _exact(bridge.decision(day, portfolio, **kwargs), expected)
        assert (cache.hits, cache.misses) == (1, 1)

        # A changed quote byte, asset order, date, implementation or schema
        # must use a distinct key. Native scans can remain cached separately.
        frame_by_symbol = dict(prepared.frames)
        symbol = next(iter(frame_by_symbol))
        frame = frame_by_symbol[symbol].copy(deep=True)
        frame.loc[frame.index[frame.index <= pd.Timestamp(day)][-1], "close"] *= 1.001
        frame_by_symbol[symbol] = frame
        changed = bridge.PreparedTrendMarket(prepared.symbols, frame_by_symbol, prepared.scan_identity)
        bridge.decision(day, portfolio, quotes=changed, symbols=symbols, config=config)
        assert cache.misses == 2
        reordered = bridge.PreparedTrendMarket(tuple(reversed(symbols)), prepared.frames, prepared.scan_identity)
        bridge.decision(day, portfolio, quotes=reordered, symbols=list(reversed(symbols)), config=config)
        assert cache.misses == 3

        scanner = bridge.native_scan_component
        before = (cache.hits, cache.misses)
        _exact(bridge.decision(day, portfolio, scan_component=lambda *args: scanner(*args), **kwargs), expected)
        assert (cache.hits, cache.misses) == before
    def forbidden_cache_helper(*args, **kwargs):
        raise AssertionError("no scope must use the ordinary pure target path")

    monkeypatch.setattr(bridge, "family_mix_market_statistics", forbidden_cache_helper)
    _exact(bridge.decision(day, portfolio, **kwargs), expected)


def test_market_cache_mutation_and_failure(oracle_case, monkeypatch):
    day, portfolio, config, symbols, prepared, expected = oracle_case
    kwargs = dict(quotes=prepared, symbols=symbols, config=config)
    original = bridge.family_mix_target

    class DeliberateMutation(Exception):
        pass

    def mutate(*args, **kwargs):
        scores, clusters = kwargs["market_statistics"]
        scores.loc[0, "raw_score"] = 123456.0
        clusters[next(iter(clusters))] = 123456
        raise DeliberateMutation

    with collection_reuse() as scope:
        cache = scope["market"]
        monkeypatch.setattr(bridge, "family_mix_target", mutate)
        with pytest.raises(DeliberateMutation):
            bridge.decision(day, portfolio, **kwargs)  # Miss-owned value.
        with pytest.raises(DeliberateMutation):
            bridge.decision(day, portfolio, **kwargs)  # Hit-owned copy.
        assert (cache.hits, cache.misses) == (1, 1)
        monkeypatch.setattr(bridge, "family_mix_target", original)
        _exact(bridge.decision(day, portfolio, **kwargs), expected)
        assert cache.hits == 2
        score, clusters = pure.family_mix_market_statistics(
            bridge.market_frames(prepared, symbols, day), day, bridge.effective_config(config))
        assert score.loc[0, "raw_score"] != 123456.0
        assert 123456 not in clusters.values()


def test_market_cache_exact_orders_and_key_boundaries(oracle_case, monkeypatch):
    day, portfolio, config, symbols, prepared, expected = oracle_case
    kwargs = dict(quotes=prepared, symbols=symbols, config=config)
    frames = bridge.market_frames(prepared, symbols, day)
    fingerprints = {symbol: (hashlib.sha256(frame.to_json().encode()).hexdigest(),)
                    for symbol, frame in frames.items()}
    effective = bridge.effective_config(config)
    key = bridge._market_statistics_key(prepared, day, symbols, fingerprints, effective)
    assert bridge._market_statistics_key(prepared, "2020-01-02", symbols, fingerprints, effective) != key
    assert bridge._market_statistics_key(prepared, day, list(reversed(symbols)), fingerprints, effective) != key
    altered = deepcopy(effective)
    altered["clustering"]["cut_threshold"] += .01
    assert bridge._market_statistics_key(prepared, day, symbols, fingerprints, altered) != key
    altered = deepcopy(effective)
    altered["scoring"]["momentum_weights"] = {"20d": .4, "60d": .3, "120d": .3}
    assert bridge._market_statistics_key(prepared, day, symbols, fingerprints, altered) != key
    different = bridge.PreparedTrendMarket(prepared.symbols, prepared.frames, "f" * 64)
    assert bridge._market_statistics_key(different, day, symbols, fingerprints, effective) != key
    monkeypatch.setattr(bridge, "MARKET_STATISTICS_SCHEMA", "trend_market_statistics_v2")
    assert bridge._market_statistics_key(prepared, day, symbols, fingerprints, effective) != key
    monkeypatch.setattr(bridge, "MARKET_STATISTICS_SCHEMA", "trend_market_statistics_v1")
    with collection_reuse() as scope:
        first = bridge.decision(day, portfolio, **kwargs)
        second = bridge.decision(day, portfolio, **kwargs)
        _exact(first, expected)
        _exact(second, expected)
        assert first["orders"] == second["orders"] == expected["orders"]
        assert scope["market"].hits == scope["market"].misses == 1
