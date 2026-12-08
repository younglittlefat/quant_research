"""Read qr-stock-source-v1 monthly panels and form anonymous close-target grids."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .dynamic_stock_execution import ROW, file_reference, pack_market


def iso(raw):
    return pd.Timestamp(raw).date().isoformat()


def select_weights(score, eligible, slots):
    values = score.where(eligible).dropna()
    if len(values) > slots:
        boundary = values.nlargest(slots).iloc[-1]
        top = values[values >= boundary]
        values = top if len(top) == slots else top[top > boundary]
    if values.empty:
        return {}
    return dict.fromkeys(values.index, 1.0 / slots)


def _actions(frame, symbols, days, delisted, ticker_starts):
    actions, issues = [], []
    first, last = days[0], days[-1]
    for symbol, day in delisted.items():
        issues.append(
            dict(
                event_id=symbol + "-delisting",
                ts_code=symbol,
                ex_date=day,
                error="unresolved_delisting_proceeds_mark_zero",
                exposure_basis="ownership_at_delisting",
                source_ref="directory.json",
            )
        )
    if frame.empty:
        return actions, issues
    # An archived later implementation cannot create a limitation before its announcement.
    frame = frame[frame.entity_id.isin(symbols) & (frame.known_at < last.replace("-", ""))]
    dated = frame.record_date.notna()
    frame = frame[~dated | frame.record_date.between(first.replace("-", ""), last.replace("-", ""))]
    for (symbol, record, ex), versions in frame.groupby(
        ["entity_id", "record_date", "ex_date"], dropna=False
    ):

        def date(v):
            return iso(v) if pd.notna(v) and v else None

        record, ex = date(record), date(ex)
        if record and (record < first or record > last):
            continue
        available = versions.loc[versions.known_at.map(date).map(lambda d: bool(d and record and d < record))]
        terms = ("cash_div_tax", "stk_bo_rate", "stk_co_rate", "stk_div", "pay_date", "div_listdate")
        # A later ticker can carry backfilled copies of historical notices.
        if record:
            available = available.loc[available.source_code.map(ticker_starts).fillna("99999999") <= record.replace("-", "")]
        evidence = available.copy()
        evidence[list(terms[:4])] = evidence[list(terms[:4])].fillna(0.0)
        distinct = evidence.drop_duplicates(subset=list(terms))
        ref = str(versions.iloc[0].source_ref)
        event_id = f"{symbol}-{record}-{ex}"
        if record and ex and record < ex and len(distinct) == 1 and not available.overlapping_implementation.any():
            r = distinct.iloc[0]
            ref = str(r.source_ref)

            def amount(key):
                return float(r[key]) if pd.notna(r[key]) else 0.0

            cash, bonus, conversion = map(amount, terms[:3])
            ratio = bonus + conversion
            pay = date(r.pay_date) if cash else ex
            unlock = date(r.div_listdate) if ratio else None
            if pay and (not ratio or unlock) and abs(amount("stk_div") - ratio) < 1e-8:
                session = next((d for d in days if d >= pay), pay)
                actions.append(
                    dict(
                        ts_code=symbol,
                        event_id=event_id,
                        record_date=record,
                        ex_date=ex,
                        pay_date=pay,
                        pay_session=session,
                        share_available_date=unlock,
                        cash_per_share=cash,
                        share_ratio=ratio,
                        taxable_bonus_per_share=bonus,
                        source_ref=ref,
                    )
                )
                continue
        issues.append(
            dict(
                event_id=event_id,
                ts_code=symbol,
                record_date=record,
                ex_date=ex,
                error="incomplete_or_conflicting_implemented_event",
                source_ref=ref,
            )
        )
    return actions, issues


def prepare_cohort(packet, source_ref, output, *, start, end, roles, face_values, workers=1):
    """Form on the full closing universe, then write one compact execution market.

    The supported signals are engineering reference operators. Future reviewed
    strategies can supply new operators here and freeze their implementation digest.
    """
    if file_reference(packet) != source_ref:
        raise ValueError("Frozen stock source digest differs")
    for role in roles.values():
        if (
            set(role) != {"signal", "slots", "step", "lookback"}
            or role["signal"] not in ("equal", "liquidity", "momentum")
            or any(type(role[k]) != int or role[k] <= 0 for k in ("step", "slots", "lookback"))
        ):
            raise ValueError("Unknown stock role specification")
    if not roles or not 1 <= workers <= 8:
        raise ValueError("Invalid stock formation inventory")
    with ZipFile(packet) as archive:
        inventory = json.loads(archive.read("member_hashes.json"))

        def read(name):
            raw = archive.read(name)
            if inventory[name] != {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)}:
                raise ValueError(f"Frozen stock member differs: {name}")
            return raw

        if json.loads(read("metadata.json"))["schema"] != "qr-stock-source-v1":
            raise ValueError("Unsupported stock source")
        intervals = [r for r in json.loads(read("directory.json")) if r["identity_state"] == "reconciled"]
        directory = {r["entity_id"]: r for r in intervals}
        ticker_starts = {r["ticker"]:r.get("valid_from", r.get("listing","")) for r in intervals}
        names = list(directory)
        calendar = [
            iso(d)
            for d in pd.read_parquet(BytesIO(read("pool_width.parquet")), columns=["trade_date"]).trade_date
        ]
        dates = [d for d in calendar if start <= d <= end]
        if not dates or dates[0] != start or dates[-1] != end or calendar != sorted(set(calendar)):
            raise ValueError("Stock cohort calendar differs")
        begin = calendar.index(start)
        warm = max(20, max(role["lookback"] for role in roles.values()))
        months = sorted(
            {d[:7].replace("-", "") for d in calendar[max(0, begin - warm) : calendar.index(end) + 1]}
        )

        def days():
            for month in months:
                block = pd.read_parquet(BytesIO(read(f"market/{month}.parquet")))
                for raw, group in block.groupby("trade_date", sort=True):
                    day = iso(raw)
                    if day <= end:
                        yield day, group.set_index("entity_id", verify_integrity=True)

        history = deque(maxlen=warm + 1)
        grids = {role: {} for role in roles}
        observed = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for day, frame in days():
                close = (frame.close * frame.adj_factor).where(frame.listed).reindex(names)
                history.append(close)
                if day < start:
                    continue
                i = len(observed)
                observed.append(day)

                def form(item):
                    role, cfg = item
                    if i % cfg["step"] or day == end:
                        return
                    score = frame.median_amount20_cny
                    if cfg["signal"] == "equal":
                        weights = dict.fromkeys(
                            frame.index[frame.eligible], 1 / max(1, int(frame.eligible.sum()))
                        )
                    else:
                        if cfg["signal"] == "momentum":
                            lag = cfg["lookback"]
                            score = close / history[-lag - 1] - 1 if len(history) > lag else close * np.nan
                        weights = select_weights(score, frame.eligible, cfg["slots"])
                    grids[role][day] = weights

                list(pool.map(form, roles.items()))
        if observed != dates:
            raise ValueError("Monthly stock members do not cover the funded calendar")
        if output is None:
            return None, grids, dates
        symbols = sorted({s for g in grids.values() for weights in g.values() for s in weights})
        if not symbols:
            symbols = names[:1]  # cash-only calendar carrier
        instruments = []
        for s in symbols:
            record = directory[s]
            lot = record["board"]
            if lot not in ("star", "main", "chinext") or (record["lot_min"], record["lot_step"]) != (
                (200, 1) if lot == "star" else (100, 100)
            ):
                raise ValueError(f"Unknown board lot rule for {s}")
            # Exchange comes from the frozen directory ticker, before anonymization.
            exchange = {"SH": "SSE", "SZ": "SZSE"}[record["ticker"].split(".")[-1]]
            face = face_values.get(s)
            if (
                exchange == "SSE"
                and start < "2015-08-01"
                and record.get("listing", "") < "20150801"
                and not face
            ):
                raise ValueError(f"Frozen nominal share value required for {s}")
            instruments.append(
                dict(
                    ledger_id=int.from_bytes(sha256(s.encode()).digest()[:8], "big"),
                    exchange=exchange,
                    face_value=face or 1.0,
                    board_lot_rule="star" if lot == "star" else "main",
                )
            )
        delisted = {
            s: iso(directory[s]["delisting_exclusive"])
            for s in symbols
            if directory[s]["delisting_exclusive"]
        }
        events, issues = _actions(
            pd.read_parquet(BytesIO(read("implemented_dividends.parquet"))), symbols, dates, delisted, ticker_starts
        )
        # Use a disk-backed execution matrix to permit a full-market passive at bounded heap size.
        from tempfile import TemporaryDirectory

        with TemporaryDirectory(dir=Path(output).parent) as scratch:
            matrix = np.memmap(
                Path(scratch) / "quotes.bin", mode="w+", dtype=ROW, shape=(len(dates), len(symbols))
            )
            prior = deque(maxlen=20)
            evidence = {}
            try:
                for day, frame in days():
                    f = frame.reindex(symbols)
                    amount = (1000 * f.amount).where(f.listed.eq(True))
                    amount = amount.mask(f.suspend_state.eq("full_day"), 0.0)
                    if day >= start:
                        row = matrix[dates.index(day)]
                        for key in ("open", "high", "low", "close", "pre_close", "up_limit", "down_limit"):
                            row[key] = f[key].where(f.listed.eq(True)).to_numpy(float)
                        row["volume"] = f.vol.to_numpy(float) * 100
                        row["adv20"] = np.mean(prior, axis=0) if len(prior) == 20 else np.nan
                        state = f.limit_state.map({"unrestricted": 2, "native": 1, "missing": 0})
                        if (f.limit_state.notna() & state.isna()).any():
                            raise ValueError("Unsupported source limit state")
                        state = state.where(f.listed.eq(True), 0)
                        row["limit_status"] = state.fillna(0)
                        for symbol in f.index[state.eq(2)]:
                            reason = f.at[symbol, "limit_evidence"]
                            if reason not in ("ipo_first_five", "winddown_first"):
                                raise ValueError("Unsubstantiated unlimited stock session")
                            evidence.setdefault(symbol, {})[day] = reason
                        row["halt_status"] = np.where(
                            f.suspend_state.eq("full_day"),
                            2,
                            np.where(
                                f.suspend_state.isin(["no_event", "resumption"]),
                                0,
                                np.where(f.suspend_state.isin(["timed_halt", "timed_resumption"]), 1, 3),
                            ),
                        )
                    prior.append(amount.to_numpy(float))
                reference = pack_market(
                    output,
                    sessions=dates,
                    codes=symbols,
                    instruments=instruments,
                    read_shard=lambda a, b: matrix[:, a:b],
                    source_ref=source_ref,
                    actions=events,
                    action_issues=issues,
                    delisted=delisted,
                    unlimited_evidence=evidence,
                )
            finally:
                matrix._mmap.close()
        return reference, grids, dates
