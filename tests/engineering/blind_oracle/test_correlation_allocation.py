import numpy as np
import pandas as pd

from ops.blind_oracle.aer_orders import strategy_payload, target_roles
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.adapters.market import correlation_replacement_ranks
from quant_research_blind_oracle.schema import VaultSpec


ENTITIES = tuple(f"ETF-{letter}" for letter in "ABCDEFG")
THRESHOLDS = (0.50, 0.60, 0.70, 0.80, 0.90)


def correlation_fixture():
    rng = np.random.default_rng(20261211)
    basis = rng.normal(size=(20, 7))
    basis -= basis.mean(axis=0)
    basis, _ = np.linalg.qr(basis)
    anchor = basis[:, 0]
    correlations = (0.99, 0.85, 0.75, 0.65, 0.55, 0.10)
    series = [anchor]
    for column, correlation in enumerate(correlations, start=1):
        series.append(correlation * anchor + np.sqrt(1 - correlation**2) * basis[:, column])
    return np.column_stack(series)


def make_targets(entities=ENTITIES, correlations=None, cluster_seed=1):
    dates = pd.bdate_range("2020-01-02", periods=22).strftime("%Y-%m-%d")
    order = [ENTITIES.index(entity) for entity in entities]
    correlated = correlation_fixture() if correlations is None else correlations
    panel = np.full((len(dates), len(ENTITIES)), np.nan)
    panel[1:21] = correlated
    panel[21] = np.arange(len(ENTITIES), dtype=float)
    returns = pd.DataFrame(panel[:, order], index=dates, columns=entities)
    vol = pd.DataFrame(0.01, index=dates, columns=entities)
    can_buy = np.ones(returns.shape, dtype=bool)
    cluster_id = np.random.default_rng(cluster_seed).integers(0, 8, size=returns.shape)
    raw = {
        "can_buy": can_buy,
        "turnover_rank": np.broadcast_to(
            [len(ENTITIES) - ENTITIES.index(entity) for entity in entities], returns.shape),
        "cluster_id": cluster_id,
    }
    scores = np.broadcast_to(
        [len(ENTITIES) - ENTITIES.index(entity) for entity in entities], returns.shape).copy()

    adapter = AERETF()
    vault = VaultSpec("V1", "contaminated_retest")
    campaign = "correlation-engineering"
    adapter._session.key = (campaign, vault, entities, b"seed", None, None, None)
    adapter._session.last = (returns, vol, None)
    adapter._session.raw = raw
    adapter._session.cache = {}
    adapter._session.correlation_returns = returns
    return adapter, campaign, vault, entities, scores, dates


def construction(correlation_limit=None):
    result = dict(top_k=2, volatility_target=0.95, rebalance_step=10,
                  weight_cap=0.5, mode="long_only")
    if correlation_limit is not None:
        result["correlation_limit"] = correlation_limit
    return result


def targets_for(limit=None, entities=ENTITIES, cluster_seed=1, correlations=None):
    adapter, campaign, vault, entities, scores, dates = make_targets(
        entities, correlations=correlations, cluster_seed=cluster_seed)
    target = adapter.target_weights(campaign, vault, entities, scores, construction(limit))
    return target, dates


def test_five_thresholds_make_distinct_close_only_targets():
    selected = []
    parent, _ = targets_for()
    for limit in THRESHOLDS:
        target, dates = targets_for(limit)
        assert target.neighbor == parent.grid
        selected.append(tuple(sorted(target.grid[dates[20]])))
        for weights in target.grid.values():
            assert len(weights) <= 2
            assert all(0 < weight <= 0.5 for weight in weights.values())
            assert sum(weights.values()) <= 1.0
        for day, weights in target.grid.items():
            row = target.returns.index.get_loc(day)
            assert all(target.features["can_buy"][row, ENTITIES.index(entity)] for entity in weights)
    assert selected == [("ETF-A", "ETF-G"), ("ETF-A", "ETF-F"), ("ETF-A", "ETF-E"),
                        ("ETF-A", "ETF-D"), ("ETF-A", "ETF-C")]
    assert len(set(selected)) == 5


def test_parent_off_insufficient_pairs_and_entity_permutation_are_stable():
    parent, dates = targets_for()
    explicit_off, _ = targets_for("off")
    assert (parent.grid, parent.base, parent.neighbor, parent.construction) == (
        explicit_off.grid, explicit_off.base, explicit_off.neighbor, explicit_off.construction)
    assert set(parent.grid[dates[20]]) == {"ETF-A", "ETF-B"}

    permuted_entities = ("ETF-D", "ETF-A", "ETF-G", "ETF-B", "ETF-F", "ETF-C", "ETF-E")
    permuted, permuted_dates = targets_for(0.70, entities=permuted_entities, cluster_seed=91)
    relabeled, _ = targets_for(0.70, cluster_seed=7)
    assert permuted.grid[permuted_dates[20]] == relabeled.grid[dates[20]]

    insufficient = correlation_fixture().copy()
    insufficient[10:] = np.nan
    fallback, _ = targets_for(0.70, correlations=insufficient)
    assert fallback.grid == parent.grid

    missing_pair = correlation_fixture().copy()
    missing_pair[:, 1] = np.nan
    missing, _ = targets_for(0.70, correlations=missing_pair)
    assert missing.grid == parent.grid


def test_future_correlation_tail_changes_do_not_change_past_targets():
    dates = pd.bdate_range("2020-01-02", periods=21).strftime("%Y-%m-%d")
    trailing = pd.DataFrame(
        np.vstack((correlation_fixture(), np.zeros((1, len(ENTITIES))))),
        index=dates,
        columns=ENTITIES,
    )
    ranked = pd.DataFrame([[1., 2., 3., 4., 5., 6., 7.]],
                          index=[dates[19]], columns=ENTITIES)
    scores = pd.DataFrame([[7., 6., 5., 4., 3., 2., 1.]],
                          index=[dates[19]], columns=ENTITIES)
    original = correlation_replacement_ranks(ranked, scores, trailing, ENTITIES, 2, 0.70)

    changed_future = trailing.copy()
    changed_future.loc[dates[20]] = np.arange(len(ENTITIES), dtype=float) ** 3
    shocked = correlation_replacement_ranks(ranked, scores, changed_future, ENTITIES, 2, 0.70)

    assert original.loc[dates[19]].to_dict() == shocked.loc[dates[19]].to_dict()


def test_score_ties_keep_the_parent_rank_mask_with_canonical_order():
    adapter, campaign, vault, entities, scores, dates = make_targets()
    scores[:] = np.broadcast_to([7., 7., 5., 4., 3., 2., 1.], scores.shape)
    tied = adapter.target_weights(campaign, vault, entities, scores, construction(0.70))
    assert set(tied.grid[dates[20]]) == {"ETF-A", "ETF-E"}

    permuted_entities = ("ETF-D", "ETF-A", "ETF-G", "ETF-B", "ETF-F", "ETF-C", "ETF-E")
    permuted_adapter, permuted_campaign, permuted_vault, permuted_entities, _, permuted_dates = make_targets(
        permuted_entities)
    score_by_entity = dict(zip(ENTITIES, (7., 6., 5., 4., 3., 2., 1.)))
    score_by_entity["ETF-B"] = 7.
    permuted_scores = np.broadcast_to([score_by_entity[entity] for entity in permuted_entities], (22, 7)).copy()
    permuted_tied = permuted_adapter.target_weights(
        permuted_campaign, permuted_vault, permuted_entities, permuted_scores, construction(0.70))
    assert permuted_tied.grid[permuted_dates[20]] == tied.grid[dates[20]]


def test_replacement_search_counts_five_names_across_rank_gaps():
    entities = ("ETF-A", "ETF-B", "ETF-00", "ETF-C", "ETF-D", "ETF-E",
                "ETF-F", "ETF-G", "ETF-H", "ETF-I")
    rng = np.random.default_rng(4)
    basis = rng.normal(size=(20, len(entities)))
    basis -= basis.mean(axis=0)
    basis, _ = np.linalg.qr(basis)
    anchor = basis[:, 0]
    returns = [anchor, 0.99 * anchor + np.sqrt(1 - 0.99**2) * basis[:, 1]]
    returns.append(basis[:, 8])
    returns.extend(0.99 * anchor + np.sqrt(1 - 0.99**2) * basis[:, col]
                   for col in (2, 3, 4, 5, 6, 7, 9))
    dates = pd.bdate_range("2020-01-02", periods=20).strftime("%Y-%m-%d")
    trailing = pd.DataFrame(np.column_stack(returns), index=dates, columns=entities)
    ranked = pd.DataFrame([[1., 2., *([10.] * 8)]], index=[dates[-1]], columns=entities)
    scores = pd.DataFrame([[10., 9., *([1.] * 8)]], index=[dates[-1]], columns=entities)

    adjusted = correlation_replacement_ranks(
        ranked, scores, trailing, entities, count=2, limit=0.70)

    assert adjusted.iloc[0]["ETF-A"] == 1.
    assert adjusted.iloc[0]["ETF-00"] == 2.
    assert (adjusted.iloc[0] <= 2.).sum() == 2


def test_no_confirmed_replacement_leaves_the_other_seat_as_cash():
    duplicate = np.repeat(correlation_fixture()[:, :1], len(ENTITIES), axis=1)
    target, dates = targets_for(0.40, correlations=duplicate)
    weights = target.grid[dates[20]]
    assert set(weights) == {"ETF-A"}
    assert sum(weights.values()) == 0.5


def test_unknown_replacement_correlation_is_skipped_and_leaves_cash():
    returns = correlation_fixture().copy()
    returns[:, 2] = np.nan
    returns[:, 3:] = np.repeat(returns[:, 1:2], 4, axis=1)
    target, dates = targets_for(0.70, correlations=returns)

    weights = target.grid[dates[20]]

    assert set(weights) == {"ETF-A"}
    assert sum(weights.values()) == 0.5


def test_aer_roles_include_parent_control_only_for_opted_in_recent_windows():
    target = type("Target", (), dict(grid={}, base={}, neighbor={}))()
    target.construction = construction(0.70)
    assert set(target_roles(target, "V3-Early")) == {"candidate", "base", "neighbor"}
    assert set(target_roles(target, "V3-Recent")) == {"candidate", "base", "neighbor"}
    assert set(target_roles(target, "V2")) == {"candidate"}
    target.construction = construction()
    assert set(target_roles(target, "V3-Early")) == {"candidate", "base"}
    assert set(target_roles(target, "V1")) == {"candidate", "base", "neighbor"}


def test_off_strategy_payload_preserves_all_frozen_grid_roles():
    candidate = {"2020-01-02": {"ETF-A": 0.5}}
    base = {"2020-01-02": {"ETF-B": 0.5}}
    neighbor = {"2020-01-02": {"ETF-C": 0.5}}
    target = type("Target", (), dict(grid=candidate, base=base, neighbor=neighbor))()
    target.construction = construction()
    expected = dict(
        schema="blindbox-scored-construction",
        construction=target.construction,
        grids=dict(candidate=candidate, base=base, neighbor=neighbor),
        base="turnover_rank",
    )

    for vault in ("V1", "V2", "V3-Early", "V3-Recent"):
        assert strategy_payload(target) == expected
        assert strategy_payload(target)["grids"].keys() == {"candidate", "base", "neighbor"}
        expected_formed = {
            "V1": {"candidate", "base", "neighbor"},
            "V2": {"candidate"},
            "V3-Early": {"candidate", "base"},
            "V3-Recent": {"candidate", "base"},
        }[vault]
        assert set(target_roles(target, vault)) == expected_formed


def test_aer_panel_cache_retains_causal_warmup_returns(tmp_path, monkeypatch):
    monkeypatch.setenv("BLIND_ORACLE_CACHE_DIR", str(tmp_path))
    entities = ("ETF-A", "ETF-B", "ETF-C")

    class Slice(AERETF):
        def window(self, vault):
            return "2020-02-03", "2020-02-14"

    lane = Slice()
    lane.symbols = lambda vault: entities
    lane.panel_sources = lambda vault: ("correlation-cache-fixture",)
    dates = pd.bdate_range(end="2020-02-14", periods=80).strftime("%Y-%m-%d")
    rng = np.random.default_rng(8)
    close = pd.DataFrame(20 * np.exp(rng.normal(0, 0.01, (len(dates), len(entities))).cumsum(axis=0)),
                         index=dates, columns=entities)

    def bars(columns, start, end):
        selected = close.loc[:end, list(columns)]
        prior = selected.shift(1)
        return dict(price=selected, close=selected, open=selected, high=selected * 1.01,
                    low=selected * 0.99, pre_close=prior, factor=selected * 0 + 1,
                    amount=selected * 1000, size=None, halted=selected.lt(0), up=selected.lt(0),
                    down=selected.lt(0), tradable=selected.gt(0))

    lane.bars = bars
    vault = VaultSpec("V1", "contaminated_retest")
    raw = lane.features("cache-fixture", vault, entities, b"c" * 32)
    original = lane._session.correlation_returns

    restored = Slice()
    restored.symbols = lane.symbols
    restored.panel_sources = lane.panel_sources
    restored.bars = lambda *args: (_ for _ in ()).throw(AssertionError("cache miss"))
    cached = restored.features("cache-fixture", vault, entities, b"c" * 32)

    assert restored._session.correlation_returns.index[0] < "2020-02-03"
    np.testing.assert_array_equal(restored._session.correlation_returns.to_numpy(), original.to_numpy())
    assert all(raw[key].tobytes() == cached[key].tobytes() for key in raw)

