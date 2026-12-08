"""Post-selection diagnostics on same-window, unrounded account evidence."""
from collections.abc import Mapping
from itertools import combinations
from math import e, sqrt

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, rankdata, skew

from .evaluation import metrics
from .experiment import EvidenceError
from .live_selection import nomination_decision_v2, nomination_stresses
from .wealth import decompose_wealth_identity, verify_fire_withdrawal_schedule


def _series(values):
    series = pd.Series(values, dtype=float)
    if (len(series) < 2 or not series.index.is_unique or not series.index.is_monotonic_increasing
            or not np.isfinite(series).all() or series.min() <= -1):
        raise ValueError("Expected finite daily net returns on an ordered, unique calendar")
    return series


def _paired(left, right):
    left, right = _series(left), _series(right)
    if not left.index.equals(right.index):
        raise ValueError("Return calendars differ")
    return left, right


def _weights(frame):
    frame = pd.DataFrame(frame, dtype=float)
    if (frame.empty or not frame.columns.is_unique or not frame.index.is_unique
            or not np.isfinite(frame.to_numpy()).all()):
        raise ValueError("Invalid target weight frame")
    return frame.sort_index()


def c1_trigger_census(candidate_returns, baseline_returns, *, triggers=None, candidate_weights=None,
                      baseline_weights=None, parameter_jitter=None):
    """Formation labels are first effective return dates. A changed active state starts a new event.

    Attribute terminal excess using candidate wealth before each session and baseline growth
    after it. LOEO replaces the event's daily returns with the baseline account's returns.
    """
    cand, base = _paired(candidate_returns, baseline_returns)
    if triggers is None:
        a, b = _weights(candidate_weights), _weights(baseline_weights)
        if not a.index.equals(b.index):
            raise ValueError("Formation calendars differ")
        a, b = a.align(b, join="outer", axis=1, fill_value=0)
        delta = a - b
        active = delta.ne(0).any(axis=1)
        changed = delta.ne(delta.shift()).any(axis=1)
    else:
        active = pd.Series(triggers)
        if not active.isin([0, 1]).all():
            raise ValueError("Triggers must be zero or one")
        active = active.astype(bool)
        changed = active.ne(active.shift())
    if (active.empty or not active.index.is_monotonic_increasing or not active.index.is_unique
            or not active.index.isin(cand.index).all()):
        raise ValueError("Expected effective formation dates on the return calendar")
    starts = active & changed
    event = starts.cumsum().where(active, 0).reindex(cand.index, method="ffill").fillna(0)
    x, y = cand.to_numpy(), base.to_numpy()
    contribution = (np.r_[1., np.cumprod(1+x[:-1])] * (x-y)
                    * np.r_[np.cumprod((1+y[1:])[::-1])[::-1], 1.])
    base_nav, cand_nav = np.prod(1+y), np.prod(1+x)
    margin = float(cand_nav - base_nav)
    events = []
    for i, start in enumerate(active.index[starts], 1):
        mask = event.to_numpy() == i
        growth = np.where(mask, 1+y, 1+x)
        without = float(np.prod(growth) - base_nav)
        nav = np.cumprod(growth)
        peaks = np.maximum.accumulate(np.r_[1., nav])[1:]
        drawdown = float(np.min(nav/peaks-1))
        events.append(dict(start=str(start), excess_contribution=float(contribution[mask].sum()),
                           leave_one_out_excess=without, drop=margin-without, leave_one_out_max_drawdown=drawdown))
    drop = max((v["drop"] for v in events), default=0.)
    collapse = margin > 0 and drop > margin / 2
    profits = [max(0., v["excess_contribution"]) for v in events]
    concentrated = bool(sum(profits) and max(profits) >= .5 * sum(profits))
    sparse = concentrated and (len(events) <= 10 or len(events) <= .1 * len(active))
    jitter = {}
    for name, run in (parameter_jitter or {}).items():
        if np.isscalar(run):
            excess = float(run)
        else:
            perturbed, _ = _paired(run, base)
            excess = float(np.prod(1+perturbed)-base_nav)
        if not np.isfinite(excess):
            raise ValueError("Nonfinite parameter-jitter result")
        jitter[name] = excess
    return dict(status="flagged" if sparse or collapse else "observed", trigger_count=len(events),
                active_fraction=float(active.mean()), events=events, cumulative_excess=margin,
                worst_drop=drop, leave_one_event_out_collapse=collapse, sparse_trigger=sparse,
                parameter_jitter=jitter, jitter_min_excess=min(jitter.values(), default=None),
                jitter_nonpositive_count=sum(v <= 0 for v in jitter.values()))


def select_critical_loeo_events(c1_result, *, top_k=3):
    """Shortlist full-book checks by worst LOEO excess, worst drawdown, then return drop.

    Ties favor the larger drop, then census order. Historical return-only censuses
    rank by excess/drop alone. With one slot the worst return has priority.
    """
    if type(top_k) is not int or top_k < 0:
        raise ValueError("top_k must be a nonnegative integer")
    events = c1_result["events"]
    if not events or not top_k:
        return []
    ranked = sorted(range(len(events)), key=lambda i: -events[i]["drop"])
    worst_return = min(ranked, key=lambda i: events[i]["leave_one_out_excess"])
    drawdowns = [i for i in ranked if "leave_one_out_max_drawdown" in events[i]]
    priority = [worst_return]
    if drawdowns:
        priority.append(min(drawdowns, key=lambda i: events[i]["leave_one_out_max_drawdown"]))
    return [events[i] for i in list(dict.fromkeys(priority + ranked))[:top_k]]


def _shares(pnl):
    amounts = np.asarray(list(pnl.values()), dtype=float)
    if not np.isfinite(amounts).all():
        raise ValueError("Invalid PnL amount")
    positive = amounts[amounts > 0]
    if not positive.size:
        return None, None
    shares = positive / positive.sum()
    return float(shares.max()), float(shares @ shares)


def c2_concentration(instrument_pnl=None, year_pnl=None, *, sector_pnl=None, pnl_table=None):
    """Aggregate net account-currency PnL per group before taking positive shares."""
    if pnl_table is not None:
        table = pd.DataFrame(pnl_table)
        if table[["trade_date", "ts_code", "pnl_contribution_cny"]].isna().any().any():
            raise ValueError("Incomplete PnL attribution")
        amounts = pd.to_numeric(table.pnl_contribution_cny)
        instrument_pnl = amounts.groupby(table.ts_code).sum().to_dict()
        year_pnl = amounts.groupby(pd.to_datetime(table.trade_date).dt.year).sum().to_dict()
        if "sector" in table:
            sector_pnl = amounts.groupby(table.sector, dropna=False).sum().to_dict()
    asset, hhi = _shares(instrument_pnl)
    year, year_hhi = _shares(year_pnl)
    sector, sector_hhi = _shares(sector_pnl or {})
    high = (asset or 0) >= .35 or (year or 0) >= .50
    return dict(status="flagged" if high else "observed", top_asset_share=asset, hhi=hhi,
                top_year_share=year, year_hhi=year_hhi, top_sector_share=sector,
                sector_hhi=sector_hhi, high_concentration=high)


def _bootstrap_indices(n, block, draws, seed):
    if block < 1 or draws < 2:
        raise ValueError("Expected a positive block length and at least two resamples")
    block = min(block, max(1, n//2))
    rng = np.random.default_rng(seed)
    for first in range(0, draws, 32):
        size = min(32, draws-first)
        starts = rng.integers(n, size=(size, (n+block-1)//block))
        yield ((starts[..., None] + np.arange(block)) % n).reshape(size, -1)[:, :n]


def c3_margin_and_stress(candidate_returns, incumbent_returns, *, cost_2x=None, delay_1d=None,
                         block_length=20, resamples=1000, seed=1964053):
    a, b = _paired(candidate_returns, incumbent_returns)
    ca, cb = metrics(a), metrics(b)
    x, y = a.to_numpy(), b.to_numpy()
    draws = [np.prod(1+x[ix], axis=1) - np.prod(1+y[ix], axis=1)
             for ix in _bootstrap_indices(len(x), block_length, resamples, seed)]
    se = float(np.std(np.concatenate(draws), ddof=1))
    return _c3_result(ca, cb, se, dict(cost_2x=cost_2x, delay_1d=delay_1d), block_length, resamples, seed)


def _c3_result(ca, cb, se, scenarios, block_length, resamples, seed):
    sessions = ca["sessions"]
    margin = ca["total_return"] - cb["total_return"]
    checks = {}
    for scenario in ("cost_2x", "delay_1d"):
        pair = scenarios.get(scenario)
        checks[scenario] = {}
        for role in ("candidate", "control"):
            account = (pair or {}).get(role) or {}
            checks[scenario][role] = {key: account[key] for key in ("total_return", "max_drawdown", "sessions")
                                      if key in account}
    stress = nomination_stresses(checks, sessions)
    return dict(status="flagged" if margin <= se or "inverted" in stress.values() else "observed",
                unrounded_return_margin=margin, unrounded_drawdown_margin=ca["max_drawdown"]-cb["max_drawdown"],
                bootstrap_se=se, margin_to_se_ratio=margin/se if se else None, within_noise_margin=margin <= se,
                stress_status=stress, stress_checks=checks, block_length=min(block_length, max(1, sessions//2)),
                resamples=resamples, seed=seed)


def c3_margin_and_stress_batch(candidate_returns_map, incumbent_returns, *, stress_checks_map=None,
                               block_length=20, resamples=1000, seed=1964053):
    """Pair each candidate with one incumbent. Multiply in draw order for scalar parity."""
    base = _series(incumbent_returns)
    names = list(candidate_returns_map)
    if not names:
        return {}
    columns = []
    for name in names:
        candidate = pd.Series(candidate_returns_map[name], dtype=float)
        if not candidate.index.equals(base.index):
            raise ValueError("Return calendars differ")
        columns.append(candidate.to_numpy())
    factors = np.column_stack([*columns, base.to_numpy()])
    if not np.isfinite(factors).all() or np.min(factors) <= -1:
        raise ValueError("Invalid daily net returns")
    factors += 1
    draws = []
    for ix in _bootstrap_indices(len(base), block_length, resamples, seed):
        # Keep small draw groups in cache, vectorizing across draws and accounts.
        growth = np.ones((len(ix), len(names)+1))
        for days in ix.T:
            growth *= factors[days]
        draws.append(growth[:, :-1] - growth[:, -1:])
    spreads = np.ascontiguousarray(np.concatenate(draws).T).std(axis=1, ddof=1)
    control = metrics(base)
    scenarios = stress_checks_map or {}
    return {name: _c3_result(metrics(values), control, float(se), scenarios.get(name) or {},
                             block_length, resamples, seed)
            for name, values, se in zip(names, columns, spreads)}


def c4_placebo_comparison(candidate, controls):
    matched = [name for name, control in controls.items()
               if control.get("passed_target_gate") is True or (
                   control["total_return"] >= candidate["total_return"]
                   and control["max_drawdown"] >= candidate["max_drawdown"])]
    return dict(status=("flagged" if matched else "observed") if controls else "unverified",
                placebo_beat_or_matched=bool(matched), matched_controls=sorted(matched))


def deduplicate_behaviors(weight_frames, *, corr_threshold=.98, promoted_controls=()):
    """Complete-link clusters on a common calendar. Missing instrument columns denote zero weight."""
    frames = {name: _weights(frame) for name, frame in weight_frames.items()}
    promoted = set(promoted_controls)
    if not frames or promoted.difference(frames):
        raise ValueError("Missing behavior frames")
    first = next(iter(frames.values()))
    assets = first.columns
    for frame in frames.values():
        if not frame.index.equals(first.index):
            raise ValueError("Behavior calendars differ")
        assets = assets.union(frame.columns)
    values = {k: f.reindex(columns=assets, fill_value=0).to_numpy().ravel() for k, f in frames.items()}
    def close(left, right):
        a, b = values[left], values[right]
        if np.array_equal(a, b):
            return True
        return a.std() > 0 and b.std() > 0 and np.corrcoef(a, b)[0, 1] > corr_threshold

    clusters = {}
    for name in sorted(frames, key=lambda k: (k in promoted, k)):
        # Promoted controls always retain their own trial identity.
        match = None if name in promoted else next(
            (key for key, group in clusters.items() if all(close(name, other) for other in group)), None)
        clusters.setdefault(name if match is None else match, []).append(name)
    return dict(clusters=clusters, effective_n=len(clusters), n_is_lower_bound=True)


def _pbo(values, blocks):
    """CSCV probability that an IS winner ranks at/below the complementary OOS median."""
    if blocks % 2 or blocks < 2 or len(values) < 2*blocks or values.shape[1] < 2:
        return None, 0, 0
    length = len(values)//blocks
    # Equal-sized contiguous blocks; disclose the trailing remainder.
    sample = values[:length*blocks].reshape(blocks, length, -1)
    outcomes = []
    for selected in combinations(range(blocks), blocks//2):
        train = np.zeros(blocks, dtype=bool)
        train[list(selected)] = True
        scores = []
        for split in (sample[train], sample[~train]):
            pooled = split.reshape(-1, values.shape[1])
            std = pooled.std(axis=0, ddof=1)
            if np.any(std == 0):
                return None, 0, len(values)%blocks
            scores.append(pooled.mean(axis=0)/std)
        inside, outside = scores
        ranks = rankdata(outside) / (values.shape[1]+1)
        outcomes.append(np.mean(ranks[inside == inside.max()] <= .5))
    return float(np.mean(outcomes)), len(outcomes), len(values)%blocks


def c5_multiple_testing(daily_returns_matrix, target_key, *, effective_n=None, benchmark_returns=None,
                        weight_frames=None, promoted_controls=(), blocks=8, block_length=20, resamples=1000,
                        seed=1964053):
    """Daily (nonannualized) DSR, CSCV PBO and a joint centered, studentized max-mean bootstrap.

    Supply one column per retained behavior including promoted controls. effective_n may also
    count observed search identities without available returns. CSCV and SPA use observed columns.
    """
    frame = pd.DataFrame(daily_returns_matrix)
    if not frame.columns.is_unique:
        raise ValueError("Duplicate trial columns")
    if target_key not in frame:
        raise KeyError(target_key)
    clusters = None
    if weight_frames is not None:
        if set(frame) != set(weight_frames):
            raise ValueError("Weight and return trial identities differ")
        clusters = deduplicate_behaviors(weight_frames, promoted_controls=promoted_controls)["clusters"]
        frame = frame[[target_key if target_key in group else name for name, group in clusters.items()]]
        if effective_n is not None and effective_n < len(clusters):
            raise ValueError("Effective N omits retained trial identities")
    return _c5_family(frame, [target_key], effective_n, benchmark_returns, clusters,
                      blocks, block_length, resamples, seed)[target_key]


def _c5_family(frame, targets, effective_n, benchmark_returns, clusters, blocks, block_length, resamples, seed):
    """CSCV folds and joint bootstrap are common to all targets in this retained family."""
    for name in frame:
        _series(frame[name])
    values = frame.to_numpy(dtype=float)
    if benchmark_returns is not None:
        _, benchmark = _paired(frame.iloc[:, 0], benchmark_returns)
        values = values - benchmark.to_numpy()[:, None]
    n = len(frame.columns) if effective_n is None else effective_n
    if int(n) != n or n < 1:
        raise ValueError("Invalid effective trial count")
    length = len(values)
    scales = values.std(axis=0, ddof=1)
    if length < 4 or np.any(scales <= 1e-15):
        return {name: dict(status="unverified", reason="insufficient observations or undefined trial Sharpe",
                    dsr=None, pbo=None, spa_pvalue=None, effective_n=int(n), n_is_lower_bound=True,
                    behavior_clusters=clusters) for name in targets}
    sample_means = values.mean(axis=0)
    ratios = sample_means/scales
    cutoff = 0.
    if n > 1:
        cutoff = (float(ratios.std(ddof=1)) * ((1-np.euler_gamma)*norm.isf(1/n)
                  + np.euler_gamma*norm.isf(1/(n*e)))) if len(ratios) > 1 else None
    pbo, folds, dropped = _pbo(values, blocks)
    # Bootstrap vector means with shared circular blocks, preserving cross-strategy dependence.
    # Aggregate block sums first to avoid materializing (draws x sessions x strategies).
    block = min(block_length, max(1, length//2))
    prefix = np.vstack([np.zeros(values.shape[1]), np.cumsum(np.vstack([values, values[:block]]), axis=0)])
    observed = max(0., float(ratios.max()))
    exceed = 0
    for ix in _bootstrap_indices(length, block, resamples, seed):
        starts = ix[:, ::block]
        lengths = np.minimum(block, length-np.arange(0, length, block))
        means = (prefix[starts+lengths]-prefix[starts]).sum(axis=1)/length
        null_max = np.maximum(0., ((means-sample_means)/scales).max(axis=1))
        exceed += int(np.count_nonzero(null_max >= observed))
    results = {}
    for name in targets:
        target = frame.columns.get_loc(name)
        x = values[:, target]
        sr = ratios[target]
        variance = 1 - skew(x)*sr + (kurtosis(x, fisher=False)-1)*sr**2/4
        dsr = float(norm.cdf((sr-cutoff)*sqrt((length-1)/variance))) if cutoff is not None and variance > 0 else None
        results[name] = dict(status="observed" if dsr is not None and pbo is not None else "unverified",
                    dsr=dsr, expected_max_sharpe=cutoff, pbo=pbo, cscv_folds=folds,
                    cscv_trailing_sessions=dropped, spa_pvalue=(1+exceed)/(1+resamples),
                    effective_n=int(n), observed_columns=len(ratios), n_is_lower_bound=True, behavior_clusters=clusters)
    return results


def c6_patch_depth(lineage):
    """Chronological child records, each with clauses or a single clause's affected scope."""
    depth = 0
    for child in lineage:
        if child.get("prospectively_verified") is True:
            depth = 0
            continue
        for clause in child.get("clauses", [child]):
            instruments = clause.get("affected_instruments")
            fraction = clause.get("formation_fraction")
            if fraction is None and "affected_dates" in clause:
                fraction = len(set(clause["affected_dates"]))/clause["formation_count"]
            if instruments is None and fraction is None:
                raise ValueError("Missing patch scope")
            depth += int((instruments is not None and len(set(instruments)) <= 2)
                         or (fraction is not None and fraction <= .1))
    return dict(status="flagged" if depth >= 2 else "observed", patch_depth=depth, high_patch_depth=depth >= 2)


def c7_prospective_shrinkage(records):
    """Median of paired excess-return ratios for one lane. Zero historical excess is undefined."""
    ratios = []
    lanes = set()
    for record in records:
        lanes.add(record.get("lane"))
        back, forward = record.get("backtest_excess_return"), record.get("prospective_excess_return")
        if forward is not None and back not in (None, 0):
            if not np.isfinite([forward, back]).all():
                raise ValueError("Nonfinite excess return")
            ratios.append(forward/back)
    if len(lanes) > 1:
        raise ValueError("Expected one prospective lane")
    return dict(status="observed" if ratios else "unobserved", paired_count=len(ratios),
                shrinkage_ratio=float(np.median(ratios)) if ratios else None)


def c8_equal_exposure_derisk(parent_returns, candidate_returns, avg_exp_cand, avg_exp_parent, cash_returns=0.):
    parent, candidate = _paired(parent_returns, candidate_returns)
    if not np.isfinite([avg_exp_parent, avg_exp_cand]).all() or avg_exp_parent <= 0 or avg_exp_cand < 0:
        raise ValueError("Invalid average gross exposure")
    cash = pd.Series(cash_returns, index=parent.index) if np.isscalar(cash_returns) else cash_returns
    _, cash = _paired(parent, cash)
    ratio = min(1., avg_exp_cand/avg_exp_parent)
    mix_daily = ratio*parent + (1-ratio)*cash
    mix = metrics(mix_daily)
    actual, original = metrics(candidate), metrics(parent)
    tol = 1e-12
    explained = (ratio < 1 and actual["max_drawdown"] > original["max_drawdown"]+tol
                 and actual["max_drawdown"] <= mix["max_drawdown"]+tol)
    sr, msr = actual["sharpe"], mix["sharpe"]
    equivalent = (explained or np.allclose(candidate, mix_daily, atol=tol, rtol=0)
                  or (actual["total_return"] <= mix["total_return"]+tol
                      and sr is not None and msr is not None and sr <= msr+tol))
    status = "flagged" if equivalent else "unverified" if sr is None or msr is None else "observed"
    return dict(status=status, ratio=ratio, mix_total_return=mix["total_return"], mix_sharpe=msr,
                mix_max_drawdown=mix["max_drawdown"], drawdown_explained=explained,
                derisk_equivalent=equivalent if status != "unverified" else None)


def c9_cashflow_conservation(rows, *, actual_withdrawals=None, contract_schedule=None, tol=1e-6):
    """Wealth identity and exact FIRE dates/amounts, including surplus and off-schedule payments."""
    if not isinstance(rows, pd.DataFrame):
        rows = list(rows)
    wealth = decompose_wealth_identity(rows, tol=tol)
    if contract_schedule is not None or actual_withdrawals is not None:
        def amounts(entries):
            if entries is None:
                raise ValueError("FIRE requires actual and contractual withdrawals")
            totals = {}
            for date, amount in entries.items() if isinstance(entries, Mapping) else entries:
                date = pd.Timestamp(date).date().isoformat()
                if not np.isfinite(amount) or amount < 0:
                    raise EvidenceError("accounting", "fire_withdrawal_violation", date=date)
                totals[date] = totals.get(date, 0.) + amount
            return totals
        actual, contract = amounts(actual_withdrawals), amounts(contract_schedule)
        verify_fire_withdrawal_schedule(actual, contract, tol=tol)
        entries = rows.to_dict("records") if isinstance(rows, pd.DataFrame) else rows
        booked = [(r.get("trade_date", r.get("date")), r["withdrawals"]) for r in entries if r.get("withdrawals")]
        if abs(sum(actual.values()) - wealth["withdrawals"]) > tol:
            raise EvidenceError("accounting", "fire_withdrawal_violation", detail="ledger total differs")
        sources = [actual]
        if all(date is not None for date, amount in booked):
            sources.append(amounts(booked))
        for source in sources:
            for date in source.keys() | contract.keys():
                if abs(source.get(date, 0.) - contract.get(date, 0.)) > tol:
                    raise EvidenceError("accounting", "fire_withdrawal_violation", date=date)
    return dict(status="observed", wealth=wealth, fire_schedule_checked=contract_schedule is not None)


def c10_data_adjudication_symmetry(adjudications, role_books, *, accounts=()):
    """Dated holdings map session -> instruments; undated holdings apply throughout the window.

    For multiple corrections use per-adjudication mappings of rerun/disclosure booleans.
    """
    books = list(role_books)
    checked = 0
    for record in adjudications:
        cohort = record.get("cohort")
        same_window = [b for b in books if cohort is None or b.get("cohort", cohort) == cohort]
        required = {a["role"] for a in accounts if cohort is None or a["cohort"] == cohort}
        missing = required.difference(b["role"] for b in same_window)
        if missing:
            raise EvidenceError("source", "asymmetric_data_adjudication", missing_roles=sorted(missing))
        if not same_window:
            raise EvidenceError("source", "asymmetric_data_adjudication", detail="missing role books")
        instruments = set(record["affected_instruments"])
        dates = {pd.Timestamp(d).date() for d in record["affected_dates"]}
        for book in same_window:
            held = book["held_instruments"]
            if isinstance(held, Mapping):
                affected = any(pd.Timestamp(day).date() in dates and instruments.intersection(names)
                               for day, names in held.items())
            else:
                affected = bool(instruments.intersection(held) and dates)
                if affected and "held_dates" in book:
                    affected = any(pd.Timestamp(day).date() in dates for day in book["held_dates"])
            if not affected:
                continue
            checked += 1
            def covered(field):
                value = book.get(field, False)
                if isinstance(value, Mapping):
                    value = value.get(record["adjudication_id"], False)
                return value is True
            if not (covered("rerun_after_adjudication") or covered("restricted_disclosure")):
                raise EvidenceError("source", "asymmetric_data_adjudication", role=book["role"],
                                    adjudication=record.get("adjudication_id"))
    return dict(status="observed", affected_role_checks=checked)


_CHECKS = (c1_trigger_census, c2_concentration, c3_margin_and_stress, c4_placebo_comparison,
           c5_multiple_testing, c6_patch_depth, c7_prospective_shrinkage, c8_equal_exposure_derisk,
           c9_cashflow_conservation, c10_data_adjudication_symmetry)


def evaluate_diagnostics_2020(inputs, *, start, end, sessions):
    """Run supplied C1..C10 keyword-argument bundles for the declared account window."""
    flags, calendar = {}, None
    for i, check in enumerate(_CHECKS, 1):
        name = f"C{i}"
        if name not in inputs:
            continue
        for field in ("candidate_returns", "daily_returns_matrix"):
            if field in inputs[name]:
                frame = pd.DataFrame(inputs[name][field]) if field == "daily_returns_matrix" else pd.Series(inputs[name][field])
                validate_window(frame, start, end, sessions)
                dates = pd.DatetimeIndex(frame.index)
                if calendar is not None and not dates.equals(calendar):
                    raise ValueError("Daily diagnostic calendars differ")
                calendar = dates
        flags[name] = check(**inputs[name])
    return summarize_c1_to_c10(flags, start=start, end=end, sessions=sessions)


def validate_window(frame, start, end, sessions):
    index = frame.index
    if (len(frame) != sessions or not len(frame) or pd.Timestamp(index[0]).date().isoformat() != start
            or pd.Timestamp(index[-1]).date().isoformat() != end):
        raise ValueError("Daily diagnostic evidence differs from the claimed window")


def summarize_c1_to_c10(flags, *, start, end, sessions):
    flags = {f"C{i}": flags.get(f"C{i}", {"status": "unverified"}) for i in range(1, 11)}
    statuses = [value.get("status", "observed") if isinstance(value, dict) else value for value in flags.values()]
    full = start == "2020-01-02" and all(s in ("observed", "flagged", "passed", "unobserved") for s in statuses)
    return dict(start=start, end=end, sessions=sessions, full_window=full, flags=flags)


def run_round_lookahead_diagnostics(candidate_returns_map, incumbent_returns, *, evidence_by_candidate,
                                    start, end, sessions, trial_returns=None, effective_n=None,
                                    block_length=20, resamples=1000, seed=1964053):
    """Evaluate same-calendar accounts. Evidence bundles use evaluate_diagnostics_2020 keyword fields.

    trial_returns optionally supplies one column per retained behavior (including controls) for shared C5.
    Each record carries inputs (C1..C10 argument bundles), stress_checks,
    formation_authenticated and hard_lookahead_contaminated. Missing checks stay unverified.
    """
    base = _series(incumbent_returns)
    span = dict(start=start, end=end, sessions=sessions)
    validate_window(base, **span)
    if set(evidence_by_candidate) != set(candidate_returns_map):
        raise ValueError("Round evidence differs from the candidate inventory")
    stresses = {name: record.get("stress_checks") for name, record in evidence_by_candidate.items()}
    batched = c3_margin_and_stress_batch(candidate_returns_map, base, stress_checks_map=stresses,
                                         block_length=block_length, resamples=resamples, seed=seed)
    family = {}
    if trial_returns is not None:
        frame = pd.DataFrame(trial_returns)
        if (not frame.columns.is_unique or not frame.index.equals(base.index)
                or any(name not in frame or not np.array_equal(frame[name], values)
                       for name, values in candidate_returns_map.items())):
            raise ValueError("C5 family differs from the round accounts")
        family = _c5_family(frame, candidate_returns_map, effective_n, base, None, 8,
                            block_length, resamples, seed)
    reports = {}
    incumbent = metrics(base)
    for name, returns in candidate_returns_map.items():
        record = evidence_by_candidate[name]
        inputs = {k: dict(v) for k, v in record.get("inputs", {}).items() if k != "C3"}
        if "C1" in inputs:
            inputs["C1"].update(candidate_returns=returns, baseline_returns=base)
        if "C4" in inputs:
            inputs["C4"]["candidate"] = metrics(returns)
        if "C8" in inputs:
            inputs["C8"]["candidate_returns"] = returns
        # A balanced one-day account cannot attest conservation across the entire round.
        accounting = inputs.pop("C9", None)
        adjudication = inputs.pop("C10", None)
        flags = evaluate_diagnostics_2020(inputs, **span)["flags"]
        if accounting is not None:
            rows = pd.DataFrame(accounting["rows"])
            dates = rows.get("trade_date", rows.get("date"))
            if dates is not None and pd.DatetimeIndex(dates).unique().equals(pd.DatetimeIndex(base.index)):
                try:
                    flags["C9"] = c9_cashflow_conservation(**{**accounting, "rows": rows})
                except EvidenceError as error:
                    flags["C9"] = dict(status="failed", reason=error.reason)
            else:
                flags["C9"] = dict(status="unverified", reason="wealth rows do not cover the return calendar")
        if adjudication is not None:
            try:
                flags["C10"] = c10_data_adjudication_symmetry(**adjudication)
            except EvidenceError as error:
                flags["C10"] = dict(status="failed", reason=error.reason)
        if name in family:
            if "C5" in inputs:
                raise ValueError("Specify one C5 family per candidate")
            flags["C5"] = family[name]
        flags["C3"] = batched[name]
        diagnostics = summarize_c1_to_c10(flags, **span)
        decision = nomination_decision_v2(metrics(returns), incumbent, diagnostics_2020=diagnostics,
                                         formation_authenticated=record.get("formation_authenticated"),
                                         stress_checks=stresses[name])
        contaminated = (record.get("hard_lookahead_contaminated") is True or record.get("hard_lookahead_status")
                        in ("hard_lookahead_contaminated", "contaminated_sw2021_taxonomy"))
        if contaminated or record.get("hard_lookahead_contaminated") is not False:
            decision["qualified"] = False
            decision["reasons"].append("hard_lookahead_contaminated" if contaminated
                                       else "hard_lookahead_unverified")
        reports[name] = dict(diagnostics_2020=diagnostics, decision=decision,
                             critical_loeo_events=select_critical_loeo_events(flags["C1"]) if "C1" in inputs else [])
    return reports
