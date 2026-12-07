"""Freeze the three issuer-confirmed entitlement corrections on the R2 leader market."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd

from quant_research_signals.dividend_income_risk import _ordered, fixed_bank_slots, named_bank_rows, stable_stock_rows
from quant_research_signals.dividend_sectors import NAMED_BANKS
from .dividend_broader_features import PaidStockFormations
from .dividend_features import LEADER_ISSUER_REVISION_SHA, build, leader_issuer_revision, normalize_events
from .dividend_leader_source import MANIFEST, _json_bytes, _pack, _publish, _publish_bundle, _read_json, frozen_selections
from .dividend_research import action_tables, detect_reference_breaks, write
from .dividend_sources import digest, persist


RULE = Path(__file__).parents[1] / "quant_research/data/dividend_income_leader_revision.json"
FEATURE_FIELDS = ("yield_ttm", "stable_yield", "paid_years", "covered")


class _FixedSlots(PaidStockFormations):
    """Form the adopted anchor without running the other D candidates."""

    def observe(self, day, sp, financial, targets):
        named = sp.loc[sp.index.isin(NAMED_BANKS)]
        rows = [dict(code=r.Index, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                     stable_yield=r.stable_yield, adv20=adv)
                for r, _, adv in self.eligible(day, named, targets, NAMED_BANKS)]
        weights = fixed_bank_slots(named_bank_rows(stable_stock_rows(rows)))
        self.collect(day, {"control_DSD01": _ordered(weights)})


def _event_key(event):
    ex_date = event.get("ex_date")
    return event["ts_code"], pd.Timestamp(ex_date).strftime("%Y%m%d") if ex_date else None


def _replace_ledgers(root, stock, fund, calendar, rule):
    keys = {(e["ts_code"], e["ex_date"]) for e in rule["events"]}
    raw = root / "input"
    events, issues = action_tables(raw, stock, fund, {code for code, _ in keys}, calendar)
    issues += detect_reference_breaks(raw, {code for code, _ in keys}, events)
    updates = [event for event in events if _event_key(event) in keys]
    if len(updates) != len(keys) or {_event_key(e) for e in updates} != keys or any(_event_key(e) in keys for e in issues):
        raise ValueError("Issuer correction did not replace exactly three payable events")
    changes = {}
    for name, added in (("actions.json", updates), ("issues.json", [])):
        path = root / "prepared" / name
        old = _read_json(path)
        retained = [row for row in old if _event_key(row) not in keys]
        write(path, [*retained, *added])
        after = _read_json(path)
        if [row for row in after if _event_key(row) not in keys] != retained:
            raise ValueError("An unrelated issuer ledger entry changed")
        changes[name] = {"removed": [row for row in old if _event_key(row) in keys],
                         "added": [row for row in after if _event_key(row) in keys], "retained": len(retained)}
    return changes


def _reference_prices(raw, rule):
    result = []
    for event in rule["events"]:
        code = event["ts_code"]
        quotes = pd.read_parquet(raw / "quotes_verified" / (code + ".parquet")).set_index("trade_date")
        original_close = float(quotes.at[event["record_date"], "close"])
        reference = float(quotes.at[event["ex_date"], "pre_close"])
        expected = float(event["exchange_reference_cash_per_share"])
        if abs(original_close - expected - reference) > .0101:
            raise ValueError(f"Issuer exchange adjustment disagrees with raw prices: {code}")
        result.append(dict(ts_code=code, record_date=event["record_date"], ex_date=event["ex_date"],
                           original_close=original_close, ex_reference=reference,
                           expected_exchange_adjustment=expected, cash_per_share=float(event["cash_per_share"])))
    return result


def _rebuild(root, stock, fund, focus):
    raw, prepared = root / "input", root / "prepared"
    observer = _FixedSlots(raw, stock)
    targets, features, coverage = build(raw, stock, fund, observe=observer.observe, reproduce_legacy_taxonomy=True)
    old_feature = pd.read_parquet(prepared / "features.parquet")
    pd.testing.assert_frame_equal(features.loc[~features.ts_code.isin(focus)],
                                  old_feature.loc[~old_feature.ts_code.isin(focus)], check_exact=True)
    pd.testing.assert_frame_equal(features.drop(columns=list(FEATURE_FIELDS)),
                                  old_feature.drop(columns=list(FEATURE_FIELDS)), check_exact=True)
    old_targets = pd.read_parquet(prepared / "targets.parquet")
    active = observer.targets()
    passive = targets.loc[targets.role.eq("base")].reset_index(drop=True)
    pd.testing.assert_frame_equal(passive, old_targets.loc[old_targets.role.eq("base")].reset_index(drop=True), check_exact=True)
    old_selected = old_feature[list(FEATURE_FIELDS)]
    current_selected = features[list(FEATURE_FIELDS)]
    changed_feature = ~(old_selected.eq(current_selected) | (old_selected.isna() & current_selected.isna())).all(axis=1)
    feature_keys = list(features.loc[changed_feature, ["formation_date", "ts_code"]].itertuples(index=False, name=None))
    proof = {"features": {"old_rows": len(old_feature), "new_rows": len(features), "changed_keys": feature_keys}}
    if feature_keys:
        persist(prepared / "features.parquet", features)
    for name, old, current, keys in (
        ("targets", old_targets, targets, ["formation_date", "role"]),
        ("coverage", pd.read_parquet(prepared / "coverage.parquet"), coverage, ["day"]),
    ):
        # Group membership and row order both contribute to the frozen formation.
        def grouped(frame):
            return {key: block.reset_index(drop=True) for key, block in frame.groupby(keys, sort=False)}
        previous, revised = grouped(old), grouped(current)
        changed = [key for key in sorted(previous.keys() | revised.keys())
                   if key not in previous or key not in revised or not previous[key].equals(revised[key])]
        proof[name] = {"old_rows": len(old), "new_rows": len(current), "changed_keys": changed}
        if changed:
            persist(prepared / (name + ".parquet"), current)
    return active, passive, proof


def assemble(parent, evidence, out):
    if digest(RULE) != LEADER_ISSUER_REVISION_SHA:
        raise ValueError("Incorrect leader issuer revision rule")
    rule = _read_json(RULE)
    with TemporaryDirectory(prefix="dividend-leader-issuer-") as temp:
        staging = Path(temp)
        frozen_parent = staging / "parent.zip"
        copyfile(parent, frozen_parent)
        if digest(frozen_parent) != rule["parent_zip_sha256"]:
            raise ValueError("Incorrect R2 ZIP")
        root = staging / "packet"
        with ZipFile(frozen_parent) as archive:
            archive.extractall(root)
        if digest(root / MANIFEST) != rule["parent_manifest_sha256"]:
            raise ValueError("Incorrect R2 prepared manifest")
        manifest = _read_json(root / MANIFEST)
        before = {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*") if p.is_file() and p != root / MANIFEST}
        if any(before.get(name) != identity for name, identity in manifest["files"].items()):
            raise ValueError("Incorrect R2 prepared member bytes")
        old_selection = frozen_selections(root)
        if sha256(_json_bytes(old_selection)).hexdigest() != manifest["leader_revision"]["monthly_selection_sha256"]:
            raise ValueError("R2 profit-leader roster could not be reproduced")

        raw = root / "input"
        evidence_folder = raw / "leader_issuer_revision"
        evidence_folder.mkdir()
        copyfile(RULE, evidence_folder / "revision.json")
        for event in rule["events"]:
            copyfile(evidence / event["file"], evidence_folder / event["file"])
        leader_issuer_revision(evidence_folder)
        source_prices = _reference_prices(raw, rule)
        stock, fund = normalize_events(raw)
        dates = pd.to_datetime(pd.read_parquet(raw / "calendar.parquet").cal_date)
        ledgers = _replace_ledgers(root, stock, fund, pd.DatetimeIndex(dates[dates >= pd.Timestamp("2019-11-01")]), rule)
        active, passive, prepared_diffs = _rebuild(root, stock, fund, {e["ts_code"] for e in rule["events"]})
        new_selection = frozen_selections(root)
        for name, frame in (("active-anchor.parquet", active), ("passive-anchor.parquet", passive)):
            persist(staging / name, frame)
        allowed = {"prepared/" + name for name in ("actions.json", "issues.json", "features.parquet",
                                                     "targets.parquet", "coverage.parquet")}
        additions = {f"input/leader_issuer_revision/{path.name}" for path in evidence_folder.iterdir()}
        after = {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*") if p.is_file() and p != root / MANIFEST}
        changed = {name for name, identity in before.items() if after.get(name) != identity}
        if not changed <= allowed or after.keys() - before.keys() != additions or before.keys() - after.keys():
            raise ValueError("Unexpected change to R2 evidence")
        selection = _json_bytes(new_selection)
        manifest["files"] = {name: after[name] for name in sorted(manifest["files"].keys() | additions)}
        manifest["leader_issuer_revision"] = dict(parent_zip_sha256=rule["parent_zip_sha256"],
                                                  parent_manifest_sha256=rule["parent_manifest_sha256"],
                                                  rule_sha256=LEADER_ISSUER_REVISION_SHA,
                                                  monthly_selection_sha256=sha256(selection).hexdigest())
        write(root / MANIFEST, manifest)
        packed = staging / "derived.zip"
        _pack(root, packed)
        identity = digest(packed)
        out.mkdir(parents=True, exist_ok=True)
        target = out / f"dividend-source-r3-{identity}.zip"
        _publish_bundle(packed, target, identity)
        proof = dict(schema="dividend_profit_leader_issuer_derivation_v1", **manifest["leader_issuer_revision"],
                     input_zip_sha256=identity, packet_sha256=digest(root / MANIFEST), bytes=target.stat().st_size,
                     zip_path=str(target), preserved_parent_members=len(before) - len(changed),
                     modified_parent_members=[MANIFEST, *sorted(changed)], new_members={name: after[name] for name in sorted(additions)},
                     prepared=prepared_diffs, ledger_changes=ledgers, reference_prices=source_prices,
                     selected_seats=len(new_selection), selected_stocks=len({r["ts_code"] for r in new_selection}))
        _publish(out / "monthly-selection.json", selection)
        _publish(out / "derivation.json", _json_bytes(proof))
        for name in ("active-anchor.parquet", "passive-anchor.parquet"):
            _publish(out / name, (staging / name).read_bytes())
    return {k: proof[k] for k in ("input_zip_sha256", "packet_sha256", "monthly_selection_sha256", "zip_path", "bytes")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent_zip", type=Path)
    parser.add_argument("issuer_evidence", type=Path)
    parser.add_argument("output_directory", type=Path)
    arguments = parser.parse_args()
    print(json.dumps(assemble(arguments.parent_zip, arguments.issuer_evidence, arguments.output_directory)))
