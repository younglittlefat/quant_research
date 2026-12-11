"""AER233 prespecified ETF mechanisms using only retained T-close information."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = "159919.SZ"
GOLD = "518880.SH"
DIV = "510880.SH"
GROWTH = "159915.SZ"
HK = "159920.SZ"
CODES = (CN, GOLD, DIV, GROWTH, HK)
REQUIRED = {
    "style_risk_budget": {"information": {GROWTH: "new_trade", DIV: "new_trade"},
                          "matched": {DIV: "holding"}},
    "downside_gold_reserve": {"information": {CN: "new_trade", GOLD: "new_trade"},
                              "matched": {CN: "new_trade", GOLD: "new_trade"}},
    "regional_spillover": {"information": {CN: "new_trade"},
                           "matched": {CN: "new_trade"}},
    "liquidity_drought": {"information": {CN: "new_trade"},
                          "matched": {CN: "new_trade"}},
    "failed_open_gap": {"information": {CN: "new_trade"},
                        "matched": {CN: "new_trade"}},
}


def compound(frame, code, n):
    return float((1.0 + frame[code].tail(n)).prod() - 1.0)


def drawdown(frame, code, n):
    wealth = (1.0 + frame[code].tail(n)).cumprod()
    return float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)


def generate(base, returns, observed, amount, gap_quotes, kind):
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
        r = risk.loc[:, list(CODES)]
        if kind == "style_risk_budget":
            c = r[[GROWTH, DIV]].cov()
            vg, vd, cd = float(c.loc[GROWTH, GROWTH]), float(c.loc[DIV, DIV]), float(c.loc[GROWTH, DIV])
            denominator = vg + vd - 2.0 * cd
            w_growth = float(np.clip((vd - cd) / denominator, 0.1, 0.9)) if denominator > 1e-12 else 0.5
            weights, parent = {GROWTH: w_growth, DIV: 1.0 - w_growth}, {DIV: 1.0}
            row.update(growth_minvar_weight=w_growth, selected="continuous_style_risk_budget",
                       parent="fixed_dividend")
        elif kind == "downside_gold_reserve":
            equity_dd = drawdown(r, CN, 63)
            equity_share = float(np.clip(1.0 + equity_dd / 0.15, 0.0, 1.0))
            tail = r[[CN, GOLD]].nsmallest(13, CN)
            tail_gold_mean = float(tail[GOLD].mean())
            weights = {CN: equity_share}
            if tail_gold_mean > 0.0:
                weights[GOLD] = 1.0 - equity_share
            parent = {CN: equity_share, GOLD: 1.0 - equity_share}
            row.update(equity_drawdown63=equity_dd, equity_share=equity_share,
                       tail_gold_mean=tail_gold_mean, gold_tail_active=tail_gold_mean > 0,
                       selected="tail_hedge_gold_reserve", parent="unconditional_gold_reserve")
        elif kind == "regional_spillover":
            hk20, cn20 = compound(r, HK, 20), compound(r, CN, 20)
            early_shock = hk20 < 0.0 and cn20 >= 0.0
            own_stress = cn20 < 0.0
            weights = {CN: 0.5 if early_shock else 1.0}
            parent = {CN: 0.5 if own_stress else 1.0}
            row.update(hk_return20=hk20, cn_return20=cn20, early_shock=early_shock,
                       selected="regional_early_warning", parent="domestic_own_stress")
        elif kind == "liquidity_drought":
            a = amount.loc[:date, CN].tail(40)
            require(len(a) == 40 and np.isfinite(a.to_numpy()).all() and (a.to_numpy() > 0).all(),
                    "ETF amount panel incomplete")
            amount_ratio = float(a.tail(20).mean() / a.head(20).mean())
            vol20 = float(r[CN].tail(20).std(ddof=1))
            vol63 = float(r[CN].std(ddof=1))
            weights = {CN: 0.5 if amount_ratio < 1.0 else 1.0}
            parent = {CN: 0.5 if vol20 > vol63 else 1.0}
            row.update(amount_ratio20=amount_ratio, cn_vol20=vol20, cn_vol63=vol63,
                       selected="secondary_liquidity_drought", parent="price_vol_stress")
        elif kind == "failed_open_gap":
            q = gap_quotes.loc[date]
            gap = float(q.raw_open / q.raw_pre_close - 1.0)
            intraday = float(q.raw_close / q.raw_open - 1.0)
            full_day = float(q.raw_close / q.raw_pre_close - 1.0)
            failed_gap = gap > 0.005 and intraday < 0.0
            simple_rally = full_day > 0.005
            weights = {CN: 0.5 if failed_gap else 1.0}
            parent = {CN: 0.5 if simple_rally else 1.0}
            row.update(open_gap=gap, intraday_return=intraday, full_day_return=full_day,
                       selected="failed_open_gap", parent="close_rally_reversion")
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
                        role + "_gross": float(target.sum()), role + "_raw": str(raw)})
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
                                panel("observed_ref"), panel("turnover_amount_ref"),
                                panel("gap_quotes_ref"), config["kind"])
    receipt["role"] = config["role"]
    receipt["kind"] = config["kind"]
    receipt["information_clock"] = "T close observed prefix; first vintage and opening depth uncertified"
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, "formation_date"].iloc[0]).date().isoformat()
    participation = REQUIRED[config["kind"]][config["role"]]
    prepared.update(targets=targets[config["role"]], details={
        "decisions": prepared["sessions"], "receipt": receipt,
        "implementation": {"version": 2, "signal_start": start,
                           "required_instruments": list(participation),
                           "participation": participation}})
    return prepared