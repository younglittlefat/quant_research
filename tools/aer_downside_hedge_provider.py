"""Frozen AER217 downside co-loss versus unconditional-correlation hedge."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


HEDGES = ("511260.SH", "518880.SH")
ROLES = ("information", "unconditional")


def generate(base, returns, observed):
    """Use current Base weights on trailing returns, never future Base returns."""
    returns = returns.reindex(columns=base.columns)
    observed = observed.reindex(columns=base.columns)
    require(set(HEDGES) <= set(base.columns), "required hedge carrier absent")
    outputs = {role: base.copy() * 0.0 for role in ROLES}
    selected = {role: None for role in ROLES}
    records = []
    for ordinal, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63)
        seen = observed.loc[:date].tail(63)
        needed = list(set(base.columns[b > 0]) | set(HEDGES))
        ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all()
                 and seen.index.equals(risk.index)
                 and not seen[needed].isna().any().any()
                 and bool(seen[needed].all().all()))
        row = {"formation_date": date, "risk_ready": ready,
               "rebalance": False, "base_fallback": not ready,
               "zero_base_loss_or_variance": False,
               "base_exante_variance": None, "common_exante_variance": None}
        for role in ROLES:
            row.update({role + "_selected": None, role + "_scale": None,
                        role + "_exante_variance": None})
            for code in HEDGES:
                row[role + "_score_" + code] = None
        if not ready:
            for role in ROLES:
                outputs[role].loc[date] = b
                selected[role] = None
            records.append(row)
            continue
        covariance = risk.cov().to_numpy()
        variance = lambda w: max(0.0, float(w @ covariance @ w))
        portfolio_returns = risk.to_numpy() @ b
        loss = np.minimum(portfolio_returns, 0.0)
        loss_norm = float(np.linalg.norm(loss))
        # A zero-risk/zero-loss portfolio has no observable hedge selection need.
        if loss_norm <= 1e-14 or np.std(portfolio_returns) <= 1e-14:
            for role in ROLES:
                outputs[role].loc[date] = b
                selected[role] = None
            row["base_fallback"] = True
            row["zero_base_loss_or_variance"] = True
            records.append(row)
            continue
        if selected["information"] is None or ordinal % 20 == 0:
            scores = {role: {} for role in ROLES}
            for code in HEDGES:
                r = risk[code].to_numpy()
                downside = np.minimum(r, 0.0)
                denominator = loss_norm * float(np.linalg.norm(downside))
                scores["information"][code] = float(loss @ downside / denominator) if denominator > 1e-14 else 0.0
                scores["unconditional"][code] = float(np.corrcoef(portfolio_returns, r)[0, 1]) if np.std(r) > 1e-14 else 0.0
            for role in ROLES:
                selected[role] = min(HEDGES, key=lambda code: (scores[role][code], code))
                for code in HEDGES:
                    row[role + "_score_" + code] = scores[role][code]
            row["rebalance"] = True
        base_variance = variance(b)
        raw = {}
        for role in ROLES:
            weights = 0.5 * b
            weights[base.columns.get_loc(selected[role])] += 0.5 * float(b.sum())
            raw[role] = weights
        # Both roles use exactly the same ex-ante variance ceiling.
        ceiling = min(base_variance, *(variance(w) for w in raw.values()))
        row["base_exante_variance"] = base_variance
        row["common_exante_variance"] = ceiling
        for role in ROLES:
            v = variance(raw[role])
            scale = min(1.0, np.sqrt(ceiling / v)) if v > 1e-28 else 0.0
            target = raw[role] * scale
            require(target.min() >= -1e-12 and target.sum() <= b.sum() + 1e-10,
                    "hedge target violates long-only or Base gross")
            require(variance(target) <= base_variance + 1e-12,
                    "hedge target exceeds Base ex-ante variance")
            outputs[role].loc[date] = target
            row[role + "_selected"] = selected[role]
            row[role + "_scale"] = float(scale)
            row[role + "_exante_variance"] = variance(target)
        records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request["config"]

    def panel(name):
        frame = pd.read_parquet(verify_ref(config[name], request["workspace"]))
        frame["trade_date"] = pd.to_datetime(frame["trade_date"])
        return frame.set_index("trade_date")

    targets, receipt = generate(prepared["targets"], panel("risk_returns_ref"), panel("observed_ref"))
    role = config["role"]
    require(role in ROLES, "unknown downside hedge role")
    receipt["role"] = role
    receipt["information_clock"] = "Formation-close retained daily returns and current Base weights; Shanghai 23:59; next-session first print. Historical first vintages and opening depth remain unproven."
    prepared.update(targets=targets[role], details={"decisions": prepared["sessions"], "receipt": receipt})
    return prepared
