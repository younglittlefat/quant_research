"""Shared close-time construction for the three cash-account adapters."""
from dataclasses import asdict, dataclass
from functools import lru_cache
import os
from pathlib import Path
import re
from threading import local

import numpy as np
import pandas as pd

from ..anonymizer import regime_percentile, trailing_clusters
from ..schema import ConstructionMenu, REGIMES, VAULTS, require
from quant_research_signal_runtime.dynamic_stock_execution import file_reference

WINDOWS = {"V1": ("2018-01-02", "2024-12-31"), "V2": ("2018-01-02", "2024-12-31"),
           "V3-Early": ("2015-01-05", "2017-12-29"), "V3-Recent": ("2025-01-02", "2026-12-07")}
FIELDS = ("return_rank", "vol_scaled_return", "turnover_rank", "volatility_rank", "cluster_id",
          "can_buy", "can_sell", "halted", "limit_up_hit", "limit_down_hit", "t_plus_1",
          *(r + "_percentile" for r in REGIMES))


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
        if window is None:
            rng = np.random.default_rng(109)
            price = pd.DataFrame(np.exp(rng.normal(0, .02, (100, len(entities))).cumsum(axis=0)), columns=entities)
            bars = dict(price=price, amount=price.abs(), halted=price.lt(0), up=price.lt(0),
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
        for key, series in zip(REGIMES, (vol.median(axis=1), returns.std(axis=1),
                                        returns.gt(0).where(returns.notna()).mean(axis=1))):
            pct = pd.Series(regime_percentile(series), index=price.index).ffill().fillna(.5).loc[index]
            x[key+"_percentile"] = np.broadcast_to(pct.to_numpy()[:,None], valid.shape)
        if window:
            self._session.last = ((campaign, vault, entities), returns.loc[index], vol.loc[index], bars.get("size"), x)
        return x

    def target_weights(self, campaign, vault, entities, scores, construction):
        ConstructionMenu().validate(construction)
        key, returns, vol, size, features = self._session.last
        require(key == (campaign, vault, entities) and scores.shape == returns.shape, "FEATURE_CONTRACT")
        scores = pd.DataFrame(scores, index=returns.index, columns=entities)
        k = construction["top_k"]
        valid = features["can_buy"] & vol.gt(0).to_numpy()
        def construct(signal, count):
            ranked = signal.where(valid).rank(axis=1, ascending=False, method="max")
            risk = construction["volatility_target"] / (vol * np.sqrt(252))
            weights = (risk.clip(upper=1.) / count).clip(upper=construction["weight_cap"]).where(ranked <= count, 0.)
            return {day: row[row > 0].to_dict() for day, row in
                    weights.iloc[:-1:construction["rebalance_step"]].iterrows()}
        # Benchmark and neighbor use the same execution clock, cost policy and risk budget.
        liquid = pd.DataFrame(features["turnover_rank"], index=scores.index, columns=entities)
        return Targets(self, construct(scores, k), construct(liquid, k), construct(scores, k+1),
                       returns, scores, features, construction, size)
