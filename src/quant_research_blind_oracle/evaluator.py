"""Trusted evaluation through the standard engineering client and verified account tables."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy.stats import ttest_1samp

from .schema import REGIMES, require
from .feedback import rank_ic


class RustEvaluator:
    def __init__(self, prepare=None):
        self.prepare = prepare

    def run(self, campaign, targets, *, vault=None):
        from ops.backtest_service.service_client import ServiceClient
        from ops.blind_oracle.stock_orders import prepare_stock
        from ops.blind_oracle.etf_orders import prepare_etf
        form = self.prepare or (prepare_stock if targets.adapter.name == "trend_mainboard" else prepare_etf)
        with ServiceClient() as client, TemporaryDirectory() as tmp:
            options = {"vault": vault} if vault and self.prepare is None else {}
            spec = form(client, Path(tmp), campaign, targets, **options)
            plan = client.prepare_orders(spec)
            job = client.submit(plan)
            client.poll_until_done(job["run_id"], initial_delay=.05, max_delay=.2)
            receipt = client.verify(job["run_id"], plan["trial_id"], plan["definition_sha256"], tables=True)
            require(receipt["run_id"] == job["run_id"] and receipt["trial_id"] == plan["trial_id"]
                    and receipt["scope"] == "engineering" and receipt["build_sha256"] == client.settings["build_sha256"]
                    and receipt["formation_authenticated"] is True
                    and receipt["verified_accounts"] == len(receipt["accounts"]), "VERIFIED_RECEIPT_REQUIRED")
            return receipt

    def __call__(self, campaign, vault, targets):
        return observations(self.run(campaign, targets, vault=vault.name), targets, vault=vault.name)

    def evaluate_v1(self, campaign, vault, targets):
        # The sandbox has exited and targets are fixed. IC needs only those scores
        # and the adapter's returns. Release both results after full Rust verification.
        with ThreadPoolExecutor(max_workers=1) as pool:
            diagnostic = pool.submit(rank_ic, targets.scores.to_numpy(), targets.returns,
                                     tuple(targets.returns.columns), cache=targets.cache)
            data = self(campaign, vault, targets)
            return data, diagnostic.result()


def verified_table(account, name, columns=None):
    t, = [t for t in account["tables"] if t["name"] == name+".parquet"]
    raw = Path(t["path"]).read_bytes()
    require(len(raw)==t["bytes"] and sha256(raw).hexdigest()==t["sha256"], "VERIFIED_RECEIPT_REQUIRED")
    return pd.read_parquet(BytesIO(raw), columns=columns)


def observations(receipt, target, *, vault=None):
    dates, entities = target.returns.axes
    rows = {(r["role"],r["scenario"]):r for r in receipt["accounts"]}
    def table(role, scenario, name, columns=None):
        df = verified_table(rows[role,scenario], name, columns)
        unique, inverse = np.unique(df.trade_date.to_numpy(), return_inverse=True)
        df["trade_date"] = pd.to_datetime(unique).strftime("%Y-%m-%d").take(inverse.ravel())
        return df

    def daily(role, scenario):
        columns = None if (role, scenario) == ("candidate", "normal") else ["trade_date", "daily_return"]
        frame = table(role, scenario, "daily_equity", columns).set_index("trade_date")
        require(frame.index.equals(dates), "ACCOUNT_CALENDAR_DIFFERS")
        return frame

    equity = daily("candidate","normal")
    net = equity.daily_return
    result = dict(net=net, receipt=receipt["run_id"]+"/"+receipt["artifact"]["sha256"])
    if vault == "V2":
        return result
    base_role, = {r for r,s in rows if r=="base" or r.startswith("base-")}
    base = daily(base_role,"normal").daily_return
    excess = net - base
    p = ttest_1samp(excess, 0., alternative="greater").pvalue if excess.nunique() > 1 else 1.
    if vault and vault.startswith("V3"):
        return dict(result, p_value=float(p))
    aer = target.adapter.name == "aer_etf"
    stock = target.adapter.name == "trend_mainboard"
    positions = table("candidate","normal","holding_ledger" if aer else "positions")
    orders = table("candidate","normal","order_ledger" if aer else "orders" if stock else "fills")
    if aer:
        prior = equity.nav_cny.shift(1,fill_value=50000.)
        turnover = equity.turnover
        slip = (orders.filled_shares * orders.execution_price).abs().fillna(0)*.0002
        fee = (equity.commission_cny-slip.groupby(orders.trade_date).sum().reindex(dates,fill_value=0))/prior
        limit = orders.reason.eq("limit_up_proxy_block")
        halt = orders.reason.eq("execution_clock_block")
        retained = orders.reason.eq("t_plus_one_block")
    elif stock:
        prior = equity.nav_cny.shift(1,fill_value=100000.)
        fee, turnover, slip = equity.cost_cny/prior, equity.traded_cny/prior, orders.slippage_cny
        limit = orders.requested_quantity.gt(0) & orders.status.isin(["stock_price_limit","slippage_stock_price_limit"])
        halt = orders.status.eq("suspended")
        bought = orders.fill_quantity.clip(lower=0).groupby([orders.trade_date,orders.ts_code]).cumsum()
        wanted = -orders.requested_quantity
        # The stock service's typed empty order table omits optional old_quantity.
        if orders.empty and target.construction.get("cash_gate") == "positive_score":
            retained = pd.Series(False, index=orders.index, dtype=bool)
        else:
            retained = (wanted > (orders.old_quantity-bought).clip(lower=0)) & (bought>0) & (-orders.fill_quantity < wanted)
    else:
        ledger = table("candidate","normal","daily_account").set_index("trade_date").loc[dates]
        prior = ledger.reported_nav.shift(1,fill_value=100000.)
        positions["weight"] = positions.market_value / positions.trade_date.map(ledger.reported_nav)
        fee, slip = ledger.cost/prior, orders.slippage_cost
        turnover = orders.fill_notional.abs().groupby(orders.trade_date).sum().reindex(dates,fill_value=0)/prior
        limit = orders.side.eq("buy") & orders.reason.isin(["opening_price_at_directional_limit","opening_price_at_limit"])
        halt = orders.reason.eq("known_opening_halt")
        retained = orders.reason.eq("t_plus_one_block")
    pos = positions.pivot(index="trade_date", columns="ts_code", values="weight").reindex(index=dates,columns=entities).fillna(0)
    values = pos.to_numpy()
    day, asset = np.nonzero(values > 0)
    counts = np.bincount(day, minlength=len(dates))
    ages = np.full((len(dates), counts.max(initial=1)), np.nan)
    if len(day):
        sequence = np.lexsort((day, asset))
        breaks = np.r_[True, (np.diff(asset[sequence]) != 0) | (np.diff(day[sequence]) != 1)]
        ix = np.arange(len(day))
        seats = ix - (counts.cumsum() - counts)[day]
        ages[day[sequence], seats[sequence]] = ix - np.maximum.accumulate(np.where(breaks, ix, 0)) + 1
    n = orders.groupby("trade_date").size().reindex(dates,fill_value=0).clip(lower=1)
    def sum_daily(x):
        return x.groupby(orders.trade_date).sum().reindex(dates,fill_value=0)
    slippage = sum_daily(slip)/prior
    data = dict(net=net, gross=net+fee+slippage, base=base, delayed=daily("candidate","delay").daily_return,
                double_cost=daily("candidate","cost").daily_return, neighbor_delta=daily("neighbor","normal").daily_return-net,
                slippage=slippage, commission_tax=fee, turnover=turnover,
                limit_rejection=sum_daily(limit)/n, halt_fraction=sum_daily(halt)/n, t1_retention=sum_daily(retained)/n,
                holding_age=ages, holding_hhi=(pos**2).sum(axis=1),
                top5_weight=np.sort(np.partition(values, -min(5,len(entities)), axis=1)[:,-5:], axis=1).sum(axis=1),
                asset_returns=target.returns, p_value=float(p),
                receipt=result["receipt"])
    if target.construction.get("cash_gate") == "positive_score":
        # Auditor-only daily series; never part of feedback's metric allowlist.
        cash_fraction = equity.cash_cny / equity.nav_cny if aer or stock else ledger.cash_after / ledger.reported_nav
        target_gross = pd.Series({d: sum(w.values()) for d, w in target.grid.items()}).reindex(dates).ffill().fillna(0.)
        data["private_exposure"] = dict(
            dates=list(dates), target_gross=target_gross.tolist(),
            actual_gross=pos.sum(axis=1).tolist(), cash_fraction=cash_fraction.tolist())
    for r in REGIMES:
        data[r] = target.features[r+"_percentile"][:,0]
    for name, ranks in (("volatility_rank",target.features["volatility_rank"]),("momentum_rank",target.features["return_rank"])):
        data[name] = (pos*ranks).sum(axis=1)
    if stock:
        require(target.size is not None, "MISSING_DIAGNOSTIC")
        if "size_ranks" not in target.cache:
            ranks = target.size.where(target.size>0).rank(axis=1,pct=True).ffill().loc[dates]
            ranks.to_numpy(copy=False).flags.writeable = False
            target.cache["size_ranks"] = ranks
        ranks = target.cache["size_ranks"]
        known = ~((pos>0) & ranks.isna()).any(axis=1)
        require((ranks.notna() & (pos>0)).any().any() or not (pos>0).any().any(), "MISSING_DIAGNOSTIC")
        data["size_rank"] = (pos*ranks).sum(axis=1).where(known)
    clusters = target.features["cluster_id"]
    data["cluster_hhi"] = sum(pos.where(clusters==label,0).sum(axis=1)**2 for label in np.unique(clusters))
    # Cross-sectional Spearman slope of next-session performance over ordered score quintiles.
    groups = np.ceil(5 * target.scores.rank(axis=1,pct=True))
    future = target.returns.shift(-1)
    means = pd.DataFrame({q:future.where(groups.eq(q)).mean(axis=1) for q in range(1,6)})
    # Only the ordering of the five means enters the correlation. Zero is a
    # missing-rank sentinel; use the original paired pandas operation once per ordering.
    patterns, inverse = np.unique(means.rank(axis=1).fillna(0).to_numpy(), axis=0, return_inverse=True)
    ranked = pd.DataFrame(patterns, columns=means.columns).replace(0, np.nan)
    correlations = ranked.corrwith(pd.Series(range(1,6), index=means.columns), axis=1)
    data["monotonicity"] = pd.Series(correlations.to_numpy()[inverse.ravel()], index=dates)
    return data
