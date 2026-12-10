"""Trusted-side transforms. Rows are consecutive sessions and columns are canonical assets."""
from hashlib import sha256
import hmac
import numpy as np
import pandas as pd

from .schema import BlindTensor, HORIZONS, require


def keyed(seed, domain, value=""):
    return hmac.digest(seed, (domain + "\0" + value).encode(), sha256)


def entity_order(entities, seed, domain="entities"):
    require(len(set(entities)) == len(entities) and len(entities) > 0, "INVALID_ENTITIES")
    return np.array(sorted(range(len(entities)), key=lambda i: keyed(seed, domain, entities[i])))


def asset_halves(entities, seed):
    order = entity_order(entities, seed, "asset split")
    require(len(order) >= 2, "EMPTY_ASSET_HALF")
    halves = np.array_split(order, 2)
    return tuple(frozenset(entities[i] for i in half) for half in halves)


def blind(features, entities, seed):
    order = entity_order(entities, seed)
    require(all(np.shape(a)[-1:] == (len(order),) for a in features.values()), "INVALID_TENSOR")
    offset = int.from_bytes(keyed(seed, "sessions")[:4], "big")
    return BlindTensor(offset, {k: np.asarray(a)[:, order] for k, a in features.items()}), order


def real_scores(scores, order):
    return scores[:, np.argsort(order)]


def return_features(prices, window=20, horizons=(1,)):
    p = pd.DataFrame(prices, dtype=float)
    require(window >= 2 and not (p <= 0).any().any() and set(horizons) <= set(HORIZONS)
            and len(horizons) > 0, "INVALID_PRICE")
    log_price = np.log(p)
    r = log_price.diff()
    vol = r.rolling(window, min_periods=2).std()
    out = {}
    for h in horizons:
        suffix = "" if h == 1 else f"_{h}"
        scaled = log_price.diff(h) / (vol.where(vol > 0)*np.sqrt(h))
        rank = scaled.rank(axis=1, pct=True).to_numpy()
        out.update({f"vol_scaled_return{suffix}": scaled.to_numpy(), f"return_rank{suffix}": rank,
                    f"return_quantile{suffix}": np.ceil(rank*5)/5})
    return out


def regime_percentile(values):
    return pd.Series(values, dtype=float).expanding().rank(pct=True).to_numpy()


def trailing_clusters(returns, entities, seed, window=20, groups=8):
    """Classify by trailing Pearson correlation with fixed canonical reference assets."""
    x = np.asarray(returns, dtype=float)
    require(x.ndim == 2 and x.shape[1] == len(entities) and window >= 3 and groups >= 1,
            "INVALID_CLUSTER_INPUT")
    # Fill prototype slots as assets first become observable. Later listings
    # must not displace an earlier anchor, even when replayed in a wider panel.
    observed = np.isfinite(x)
    first = observed.argmax(axis=0)
    canonical = entity_order(entities, b"fixed correlation prototypes")
    available = canonical[observed.any(axis=0)[canonical]]
    anchors = available[np.argsort(first[available], kind="stable")][:groups]
    labels = entity_order([str(i) for i in range(groups)], seed, "cluster labels") + 1
    frame = pd.DataFrame(x)
    best = np.full(x.shape, -np.inf)
    classes = np.zeros(x.shape, dtype=int)  # zero denotes insufficient paired history
    for anchor, label in zip(anchors, labels):
        corr = frame.rolling(window, min_periods=3).corr(frame[anchor]).to_numpy()
        take = np.isfinite(corr) & (corr > best)
        classes[take], best[take] = label, corr[take]
    return classes
