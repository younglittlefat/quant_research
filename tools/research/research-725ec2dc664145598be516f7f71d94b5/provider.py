"""AER232 frozen ETF allocation mechanisms; T-close information only."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = "159919.SZ"
GOLD = "518880.SH"
BOND10 = "511260.SH"
BOND5 = "511010.SH"
STEEL = "515210.SH"
COAL = "515220.SH"
DIV = "510880.SH"
GROWTH = "159915.SZ"
HK = "159920.SZ"
CODES = (CN, GOLD, BOND10, BOND5, STEEL, COAL, DIV, GROWTH, HK)
REQUIRED = {
    "gold_hedge_efficacy": {
        "information": {CN: "new_trade", GOLD: "new_trade"},
        "matched": {CN: "new_trade", GOLD: "new_trade"},
    },
    "duration_loss_defense": {
        "information": {BOND5: "new_trade", BOND10: "new_trade"},
        "matched": {BOND5: "holding", BOND10: "holding"},
    },
    "producer_pair_reversion": {
        "information": {STEEL: "new_trade", COAL: "new_trade"},
        "matched": {STEEL: "new_trade", COAL: "new_trade"},
    },
    "style_volatility_regime": {
        "information": {GROWTH: "new_trade", DIV: "new_trade"},
        "matched": {GROWTH: "holding", DIV: "holding"},
    },
    "turnover_capitulation": {
        "information": {CN: "new_trade", DIV: "new_trade"},
        "matched": {CN: "new_trade", DIV: "new_trade"},
    },
}


def compound(frame, code, n):
    return float((1.0 + frame[code].tail(n)).prod() - 1.0)


def drawdown(frame, code, n):
    wealth = (1.0 + frame[code].tail(n)).cumprod()
    return float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)


def generate(base, returns, observed, amount, kind):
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
        if kind == "gold_hedge_efficacy":
            equity_dd = drawdown(r, CN, 63)
            equity_share = float(np.clip(1.0 + equity_dd / 0.15, 0.0, 1.0))
            hedge_cov = float(r[[CN, GOLD]].cov().loc[CN, GOLD])
            weights = {CN: equity_share}
            if hedge_cov < 0:
                weights[GOLD] = 1.0 - equity_share
            parent = {CN: equity_share, GOLD: 1.0 - equity_share}
            row.update(equity_drawdown63=equity_dd, equity_share=equity_share,
                       gold_equity_cov63=hedge_cov, gold_hedge_active=hedge_cov < 0,
                       selected="conditional_gold_reserve", parent="unconditional_gold_reserve")
        elif kind == "duration_loss_defense":
            dd5 = drawdown(r, BOND5, 63)
            dd10 = drawdown(r, BOND10, 63)
            chosen = BOND5 if dd10 < dd5 else BOND10
            weights, parent = {chosen: 1.0}, {BOND5: 0.5, BOND10: 0.5}
            row.update(bond5_drawdown63=dd5, bond10_drawdown63=dd10,
                       selected=chosen, parent="static_duration_ladder")
        elif kind == "producer_pair_reversion":
            steel20 = compound(r, STEEL, 20)
            coal20 = compound(r, COAL, 20)
            laggard = STEEL if steel20 <= coal20 else COAL
            leader = COAL if laggard == STEEL else STEEL
            weights, parent = {laggard: 1.0}, {leader: 1.0}
            row.update(steel_return20=steel20, coal_return20=coal20,
                       selected=laggard, parent=leader)
        elif kind == "style_volatility_regime":
            vol_growth = float(r[GROWTH].tail(20).std(ddof=1))
            vol_div = float(r[DIV].tail(20).std(ddof=1))
            chosen = GROWTH if vol_growth <= vol_div else DIV
            weights, parent = {chosen: 1.0}, {GROWTH: 0.5, DIV: 0.5}
            row.update(growth_vol20=vol_growth, dividend_vol20=vol_div,
                       selected=chosen, parent="static_style_half")
        elif kind == "turnover_capitulation":
            a = amount.loc[:date, CN].tail(40)
            require(len(a) == 40 and np.isfinite(a.to_numpy()).all()
                    and (a.to_numpy() > 0).all(), "turnover panel incomplete")
            growth = float(a.tail(20).mean() / a.head(20).mean())
            market20 = compound(r, CN, 20)
            stressed = market20 < 0.0
            retain_equity = stressed and growth > 1.0
            chosen = CN if retain_equity or not stressed else DIV
            price_only = DIV if stressed else CN
            weights, parent = {chosen: 1.0}, {price_only: 1.0}
            row.update(market_return20=market20, turnover_growth20= growth,
                       stressed=stressed, selected=chosen, parent=price_only)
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
                                panel("observed_ref"), panel("turnover_amount_ref"), config["kind"])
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
