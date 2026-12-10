"""Shared close-time construction for the three cash-account adapters."""
from dataclasses import asdict, dataclass
from functools import lru_cache
import os
from pathlib import Path
import re
from threading import local
from types import MappingProxyType

import numpy as np
import pandas as pd

from ..anonymizer import blind, regime_percentile, trailing_clusters
from ..schema import ConstructionMenu, MARKET_FEATURES, REGIMES, VAULTS, require
from quant_research_signal_runtime.dynamic_stock_execution import file_reference

WINDOWS = {"V1": ("2018-01-02", "2024-12-31"), "V2": ("2018-01-02", "2024-12-31"),
           "V3-Early": ("2015-01-05", "2017-12-29"), "V3-Recent": ("2025-01-02", "2026-12-07")}
FIELDS = ("return_rank", "vol_scaled_return", "turnover_rank", "volatility_rank", "cluster_id",
          "can_buy", "can_sell", "halted", "limit_up_hit", "limit_down_hit", "t_plus_1",
          *(r + "_percentile" for r in REGIMES), *MARKET_FEATURES)


def cas_path(digest):
    require(bool(re.fullmatch("[0-9a-f]{64}", digest)), "INVALID_REFERENCE")
    return Path(os.environ["BT_ARCHIVE_ROOT"]) / "quant_research/objects/sha256" / digest[:2] / digest[2:4] / digest


@lru_cache(maxsize=8)
def _verified(path, sha, stamp, size):
    require(file_reference(path) == {"sha256": sha, "bytes": size}, "SOURCE_DIFFERS")
    return path


def verified(sha):
    path = cas_path(sha)
    stat = path.stat()
    return _verified(path, sha, stat.st_mtime_ns, stat.st_size)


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

    def config(self, *, asset_split=None, **campaign):
        if asset_split is None:
            asset_split = self.tags["asset_class"] == "equity"
        require(type(asset_split) is bool and (asset_split or self.tags["asset_class"]=="etf"), "ASSET_SPLIT_REQUIRED")
        return dict(adapter=self.name, tags=self.tags, features=list(FIELDS), menu=asdict(ConstructionMenu()),
                    vaults=[dict(name=v, view=self.early_view if v=="V3-Early" else "",
                                 exposure_status="synthetic" if v=="V0" else "contaminated_retest")
                            for v in VAULTS], asset_split=asset_split, **campaign)

    def universe(self, campaign, vault):
        self.window(vault)
        if vault.name == "V0":
            return tuple(f"synthetic-{i}" for i in range(16))
        return self.symbols(vault)

    def features(self, campaign, vault, entities, seed):
        window = self.window(vault)
        source_view = self.early_view if vault.name == "V3-Early" else self.supplement_ref
        key = (campaign, vault, entities, seed, window, os.getenv("BT_ARCHIVE_ROOT"), source_view)
        if key == getattr(self._session, "key", None):
            return self._session.raw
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
        self._session.key, self._session.raw, self._session.cache = key, raw, cache
        return raw

    def blind_panel(self, raw, entities, seed):
        require(raw is self._session.raw and (entities, seed) == self._session.key[2:4], "FEATURE_CONTRACT")
        cache = self._session.cache
        if "blind" not in cache:
            tensor, order = blind(raw, entities, seed)
            cache["blind"] = tensor, readonly(order)
        return cache["blind"]

    def target_weights(self, campaign, vault, entities, scores, construction):
        ConstructionMenu().validate(construction)
        returns, vol, size = self._session.last
        features = self._session.raw
        require(vault.name != "V0" and self._session.key[:3] == (campaign, vault, entities)
                and scores.shape == returns.shape, "FEATURE_CONTRACT")
        scores = pd.DataFrame(scores, index=returns.index, columns=entities)
        k = construction["top_k"]
        formation = slice(None, -1, construction["rebalance_step"])
        vol = vol.iloc[formation]
        valid = features["can_buy"][formation] & vol.gt(0).to_numpy()
        risk = construction["volatility_target"] / (vol * np.sqrt(252))
        def ranks(signal):
            return signal.iloc[formation].where(valid).rank(axis=1, ascending=False, method="max")
        def construct(ranked, count):
            weights = (risk.clip(upper=1.) / count).clip(upper=construction["weight_cap"]).where(ranked <= count, 0.)
            values = weights.to_numpy()
            days, cols = np.nonzero(values > 0)
            grid = {day: {} for day in weights.index}
            for i, j, w in zip(days, cols, values[days, cols]):
                grid[weights.index[i]][entities[j]] = float(w)
            return grid
        # Benchmark and neighbor use the same execution clock, cost policy and risk budget.
        liquid = pd.DataFrame(features["turnover_rank"], index=scores.index, columns=entities)
        ranked = ranks(scores)
        return Targets(self, construct(ranked, k), construct(ranks(liquid), k), construct(ranked, k+1),
                       returns.copy(deep=False), scores, features, construction,
                       size.copy(deep=False) if size is not None else None, self._session.cache)
