"""Archive the installed code and approved plan bytes used by an engineering comparison."""
import argparse
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings = json.loads((release / "installation.json").read_bytes())
    if settings["environment"] != "engineering":
        parser.error("Only local engineering installations can be archived here")
    destination = args.destination.resolve()
    archive = Path(settings["archive_root"]).resolve(strict=True)
    if not destination.is_relative_to(archive.parent) or destination.suffix != ".zip":
        parser.error("Choose a new ZIP path under the engineering evidence directory")
    sys.path.insert(0, str(release / "src"))
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash
    from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, plan_filename
    from quant_research_backtest_service.worker import runtime_build_sha256

    if runtime_build_sha256() != settings["build_sha256"]:
        raise ValueError("Installed source or dependency metadata changed")
    paths = sorted(p for p in (release / "src").rglob("*") if p.suffix in (".py", ".json") and p.is_file())
    paths.extend(release / name for name in ("host.py", "hidden_task_runner.py"))
    plans = sorted((release / "plans").glob("*.json"))
    studies = sorted((release / "plans" / "prepared-dividend").glob("*.json"))
    destination.parent.mkdir(exist_ok=True, parents=True)
    hashes = {}
    plan_count = len(plans)
    with ZipFile(destination, mode="x") as bundle:
        def add(name, content):
            entry = ZipInfo(name)
            entry.compress_type = ZIP_DEFLATED
            bundle.writestr(entry, content)
            hashes[name] = sha256(content).hexdigest()

        for path in paths + plans + studies:
            if not path.resolve(strict=True).is_relative_to(release):
                raise ValueError("Release source escapes the installed directory")
            data = path.read_bytes()
            if path.parent == release / "plans":
                plan = json.loads(data)
                PlanRegistry([plan])
                if path.name != plan_filename(plan["trial_id"], plan["definition_sha256"]) or plan["build_sha256"] != settings["build_sha256"]:
                    raise ValueError("Registered plan filename or build differs")
            if path in studies:
                from quant_research_backtest_service.protocol import read_dividend_study
                prepared = read_dividend_study(path)["plans"]
                if any(plan["build_sha256"] != settings["build_sha256"] for plan in prepared):
                    raise ValueError("Prepared dividend study build differs")
                plan_count += len(prepared)
            add(path.relative_to(release).as_posix(), data)
        descriptor = {key: settings[key] for key in ("environment", "build_sha256", "key_id", "public_key_hex", "parent_commit")}
        descriptor.update(python=sys.version, packages={name: metadata.version(name) for name in
            ("numpy", "pandas", "pyarrow", "scipy", "PyMySQL", "cryptography")}, plans=plan_count, files=dict(hashes))
        add("release-manifest.json", canonical_bytes(descriptor))
    digest = file_hash(destination)
    store = CentralStore(prefix=settings["store_prefix"], archive_root=archive)
    obj = store.stage_object(destination, expected=digest)
    store.register_objects([obj])
    with ZipFile(store.resolve(digest)) as restored:
        if set(restored.namelist()) != set(hashes) or any(sha256(restored.read(name)).hexdigest() != h for name, h in hashes.items()):
            raise ValueError("Archived release member set or content changed")
    print(json.dumps({"build_sha256": settings["build_sha256"], "plans": plan_count, "artifact": obj}))


if __name__ == "__main__":
    main()
