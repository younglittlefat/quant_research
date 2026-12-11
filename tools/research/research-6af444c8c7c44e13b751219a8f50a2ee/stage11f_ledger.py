"""Verify the main R94 service inventory and summarize ledger rows for its report."""
from collections import Counter
from fractions import Fraction

import numpy as np
import pandas as pd

from ops.backtest_service.dynamic_round_report import book, read
from quant_research.core.evaluation import metrics
from resume_stage11d import DEST, TASK
from resume_stage11e import BUILD


def summarize(cohort):
    folder = DEST / "service" / cohort
    receipt = read(folder / "verified.json")
    plan = read(folder / "service-plan.json")
    spec = read(DEST / "protocol-freeze.json")
    expected = {(r, s) for r in spec["roles"] for s in ("normal", "cost", "delay")}
    accounts = receipt["accounts"]
    assert len(accounts) == 42 and {(a["role"], a["scenario"]) for a in accounts} == expected
    assert receipt["build_sha256"] == BUILD and receipt["formation_authenticated"]
    assert plan["task_id"] == TASK and receipt["trial_id"] == plan["trial_id"]
    data = {}
    residual = Fraction()
    postings = 0
    for a in accounts:
        frame = book(a, "corporate_actions")
        losses = (frame["fractional_share_lower_bound_loss"].dropna()
                  if len(frame) else pd.Series(dtype=float))
        assert losses.ge(0).all() and losses.lt(1).all()
        positive = losses[losses.gt(0)]
        postings += len(positive)
        residual += sum(map(Fraction.from_float, positive))
        equity = book(a, "daily_equity")
        returns = pd.Series(equity.daily_return.values, index=pd.to_datetime(equity.trade_date))
        ledger = book(a, "accounting")
        nav = ledger.reported_nav.to_numpy()
        np.testing.assert_allclose(nav / np.r_[100000., nav[:-1]] - 1, returns, atol=1e-12, rtol=0)
        years = (returns.index[-1] - returns.index[0]).days / 365.25
        m = metrics(returns)
        m.update(total_return=float(nav[-1]/100000.-1), calendar_cagr=float((nav[-1]/100000.)**(1/years)-1))
        if cohort == "continuous_2020":
            orders = book(a, "orders")
            targets = book(a, "targets")
            fills = orders[orders.fill_quantity.ne(0)]
            notionals = (fills.fill_quantity.abs()*fills.execution_price).groupby(fills.trade_date).sum()
            m.update(turnover=float((notionals.reindex(ledger.trade_date, fill_value=0).to_numpy()
                                     / np.r_[100000., nav[:-1]]).sum()/years),
                     fills=len(fills), zero_quantity_seats=int((targets.target_weight.gt(0)
                         & targets.requested_quantity.eq(0)).sum()),
                     unfilled_by_reason=dict(Counter(orders.loc[orders.requested_quantity.ne(0)
                         & orders.fill_quantity.eq(0), "reason"])))
        data.setdefault(a["role"], {})[a["scenario"]] = m
    job = read(folder / "submitted.json")
    assert job["run_id"] == receipt["run_id"] and job["trial_id"] == receipt["trial_id"]
    return dict(cohort=cohort, definition_sha256=job["definition_sha256"],
                **{k:receipt[k] for k in ("run_id", "trial_id", "artifact")},
                accounts=data, fractional_postings=postings, fractional_sum_ratio=str(residual))


if __name__ == "__main__":
    import sys
    from ops.backtest_service.admit_research_orders import immutable
    for name in sys.argv[1:]:
        out = DEST.parent / "stage11f"
        out.mkdir(exist_ok=True)
        row = summarize(name)
        immutable(out / (name + "-ledger.json"), row)
        print(name, row["run_id"], row["fractional_postings"], flush=True)

