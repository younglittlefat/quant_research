"""AER238 return-blind T-close allocations; hypotheses frozen before target or PnL inspection."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = "159919.SZ"
CN_ALT = "510300.SH"
MID = "510500.SH"
HK = "159920.SZ"
DIV = "510880.SH"
BOND10 = "511260.SH"
SECTORS = ("512480.SH", "512880.SH", "512800.SH",
           "512660.SH", "159928.SZ", "512170.SH")
CODES = (CN, CN_ALT, MID, HK, DIV, BOND10, *SECTORS)
REQUIRED = {
    "breadth_exit": {
        "information": {CN: "new_trade", BOND10: "new_trade"},
        "matched": {CN: "new_trade", **{c: "new_trade" for c in SECTORS}},
    },
    "joint_tail": {
        "information": {CN: "new_trade", DIV: "new_trade", BOND10: "new_trade"},
        "matched": {CN: "new_trade", DIV: "new_trade"},
    },
    "size_stress": {
        "information": {CN: "new_trade", BOND10: "new_trade"},
        "matched": {CN: "holding"},
    },
    "venue_range": {
        "information": {CN: "new_trade", CN_ALT: "new_trade"},
        "matched": {CN: "holding"},
    },
    "hk_divergence": {
        "information": {CN: "new_trade", HK: "new_trade"},
        "matched": {CN: "holding"},
    },
}


def _cum_return(frame, code, count):
    return float(np.prod(1.0 + frame[code].tail(count).to_numpy(float)) - 1.0)


def _rms(values):
    a = np.minimum(np.asarray(values, dtype=float), 0.0)
    return float(np.sqrt(np.mean(np.square(a))))


def range_panel(quote):
    """Past raw high-low / raw pre-close is a price-shape proxy, not an executable spread."""
    data = quote.copy()
    data["range_ratio"] = (data["raw_high"] - data["raw_low"]) / data["raw_pre_close"]
    require(np.isfinite(data["range_ratio"]).all() and data["range_ratio"].ge(0).all(),
            "invalid observed range")
    out = data.pivot(index="trade_date", columns="ts_code", values="range_ratio")
    out.index = pd.to_datetime(out.index)
    return out.sort_index()


def generate(base, returns, observed, kind, ranges=None):
    """Return causal candidate/control targets and a formation-only receipt."""
    outputs = {role: base * 0.0 for role in ("information", "matched")}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        if kind == "venue_range":
            q = ranges.loc[:date, [CN, CN_ALT]].tail(20) if ranges is not None else None
            ready = ready and q is not None and len(q) == 20 and np.isfinite(q.to_numpy()).all()
        row = {"formation_date": date, "risk_ready": bool(ready),
               "base_fallback": not ready, "base_gross": gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        if kind == "breadth_exit":
            daily_std = risk.loc[:, list(SECTORS)].std(axis=1, ddof=0)
            recent, prior = float(daily_std.tail(20).mean()), float(daily_std.iloc[:43].mean())
            dispersed = recent > prior
            sector20 = {c: _cum_return(risk, c, 20) for c in SECTORS}
            positive = sum(v > 0.0 for v in sector20.values())
            rank = sorted(SECTORS, key=lambda c: (-sector20[c], c))
            if dispersed:
                weights = ({c: 1.0 / len(SECTORS) for c in SECTORS}
                           if positive >= 4 else {BOND10: 1.0})
                parent = {c: 0.5 for c in rank[:2]}
            else:
                weights = parent = {CN: 1.0}
            row.update(dispersed=bool(dispersed), positive_sector_count=positive,
                       top_two=",".join(rank[:2]), selected="sector_equal" if dispersed and positive >= 4
                       else BOND10 if dispersed else CN, parent="AER237-01")
        elif kind == "joint_tail":
            latest = {c: _rms(risk[c].tail(20)) for c in (CN, DIV)}
            prior = {c: _rms(risk[c].iloc[:43]) for c in (CN, DIV)}
            both_worse = all(latest[c] > prior[c] for c in (CN, DIV))
            weights = {BOND10: 1.0} if both_worse else {CN: 0.5, DIV: 0.5}
            full = {c: _rms(risk[c]) for c in (CN, DIV)}
            low, high = sorted((CN, DIV), key=lambda c: (full[c], c))
            ratio = full[high] / max(full[low], 1e-6)
            parent = {low: 0.75, high: 0.25} if ratio > 1.5 else {CN: 0.5, DIV: 0.5}
            row.update(both_downside_rising=bool(both_worse), selected=BOND10 if both_worse else "equal_equity",
                       cn_rms20=latest[CN], div_rms20=latest[DIV],
                       cn_rms_prior43=prior[CN], div_rms_prior43=prior[DIV],
                       parent_ratio=ratio, parent="AER237-02")
        elif kind == "size_stress":
            mid20, cn20 = _cum_return(risk, MID, 20), _cum_return(risk, CN, 20)
            stressed = mid20 < 0.0 and mid20 < cn20
            weights = {BOND10: 1.0} if stressed else {CN: 1.0}
            parent = {CN: 1.0}
            row.update(mid_return20=mid20, cn_return20=cn20, size_stressed=bool(stressed),
                       selected=BOND10 if stressed else CN, parent="fixed_cn")
        elif kind == "venue_range":
            r20 = {c: float(q[c].mean()) for c in (CN, CN_ALT)}
            selected = CN if r20[CN] <= r20[CN_ALT] else CN_ALT
            weights, parent = {selected: 1.0}, {CN: 1.0}
            row.update(cn_range20=r20[CN], alt_range20=r20[CN_ALT],
                       selected=selected, parent="fixed_cn")
        elif kind == "hk_divergence":
            hk20, cn20 = _cum_return(risk, HK, 20), _cum_return(risk, CN, 20)
            divergent = hk20 > 0.0 and cn20 < 0.0
            weights = {HK: 1.0} if divergent else {CN: 1.0}
            parent = {CN: 1.0}
            row.update(hk_return20=hk20, cn_return20=cn20, divergent=bool(divergent),
                       selected=HK if divergent else CN, parent="fixed_cn")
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

    quote = pd.read_parquet(verify_ref(config["quote_ref"], request["workspace"]))
    ranges = range_panel(quote)
    targets, receipt = generate(prepared["targets"], panel("risk_returns_ref"),
                                panel("observed_ref"), config["kind"], ranges)
    receipt["role"] = config["role"]
    receipt["kind"] = config["kind"]
    receipt["information_clock"] = "T close retained prefix; first vintage/opening depth uncertified"
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, "formation_date"].iloc[0]).date().isoformat()
    participation = REQUIRED[config["kind"]][config["role"]]
    prepared.update(targets=targets[config["role"]], details={
        "decisions": prepared["sessions"], "receipt": receipt,
        "implementation": {"version": 2, "signal_start": start,
                           "required_instruments": list(participation),
                           "participation": participation}})
    return prepared