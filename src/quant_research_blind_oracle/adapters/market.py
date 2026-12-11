"""Shared close-time construction for the three cash-account adapters."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
from threading import local
from types import MappingProxyType

import numpy as np
import pandas as pd

from ..anonymizer import blind, regime_percentile, trailing_clusters
from .. import panel_cache
from ..schema import ConstructionMenu, MARKET_FEATURES, REGIMES, VAULTS, require
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research.adapters.central import _cas_file_stamp

WINDOWS = {"V1": ("2018-01-02", "2024-12-31"), "V2": ("2018-01-02", "2024-12-31"),
           "V3-Early": ("2015-01-05", "2017-12-29"), "V3-Recent": ("2025-01-02", "2026-12-07")}
FIELDS = ("return_rank", "vol_scaled_return", "turnover_rank", "volatility_rank", "cluster_id",
          "can_buy", "can_sell", "halted", "limit_up_hit", "limit_down_hit", "t_plus_1",
          *(r + "_percentile" for r in REGIMES), *MARKET_FEATURES)
CORRELATION_WINDOW = 20
MIN_CORRELATION_PAIRS = 15
CORRELATION_REPLACEMENT_DEPTH = 5


def cas_path(digest):
    require(bool(re.fullmatch("[0-9a-f]{64}", digest)), "INVALID_REFERENCE")
    return Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256" / digest[:2] / digest[2:4] / digest


def source_identity(sha, path=None):
    # Replacing a frozen object invalidates the local derivation even if its
    # path, byte length and modification time are reused.
    actual, *stamp = _cas_file_stamp(path or cas_path(sha))
    return sha, str(actual), *stamp


@lru_cache(maxsize=64)
def _verified(path, sha, stamp, size):
    require(file_reference(path) == {"sha256": sha, "bytes": size}, "SOURCE_DIFFERS")
    return path


def verified(sha):
    path = cas_path(sha)
    identity = source_identity(sha, path)
    return _verified(path, sha, identity, path.stat().st_size)


@dataclass
class Targets:
    adapter: object
    grid: dict
    base: dict
    neighbor: dict
    returns: pd.DataFrame
    scores: pd.DataFrame
    features: dict
    construction: dict
    size: pd.DataFrame | None
    cache: dict


def readonly(a):
    a = np.asarray(a)
    order = "F" if a.flags.f_contiguous else "C"
    return np.frombuffer(a.tobytes(order), a.dtype).reshape(a.shape, order=order)


def frozen_frame(frame):
    return pd.DataFrame(readonly(frame.to_numpy()), index=frame.index, columns=frame.columns, copy=False)


def correlation_replacement_ranks(ranked, scores, trailing_returns, entities, count, limit):
    """Keep the parent rank mask, replacing confirmed duplicates from five lower ranks."""
    rank_values = ranked.to_numpy(dtype=float)
    score_values = scores.to_numpy(dtype=float)
    adjusted = np.full(rank_values.shape, count + 1., dtype=float)
    entity_order = tuple(entities)

    for row, day in enumerate(ranked.index):
        available = np.flatnonzero(np.isfinite(rank_values[row]))
        available = sorted(available, key=lambda col: (rank_values[row, col], -score_values[row, col],
                                                       entity_order[col]))
        primary = [col for col in available if rank_values[row, col] <= count]
        replacements = [col for col in available if rank_values[row, col] > count][
            :CORRELATION_REPLACEMENT_DEPTH]
        history = trailing_returns.loc[:day].tail(CORRELATION_WINDOW)
        correlations = history.corr(min_periods=MIN_CORRELATION_PAIRS).to_numpy()
        selected = []

        def parent_not_confirmed_duplicate(candidate):
            return all(not np.isfinite(correlations[held, candidate]) or
                       correlations[held, candidate] < limit for held in selected)

        def replacement_is_confirmed_distinct(candidate):
            return all(np.isfinite(correlations[held, candidate]) and
                       correlations[held, candidate] < limit for held in selected)

        for candidate in primary:
            if parent_not_confirmed_duplicate(candidate):
                selected.append(candidate)
                continue
            while replacements:
                replacement = replacements.pop(0)
                if replacement_is_confirmed_distinct(replacement):
                    selected.append(replacement)
                    break
        for position, col in enumerate(selected, start=1):
            adjusted[row, col] = position

    return pd.DataFrame(adjusted, index=ranked.index, columns=ranked.columns)


def ohlcv_features(bars, clusters, index):
    close = bars["close"]
    price = bars["price"].where(close.gt(0))
    returns = price.pct_change(fill_method=None)
    sigma = returns.rolling(20).std()
    sigma = sigma.where(sigma.gt(0))
    amount = bars["amount"].where(bars["amount"].gt(0) & close.gt(0))
    eligible = bars["tradable"].loc[index] & ~bars["halted"].loc[index]

    def rank(values):
        return values.loc[index].where(eligible).rank(axis=1, pct=True).to_numpy()

    features = {}
    high, low = bars["high"], bars["low"]
    adj_high = high.where(high.gt(0)) * bars["factor"].where(bars["factor"].gt(0))
    for h in (20, 60):
        features[f"drawdown_{h}_rank"] = rank(price / adj_high.rolling(h).max() - 1)
        features[f"return_{h}_rank"] = rank(price.pct_change(h, fill_method=None))
    features["vol_ratio_5_20"] = rank(returns.rolling(5).std() / sigma)
    spread = (high - low).where(low.gt(0) & low.le(close) & close.le(high))
    features["intraday_range_rank"] = rank((spread / close).rolling(5).mean())
    features["amount_ratio_5_20"] = rank(amount.rolling(5).mean() / amount.rolling(20).mean())
    location = ((close - low) / spread.where(spread.gt(0))).rolling(5).mean().clip(0., 1.)
    features["close_pos_in_range"] = location.loc[index].where(eligible).to_numpy()
    gap = bars["open"].where(bars["open"].gt(0)) / bars["pre_close"].where(bars["pre_close"].gt(0)) - 1
    features["gap_return_rank"] = rank(gap / sigma)

    daily = returns.loc[index]
    residual = np.full(daily.shape, np.nan)
    for label in np.unique(clusters):
        if label:
            members = clusters == label
            group = daily.where(members)
            centered = group.sub(group.mean(axis=1), axis=0).to_numpy()
            residual[members] = centered[members]
    features["cluster_rel_return_rank"] = rank(pd.DataFrame(residual, index=index, columns=price.columns))
    return features


class MarketAdapter:
    lane = "trend_following"
    supplement_ref = None
    early_view = "original"

    def __init__(self):
        self._session = local()

    def window(self, vault):
        expected = "synthetic" if vault.name == "V0" else "contaminated_retest"
        require(vault.exposure_status == expected and (not vault.view or
                vault.name == "V3-Early" and vault.view == self.early_view), "INVALID_VAULT")
        if vault.name == "V3-Early" and self.supplement_ref:
            return "2010-01-04", WINDOWS[vault.name][1]
        return WINDOWS.get(vault.name)

    def config(self, *, asset_split=None, menu=None, **campaign):
        if asset_split is None:
            asset_split = self.tags["asset_class"] == "equity"
        require(type(asset_split) is bool and (asset_split or self.tags["asset_class"]=="etf"), "ASSET_SPLIT_REQUIRED")
        choices = ConstructionMenu() if menu is None else ConstructionMenu(**menu)
        return dict(adapter=self.name, tags=self.tags, features=list(FIELDS), menu=choices.record(),
                    vaults=[dict(name=v, view=self.early_view if v=="V3-Early" else "",
                                 exposure_status="synthetic" if v=="V0" else "contaminated_retest")
                            for v in VAULTS], asset_split=asset_split, **campaign)

    def universe(self, campaign, vault):
        self.window(vault)
        if vault.name == "V0":
            return tuple(f"synthetic-{i}" for i in range(16))
        sources = self.panel_sources(vault)
        if sources is None:
            return self.symbols(vault)
        path = panel_cache.entry("universe", self.name, sources)
        cached = panel_cache.load(path)
        if cached is None:
            symbols = self.symbols(vault)
            panel_cache.publish(path, {"entities": np.asarray(symbols)})
            return symbols
        return tuple(cached["entities"].tolist())

    def panel_sources(self, vault):
        return None

    def features(self, campaign, vault, entities, seed):
        window = self.window(vault)
        source_view = self.early_view if vault.name == "V3-Early" else self.supplement_ref
        key = (campaign, vault, entities, seed, window, os.getenv("BT_ARCHIVE_ROOT"), source_view)
        if key == getattr(self._session, "key", None):
            return self._session.raw
        sources = self.panel_sources(vault) if window else None
        path = None
        if sources is not None:
            cache_version = ("aer-correlation-v1",) if self.name == "aer_etf" else ()
            path = panel_cache.entry("features", self.name, sources, window, campaign, vault.name, vault.view,
                                     panel_cache.digest(entities), sha256(seed).hexdigest(), *cache_version)
            arrays = panel_cache.load(path)
            if arrays is not None:
                index = arrays.pop("sessions").tolist()
                last = [pd.DataFrame(arrays.pop(k), index=index, columns=entities, copy=False)
                        for k in ("returns", "vol")]
                if self.name == "aer_etf":
                    correlation_index = arrays.pop("correlation_sessions").tolist()
                    self._session.correlation_returns = pd.DataFrame(
                        arrays.pop("correlation_returns"), index=correlation_index,
                        columns=entities, copy=False)
                size = None
                if "size" in arrays:
                    size = pd.DataFrame(arrays.pop("size"), index=arrays.pop("size_sessions").tolist(),
                                        columns=entities, copy=False)
                self._session.last = (*last, size)
                raw = MappingProxyType(arrays)
                self._session.key, self._session.raw, self._session.cache = key, raw, {}
                return raw
        if window is None:
            rng = np.random.default_rng(109)
            price = pd.DataFrame(np.exp(rng.normal(0, .02, (100, len(entities))).cumsum(axis=0)), columns=entities)
            prior = price.shift(1)
            opening = prior * np.exp(rng.normal(0, .004, price.shape))
            bars = dict(price=price, close=price, open=opening, pre_close=prior, factor=price**0,
                        high=np.maximum(price, opening) * (1 + rng.uniform(0, .015, price.shape)),
                        low=np.minimum(price, opening) * (1 - rng.uniform(0, .015, price.shape)), amount=price.abs(), halted=price.lt(0), up=price.lt(0),
                        down=price.lt(0), tradable=price.gt(0))
            start, end = 0, 99
        else:
            start, end = window
            bars = self.bars(entities, start, end)
            price = bars["price"]
            require(start in price.index and end in price.index and price.index.is_unique
                    and price.index.is_monotonic_increasing and tuple(price.columns) == entities, "SOURCE_WINDOW")
        returns = price.pct_change(fill_method=None)
        vol = returns.rolling(20, min_periods=3).std()
        if self.name == "aer_etf":
            self._session.correlation_returns = frozen_frame(returns)
        scaled = np.log(price).diff().div(vol.where(vol > 0))
        index = price.loc[start:end].index
        masks = {k: bars[k].loc[index].to_numpy(bool) for k in ("tradable","halted","up","down")}
        valid = masks["tradable"] & ~masks["halted"]
        x = dict(vol_scaled_return=scaled.loc[index].to_numpy(), return_rank=scaled.rank(axis=1,pct=True).loc[index].to_numpy(),
                 volatility_rank=vol.rank(axis=1,pct=True).loc[index].to_numpy(),
                 turnover_rank=bars["amount"].rank(axis=1,pct=True).loc[index].to_numpy(),
                 can_buy=valid & ~masks["up"], can_sell=valid & ~masks["down"], halted=masks["halted"],
                 limit_up_hit=masks["up"], limit_down_hit=masks["down"], t_plus_1=np.ones(valid.shape, dtype=bool),
                 cluster_id=pd.DataFrame(trailing_clusters(returns, entities, seed), index=price.index).loc[index].to_numpy("uint8"))
        x.update(ohlcv_features(bars, x["cluster_id"], index))
        for regime, series in zip(REGIMES, (vol.median(axis=1), returns.std(axis=1),
                                        returns.gt(0).where(returns.notna()).mean(axis=1))):
            pct = pd.Series(regime_percentile(series), index=price.index).ffill().fillna(.5).loc[index]
            x[regime+"_percentile"] = np.broadcast_to(pct.to_numpy()[:,None], valid.shape)
        raw = MappingProxyType({k: readonly(v) for k, v in x.items()})
        cache = {}
        if window and self.name == "aer_etf":
            cache["source_amount"] = frozen_frame(bars["amount"])
        self._session.last = (frozen_frame(returns.loc[index]), frozen_frame(vol.loc[index]),
                              frozen_frame(bars["size"]) if bars.get("size") is not None else None)
        if path is not None:
            daily, volatility, size = self._session.last
            arrays = dict(raw, sessions=np.asarray(index.tolist()), returns=daily.to_numpy(),
                          vol=volatility.to_numpy())
            if self.name == "aer_etf":
                arrays.update(correlation_returns=self._session.correlation_returns.to_numpy(),
                              correlation_sessions=np.asarray(self._session.correlation_returns.index.tolist()))
            if size is not None:
                arrays.update(size=size.to_numpy(), size_sessions=np.asarray(size.index.tolist()))
            panel_cache.publish(path, arrays)
        self._session.key, self._session.raw, self._session.cache = key, raw, cache
        return raw

    def blind_panel(self, raw, entities, seed):
        require(raw is self._session.raw and (entities, seed) == self._session.key[2:4], "FEATURE_CONTRACT")
        cache = self._session.cache
        if "blind" not in cache:
            tensor, order = blind(raw, entities, seed)
            cache["blind"] = tensor, readonly(order)
        return cache["blind"]

    def target_weights(self, campaign, vault, entities, scores, construction, *, base_policy="coupled"):
        # submit() checks membership in the frozen campaign menu before reserving a trial.
        required = set(ConstructionMenu().record())
        optional = set(construction) - required
        require(required <= set(construction) and optional <= {"cash_gate", "correlation_limit"},
                "INVALID_CONSTRUCTION")
        require(base_policy in ("coupled", "broad_liquid_20"), "INVALID_BASE_POLICY")
        ConstructionMenu(**{k: (v,) for k, v in construction.items()})
        gate = construction.get("cash_gate", "off") == "positive_score"
        require(not gate or base_policy == "broad_liquid_20", "INVALID_BASE_POLICY")
        correlation_limit = construction.get("correlation_limit")
        require(correlation_limit is None or self.name == "aer_etf", "INVALID_CONSTRUCTION")
        if correlation_limit == "off":
            correlation_limit = None
        construction = {k: v for k, v in construction.items()
                        if not (k == "cash_gate" and v == "off" or
                                k == "correlation_limit" and v == "off")}
        returns, full_vol, size = self._session.last
        features = self._session.raw
        require(vault.name != "V0" and self._session.key[:3] == (campaign, vault, entities)
                and scores.shape == returns.shape, "FEATURE_CONTRACT")
        if correlation_limit is not None:
            require(getattr(self._session, "correlation_returns", None) is not None and
                    tuple(self._session.correlation_returns.columns) == entities, "FEATURE_CONTRACT")
        scores = pd.DataFrame(scores, index=returns.index, columns=entities)
        k = construction["top_k"]
        formation = slice(None, -1, construction["rebalance_step"])
        vol = full_vol.iloc[formation]
        valid = features["can_buy"][formation] & vol.gt(0).to_numpy()
        risk = construction["volatility_target"] / (vol * np.sqrt(252))
        def ranks(signal, slc=formation, mask=valid):
            return signal.iloc[slc].where(mask).rank(axis=1, ascending=False, method="max")
        def construct(ranked, count, risk_scale=risk, cap=construction["weight_cap"]):
            weights = (risk_scale.clip(upper=1.) / count).clip(upper=cap).where(ranked <= count, 0.)
            values = weights.to_numpy()
            days, cols = np.nonzero(values > 0)
            grid = {day: {} for day in weights.index}
            for i, j, w in zip(days, cols, values[days, cols]):
                grid[weights.index[i]][entities[j]] = float(w)
            return grid
        liquid = pd.DataFrame(features["turnover_rank"], index=scores.index, columns=entities)
        # Filter before ranking; retain the original seat denominator and tie rule.
        ranked = ranks(scores, mask=valid & scores.iloc[formation].gt(0).to_numpy()) if gate else ranks(scores)
        candidate_ranked = ranked
        if correlation_limit is not None:
            candidate_ranked = correlation_replacement_ranks(
                ranked, scores.iloc[formation], self._session.correlation_returns, entities, k,
                float(correlation_limit))
        if base_policy == "broad_liquid_20":
            # Fixed low-turnover broad liquidity reference, invariant to candidate step/top_k/cap.
            # Main-board 100-share lots on 100,000 CNY capital need >=6% weight (~15 names) so
            # liquid blue chips do not round to zero lots; ETFs trade at low lot notional and keep 50.
            base_slc = slice(None, -1, 20)
            base_vol = full_vol.iloc[base_slc]
            base_valid = features["can_buy"][base_slc] & base_vol.gt(0).to_numpy()
            base_k = min(15 if self.name == "trend_mainboard" else 50, len(entities))
            base_cap = max(0.10, 1.0 / base_k)
            base_risk = 0.95 / (base_vol * np.sqrt(252))
            base_grid = construct(ranks(liquid, base_slc, base_valid), base_k, base_risk, base_cap)
        else:
            # Legacy benchmark uses the same execution clock, cost policy and risk budget.
            base_grid = construct(ranks(liquid), k)
        neighbor_grid = construct(ranked, k) if correlation_limit is not None else construct(ranked, k+1)
        return Targets(self, construct(candidate_ranked, k), base_grid, neighbor_grid,
                       returns.copy(deep=False), scores, features, construction,
                       size.copy(deep=False) if size is not None else None, self._session.cache)
