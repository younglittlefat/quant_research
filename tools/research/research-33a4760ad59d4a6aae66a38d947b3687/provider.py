"""AER225 causal targets; the provider never loads candidate account outcomes."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQ_A = "159915.SZ"
EQ_B = "159919.SZ"
BOND = "511260.SH"
GOLD = "518880.SH"
CODES = (EQ_A, EQ_B, BOND, GOLD)
FRICTION = 2 * .002 + 2 * 5 / 50000
REQUIRED = {
    "breadth_quiet": {
        "information": {EQ_A: "new_trade", BOND: "new_trade"},
        "matched": {EQ_A: "new_trade", BOND: "new_trade"},
    },
    "loss_averse_hysteresis": {
        "information": {EQ_A: "new_trade", EQ_B: "new_trade"},
        "matched": {EQ_A: "new_trade", EQ_B: "new_trade"},
    },
    "cross_market_safehaven": {
        "information": {EQ_A: "new_trade", EQ_B: "new_trade", BOND: "new_trade", GOLD: "new_trade"},
        "matched": {EQ_A: "new_trade", EQ_B: "new_trade", BOND: "new_trade"},
    },
    "underwater_persistence": {
        "information": {EQ_A: "new_trade", EQ_B: "new_trade", GOLD: "new_trade"},
        "matched": {GOLD: "holding"},
    },
    "joint_trend_allocation": {
        "information": {EQ_B: "new_trade", GOLD: "new_trade", BOND: "new_trade"},
        "matched": {EQ_B: "new_trade", BOND: "new_trade"},
    },
}


def compound(frame, code, sessions=20):
    return float((1 + frame[code].tail(sessions)).prod() - 1)


def generate(base, returns, observed, kind):
    outputs = {role: base * 0. for role in ("information", "matched")}
    rows = []
    candidate_held = None
    matched_held = None
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {"formation_date": date, "risk_ready": bool(ready), "base_fallback": not ready, "base_gross": gross}
        if not ready:
            candidate_held = matched_held = None
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        r = risk.loc[:, list(CODES)]
        sd = r.std()
        require((sd > 0).all(), "zero dispersion")
        allocations = {}
        if kind == "breadth_quiet":
            a = compound(r, EQ_A)
            other = compound(r, EQ_B)
            bond = compound(r, BOND)
            calm = float(r[EQ_A].tail(20).std()) <= float(sd[EQ_A])
            parent = EQ_A if calm and a > 0 and a > bond else BOND
            selected = EQ_A if parent == EQ_A and other > 0 else BOND
            allocations = {"information": {selected: 1.}, "matched": {parent: 1.}}
            row.update(equity_return20=a, other_equity_return20=other, bond_return20=bond,
                       calm=bool(calm), selected=selected, parent=parent)
        elif kind == "loss_averse_hysteresis":
            a = compound(r, EQ_A)
            z = compound(r, EQ_B)
            leader = EQ_A if a > z else EQ_B
            if candidate_held is None:
                candidate_held = leader
            if matched_held is None:
                matched_held = leader
            challenger = EQ_B if candidate_held == EQ_A else EQ_A
            challenger_spread = (z - a) if challenger == EQ_B else (a - z)
            challenger_loss5 = max(0., -compound(r, challenger, 5))
            if challenger_spread > FRICTION + challenger_loss5:
                candidate_held = challenger
            parent_challenger = EQ_B if matched_held == EQ_A else EQ_A
            parent_spread = (z - a) if parent_challenger == EQ_B else (a - z)
            if parent_spread > FRICTION:
                matched_held = parent_challenger
            allocations = {"information": {candidate_held: 1.}, "matched": {matched_held: 1.}}
            row.update(relative_return20=a-z, friction=FRICTION, challenger_loss5=challenger_loss5,
                       selected=candidate_held, parent=matched_held)
        elif kind == "cross_market_safehaven":
            trend = {c: compound(r, c) for c in CODES}
            if trend[EQ_A] < 0 and trend[EQ_B] < 0:
                selected = GOLD if trend[GOLD] > trend[BOND] else BOND
                weights = {selected: 1.}
            elif trend[EQ_A] > 0 and trend[EQ_B] > 0:
                weights = {EQ_A: .5, EQ_B: .5}
            else:
                selected = EQ_A if trend[EQ_A] > trend[EQ_B] else EQ_B
                weights = {selected: 1.}
            parent = {EQ_A: .5, EQ_B: .5} if (trend[EQ_A] + trend[EQ_B]) / 2 > 0 else {BOND: 1.}
            allocations = {"information": weights, "matched": parent}
            row.update(equity_a_return20=trend[EQ_A], equity_b_return20=trend[EQ_B],
                       bond_return20=trend[BOND], gold_return20=trend[GOLD], selected=str(weights), parent=str(parent))
        elif kind == "underwater_persistence":
            pool = [EQ_A, EQ_B, GOLD]
            scores = {}
            for code in pool:
                wealth = (1 + r[code]).cumprod()
                scores[code] = float((wealth < wealth.cummax().clip(lower=1.)).mean())
            selected = min(pool, key=lambda c: (scores[c], c))
            parent = min(pool, key=lambda c: (float(sd[c]), c))
            allocations = {"information": {selected: 1.}, "matched": {parent: 1.}}
            row.update(selected=selected, parent=parent)
            for code in pool:
                row["underwater_fraction_" + code] = scores[code]
        elif kind == "joint_trend_allocation":
            equity = compound(r, EQ_B)
            gold = compound(r, GOLD)
            if equity > 0 and gold > 0:
                weights = {EQ_B: .5, GOLD: .5}
            elif equity > 0:
                weights = {EQ_B: 1.}
            elif gold > 0:
                weights = {GOLD: 1.}
            else:
                weights = {BOND: 1.}
            parent = {EQ_B: 1.} if equity > 0 else {BOND: 1.}
            allocations = {"information": weights, "matched": parent}
            row.update(equity_return20=equity, gold_return20=gold, selected=str(weights), parent=str(parent))
        else:
            raise ValueError(kind)
        cov = risk.cov().to_numpy()
        ceiling = max(0., float(b @ cov @ b))
        row["base_variance"] = ceiling
        for role, weights in allocations.items():
            w = np.zeros(len(b))
            for code, value in weights.items():
                w[base.columns.get_loc(code)] = gross * float(value)
            variance = max(0., float(w @ cov @ w))
            factor = min(1., np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.
            t = w * factor
            require(np.isfinite(t).all() and t.min() >= 0 and t.sum() <= gross + 1e-10, "invalid allocation")
            require(float(t @ cov @ t) <= ceiling + 1e-12, "Base covariance ceiling violated")
            outputs[role].loc[date] = t
            row.update({role + "_scale": float(factor), role + "_variance": float(t @ cov @ t),
                        role + "_gross": float(t.sum())})
            for code, value in weights.items():
                row[role + "_raw_" + code] = float(value)
        rows.append(row)
    return outputs, pd.DataFrame(rows)


def prepare(request):
    p = aer_actual.prepare(request)
    config = request["config"]

    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request["workspace"]))
        frame.trade_date = pd.to_datetime(frame.trade_date)
        return frame.set_index("trade_date")

    targets, receipt = generate(p["targets"], panel("risk_returns_ref"), panel("observed_ref"), config["kind"])
    receipt["role"] = config["role"]
    receipt["kind"] = config["kind"]
    receipt["information_clock"] = "T close observed prefix; historical first-vintage and exact opening depth uncertified"
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, "formation_date"].iloc[0]).date().isoformat()
    participation = REQUIRED[config["kind"]][config["role"]]
    p.update(targets=targets[config["role"]],
             details={"decisions": p["sessions"], "receipt": receipt,
                      "implementation": {"version": 2, "signal_start": start,
                                         "required_instruments": list(participation),
                                         "participation": participation}})
    return p