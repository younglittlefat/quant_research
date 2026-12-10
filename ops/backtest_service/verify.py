"""Read a completed result against its registered trial and archived accounts."""
import argparse
import json
from pathlib import Path
import re
import sys


def client_source(active, name):
    if name is None:
        return active / "src"
    if not isinstance(name, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name) is None:
        raise ValueError("installation.json client_release requires an installed release name")
    source = active.parent / name / "src"
    if not source.is_dir() or source.resolve(strict=True) != source:
        raise ValueError("The configured client release requires a local installed source directory")
    return source


def approved_release(active, claimed_build, claimed_plan, trial, definition, *, claimed_key=None):
    """Select a locally installed trust anchor. Treat the wire build only as a lookup hint."""
    from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, digest
    from quant_research.core.experiment import canonical_hash

    if not digest(claimed_build) or not digest(claimed_plan):
        raise ValueError("Result has no valid build or plan identity")
    def retained():
        yield active
        yield from (p for p in sorted(active.parent.iterdir()) if p != active)
    for release in retained():
        metadata = release / "installation.json"
        if not metadata.is_file() or release.resolve().parent != active.parent:
            continue
        settings = json.loads(metadata.read_bytes())
        if (settings["environment"] != "engineering" or settings["build_sha256"] != claimed_build
                or ('rust_engineering_root_identity' not in settings and claimed_key is not None and settings.get("key_id") != claimed_key)):
            continue
        try:
            plan = PlanRegistry([], plan_dir=release / "plans").get(trial, definition, "research")
        except ServiceError as exc:
            if exc.status == 404:
                continue
            raise
        if canonical_hash(plan) == claimed_plan:
            return settings, plan
    raise ValueError("Result does not reference an approved trial and retained engineering release")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("release", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("trial_id")
    parser.add_argument("definition_sha256")
    parser.add_argument("--tables", action="store_true", help="Return paths of verified account Parquet tables")
    parser.add_argument("--archived", action="store_true", help="Read the original queue of a retired Python service")
    parser.add_argument('--clock-start', help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = args.release.resolve(strict=True)
    settings = json.loads((root / "installation.json").read_bytes())
    source = (Path(__file__).resolve().parents[2] / "src" if (root / "qr-backtest.exe").is_file()
              else client_source(root, settings.get("client_release")))
    sys.path.insert(0, str(source))
    from quant_research_backtest_service.cli import dispatch
    if args.archived:
        from legacy_service import historical_read
        response = historical_read(root, 'result', args.run_id)
    else:
        response = dispatch(argparse.Namespace(action="result", run_id=args.run_id, url=f"http://127.0.0.1:{settings['port']}"))
    print(json.dumps(verified_result(root, response, args, live_settings=settings)))


def verified_result(root, response, args, *, live_settings=None):
    from quant_research.adapters.central import CentralStore
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.protocol import verify_attestation
    claims = response["manifest"]
    settings, plan = approved_release(root, claims["build_sha256"], claims["plan_sha256"], args.trial_id,
                                      args.definition_sha256, claimed_key=claims.get("key_id"))
    archive_root = settings["archive_root"]
    if (live_settings and 'rust_engineering_root_identity' in settings
            and 'rust_engineering_root_identity' in live_settings
            and live_settings['store_prefix'] == settings['store_prefix']
            and live_settings['environment'] == settings['environment']
            and archive_root != live_settings['archive_root'] and not Path(archive_root).is_dir()):
        # An in-place queue migration can retire the historical NAS share name.
        # Keep the original plan/build and verify every byte at the active queue's root.
        archive_root = live_settings['archive_root']
    # Some original signed plans predate the NAS share move. Resolve only the
    # registered relative location; all plan, signature and object checks still run.
    old_share = Path('//FNOS/backtesting_archive')
    registered = Path(archive_root)
    if registered.is_relative_to(old_share) and not registered.is_dir():
        relocated = Path('//FNOS/quant/backtesting_archive') / registered.relative_to(old_share)
        if relocated.is_dir():
            archive_root = str(relocated)
    archive = CentralStore(prefix=settings["store_prefix"], archive_root=archive_root)

    resolved = {}

    def resolve_expected(sizes):
        paths = archive.resolve_many(sizes, expected_sizes=sizes, io_workers=4)
        if args.tables:
            resolved.update(paths)
        return paths

    if 'rust_engineering_root_identity' in settings:
        from quant_research_backtest_service.protocol import receipt_authority
        # /result returns only the completed record for this run and instance.
        same_queue = live_settings and live_settings['store_prefix'] == settings['store_prefix']
        job = {'run_id': args.run_id, 'state': 'succeeded', 'attestation': response} if same_queue else None
        authority = receipt_authority(settings, archive, job=job)
    else:
        authority = {settings['key_id']: settings['public_key_hex']}
    from contextlib import nullcontext
    read_clock = nullcontext()
    if 'rust_engineering_root_identity' in settings:
        from quant_research.adapters.order_timing import task_timer, stage, link_job, client_setup
        timer = task_timer(plan['task_id'], plan['lane'], args.trial_id)
        client_setup(timer, 'order_readback_setup', getattr(args, 'clock_start', None))
        if live_settings and live_settings['store_prefix'] == settings['store_prefix']:
            link_job(timer, root, args.run_id)
        read_clock = stage(timer, 'order_readback', service_run_id=args.run_id)
    with read_clock:
        manifest = verify_attestation(response, authority,
            environment=settings["environment"], trial_id=args.trial_id, definition_sha256=args.definition_sha256,
            task_id=plan["task_id"], lane=plan["lane"], plan_revision=plan["plan_revision"],
            expected_accounts=plan["accounts"], resolve_many=archive.resolve_many, build_sha256=settings["build_sha256"],
            run_id=args.run_id, plan_sha256=canonical_hash(plan), resolve_expected=resolve_expected)
    result = verification_summary(manifest)
    if getattr(args, "include_plan", False):
        result["verified_plan"] = plan
    if args.tables:
        result["accounts"] = [
            {**{key: account[key] for key in ("role", "cohort", "scenario", "computation_id")},
             "tables": [{"name": Path(ref["path"]).name, "path": str(resolved[ref["sha256"]]),
                         "sha256": ref["sha256"], "bytes": ref["bytes"]}
                        for ref in account["evidence"] if ref["path"].endswith(".parquet")]}
            for account in manifest["accounts"]
        ]
    return result


def verification_summary(manifest):
    qualification = manifest['evaluation'].get('qualification')
    formation = {key: qualification[key] for key in ("formation_authenticated", "limitations")
                 if isinstance(qualification, dict) and "formation_authenticated" in qualification and key in qualification}
    return {**formation, "run_id": manifest["run_id"], "trial_id": manifest["trial_id"], "scope": manifest["environment"],
              "build_sha256": manifest["build_sha256"], "artifact": manifest["artifact_ref"],
              "verified_accounts": len(manifest["accounts"]), "qualification": qualification,
              "stress_reference": manifest["evaluation"].get("stress_reference", {"status": "not_recorded"}),
              "qualification_source": ("registered_manifest" if manifest["schema"] == "qr-backtest-result-v2" else "signed_manifest") if qualification is not None else "absent_from_older_manifest"}


if __name__ == "__main__":
    main()
