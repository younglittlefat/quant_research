"""Repeat one verified historical service plan to measure authenticated account reuse."""
import argparse
import json
import os
from pathlib import Path
import sys

from service_period_batch import collect_one


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("first_verified_observation", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    sys.path.insert(0, str(release / "src"))
    from quant_research.adapters.central import CentralStore
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.cli import dispatch
    from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation

    settings = json.loads((release / "installation.json").read_bytes())
    first = json.loads(args.first_verified_observation.read_bytes())
    if settings["environment"] != "engineering" or first["event"] != "verified":
        raise ValueError("Select a verified engineering observation")
    plan = PlanRegistry([], plan_dir=release / "plans").get(first["trial_id"], first["definition_sha256"], "research")
    fingerprint = canonical_hash(plan)
    if first["plan_sha256"] != fingerprint or not plan["execution"].get("verified_reuse"):
        raise ValueError("The approved plan must match the original receipt and allow verified reuse")
    os.environ.setdefault("QR_BACKTEST_TOKEN_FILE", str(release.parents[1] / "private/client.token"))
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])

    def client(action, **kwargs):
        return dispatch(argparse.Namespace(url=f"http://127.0.0.1:{settings['port']}", action=action, **kwargs))

    def verify(plan, fingerprint, run_id, envelope):
        return verify_attestation(envelope, {settings["key_id"]: settings["public_key_hex"]},
            environment=settings["environment"], trial_id=plan["trial_id"], task_id=plan["task_id"], lane=plan["lane"],
            run_id=run_id, definition_sha256=plan["definition_sha256"], plan_revision=plan["plan_revision"],
            plan_sha256=fingerprint, build_sha256=settings["build_sha256"], expected_accounts=plan["accounts"],
            resolve_many=store.resolve_many)

    first_manifest = verify(plan, fingerprint, first["run_id"], first["envelope"])
    output = args.evidence.resolve()
    if not output.is_relative_to(Path(settings["archive_root"]).resolve().parent):
        raise ValueError("Choose a dedicated directory under engineering evidence")
    output.mkdir(exist_ok=True, parents=True)
    repeat, _ = collect_one(output, fingerprint, plan, client=client, verify=verify,
        operator_audit=Path(settings["work_root"]) / "engineering", checkpoint_trust=settings,
        idempotency_key="cache-observation-" + first["run_id"])
    if repeat["event"] != "verified" or repeat["run_id"] == first["run_id"]:
        raise ValueError("The cache observation did not produce a separate verified run")
    second = repeat["envelope"]["manifest"]
    if (repeat["new_accounts"] != 0 or repeat["reused_verified_accounts"] != first["distinct_computations"]
            or second["evaluation"] != first_manifest["evaluation"]):
        raise ValueError("Fully reused accounts or exact financial results were not observed")
    print(json.dumps({key: repeat[key] for key in ("run_id", "role_accounts", "new_accounts",
                                                  "reused_verified_accounts", "client_seconds_including_readback")}))


if __name__ == "__main__":
    main()
