"""Install a versioned engineering release. Secrets live in the operator's private directory."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
from shutil import copy2
import subprocess
import sys

if __package__:
    from .host import WORKER_THREAD_VARS, worker_environment
else:
    from host import WORKER_THREAD_VARS, worker_environment


def save(path, value):
    with path.open("x", encoding="utf8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("install", type=Path)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--store-prefix", default="qr_bt_eng_", help="Isolated engineering queue and archive catalog")
    parser.add_argument('--worker-hash-seed', type=int, help='Fixed Python startup hash seed for this worker')
    parser.add_argument('--worker-numeric-threads', type=int,
                        help='Set OMP, OpenBLAS, MKL and NumExpr threads for this worker')
    args = parser.parse_args()
    if not re.fullmatch(r"qr_bt_eng_(?:[a-z0-9_]{1,22}_)?", args.store_prefix):
        parser.error("use an engineering table prefix beginning with qr_bt_eng_")
    profile = {}
    if args.worker_hash_seed is not None:
        profile['PYTHONHASHSEED'] = str(args.worker_hash_seed)
    if args.worker_numeric_threads is not None:
        profile.update(dict.fromkeys(WORKER_THREAD_VARS, str(args.worker_numeric_threads)))
    try:
        worker_environment(profile)
    except ValueError as exc:
        parser.error(str(exc))
    state = args.state_root.resolve(strict=True)
    archive = args.archive_root.resolve(strict=True)
    if not str(archive).startswith("\\\\") or not any(p.lower() == "tests" for p in archive.parts):
        parser.error("engineering archive must be a dedicated NAS tests directory")
    install = args.install.resolve()
    install.mkdir(parents=True, exist_ok=False)
    work = archive / "runs"
    work.mkdir(exist_ok=True)
    repo = Path(__file__).resolve().parents[2]
    src = install / "src"
    for name in ("quant_research", "quant_research_signal_runtime", "quant_research_signals", "quant_research_backtest_service"):
        for source in sorted((repo / "src" / name).rglob("*")):
            if source.is_file() and source.suffix in (".py", ".json"):
                dest = src / source.relative_to(repo / "src")
                dest.parent.mkdir(parents=True, exist_ok=True)
                copy2(source, dest)
    copy2(repo / "tools/hidden_task_runner.py", install)
    copy2(Path(__file__).with_name("host.py"), install)
    sys.path.insert(0, str(src))
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from quant_research_backtest_service.worker import runtime_build_sha256
    build = runtime_build_sha256()
    private_key = state / "signing.hex"
    token = state / "client.token"
    for path, generator in ((private_key, lambda: Ed25519PrivateKey.generate().private_bytes_raw().hex()),
                            (token, lambda: secrets.token_urlsafe(48))):
        if not path.exists():
            with path.open("x", encoding="ascii") as stream:
                stream.write(generator())
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(private_key.read_text("ascii").strip()))
    public = key.public_key().public_bytes_raw().hex()
    plans = install / "plans"
    plans.mkdir()
    prefix = args.store_prefix
    save(install / "config.json", {"schema":"qr-backtest-service-v1", "environment":"engineering",
        "store_prefix":prefix, "plans":[], "plan_dir":str(plans),
        "tokens":{"research":sha256(token.read_text("ascii").strip().encode("ascii")).hexdigest()}})
    key_id = "eng-" + sha256(bytes.fromhex(public)).hexdigest()[:16]
    settings = {"schema":1, "environment":"engineering", "store_prefix":prefix,
        "archive_root":str(archive), "work_root":str(work), "port":args.port, "key_id":key_id,
        "key_file":str(private_key), "public_key_hex":public, "build_sha256":build,
        "parent_commit":subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()}
    if profile:
        settings['worker_environment'] = profile
    save(install / "installation.json", settings)
    print(json.dumps({"release":str(install),"build_sha256":build,"port":args.port}))


if __name__ == "__main__":
    main()
