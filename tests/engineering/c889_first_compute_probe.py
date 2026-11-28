"""Bounded, serial C889 first-compute experiment on the original source freeze."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import ExitStack
import cProfile
import ctypes
from datetime import datetime, timezone
from functools import wraps
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import platform
import pstats
from statistics import median
import sys
from time import perf_counter, process_time
from unittest.mock import patch

THREAD_SETTINGS = {
    name: "1" for name in (
        "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
        "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS",
    )
}
os.environ.update(THREAD_SETTINGS)

import numpy as np
import pandas as pd
import pyarrow

from quant_research.adapters import placement
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import aer_deployed

NAS = Path(r"\\FNOS\backtesting_archive\quant_research")
CALLS = "52750f2205f1834bf974948a5f3c97b81cbf8913a8826ee9b9c11e95fd456f90"
CALENDAR = "1f8836ca7f1e9e1b1b46711c5ae0a4f9a346f98f3ffe78b68fb76fc63c83e165"
POLICY = aer_deployed.C889_POLICY_SHA
ORACLE = "869cc31e17986742099fbe8d1f6299aa28f6835376cfb3b57b832c5ffcdf66b1"
CASES = (
    "2020-01-02", "2020-01-15", "2020-01-16", "2020-11-13", "2020-11-16",
    "2024-04-09", "2024-04-10", "2024-04-11", "2024-04-12", "2024-04-15",
    "2026-08-20", "2026-09-23", "2026-09-24", "2026-09-28", "2026-09-29", "2026-09-30",
)
MACROS = {
    "fetch_shibor": "shibor", "fetch_lpr": "lpr",
    "fetch_hsgt": "hsgt", "fetch_yield_curve": "yields",
}
SIGNAL = aer_deployed.signal
C = SIGNAL.c
NO_INSTRUCTION = set(aer_deployed.C889_NO_INSTRUCTION)
NO_PREDICTIONS_ERROR = "adaptive ETF true top1 model produced no live predictions"


def verified_object(nas, digest):
    path = nas / "objects" / "sha256" / digest[:2] / digest[2:4] / digest
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise RuntimeError(f"Archived bytes changed for {path}")
    return path, raw


def file_ref(path):
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def load_frozen(nas):
    sessions_path, _ = verified_object(nas, CALENDAR)
    policy_path, _ = verified_object(nas, POLICY)
    aer_deployed._c889_policy({"path": str(policy_path), "sha256": POLICY}, "continuous", Path.cwd())
    sessions = aer_deployed._c889_sessions(
        {"path": str(sessions_path), "sha256": CALENDAR}, "2026-09-30", Path.cwd(),
    )
    if len(sessions) != 1636 or sessions[0] != "2020-01-02" or not set(CASES) <= set(sessions):
        raise RuntimeError("Official C889 scope changed")
    _, calls_raw = verified_object(nas, CALLS)
    calls = json.loads(calls_raw)
    tables = {}
    for call in calls:
        _, raw = verified_object(nas, call["sha256"])
        table = pd.read_parquet(BytesIO(raw), engine="pyarrow", use_threads=False)
        dates = pd.DatetimeIndex(table.trade_date)
        if (len(table) != call["rows"] or str(dates.min()) != call["first"] or
                str(dates.max()) != call["last"] or not dates.is_unique or dates.hasnans):
            raise RuntimeError(f"Source rows differ from manifest for {call['name']} {call['code']}")
        tables[call["name"], call["code"]] = table
    expected = {("fetch_daily", code) for code in SIGNAL.REQUIRED_CODES} | {
        (name, None) for name in MACROS
    }
    if len(calls) != 25 or set(tables) != expected:
        raise RuntimeError("C889 requires the original 25 distinct inputs")
    daily = {code: tables["fetch_daily", code] for code in SIGNAL.REQUIRED_CODES}
    macro = {name: tables[original, None] for original, name in MACROS.items()}
    _, oracle_raw = verified_object(nas, ORACLE)
    oracle = pd.read_parquet(BytesIO(oracle_raw), engine="pyarrow", use_threads=False)
    hashes = dict(zip(oracle.formation_date.dt.strftime("%Y-%m-%d"), oracle.original_decision_sha256))
    if sorted(hashes) != sessions:
        raise RuntimeError("Oracle receipt coverage changed")
    return sessions, daily, macro, hashes


def collect_decision(day, calculate, **kwargs):
    try:
        decision = calculate(day, **kwargs)
    except RuntimeError as error:
        if day not in NO_INSTRUCTION or str(error) != NO_PREDICTIONS_ERROR:
            raise
        return None
    if day in NO_INSTRUCTION:
        raise RuntimeError(f"{day} must retain {NO_PREDICTIONS_ERROR}")
    return decision


def use_one_performance_cpu():
    info = placement.apply()
    if info["status"] not in {"applied", "homogeneous"} or not info["eco_qos_disabled"]:
        raise RuntimeError(f"Performance placement failed: {info}")
    cpu = min(info["cpus"])
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    if not kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), 1 << cpu):
        raise OSError(ctypes.get_last_error(), "Could not pin the experiment to one logical CPU")
    return {**info, "selected_logical_cpu": cpu, "experiment_affinity_mask": hex(1 << cpu)}


def measure_profile(daily, macro, oracle):
    stages = defaultdict(lambda: {"seconds": 0.0, "calls": 0})
    now = perf_counter

    def timed(original, name):
        @wraps(original)
        def wrapper(*args, **kwargs):
            label = name
            if name == "guard":
                label += "_candidate" if kwargs.get("external_spec") is not None else "_reference"
            start = now()
            try:
                return original(*args, **kwargs)
            finally:
                stages[label]["seconds"] += now() - start
                stages[label]["calls"] += 1
        return wrapper

    def calculate():
        stream = SIGNAL._StreamCalculations()
        return {
            day: collect_decision(day, SIGNAL._compute_c889_base_decision, daily=daily,
                                  calculations=stream, **macro) for day in CASES
        }

    with ExitStack() as scope:
        for module, function, label in [
            (SIGNAL, "_prefix", "physical_prefix"),
            (C, "build_features", "index_features"),
            (SIGNAL, "_build_signal_targets", "macro_and_selector_targets"),
            (SIGNAL, "_synthetic", "synthetic_price_frame"),
            (SIGNAL, "_synthetic_opens", "synthetic_opens"),
            (C, "prepare_guard_timeline", "timeline"),
            (C, "simulate_guarded_budget", "guard"),
            (C, "build_trade_feature_frame", "trade_features"),
            (SIGNAL, "_predict", "annual_predictions"),
        ]:
            scope.enter_context(patch.object(module, function, timed(getattr(module, function), label)))
        start = now()
        decisions = calculate()
        stage_pass = now() - start
    verify_decisions(decisions, oracle)

    profile = cProfile.Profile()
    profile.runcall(calculate)
    stats = StringIO()
    pstats.Stats(profile, stream=stats).strip_dirs().sort_stats("cumulative").print_stats(50)
    pstats.Stats(profile, stream=stats).strip_dirs().sort_stats("time").print_stats(50)
    return {"wall_seconds": stage_pass, "stages": dict(stages), "cprofile": stats.getvalue()}


def verify_decisions(decisions, oracle):
    hashes = {}
    for day, decision in decisions.items():
        digest = canonical_hash(decision) if decision is not None else None
        expected = oracle[day]
        if digest != expected:
            raise RuntimeError(f"Original C889 full decision differs on {day}: {digest} vs {expected}")
        hashes[day] = digest
    return hashes


class PreparedSignals:
    """Reuse only causal raw-input features. The original kernel owns synthetic rows."""

    def __init__(self, daily, macro, through):
        prices, visible_macro = physical_inputs(daily, macro, through)
        self.build_index_features = C.build_features
        self.build_targets = SIGNAL._build_signal_targets
        self.synthetic_prices = SIGNAL._synthetic
        self.features = self.build_index_features(prices[C.SIGNAL_INDEX])
        self.targets = self.build_targets(
            prices, *(visible_macro[key] for key in ("shibor", "hsgt", "yields", "lpr")),
            self.features,
        )
        self.feature_dates = pd.DatetimeIndex(self.features.trade_date)
        self.external_dates = pd.DatetimeIndex(self.targets.external.trade_date)
        self.synthetic_touches_targets = False
        self.reused_targets = 0
        self.fallback_targets = 0

    def index_prefix(self, index_daily):
        through = index_daily.trade_date.max()
        return self.features.iloc[:self.feature_dates.searchsorted(through, side="right")]

    def mark_synthetic(self, *args, **kwargs):
        self.synthetic_touches_targets = True
        return self.synthetic_prices(*args, **kwargs)

    def target_prefix(self, prices, shibor, hsgt, yields, lpr, signal_features):
        if self.synthetic_touches_targets:
            self.fallback_targets += 1
            return self.build_targets(prices, shibor, hsgt, yields, lpr, signal_features)
        self.reused_targets += 1
        if signal_features.empty:
            return SIGNAL._SignalTargets(
                self.targets.external.iloc[:0], self.targets.reference.iloc[:0], self.targets.broad.iloc[:0],
            )
        through = signal_features.trade_date.iloc[-1]
        return SIGNAL._SignalTargets(
            self.targets.external.iloc[:self.external_dates.searchsorted(through, side="right")],
            self.targets.reference.loc[:through],
            self.targets.broad.loc[:through],
        )

    def activate(self, stack):
        stack.enter_context(patch.object(C, "build_features", self.index_prefix))
        stack.enter_context(patch.object(SIGNAL, "_synthetic", self.mark_synthetic))
        stack.enter_context(patch.object(SIGNAL, "_build_signal_targets", self.target_prefix))


def physical_inputs(daily, macro, through):
    cutoff = pd.Timestamp(through)
    names = {
        "shibor": "market_shibor", "hsgt": "market_moneyflow_hsgt",
        "yields": "market_yield_curve_cb", "lpr": "market_lpr",
    }
    return (
        {code: SIGNAL._prefix(frame, cutoff, code, c889_prelisting=True) for code, frame in daily.items()},
        {key: SIGNAL._prefix(frame, cutoff, names[key]) for key, frame in macro.items()},
    )


def measure_pass(arm, days, daily, macro, *, prepare_through=None):
    start, cpu_start = perf_counter(), process_time()
    stream = SIGNAL._StreamCalculations()
    prepared = PreparedSignals(daily, macro, prepare_through or days[-1]) if arm == "B" else None
    prep_wall, prep_cpu = perf_counter() - start, process_time() - cpu_start
    decisions = {}
    with ExitStack() as stack:
        if prepared is not None:
            prepared.activate(stack)
        for day in days:
            if prepared is not None:
                prepared.synthetic_touches_targets = False
            decisions[day] = collect_decision(day, SIGNAL._compute_c889_base_decision, daily=daily,
                                              calculations=stream, **macro)
    wall, cpu = perf_counter() - start, process_time() - cpu_start
    metrics = {
        "arm": arm, "wall_seconds": wall, "cpu_seconds": cpu,
        "setup_wall_seconds": prep_wall, "setup_cpu_seconds": prep_cpu,
        "daily_decisions": len(decisions),
        "no_new_instruction": sum(decision is None for decision in decisions.values()),
        "new_raw_feature_and_target_builds": (
            1 + prepared.fallback_targets if prepared is not None else len(decisions)
        ),
        "reused_target_prefixes": prepared.reused_targets if prepared is not None else 0,
        "synthetic_signal_overlap_fallbacks": prepared.fallback_targets if prepared is not None else None,
        "volatility_cache": stream.volatility.cache_info()._asdict(),
    }
    return decisions, metrics


def measure_serial(days, daily, macro, oracle):
    passes = []
    for arm in "ABBA":
        decisions, metrics = measure_pass(arm, days, daily, macro)
        metrics["decision_sha256"] = verify_decisions(decisions, oracle)
        passes.append(metrics)
        print(f"{arm} {len(days)} decisions exact in {metrics['wall_seconds']:.3f}s wall", flush=True)
    medians = {
        arm: {
            clock: median(run[clock] for run in passes if run["arm"] == arm)
            for clock in ("wall_seconds", "cpu_seconds")
        }
        for arm in "AB"
    }
    return {
        "passes": passes, "median": medians,
        "relative_wall_reduction": 1 - medians["B"]["wall_seconds"] / medians["A"]["wall_seconds"],
        "relative_cpu_reduction": 1 - medians["B"]["cpu_seconds"] / medians["A"]["cpu_seconds"],
    }


def disturb_future(frames, cutoff, end):
    changed = {}
    count = 0
    for key, frame in frames.items():
        frame = frame.copy()
        future = (frame.trade_date > cutoff) & (frame.trade_date <= end)
        columns = frame.drop(columns="trade_date").select_dtypes(include="number").columns
        rows = int(future.sum())
        if rows:
            for number, column in enumerate(columns):
                baseline = frame.loc[future, column].fillna(0)
                disturbance = (np.arange(rows) % 17 + 1) * (10 + number)
                frame.loc[future, column] = baseline + disturbance
            count += rows * len(columns)
        changed[key] = frame
    return changed, count


def verify_causality(daily, macro, oracle):
    truncated = {}
    for day in CASES:
        prefix_daily, prefix_macro = physical_inputs(daily, macro, day)
        decisions, _ = measure_pass("B", (day,), prefix_daily, prefix_macro)
        truncated.update(verify_decisions(decisions, oracle))

    from_perturbed = {}
    through = pd.Timestamp(CASES[-1])
    for day in CASES[:-1]:
        changed_daily, daily_count = disturb_future(daily, pd.Timestamp(day), through)
        changed_macro, macro_count = disturb_future(macro, pd.Timestamp(day), through)
        if daily_count + macro_count == 0:
            continue
        decisions, _ = measure_pass("B", (day,), changed_daily, changed_macro,
                                    prepare_through=CASES[-1])
        from_perturbed[day] = {
            "changed_future_numeric_cells": daily_count + macro_count,
            "decision_sha256": verify_decisions(decisions, oracle)[day],
        }
    if len(from_perturbed) < 10:
        raise RuntimeError("Future disturbance did not touch enough representative prefixes")

    # Shorten one available ETF so an otherwise real index date becomes the
    # synthetic execution date. B must use the unchanged endpoint-aware path.
    day, code = "2024-04-12", "512690.SH"
    changed = dict(daily)
    changed[code] = daily[code].loc[daily[code].trade_date != pd.Timestamp(day)]
    native, _ = measure_pass("A", (day,), changed, macro)
    candidate, metrics = measure_pass("B", (day,), changed, macro, prepare_through=CASES[-1])
    if native != candidate or metrics["synthetic_signal_overlap_fallbacks"] != 1:
        raise RuntimeError("Synthetic overlap failed to preserve the original branch")
    return {
        "physically_truncated_exact": truncated,
        "future_disturbance_exact": from_perturbed,
        "synthetic_overlap_fixture": {
            "day": day, "expired_quote_code": code, "fallback_count": 1,
            "decision_sha256": canonical_hash(native[day]),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nas", type=Path, default=NAS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--mode", choices=("profile", "paired", "contiguous"), default="paired")
    args = parser.parse_args()
    source = (args.repo / "src").resolve()
    modules = (aer_deployed, SIGNAL, C)
    if any(not Path(module.__file__).resolve().is_relative_to(source) for module in modules):
        raise RuntimeError("AER imported outside the requested worktree")
    code = aer_deployed._native_code_hashes()
    start = perf_counter()
    sessions, daily, macro, oracle = load_frozen(args.nas)
    read_seconds = perf_counter() - start
    place = use_one_performance_cpu()
    if args.mode == "profile":
        body = measure_profile(daily, macro, oracle)
    elif args.mode == "paired":
        body = {"date_scope": list(CASES), **measure_serial(CASES, daily, macro, oracle)}
        start = perf_counter()
        body["causal_checks"] = verify_causality(daily, macro, oracle)
        body["causal_checks_wall_seconds"] = perf_counter() - start
    else:
        days = [day for day in sessions if "2026-08-18" <= day <= "2026-09-30"]
        body = {"date_scope": days, **measure_serial(days, daily, macro, oracle)}
    if aer_deployed._native_code_hashes() != code:
        raise RuntimeError("Native source changed during the experiment")
    output = {
        "schema": "c889_first_compute_probe_v1",
        "mode": args.mode,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "calls_sha256": CALLS, "oracle_sha256": ORACLE, "calendar_sha256": CALENDAR,
        "policy_sha256": POLICY, "source_reads_wall_seconds": read_seconds,
        "code_sha256": code, "runner_ref": file_ref(Path(__file__)),
        "module_paths": [str(Path(module.__file__).resolve()) for module in modules],
        "env": {"python": sys.executable, "python_version": sys.version,
                "pandas": pd.__version__, "numpy": np.__version__, "pyarrow": pyarrow.__version__,
                "platform": platform.platform(), "machine": platform.node(),
                "numeric_thread_limits": THREAD_SETTINGS, "placement": place},
        **body,
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(args.output, flush=True)


if __name__ == "__main__":
    main()
