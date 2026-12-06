"""Read the signed first-round account evidence and its current central delivery."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.dividend_first_round import PACKET, TRIAL, matrix
from quant_research_backtest_service.protocol import parse_json, plan_filename, require, verify_attestation, receipt_authority


STUDY = "dividend-income-20261201"
SESSION = "a_share_dividend_income/" + STUDY
PREDECESSOR = "4ac0f80a927a2963f9df12b239c35a9862cee28636f829df40234979afc73c7b"
RELEASE_ZIP = "7665431431cc746021d5e12828bbbb3fae1ae11ef04d27b7b90264772330c0ee"
DEFINITION = "d802d35f4e213b91873d1f5af8d95f6a817c899b81f9ee1eeb43c572f281a424"


class SignedFirstRound:
    def __init__(self, store, envelope, run_id):
        # The operator's retained release binds its public key and approved plan.
        with ZipFile(store.resolve(RELEASE_ZIP)) as bundle:
            release = parse_json(bundle.read("release-manifest.json"))
            plan = parse_json(bundle.read("plans/" + plan_filename(TRIAL, DEFINITION)))
        require(plan["accounts"] == matrix() and plan["runner"] == "dividend_first_round",
                "dividend_first_round_plan_differs")

        def resolve_expected(sizes):
            return store.resolve_many(sizes, expected_sizes=sizes)

        self.manifest = verify_attestation(
            envelope, receipt_authority(release, store), environment="engineering",
            trial_id=TRIAL, definition_sha256=DEFINITION, task_id=STUDY, lane=plan["lane"],
            plan_revision=plan["plan_revision"], expected_accounts=plan["accounts"], resolve_many=store.resolve_many,
            resolve_expected=resolve_expected,
            build_sha256=release["build_sha256"], run_id=run_id, plan_sha256=canonical_hash(plan),
            audit_version="dividend_mixed_history_v1")
        self.store = store
        self.release = {"sources": {"packet": PACKET}, "initial_cash": 1_000_000, "run_id": run_id,
                        "trial_id": TRIAL, "definition_sha256": DEFINITION, "release_zip_sha256": RELEASE_ZIP,
                        "build_sha256": release["build_sha256"], "artifact_sha256": self.manifest["artifact_ref"]["sha256"],
                        "manifest_sha256": canonical_hash(self.manifest), "key_id": release["key_id"]}
        identity = lambda row: (row["role"], row["scenario"], row["cohort"])
        self.books = {identity(row): {Path(ref["path"]).name: ref["sha256"] for ref in row["evidence"]}
                      for row in self.manifest["accounts"]}
        summaries = self.manifest["evaluation"]["accounts"]
        self.rows = {identity(row): row for row in summaries}
        require(set(self.books) == set(self.rows) and len(summaries) == len(self.books), "missing_dividend_books")

    def account(self, role, scenario, cohort):
        key = (role, scenario, cohort)
        files, summary = self.books[key], self.rows[key]
        audit_sha = files["audit.json"]
        require(parse_json(self.store.object_path(audit_sha).read_bytes()) == summary, "dividend_signed_audit_differs")
        if summary["status"] == "unavailable":
            receipt = {"failure": summary["reason"]}
        else:
            require(summary["status"] == "verified", "unknown_dividend_status")
            receipt = {"audit": summary["audit"], "diagnostic": summary["metrics"],
                       "files": {name: sha for name, sha in files.items() if name.endswith(".parquet")
                                 and name != "formation.parquet"}}
        return receipt, lambda name: self.store.object_path(files[name]), audit_sha


def current_delivery(root):
    store = CentralStore()
    session, _ = store.get("research_session", SESSION)
    ref = session["dividend_service_result"]
    raw = store.resolve(ref["sha256"]).read_bytes()
    pointer = Path(root) / "final-audit/current-service.json"
    require(sha256(pointer.read_bytes()).hexdigest() == ref["sha256"], "dividend_current_pointer_differs")
    return store, parse_json(raw)


def current_signed(root):
    store, delivery = current_delivery(root)
    storage = delivery["engineering_storage"]
    archive = CentralStore(prefix=storage["prefix"], archive_root=storage["archive_root"])
    envelope = parse_json(store.resolve(delivery["envelope"]["sha256"]).read_bytes())
    return SignedFirstRound(archive, envelope, delivery["run_id"])


def current_report(root, release):
    """Support the original report command after removal of the diagnostic account directories."""
    store, delivery = current_delivery(root)
    report = parse_json(store.resolve(delivery["report"]["sha256"]).read_bytes())
    require(release in (PREDECESSOR, report["release"]) and report["environment"] == "engineering"
            and delivery["run_id"] == report["service"]["run_id"], "dividend_report_release_differs")
    return report
