"""Public prospective commitments. One JSON registry may contain several lanes."""
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from .evaluation import block_evidence, holm, paired_metrics
from .lookahead_diagnostics import c7_prospective_shrinkage


@contextmanager
def _registry_lock(path):
    # Lock a stable sibling inode while replacing the complete JSON atomically.
    with path.with_suffix(path.suffix + ".lock").open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield
        # Closing the handle releases the OS lock even on exception.


def _timestamp(value):
    stamp = pd.Timestamp(value)
    if pd.isna(stamp):
        raise ValueError("Missing commitment timestamp")
    return stamp.tz_localize("Asia/Shanghai") if stamp.tz is None else stamp


def record_precommitment(store_path, *, lane, candidate_id, definition_sha256, git_commit,
                         committed_at, first_prospective_session):
    """Deduplicate by frozen definition + revision. The public count is as of this registration."""
    first, committed = _timestamp(first_prospective_session), _timestamp(committed_at)
    if committed >= first:
        raise ValueError("Commitment must strictly precede first prospective session")
    path = Path(store_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _registry_lock(path):
        records = json.loads(path.read_bytes()) if path.exists() else []
        lane_records = [r for r in records if r["lane"] == lane]
        for record in lane_records:
            if (record["definition_sha256"], record["git_commit"]) == (definition_sha256, git_commit):
                return record
        record = dict(lane=lane, candidate_id=candidate_id, definition_sha256=definition_sha256,
                      git_commit=git_commit, committed_at=committed.isoformat(),
                      first_prospective_session=first.isoformat(),
                      total_prospective_commitments=len(lane_records)+1)
        with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as tmp:
            json.dump([*records, record], tmp, ensure_ascii=False, allow_nan=False)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return record


def evaluate_prospective_cohort(commitments, realized_returns, *, lane=None):
    """Evaluate one lane. Key outcomes by (definition_sha256, git_commit) or unique candidate_id.

    Pass the registry path to include the current public count, or all rows from a frozen
    snapshot. Supply historical excess and either dated candidate_returns/benchmark_returns
    or a realized prospective_excess_return and optional one-sided p_value. Unreported
    commitments enter Holm's family at p=1.
    """
    if isinstance(commitments, (Path, str)):
        path = Path(commitments)
        with _registry_lock(path):
            records = json.loads(path.read_bytes())
    else:
        records = list(commitments)
    if lane is not None:
        records = [r for r in records if r["lane"] == lane]
    identities = [(r["definition_sha256"], r["git_commit"]) for r in records]
    if len(set(identities)) != len(records) or len({r["lane"] for r in records}) > 1:
        raise ValueError("Expected distinct commitments from one lane")
    if records and max(r["total_prospective_commitments"] for r in records) != len(records):
        raise ValueError("Incomplete public commitment cohort")
    counts = Counter(r["candidate_id"] for r in records)
    paired, raw, reported = [], [], []
    for r, identity in zip(records, identities):
        outcome = realized_returns.get(identity)
        if outcome is None and counts[r["candidate_id"]] == 1:
            outcome = realized_returns.get(r["candidate_id"])
        outcome = dict(outcome or {})
        if "candidate_returns" in outcome or "benchmark_returns" in outcome:
            cand, base = (pd.Series(outcome[k], dtype=float) for k in ("candidate_returns", "benchmark_returns"))
            if (not cand.index.is_unique or not cand.index.is_monotonic_increasing
                    or not cand.index.equals(base.index) or len(cand) < 2):
                raise ValueError("Prospective return calendars differ or are unordered")
            pair = paired_metrics(cand, base)
            outcome["first_realized_session"] = cand.index[0]
            outcome["prospective_excess_return"] = pair["candidate"]["total_return"]-pair["control"]["total_return"]
            if len(cand) >= 3:
                test = block_evidence((cand-base).to_numpy(), block=min(20, len(cand)//3))
                outcome["p_value"] = test["one_sided_p"]
        if "first_realized_session" in outcome and (
                _timestamp(outcome["first_realized_session"]) < _timestamp(r["first_prospective_session"])):
            raise ValueError("Realized track starts before the prospective window")
        paired.append({**r, **outcome})
        realized = outcome.get("prospective_excess_return") is not None
        reported.append(realized and outcome.get("p_value") is not None)
        raw.append(outcome["p_value"] if reported[-1] else 1.)
    adjusted = holm(raw)
    return dict(total_prospective_commitments=len(records), adjustment="holm",
                observed_count=sum(r.get("prospective_excess_return") is not None for r in paired),
                candidates=[dict(candidate_id=r["candidate_id"], definition_sha256=r["definition_sha256"],
                                 git_commit=r["git_commit"], adjusted_pvalue=float(p) if seen else None)
                            for r, p, seen in zip(records, adjusted, reported)],
                c7=c7_prospective_shrinkage(paired))
