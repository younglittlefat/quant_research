"""Rebuild the July 2022 YK Energy dividend packet from signed parent bytes, offline."""
import argparse
import json
import os
from pathlib import Path
from shutil import copyfile, copyfileobj
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

from .dividend_features import ISSUER_REVISION_SHA, build, normalize_events
from .dividend_research import action_tables, detect_reference_breaks, write
from .dividend_sources import REFERENCES, digest, persist


def parent_order(rebuilt, original):
    """Removing a vendor row can perturb pandas ordering of unrelated equal-clock rows."""
    order = {row["event_id"]: i for i, row in enumerate(original)}
    if len(order) != len(original) or len({r["event_id"] for r in rebuilt}) != len(rebuilt):
        raise ValueError("ambiguous account event identity in issuer revision")
    return sorted(rebuilt, key=lambda r: (order.get(r["event_id"], len(order)), r["event_id"]))


def assemble(parent, evidence, output):
    """Write a reproducible ZIP only after all frozen-source and economic checks pass."""
    if output.exists():
        raise FileExistsError(output)
    if digest(evidence / "revision.json") != ISSUER_REVISION_SHA:
        raise ValueError("incorrect issuer revision rule")
    rule = json.loads((evidence / "revision.json").read_bytes())
    with TemporaryDirectory(prefix="dividend-issuer-") as temp:
        staged = Path(temp)
        parent_zip = staged / "parent.zip"
        copyfile(parent, parent_zip)
        if digest(parent_zip) != rule["parent_zip_sha256"]:
            raise ValueError("incorrect dividend parent ZIP")
        root = staged / "packet"
        with ZipFile(parent_zip) as archive:
            # The exact operator-approved parent ZIP is the only accepted source.
            archive.extractall(root)
        manifest_path = root / "prepared/manifest.json"
        if digest(manifest_path) != rule["parent_manifest_sha256"]:
            raise ValueError("incorrect dividend parent manifest")
        manifest = json.loads(manifest_path.read_bytes())
        raw, prepared = root / "input", root / "prepared"
        if not (raw / "record_share_upper_bounds.parquet").is_file():
            raise ValueError("frozen parent lacks its share bounds")
        folder = raw / "issuer_revision"
        folder.mkdir()
        for name in ("revision.json", rule["issuer_notice"]["file"], rule["negative_control"]["file"]):
            copyfile(evidence / name, folder / name)
        stock, fund = normalize_events(raw)
        targets, features, coverage = build(raw, stock, fund, reproduce_legacy_taxonomy=True)
        selected = set(targets.ts_code) | REFERENCES
        prior_codes = set(manifest["codes"])
        # Preserve all prior histories even when their role is no longer selected.
        codes = prior_codes | selected
        for source in ("quotes", "quotes_verified"):
            missing = codes - {p.stem for p in (raw / source).glob("*.parquet")}
            if missing:
                raise ValueError(f"target instruments missing frozen {source}: {sorted(missing)}")
        original_features = pd.read_parquet(prepared / "features.parquet")
        unaffected = features.ts_code.ne(rule["common_provider_fields"]["ts_code"])
        pd.testing.assert_frame_equal(features.loc[unaffected], original_features.loc[unaffected], check_exact=True)
        original_targets = pd.read_parquet(prepared / "targets.parquet")
        before = targets.formation_date.lt(rule["issuer_notice"]["publication"])
        pd.testing.assert_frame_equal(targets.loc[before], original_targets.loc[
            original_targets.formation_date.lt(rule["issuer_notice"]["publication"])], check_exact=True)
        old_entitlements = json.loads((prepared / "actions.json").read_bytes())
        old_issues = json.loads((prepared / "issues.json").read_bytes())
        calendar = pd.DatetimeIndex(pd.to_datetime(pd.read_parquet(raw / "calendar.parquet").cal_date))
        events, issues = action_tables(raw, stock, fund, codes, calendar[calendar >= pd.Timestamp("2019-11-01")])
        issues += detect_reference_breaks(raw, codes, events)
        for name, frame in (("targets", targets), ("features", features), ("coverage", coverage)):
            persist(prepared / (name + ".parquet"), frame)
        write(prepared / "actions.json", parent_order(events, old_entitlements))
        write(prepared / "issues.json", parent_order(issues, old_issues))
        affected = rule["common_provider_fields"]
        def rest(rows):
            return [r for r in rows if r["ts_code"] in prior_codes and
                    not (r["ts_code"] == affected["ts_code"] and r["ex_date"][:10] == "2022-07-14")]
        updated_events = json.loads((prepared / "actions.json").read_bytes())
        if rest(updated_events) != rest(old_entitlements):
            raise ValueError("unrelated frozen account entitlements changed")
        updated_issues = json.loads((prepared / "issues.json").read_bytes())
        if rest(updated_issues) != rest(old_issues):
            raise ValueError("unrelated frozen source issues changed")
        checked = [r for r in updated_events if r["ts_code"] == affected["ts_code"] and
                   r["ex_date"].startswith("2022-07-14")]
        if len(checked) != 1 or checked[0]["cash_per_share"] != 2.0 or checked[0]["share_ratio"] != 0.0:
            raise ValueError("revised account entitlement does not equal the issuer total")
        if any(r["ts_code"] == affected["ts_code"] and r["ex_date"][:10].replace("-", "") == affected["ex_date"]
               for r in updated_issues):
            raise ValueError("unresolved revised issuer entitlement")
        files = {p.relative_to(root).as_posix(): digest(p) for part in (raw, prepared)
                 for p in sorted(part.rglob("*")) if p.is_file() and p != manifest_path}
        old_hashes = manifest["files"]
        changed = sorted(k for k in old_hashes if files.get(k) != old_hashes[k])
        if any(k.startswith("input/") for k in changed):
            raise ValueError("an original vendor source file was changed")
        if codes != prior_codes:
            # A new selection must already have both independently frozen histories and a
            # stock/fund classification in the contemporaneous parent security master.
            from .dividend_features import stack
            stock_master = set(stack(raw / "stock_list").ts_code)
            etfs = set(pd.read_parquet(raw / "etf_master.parquet", columns=["ts_code"]).ts_code)
            if selected - prior_codes - stock_master - etfs:
                raise ValueError("new selection lacks parent classification")
            manifest.update(codes=sorted(codes), stocks=sorted(codes & stock_master))
        manifest.update(files=files, issuer_revision=dict(rule_sha256=ISSUER_REVISION_SHA,
                        parent_zip_sha256=rule["parent_zip_sha256"], parent_manifest_sha256=rule["parent_manifest_sha256"]))
        write(manifest_path, manifest)
        packed = staged / "derived.zip"
        with ZipFile(packed, "x", compression=ZIP_DEFLATED) as archive:
            for p in sorted(path for path in root.rglob("*") if path.is_file()):
                member = ZipInfo(p.relative_to(root).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
                member.create_system, member.external_attr, member.compress_type = 3, 0o100644 << 16, ZIP_DEFLATED
                with p.open("rb") as src, archive.open(member, "w") as dest:
                    copyfileobj(src, dest, 1024 * 1024)
        info = dict(input_zip_sha256=digest(packed), bytes=packed.stat().st_size,
                    packet_sha256=digest(manifest_path), parent_zip_sha256=rule["parent_zip_sha256"],
                    rule_sha256=ISSUER_REVISION_SHA, modified_parent_members=changed + ["prepared/manifest.json"],
                    new_members=sorted(set(files) - set(old_hashes)), retained_codes=len(codes),
                    new_target_codes=sorted(selected - prior_codes), original_action_count=len(old_entitlements),
                    derived_action_count=len(updated_events), original_issue_count=len(old_issues),
                    derived_issue_count=len(updated_issues))
        pending = NamedTemporaryFile(dir=output.parent, suffix=".pending", delete=False)
        pending_path = Path(pending.name)
        try:
            with pending as dest, packed.open("rb") as src:
                copyfileobj(src, dest, 1024 * 1024)
            if digest(pending_path) != info["input_zip_sha256"]:
                raise ValueError("derived ZIP readback differs")
            if os.name == "nt":
                pending_path.rename(output)  # Windows rename refuses an existing destination.
            else:
                os.link(pending_path, output)
        finally:
            pending_path.unlink(missing_ok=True)
        return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent_zip", type=Path)
    parser.add_argument("issuer_evidence", type=Path)
    parser.add_argument("output_zip", type=Path)
    args = parser.parse_args()
    print(json.dumps(assemble(args.parent_zip, args.issuer_evidence, args.output_zip), indent=2))
