"""Independently prove that the profit-leader market only adds stock histories to R1."""
from hashlib import sha256
from zipfile import ZipFile

from quant_research_backtest_service.protocol import digest, parse_json, require


PARENT_ZIP = "8ebe40421b30e4a594fc3f5413ec6c7a2be682b6aad5f62503f6c0304e11a64b"
PARENT_PACKET = "2cc2d857801380e8518efb6570e82a07fc891849d17c06e18d500613bd2de54a"
LEADER_ZIP = "d5d230edb7f24f5ad79485bb4e96e7fc1bcd2ab860a626b24ec0f664c0ddfb49"
LEADER_PACKET = "a4ed3f0b433465c2c9a44d35db16dbb0c0a63e16a990a491468275146aabd734"
ISSUER_ZIP = "f1a599fb50b16ef79b5894eea44452243c142d2e3538d7ea7891e518ba1a1be0"
ISSUER_PACKET = "8fd04f8e3b3f97fe333594cb4d22e87216da4a7efd9011c2895725a76f30a32c"
# Independently enumerated on the full 84 monthly cross-sections before the child was built.
NEW_STOCKS_SHA = "094399073e37adea84d815431af4aac275a57235cc930b1f2d4c370e36e48544"
MANIFEST = "prepared/manifest.json"
EVENT_TABLES = ("prepared/actions.json", "prepared/issues.json")


def verify_members(parent, child, parent_digest, child_digest, parent_zip, stock_list_sha):
    def manifest(archive, expected):
        raw = archive.read(MANIFEST)
        require(sha256(raw).hexdigest() == expected, "dividend_lineage_manifest_differs")
        return parse_json(raw)

    old, new = manifest(parent, parent_digest), manifest(child, child_digest)
    spec = new.get("leader_revision", {})
    codes = spec.get("new_stock_codes", [])
    require(spec.get("parent_zip_sha256") == parent_zip and spec.get("parent_manifest_sha256") == parent_digest
            and digest(spec.get("monthly_selection_sha256")) and isinstance(codes, list) and codes == sorted(set(codes))
            and sha256("\n".join(codes).encode()).hexdigest() == stock_list_sha, "dividend_lineage_parent_differs")
    added = set(codes)
    require(not added.intersection(old["codes"])
            and set(new["codes"]) == set(old["codes"]) | added and len(new["codes"]) == len(set(new["codes"]))
            and set(new["stocks"]) == set(old["stocks"]) | added and len(new["stocks"]) == len(set(new["stocks"])),
            "dividend_lineage_classification_differs")
    old_meta = {k: v for k, v in old.items() if k not in ("files", "stocks", "codes")}
    new_meta = {k: v for k, v in new.items() if k not in ("files", "stocks", "codes", "leader_revision")}
    require(old_meta == new_meta, "dividend_lineage_contract_differs")
    inherited = set(parent.namelist())
    quote_paths = {f"input/{folder}/{code}.parquet" for code in added for folder in ("quotes", "quotes_verified")}
    # R1 already carried a raw SQL extract for CNOOC without the verified daily series.
    extra = quote_paths - inherited
    require(len(parent.namelist()) == len(inherited) and set(child.namelist()) == inherited | extra
            and len(child.namelist()) == len(inherited) + len(extra)
            and set(new["files"]) == set(old["files"]) | extra, "dividend_lineage_members_differ")
    for name in sorted(inherited - {MANIFEST, *EVENT_TABLES}):
        raw = child.read(name)
        require(raw == parent.read(name), "dividend_lineage_original_member_changed")
        if name in old["files"]:
            require(old["files"][name] == new["files"][name] == sha256(raw).hexdigest(),
                    "dividend_lineage_original_hash_differs")
    for name in sorted(extra):
        require(sha256(child.read(name)).hexdigest() == new["files"][name], "dividend_lineage_new_hash_differs")
    for name in EVENT_TABLES:
        before, after = parent.read(name), child.read(name)
        require(sha256(before).hexdigest() == old["files"][name] and
                sha256(after).hexdigest() == new["files"][name], "dividend_lineage_actions_hash_differs")
        rows = parse_json(after)
        require([row for row in rows if row["ts_code"] not in added] == parse_json(before),
                "dividend_lineage_original_action_changed")
    return {"parent_zip_sha256": parent_zip, "parent_manifest_sha256": parent_digest,
            "packet_sha256": child_digest, "monthly_selection_sha256": spec["monthly_selection_sha256"],
            "new_stock_codes": codes, "inherited_members": len(inherited), "added_quote_members": len(extra),
            "industry_sha256": new["files"]["input/industry.parquet"]}


def review_market_lineage(store, active, candidate):
    keys = ("input_zip_sha256", "packet_sha256")
    if all(active[k] == candidate[k] for k in keys):
        return None
    target = (candidate[keys[0]], candidate[keys[1]])
    require((active[keys[0]], active[keys[1]]) == (PARENT_ZIP, PARENT_PACKET)
            and target in ((LEADER_ZIP, LEADER_PACKET), (ISSUER_ZIP, ISSUER_PACKET)),
            "dividend_review_active_market_differs")
    with ZipFile(store.resolve(PARENT_ZIP)) as parent, ZipFile(store.resolve(LEADER_ZIP)) as leader:
        result = verify_members(parent, leader, PARENT_PACKET, LEADER_PACKET, PARENT_ZIP, NEW_STOCKS_SHA)
        if target == (ISSUER_ZIP, ISSUER_PACKET):
            from .dividend_issuer_lineage import verify_issuer_members
            with ZipFile(store.resolve(ISSUER_ZIP)) as issuer:
                proof = verify_issuer_members(leader, issuer, ISSUER_PACKET)
            result.update(issuer_revision=proof, packet_sha256=ISSUER_PACKET,
                          monthly_selection_sha256=proof['monthly_selection_sha256'])
        return result
