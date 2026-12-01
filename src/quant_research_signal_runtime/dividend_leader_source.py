"""Extend the frozen R1 dividend packet with the preregistered industry leaders."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from shutil import copyfile, copyfileobj
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

from .dividend_features import normalize_events
from .dividend_research import action_tables, detect_reference_breaks, write
from .dividend_sources import digest


R1_ZIP_SHA = "8ebe40421b30e4a594fc3f5413ec6c7a2be682b6aad5f62503f6c0304e11a64b"
R1_PACKET_SHA = "2cc2d857801380e8518efb6570e82a07fc891849d17c06e18d500613bd2de54a"
SOURCE_FIELDS = ("open", "close", "pre_close", "volume", "amount", "up_limit", "down_limit")
QUOTE_DIRS = ("quotes", "quotes_verified")
LEDGER_FILES = ("prepared/actions.json", "prepared/issues.json")
MANIFEST = "prepared/manifest.json"


def _json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n").encode("utf8")


def _read_json(path):
    return json.loads(path.read_bytes())


def frozen_selections(root):
    from .dividend_profit_leader_features import ProfitLeaderStatements

    columns = ["formation_date", "ts_code", "price", "yield_ttm", "stable_yield", "sector"]
    panels = pd.read_parquet(root / "prepared/features.parquet", columns=columns)
    filings = ProfitLeaderStatements(root / "input")
    return [dict(formation_date=day, sector=leader.sector, ts_code=leader.code,
                 profit=float(leader.profit), close=float(panel.at[leader.code, "price"]))
            for day, section in panels.groupby("formation_date", sort=True)
            for panel in [section.set_index("ts_code")]
            for leader in filings.monthly_leaders(day, panel)]


def _quotes(raw, directory, code, calendar):
    quotes = pd.read_parquet(raw / directory / (code + ".parquet"))
    if (quotes.empty or not quotes.ts_code.eq(code).all() or not quotes.trade_date.is_unique
            or not quotes.trade_date.is_monotonic_increasing or not quotes.trade_date.isin(calendar).all()):
        raise ValueError(f"Invalid {directory} history for {code}")
    return quotes.set_index("trade_date").loc[:, SOURCE_FIELDS]


def quote_comparison(raw, code, calendar, selected):
    mysql, supplier = (_quotes(raw, directory, code, calendar) for directory in QUOTE_DIRS)
    dates = mysql.index.intersection(supplier.index)
    if dates.empty:
        raise ValueError(f"The two quote sources have no common trading dates for {code}")
    left, right = mysql.loc[dates].astype(float), supplier.loc[dates].astype(float)
    unequal = ~(left.eq(right) | (left.isna() & right.isna()))
    differences = {field: [dict(trade_date=day, mysql=_number(left.at[day, field]),
                               supplier=_number(right.at[day, field]))
                           for day in unequal.index[unequal[field]]]
                   for field in unequal if unequal[field].any()}
    formation = []
    for row in selected:
        day, expected = row["formation_date"], row["close"]
        value = supplier.at[day, "close"] if day in supplier.index else None
        if value != expected:
            formation.append(dict(formation_date=day, frozen_close=expected, supplier_close=_number(value)))
    return dict(mysql_rows=len(mysql), supplier_rows=len(supplier), common_rows=len(dates),
                mysql_only=sorted(set(mysql.index) - set(dates)), supplier_only=sorted(set(supplier.index) - set(dates)),
                value_differences=differences, formation_close_differences=formation,
                supplier_no_limit_dates=supplier.index[supplier[["up_limit", "down_limit"]].isna().any(axis=1)].tolist())


def _number(value):
    return None if pd.isna(value) else float(value)


def append_ledger(original, additions, new_codes):
    """Preserve identity and order for every original action and issue."""
    if any(row["ts_code"] in new_codes for row in original) or any(row["ts_code"] not in new_codes for row in additions):
        raise ValueError("New dividend account events overlap the parent code scope")
    return original + additions


def _publish(path, content):
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(content)
    if path.read_bytes() != content:
        raise ValueError(f"Existing leader source proof differs: {path.name}")


def _pack(root, output):
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            entry = ZipInfo(path.relative_to(root).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system, entry.external_attr, entry.compress_type = 3, 0o100644 << 16, ZIP_DEFLATED
            with path.open("rb") as src, archive.open(entry, "w") as dest:
                copyfileobj(src, dest, 1024 * 1024)


def _publish_bundle(packed, output, identity):
    if not output.exists():
        pending = NamedTemporaryFile(dir=output.parent, suffix=".pending", delete=False)
        pending_path = Path(pending.name)
        try:
            with pending as dest, packed.open("rb") as src:
                copyfileobj(src, dest, 1024 * 1024)
            if digest(pending_path) != identity:
                raise ValueError("Derived ZIP NAS copy differs")
            try:
                if os.name == "nt":
                    pending_path.rename(output)
                else:
                    os.link(pending_path, output)
            except FileExistsError:
                pass
        finally:
            pending_path.unlink(missing_ok=True)
    if digest(output) != identity:
        raise ValueError("Derived ZIP NAS readback differs")


def assemble(parent, captured, output):
    """Pack an immutable source revision from the exact parent and separately retained quotes."""
    with TemporaryDirectory(prefix="dividend-leader-") as temp:
        staging = Path(temp)
        parent_copy = staging / "parent.zip"
        copyfile(parent, parent_copy)
        if digest(parent_copy) != R1_ZIP_SHA:
            raise ValueError("Incorrect R1 ZIP")
        root = staging / "packet"
        with ZipFile(parent_copy) as archive:
            archive.extractall(root)
        if digest(root / MANIFEST) != R1_PACKET_SHA:
            raise ValueError("Incorrect R1 manifest")
        manifest = _read_json(root / MANIFEST)
        original = manifest["files"].copy()
        # The parent ZIP also contains protocol receipts and issuer PDFs outside the prepared manifest.
        parent_files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        external = parent_files - original.keys() - {MANIFEST}
        original_external = {member: digest(root / member) for member in sorted(external)}
        picks = frozen_selections(root)
        old_codes = set(manifest["codes"])
        new_codes = sorted({p["ts_code"] for p in picks} - old_codes)
        selected = {code: [row for row in picks if row["ts_code"] == code] for code in new_codes}
        if (len(old_codes) != 518 or len(manifest["stocks"]) != 491 or len(new_codes) != 26 or len(picks) != 1176
                or len({p["ts_code"] for p in picks}) != 45 or sum(map(len, selected.values())) != 636):
            raise ValueError("Formation study inventory differs from the preregistered source")
        selection = _json_bytes(picks)
        raw = root / "input"
        calendar = pd.read_parquet(raw / "calendar.parquet").cal_date
        calendar = calendar.loc[calendar.between("20191101", "20261130")]
        if calendar.iloc[-1] != "20261130" or not calendar.is_unique or not calendar.is_monotonic_increasing:
            raise ValueError("Wrong R1 calendar")
        histories = {f"input/{folder}/{code}.parquet" for folder in QUOTE_DIRS for code in new_codes}
        additions = histories - original.keys()
        for path in sorted(additions):
            copyfile(captured / Path(path).relative_to("input"), root / path)
        comparison = {code: quote_comparison(raw, code, calendar, selected[code]) for code in new_codes}

        stock, fund = normalize_events(raw)
        events, issues = action_tables(raw, stock, fund, new_codes, pd.DatetimeIndex(pd.to_datetime(calendar)))
        issues += detect_reference_breaks(raw, new_codes, events)
        prior_counts = {}
        for member, rows in zip(LEDGER_FILES, (events, issues), strict=True):
            previous = _read_json(root / member)
            updated = append_ledger(previous, rows, new_codes)
            write(root / member, updated)
            if _read_json(root / member)[:len(previous)] != previous:
                raise ValueError(f"R1 ledger rows changed: {member}")
            prior_counts[member] = len(previous)

        files = {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*"))
                 if p.is_file() and p != root / MANIFEST}
        changed = {k for k, value in original.items() if files.get(k) != value}
        if (changed != set(LEDGER_FILES) or files.keys() - original.keys() - external != additions
                or any(files.get(name) != value for name, value in original_external.items())):
            raise ValueError(f"Unexpected change to R1 members: {sorted(changed)}")
        manifest.update(files={k: v for k, v in files.items() if k not in external}, codes=sorted(old_codes.union(new_codes)),
                        stocks=sorted(set(manifest["stocks"]).union(new_codes)),
                        leader_revision=dict(parent_zip_sha256=R1_ZIP_SHA, parent_manifest_sha256=R1_PACKET_SHA,
                                             new_stock_codes=new_codes, monthly_selection_sha256=sha256(selection).hexdigest()))
        write(root / MANIFEST, manifest)
        packed = staging / "derived.zip"
        _pack(root, packed)
        identity = digest(packed)
        output.mkdir(parents=True, exist_ok=True)
        zip_out = output / f"dividend-source-r2-{identity}.zip"
        _publish_bundle(packed, zip_out, identity)
        proof = dict(schema="dividend_profit_leader_source_v1", **manifest["leader_revision"],
                     input_zip_sha256=identity, bytes=zip_out.stat().st_size, packet_sha256=digest(root / MANIFEST),
                     zip_path=str(zip_out), retained_members=len(original) + len(external) - len(changed),
                     retained_codes=len(old_codes), retained_protocol_members=len(external),
                     modified_parent_members=[MANIFEST, *sorted(changed)], new_members={k: files[k] for k in sorted(additions)},
                     parent_ledger_rows=prior_counts, added_action_count=len(events), added_issue_count=len(issues),
                     added_action_issues=json.loads(json.dumps(issues, default=str)), quote_comparison=comparison)
        _publish(output / "monthly-selection.json", selection)
        _publish(output / "derivation.json", _json_bytes(proof))
    return {k: proof[k] for k in ("zip_path", "bytes", "input_zip_sha256", "packet_sha256", "monthly_selection_sha256",
                                   "retained_members", "added_action_count", "added_issue_count")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent_zip", type=Path)
    parser.add_argument("captured_input", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(assemble(args.parent_zip, args.captured_input, args.output_directory), ensure_ascii=False))
