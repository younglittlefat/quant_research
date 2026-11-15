"""Constituent earnings acceleration and the frozen positive-parent carrier.

The source clock, float32 intermediates, cross-sectional winsorisation and
strict historical percentile follow the retained I24-A03 definition. Callers
own source completeness and the availability of the original parent targets.
"""
import numpy as np
import pandas as pd

from quant_research_signals.model import require


INDEX_CODES = ("000300.SH", "000905.SH", "000852.SH", "399006.SZ")


def premium_absorption_parent(base, features, eligible):
    """The I09-A01 admission rule on its original comparable-score Base.

    Features include the original pre-start formation history. This function
    preserves its strictly previous 52-formation 75th percentile and 26-value
    minimum. Eligibility is explicit for the original future-probe audit.
    """
    require(base.index.equals(eligible.index) and base.columns.equals(eligible.columns),
            "parent eligibility grid differs")
    source = features.sort_values(["ts_code", "formation_date"]).copy()
    require(not source.duplicated(["formation_date", "ts_code"]).any(), "duplicate parent feature source")
    source["threshold"] = source.groupby("ts_code", sort=False).premium_absorption20.transform(
        lambda values: pd.to_numeric(values, errors="coerce").rolling(52, min_periods=26).quantile(.75).shift(1))
    source["positive"] = source.premium_absorption20.gt(source.threshold).fillna(False)
    positives = source.pivot(index="formation_date", columns="ts_code", values="positive")
    positives = positives.reindex_like(base).eq(True) & eligible
    result = base.copy().astype(float)
    for day in base.index:
        row = base.loc[day].clip(lower=0.).copy()
        admission = positives.loc[day] & row.le(1e-12)
        gross = float(row.sum())
        if admission.any():
            if gross <= 1e-12:
                row.loc[admission] = .25/int(admission.sum())
            else:
                row.loc[admission] = float(row.loc[row.gt(0.)].median())
                row = row/float(row.sum())*gross
        result.loc[day] = row.where(eligible.loc[day], 0.)
    return result


def premium_absorption_features(events, weights, stock_close, index_close, calendar, formations, index_by_etf):
    """Only the original parent's premium and completed-five-session breadth.

    Event dates use the original research calendar. A completed response can
    enter a formation only after its fifth observed session has closed.
    """
    calendar = pd.DatetimeIndex(calendar)
    source = events.copy()
    event_positions = calendar.searchsorted(pd.DatetimeIndex(source.trade_date), side="left")
    source["event_pos"] = event_positions
    source["response_pos"] = event_positions+5
    rows = []
    for symbol, index_code in index_by_etf.items():
        snapshots = weights.loc[weights.index_code.eq(index_code)].copy()
        snapshots = snapshots.loc[snapshots.weight.gt(0.)]
        sums = snapshots.groupby("trade_date").weight.sum()
        dates = pd.DatetimeIndex(sorted(sums.index[sums.between(95., 105.)]))
        benchmark = index_code if index_code in index_close.columns else symbol
        require(benchmark in index_close.columns, "parent benchmark source missing")
        benchmark_close = index_close[benchmark].reindex(calendar).ffill().to_numpy(dtype=float)
        prices = stock_close.reindex(calendar)
        event_price = prices.to_numpy(dtype=float)
        code_positions = prices.columns.get_indexer(source.ts_code)
        valid = (event_positions >= 0) & (event_positions+5 < len(calendar)) & (code_positions >= 0)
        excess = np.full(len(source), np.nan)
        columns = code_positions[valid]
        starts, ends = event_positions[valid], event_positions[valid]+5
        excess[valid] = (event_price[ends, columns]/event_price[starts, columns]-1.
                         -(benchmark_close[ends]/benchmark_close[starts]-1.))
        qualifying = source.discount.ge(.02).to_numpy() & (excess > 0.)
        for day in formations:
            prior = dates.searchsorted(day, side="left")-1
            if prior < 0:
                continue
            snapshot = snapshots.loc[snapshots.trade_date.eq(dates[prior])].set_index("con_code").weight
            snapshot = snapshot/snapshot.sum()
            position = int(calendar.searchsorted(day))
            recent = source.response_pos.between(position-19, position).to_numpy() & qualifying
            hits = source.loc[recent, "ts_code"].unique()
            rows.append({"formation_date": day, "ts_code": symbol,
                         "premium_absorption20": float(snapshot.loc[snapshot.index.isin(hits)].sum())})
    return pd.DataFrame(rows).sort_values(["ts_code", "formation_date"]).reset_index(drop=True)


def growth_signals(earnings, sales=None):
    """Observe yesterday's positive denominator, then take log differences."""
    shifted = earnings.shift(1).where(earnings.shift(1).gt(0.))
    signals = {"ge63": np.log(shifted).diff(63).astype(np.float32),
               "ge126": np.log(shifted).diff(126).astype(np.float32)}
    if sales is not None:
        shifted_sales = sales.shift(1).where(sales.shift(1).gt(0.))
        signals.update(gs63=np.log(shifted_sales).diff(63).astype(np.float32),
                       gs126=np.log(shifted_sales).diff(126).astype(np.float32))
    return signals


def acceleration_panel(signals, index_weights, *, mutation="original", winsor_eligibility=None):
    """Four index-weighted accelerations, including the two causal controls."""
    require(mutation in ("original", "identity", "type"), "unknown acceleration mutation")
    fields = {key: frame.copy() for key, frame in signals.items()}
    if mutation == "identity":
        fields = {key: pd.DataFrame(np.roll(frame.to_numpy(), 137, axis=1),
                                   index=frame.index, columns=frame.columns)
                  for key, frame in fields.items()}
    if mutation == "type":
        require({"gs63", "gs126"} <= set(fields), "type control needs sales denominators")
        for horizon in (63, 126):
            source = fields[f"gs{horizon}"]
            magnitude = source.abs().where(source.ne(0.)).median(axis=1)
            fields[f"ge{horizon}"] = np.sign(source).mul(magnitude, axis=0).where(source.notna())
    winsor = {}
    for key in ("ge63", "ge126"):
        frame = fields[key]
        cross_section = frame
        if winsor_eligibility is not None:
            require(frame.index.equals(winsor_eligibility.index) and frame.columns.equals(winsor_eligibility.columns),
                    "winsor eligibility grid differs")
            cross_section = frame.where(winsor_eligibility)
        winsor[key] = frame.clip(lower=cross_section.quantile(.01, axis=1),
                                 upper=cross_section.quantile(.99, axis=1), axis=0)
    values = np.maximum(2.*winsor["ge63"].to_numpy(dtype=float)
                        - winsor["ge126"].to_numpy(dtype=float), 0.)
    rows = []
    for code in INDEX_CODES:
        weights = index_weights[code].reindex_like(fields["ge63"]).to_numpy(dtype=float)
        valid = np.isfinite(values) & np.isfinite(weights)
        numerator = np.where(valid, values*weights, 0.).sum(axis=1)
        denominator = np.where(valid, weights, 0.).sum(axis=1)
        result = np.divide(numerator, denominator, out=np.full(len(values), np.nan),
                           where=denominator > 1e-12)
        rows.append(pd.DataFrame({"trade_date": fields["ge63"].index,
                                  "index_code": code, "acceleration": result}))
    return pd.concat(rows, ignore_index=True).sort_values(["trade_date", "index_code"])


def acceleration_state(panel):
    """Median across indices, ranked against strictly earlier 756 sessions."""
    require(not panel.duplicated(["trade_date", "index_code"]).any(), "duplicate acceleration index/date")
    wide = panel.pivot(index="trade_date", columns="index_code", values="acceleration")
    wide = wide.reindex(index=sorted(wide.index), columns=INDEX_CODES)
    values = wide.median(axis=1, skipna=True).to_numpy(dtype=float)
    output = np.full(len(values), np.nan)
    for position, value in enumerate(values):
        history = values[max(0, position-756):position]
        history = history[np.isfinite(history)]
        if np.isfinite(value) and len(history) >= 252:
            output[position] = (np.count_nonzero(history <= value)+.5)/(len(history)+1.)
    return pd.Series(output, index=wide.index, name="state")


def carrier_targets(parent, states, eligible):
    """Select at most five positive parent targets and assign 20% times state.

    The caller supplies eligibility explicitly. The historical next-open probe
    can therefore be audited without silently changing the information clock.
    """
    require(parent.index.is_unique and parent.columns.is_unique, "duplicate parent target grid")
    require(parent.index.equals(eligible.index) and parent.columns.equals(eligible.columns),
            "carrier eligibility grid differs")
    require(np.isfinite(parent.to_numpy(dtype=float)).all() and parent.ge(0.).all().all(),
            "invalid parent targets")
    require(parent.index.isin(states.index).all(), "acceleration state source dates missing")
    targets = pd.DataFrame(0., index=parent.index, columns=parent.columns)
    audit = []
    for day in parent.index:
        row = parent.loc[day].astype(float)
        selected = row.loc[eligible.loc[day].fillna(False) & row.gt(1e-12)]
        selected = selected.sort_values(ascending=False).head(5).index
        state = float(states.loc[day])
        fallback = not np.isfinite(state)
        state = .5 if fallback else float(np.clip(state, 0., 1.))
        targets.loc[day, selected] = .2*state
        audit.append({"formation_date": day, "source_state": state,
                      "missing_state_fallback": fallback, "carrier_count": len(selected),
                      "gross_target": .2*state*len(selected), "selected": "|".join(selected)})
    return targets, pd.DataFrame(audit)


def inputs(values, *, symbols, assets, window, initial_cash):
    """Prepare a source-complete reconstruction on one account's empty window."""
    from quant_research_signals.trend_comparable import component_scores, comparable_targets
    source = values["reconstruction"]
    gate, runtime = values["admission"], values["runtime"]
    relevant_gaps = [gap for gap in source["source_gaps"]
                     if any(window["start"] <= date <= window["end"] for date in gap["dates"])]
    require(source["schema"] == "trend_earnings_acceleration_reconstruction_v1"
            and not relevant_gaps and source["lookbacks_checked"]
            and source.get("winsor_policy", {}).get("rule") == "lagged_pit_index_member_union",
            "fundamental reconstruction sources/lookbacks incomplete")
    require(gate["status"] == "passed" and gate["source_gate_before_candidate_design"]
            and gate["initial_cash"] == initial_cash and set(assets) <= set(gate["ready_symbols"]),
            "fundamental execution sources/capital were not admitted")
    require(symbols == source["symbols"] and set(symbols) == set(assets), "fundamental carrier universe differs")
    sessions = pd.DatetimeIndex(pd.to_datetime(runtime["dates"]))
    require(window == {"start": str(sessions[0].date()), "end": str(sessions[-1].date())},
            "fundamental account window differs")
    quotes = values["component_quotes"].copy()
    quotes["trade_date"] = pd.to_datetime(quotes.trade_date)
    require(not quotes.duplicated(["trade_date", "ts_code"]).any(), "duplicate comparable source quote")
    calendar = pd.DatetimeIndex(sorted(quotes.trade_date.unique()))
    require(sessions.isin(calendar).all(), "comparable source account sessions missing")
    frames = {symbol: quotes.loc[quotes.ts_code.eq(symbol)].set_index("trade_date").sort_index()
              for symbol in symbols}
    scores, _ = component_scores(frames, values["comparable_config"]["components"], calendar, symbols)
    formations = pd.DatetimeIndex(pd.to_datetime(source["formations"]))
    closes = quotes.pivot(index="trade_date", columns="ts_code", values="raw_close")
    eligible = closes.notna().reindex(index=formations, columns=symbols).fillna(False)
    base = comparable_targets(scores, formations, eligible)
    parent_features = values["parent_features"].copy()
    parent_features["formation_date"] = pd.to_datetime(parent_features.formation_date)
    parent = premium_absorption_parent(base, parent_features, eligible)
    states = values["acceleration_states"].copy()
    states["trade_date"] = pd.to_datetime(states.trade_date)
    require(not states.trade_date.duplicated().any(), "duplicate acceleration state date")
    states = states.set_index("trade_date")
    require(formations.isin(states.index).all(), "whole acceleration formation sources missing")
    targets, traces = {}, {}
    for arm in ("original", "sign", "identity", "type", "lag20"):
        targets[arm], traces[arm] = carrier_targets(parent, states[arm], eligible)
    targets["direct_parent"] = parent
    selected = formations[formations.isin(sessions)]
    require(len(selected) > 0, "cohort has no original-phase formations")
    return {"sessions": sessions, "formations": selected, "targets": targets,
            "traces": traces, "source_identity": source["identity"],
            "original_domain_extension": source["original_domain_extension"]}


def allocation(values, *, arm):
    """One causal reconstruction/control role through the shared weight provider."""
    from quant_research_signals.model import Calculation
    require(arm in ("original", "sign", "identity", "type", "lag20", "direct_parent"),
            "unknown fundamental reconstruction role")
    sessions, formations = values["sessions"], values["formations"]
    target = values["targets"][arm].reindex(formations).reindex(sessions).ffill().fillna(0.)
    receipt = pd.DataFrame({"formation_date": formations, "decision_mode": "declared_target_policy",
                            "source_identity": values["source_identity"], "arm": arm,
                            "clock": "formation close, previous-session denominators, causal parent, next raw-open execution"})
    implementation = {"version": 2, "signal_start": str(formations[0].date()),
                      "required_instruments": [], "participation": {}}
    return Calculation({arm: target}, formations, {arm: receipt}, implementation,
                       {"identity": values["source_identity"],
                        "original_domain_extension": values["original_domain_extension"]},
                       {arm: {"decision_mode": "declared_target_policy"}})


def cash_reference(values):
    """Uninvested capital on the same observed sessions and formation clock."""
    from quant_research_signals.model import Calculation
    sessions, formations = values["sessions"], values["formations"]
    target = pd.DataFrame(0., index=sessions, columns=values["targets"]["direct_parent"].columns)
    receipt = pd.DataFrame({"formation_date": formations, "decision_mode": "declared_target_policy",
                            "source_identity": values["source_identity"], "arm": "cash"})
    return Calculation({"cash": target}, formations, {"cash": receipt},
                       {"version": 2, "signal_start": str(formations[0].date()),
                        "required_instruments": [], "participation": {}},
                       {"identity": values["source_identity"], "cash_interest": 0.},
                       {"cash": {"decision_mode": "declared_target_policy"}})
