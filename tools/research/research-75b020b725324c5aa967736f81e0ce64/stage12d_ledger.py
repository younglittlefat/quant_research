"""Summarize main and reused accounts from authenticated Rust receipts."""
from fractions import Fraction

import numpy as np
import pandas as pd

from ops.backtest_service.dynamic_etf_round import comparison_books
from ops.backtest_service.dynamic_round_report import book
from quant_research.core.evaluation import metrics

from .stage12c import BUILD, ROOT, TASK, read, save, stock


def summarize(folder, *, expected, full):
    job = read(folder / "submitted.json")
    receipt = read(folder / "verified.json")
    plan = read(folder / "service-plan.json")
    assert receipt["build_sha256"] == BUILD and receipt["formation_authenticated"]
    assert plan["task_id"] == TASK and plan["trial_id"] == job["trial_id"] == receipt["trial_id"]
    assert job["run_id"] == receipt["run_id"]
    combined = comparison_books(folder, receipt)
    issued = {a["computation_id"] for a in receipt["accounts"]}
    assert len(issued) == len(receipt["accounts"])
    assert len(combined["accounts"]) == len(expected)
    assert {(a["role"],a["scenario"]) for a in combined["accounts"]} == expected
    accounts = {}
    postings = 0
    loss = Fraction()
    for account in combined["accounts"]:
        if account["computation_id"] in issued:
            actions = book(account, "corporate_actions")
            if len(actions):
                residual = actions.fractional_share_lower_bound_loss.dropna()
                assert (residual.ge(0) & residual.lt(1)).all()
                positive = residual[residual.gt(0)]
                postings += len(positive)
                loss += sum(map(Fraction.from_float, positive))
        if not full:
            continue
        equity = book(account, "daily_equity")
        ledger = book(account, "accounting")
        daily = pd.Series(equity.daily_return.to_numpy(), index=pd.DatetimeIndex(equity.trade_date))
        assert daily.index.equals(pd.DatetimeIndex(ledger.trade_date))
        nav = ledger.reported_nav.to_numpy()
        prior = np.r_[100000., nav[:-1]]
        np.testing.assert_allclose(nav/prior-1, daily, atol=1e-12, rtol=0)
        years = (daily.index[-1]-daily.index[0]).days/365.25
        m = metrics(daily)
        m.update(calendar_cagr=float((nav[-1]/100000)**(1/years)-1),total_return=float(nav[-1]/100000-1),
            exposure=float((ledger.market_value/nav).mean()), mean_cash_cny=float(equity.cash_cny.mean()))
        if account["cohort"] == "continuous_2020" or (account["scenario"] == "normal" and account["role"].startswith("TS95-05")):
            orders = book(account, "orders")
            targets = book(account, "targets")
            fills = orders[orders.fill_quantity.ne(0)]
            empty_seats = targets.loc[targets.target_weight.gt(0) & targets.requested_quantity.eq(0), "target_id"]
            order_seats = orders.set_index("target_id", verify_integrity=True).loc[empty_seats]
            unfilled = orders[orders.requested_quantity.notna() & orders.requested_quantity.ne(0) & orders.fill_quantity.eq(0)]
            notional = (fills.fill_quantity.abs()*fills.execution_price).groupby(fills.trade_date).sum()
            m.update(turnover=float((notional.reindex(ledger.trade_date,fill_value=0).to_numpy()/prior).sum()/years),
                fills=len(fills), zero_quantity_seats=int((targets.target_weight.gt(0)&targets.requested_quantity.eq(0)).sum()),
                zero_quantity_empty_seats=int(order_seats.old_quantity.eq(0).sum()),
                unfilled_by_reason={str(k):int(v) for k,v in unfilled.status.value_counts().items()})
        accounts.setdefault(account["role"], {})[account["scenario"]] = m
    return dict(run_id=receipt["run_id"],trial_id=receipt["trial_id"],definition_sha256=job["definition_sha256"],
        artifact=receipt["artifact"],accounts=accounts,new_accounts=len(issued),reused=len(expected)-len(issued),
        reused_reference=combined.get("passive_reference"),fractional_postings=postings, fractional_sum_ratio=str(loss))


def collect(root=ROOT):
    spec = read(root/"protocol-freeze.json")
    expected = {(r,s) for r in spec["roles"] for s in ("normal","cost","delay")}
    cohorts = {}
    for cohort in spec["periods"]:
        row = main_cohort(root,cohort,expected)
        assert (row["new_accounts"],row["reused"]) == (30,12)
        parent = spec["passive_references"][cohort]
        assert all(row["reused_reference"][k]==v for k,v in parent.items())
        cohorts[cohort]=row
    supplements = {}
    for receipt in sorted((root/"supplements").glob("*/service/*/verified.json")):
        folder=receipt.parent
        sub=read(folder.parent.parent/"protocol-freeze.json")
        expected={(r,s) for r in sub["roles"] for s in ("normal","cost","delay")}
        supplements[sub["supplement"]]=summarize(folder,expected=expected,full=False)
    return cohorts,supplements


def main_cohort(root, cohort, expected):
    folder = root/"service"/cohort
    identity = {name:stock.file_reference(folder/name) for name in ("verified.json","passive-verified.json","service-plan.json","submitted.json")}
    cache = root/"stage12d-ledgers"/(cohort+".json")
    cache.parent.mkdir(exist_ok=True)
    if cache.exists():
        row = read(cache)
        assert row["sources"] == identity
        return row
    row = dict(summarize(folder,expected=expected,full=True),sources=identity)
    save(cache,row)
    return row

