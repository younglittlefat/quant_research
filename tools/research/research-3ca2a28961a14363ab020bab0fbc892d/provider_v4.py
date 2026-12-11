"""AER226 causal target generator; no candidate outcome is loaded."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQ_A = "159915.SZ"
EQ_B = "159919.SZ"
BOND_ALT = "511010.SH"
BOND = "511260.SH"
GOLD = "518880.SH"
CODES = (EQ_A, EQ_B, BOND_ALT, BOND, GOLD)
REQUIRED = {
    "conditional_min_variance": {
        "information": {EQ_B: "new_trade", GOLD: "new_trade"},
        "matched": {EQ_B: "new_trade", GOLD: "new_trade"},
    },
    "bond_tail_veto": {
        "information": {BOND_ALT: "new_trade", BOND: "new_trade"},
        "matched": {BOND_ALT: "new_trade", BOND: "new_trade"},
    },
    "trend_pullback_entry": {
        "information": {EQ_B: "new_trade", BOND: "new_trade"},
        "matched": {EQ_B: "new_trade", BOND: "new_trade"},
    },
    "bond_pair_stress_veto": {
        "information": {EQ_A: "new_trade", BOND: "new_trade"},
        "matched": {EQ_A: "new_trade", BOND: "new_trade"},
    },
    "gold_bond_relative_momentum": {
        "information": {GOLD: "new_trade", BOND: "new_trade"},
        "matched": {BOND: "holding"},
    },
    "bond_equity_risk_share": {
        "information": {EQ_B: "new_trade", BOND: "new_trade"},
        "matched": {BOND: "new_trade"},
    },
}


def compound(frame, code, sessions=20):
    return float((1 + frame[code].tail(sessions)).prod() - 1)


def downside(frame, code, sessions=20):
    values = np.minimum(frame[code].tail(sessions).to_numpy(float), 0.)
    return float(np.sqrt(np.mean(np.square(values))))


def generate(base, returns, observed, kind):
    outputs = {role: base * 0. for role in ("information", "matched")}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {"formation_date": date, "risk_ready": bool(ready), "base_fallback": not ready, "base_gross": gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        r = risk.loc[:, list(CODES)]
        sd = r.std()
        require((sd > 0).all(), "zero dispersion")
        if kind == "conditional_min_variance":
            corr = float(r[[EQ_B, GOLD]].tail(20).corr().loc[EQ_B, GOLD])
            low = min((EQ_B, GOLD), key=lambda c: (float(sd[c]), c))
            parent = {EQ_B: .5, GOLD: .5} if corr < 0 else {low: 1.}
            if corr < 0:
                a = float(r[EQ_B].var())
                z = float(r[GOLD].var())
                cov = float(r[[EQ_B, GOLD]].cov().loc[EQ_B, GOLD])
                denominator = a + z - 2 * cov
                require(denominator > 0, "invalid minimum variance denominator")
                equity_weight = float(np.clip((z - cov) / denominator, 0., 1.))
                weights = {EQ_B: equity_weight, GOLD: 1. - equity_weight}
            else:
                equity_weight = float(low == EQ_B)
                weights = {low: 1.}
            row.update(correlation20=corr, equity_min_variance_weight=equity_weight, parent=str(parent))
        elif kind == "bond_tail_veto":
            parent_code = min((BOND_ALT, BOND), key=lambda c: (float(r[c].tail(20).std()), 0 if c == BOND else 1))
            tail_alt = downside(r, BOND_ALT)
            tail_bond = downside(r, BOND)
            selected = BOND_ALT if parent_code == BOND_ALT and tail_alt < tail_bond else BOND
            weights, parent = {selected: 1.}, {parent_code: 1.}
            row.update(bond_alt_downside20=tail_alt, bond_downside20=tail_bond,
                       selected=selected, parent=parent_code)
        elif kind == "trend_pullback_entry":
            trend = compound(r, EQ_B, 63)
            pullback = compound(r, EQ_B, 5)
            selected = EQ_B if trend > 0 and pullback < 0 else BOND
            parent_code = EQ_B if trend > 0 else BOND
            weights, parent = {selected: 1.}, {parent_code: 1.}
            row.update(equity_return63=trend, equity_return5=pullback, selected=selected, parent=parent_code)
        elif kind == "bond_pair_stress_veto":
            equity = compound(r, EQ_A)
            bond = compound(r, BOND)
            alt = compound(r, BOND_ALT)
            parent_code = EQ_A if equity > bond else BOND
            selected = EQ_A if equity > bond and alt <= bond else BOND
            weights, parent = {selected: 1.}, {parent_code: 1.}
            row.update(equity_return20=equity, bond_return20=bond, bond_alt_return20=alt,
                       selected=selected, parent=parent_code)
        elif kind == "bond_equity_risk_share":
            equity = compound(r, EQ_B)
            bond = compound(r, BOND)
            active = equity > bond and equity > 0
            if active:
                equity_weight = float(sd[BOND] / (sd[EQ_B] + sd[BOND]))
                weights = {EQ_B: equity_weight, BOND: 1. - equity_weight}
                parent = {BOND: 1.}
            else:
                equity_weight = 0.
                weights = parent = {BOND: 1.}
            row.update(equity_return20=equity, bond_return20=bond,
                       equity_risk_share=equity_weight, active=bool(active))
        elif kind == "gold_bond_relative_momentum":
            gold_ret = compound(r, GOLD)
            bond_ret = compound(r, BOND)
            selected = GOLD if gold_ret > bond_ret and gold_ret > 0 else BOND
            weights, parent = {selected: 1.}, {BOND: 1.}
            row.update(gold_return20=gold_ret, bond_return20=bond_ret, selected=selected,
                       parent=BOND, gold_advantage=gold_ret-bond_ret)
        else:
            raise ValueError(kind)
        allocations = {"information": weights, "matched": parent}
        cov = risk.cov().to_numpy()
        ceiling = max(0., float(b @ cov @ b))
        row["base_variance"] = ceiling
        for role, raw in allocations.items():
            w = np.zeros(len(b))
            for code, value in raw.items():
                w[base.columns.get_loc(code)] = gross * float(value)
            variance = max(0., float(w @ cov @ w))
            factor = min(1., np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.
            target = w * factor
            require(np.isfinite(target).all() and target.min() >= 0 and target.sum() <= gross + 1e-10,
                    "invalid allocation")
            require(float(target @ cov @ target) <= ceiling + 1e-12, "Base covariance ceiling violated")
            outputs[role].loc[date] = target
            row.update({role + "_scale": float(factor), role + "_variance": float(target @ cov @ target),
                        role + "_gross": float(target.sum()), role + "_raw": str(raw)})
        rows.append(row)
    return outputs, pd.DataFrame(rows)


def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request["config"]

    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request["workspace"]))
        frame.trade_date = pd.to_datetime(frame.trade_date)
        return frame.set_index("trade_date")

    targets, receipt = generate(prepared["targets"], panel("risk_returns_ref"),
                                panel("observed_ref"), config["kind"])
    receipt["role"] = config["role"]
    receipt["kind"] = config["kind"]
    receipt["information_clock"] = "T close observed prefix; first vintage and exact opening depth uncertified"
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, "formation_date"].iloc[0]).date().isoformat()
    participation = REQUIRED[config["kind"]][config["role"]]
    prepared.update(targets=targets[config["role"]],
                    details={"decisions": prepared["sessions"], "receipt": receipt,
                             "implementation": {"version": 2, "signal_start": start,
                                                "required_instruments": list(participation),
                                                "participation": participation}})
    return prepared