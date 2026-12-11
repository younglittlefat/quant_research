"""AER237 prespecified T-close allocation rules; no return labels are used to select formulas."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = "159919.SZ"
DIV = "510880.SH"
BOND5 = "511010.SH"
BOND10 = "511260.SH"
SECTORS = ("512480.SH", "512880.SH", "512800.SH",
           "512660.SH", "159928.SZ", "512170.SH")
CODES = (CN, DIV, BOND5, BOND10, *SECTORS)
REQUIRED = {
    "sector_leader": {
        # The economic requirement is a rotating sector group, not any one named sector.
        # Its actual winners and switches are audited separately from this public minimum.
        "information": {CN: "new_trade"},
        "matched": {CN: "new_trade", **{c: "new_trade" for c in SECTORS}},
    },
    "downside_guard": {
        "information": {CN: "new_trade", DIV: "new_trade"},
        "matched": {CN: "new_trade", DIV: "new_trade"},
    },
    "style_reversal": {
        "information": {CN: "new_trade", DIV: "new_trade"},
        "matched": {DIV: "holding"},
    },
    "vol_acceleration": {
        "information": {CN: "new_trade", BOND10: "new_trade"},
        "matched": {BOND10: "holding"},
    },
    "duration_defense": {
        "information": {BOND5: "new_trade", BOND10: "new_trade"},
        "matched": {BOND10: "holding"},
    },
}


def _cum_return(frame, code, count):
    return float(np.prod(1.0 + frame[code].tail(count).to_numpy(float)) - 1.0)


def generate(base, returns, observed, kind):
    """Produce candidate/control native targets and return-blind formation receipt."""
    outputs = {role: base * 0.0 for role in ("information", "matched")}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {"formation_date": date, "risk_ready": bool(ready),
               "base_fallback": not ready, "base_gross": gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        if kind == "sector_leader":
            daily_std = risk.loc[:, list(SECTORS)].std(axis=1, ddof=0)
            recent, prior = float(daily_std.tail(20).mean()), float(daily_std.iloc[:43].mean())
            dispersed = recent > prior
            basket = {c: 1.0 / len(SECTORS) for c in SECTORS}
            rank = sorted(SECTORS, key=lambda c: (-_cum_return(risk, c, 20), c))
            weights = {c: 0.5 for c in rank[:2]} if dispersed else {CN: 1.0}
            parent = basket if dispersed else {CN: 1.0}
            row.update(sector_dispersion_recent=recent, sector_dispersion_prior=prior,
                       dispersed=bool(dispersed), top_two=",".join(rank[:2]),
                       selected="top_two_sectors" if dispersed else CN,
                       parent="AER236-03")
        elif kind == "downside_guard":
            down = {c: float(np.sqrt(np.mean(np.square(np.minimum(
                risk[c].to_numpy(float), 0.0))))) for c in (CN, DIV)}
            low, high = sorted((CN, DIV), key=lambda c: (down[c], c))
            ratio = down[high] / max(down[low], 1e-6)
            weights = {low: 0.75, high: 0.25} if ratio > 1.5 else {CN: 0.5, DIV: 0.5}
            inverse = {c: 1.0 / max(down[c], 1e-6) for c in (CN, DIV)}
            total = sum(inverse.values())
            parent = {c: inverse[c] / total for c in (CN, DIV)}
            row.update(cn_downside_rms63=down[CN], dividend_downside_rms63=down[DIV],
                       downside_ratio=ratio, separated=bool(ratio > 1.5),
                       selected=low if ratio > 1.5 else "equal",
                       parent="AER236-04")
        elif kind == "style_reversal":
            cn20, div20 = _cum_return(risk, CN, 20), _cum_return(risk, DIV, 20)
            loser = CN if cn20 <= div20 else DIV
            weights, parent = {loser: 1.0}, {DIV: 1.0}
            row.update(cn_return20=cn20, dividend_return20=div20,
                       selected=loser, parent="fixed_dividend")
        elif kind == "vol_acceleration":
            short = float(risk[CN].tail(20).std(ddof=0))
            long = float(risk[CN].iloc[:43].std(ddof=0))
            accelerating = short > long
            selected = BOND10 if accelerating else CN
            weights, parent = {selected: 1.0}, {BOND10: 1.0}
            row.update(cn_vol20=short, cn_vol_prior43=long,
                       accelerating=bool(accelerating), selected=selected,
                       parent="fixed_bond10")
        elif kind == "duration_defense":
            bond20, bond63 = _cum_return(risk, BOND10, 20), _cum_return(risk, BOND10, 63)
            defensive = bond20 < 0.0 and bond63 < 0.0
            selected = BOND5 if defensive else BOND10
            weights, parent = {selected: 1.0}, {BOND10: 1.0}
            row.update(bond10_return20=bond20, bond10_return63=bond63,
                       defensive=bool(defensive), selected=selected,
                       parent="fixed_bond10")
        else:
            raise ValueError(kind)
        cov = risk.cov().to_numpy()
        ceiling = max(0.0, float(b @ cov @ b))
        row["base_variance"] = ceiling
        for role, raw in {"information": weights, "matched": parent}.items():
            w = np.zeros(len(b))
            for code, value in raw.items():
                w[base.columns.get_loc(code)] = gross * float(value)
            variance = max(0.0, float(w @ cov @ w))
            factor = min(1.0, np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.0
            target = w * factor
            require(np.isfinite(target).all() and target.min() >= 0 and
                    target.sum() <= gross + 1e-10, "invalid allocation")
            require(float(target @ cov @ target) <= ceiling + 1e-12,
                    "Base covariance ceiling violated")
            outputs[role].loc[date] = target
            row.update({role + "_scale": float(factor),
                        role + "_variance": float(target @ cov @ target),
                        role + "_gross": float(target.sum()),
                        role + "_raw": str(raw)})
        rows.append(row)
    return outputs, pd.DataFrame(rows)


def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request["config"]

    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request["workspace"]))
        if "trade_date" in frame.columns:
            frame.trade_date = pd.to_datetime(frame.trade_date)
            frame = frame.set_index("trade_date")
        frame.index = pd.to_datetime(frame.index)
        return frame

    targets, receipt = generate(prepared["targets"], panel("risk_returns_ref"),
                                panel("observed_ref"), config["kind"])
    receipt["role"] = config["role"]
    receipt["kind"] = config["kind"]
    receipt["information_clock"] = "T close retained prefix; first vintage and opening depth uncertified"
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, "formation_date"].iloc[0]).date().isoformat()
    participation = REQUIRED[config["kind"]][config["role"]]
    prepared.update(targets=targets[config["role"]], details={
        "decisions": prepared["sessions"], "receipt": receipt,
        "implementation": {"version": 2, "signal_start": start,
                           "required_instruments": list(participation),
                           "participation": participation}})
    return prepared
