"""Exercise an isolated Rust engineering install with no financial runner.

The short-lived loopback server uses a synthetic token and signing key; neither
is printed or archived. No existing service or queue is stopped or altered.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from quant_research.adapters.central import CentralStore


def ref(path):
    data = Path(path).read_bytes()
    return {"path":str(path), "sha256":hashlib.sha256(data).hexdigest(), "bytes":len(data)}


def save(path, value):
    with Path(path).open("x", encoding="utf8", newline="\n") as out:
        json.dump(value, out, ensure_ascii=False, sort_keys=True, indent=2)
        out.write("\n")


def command(argv, env, label, folder):
    proc = subprocess.run(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    (folder / (label + ".stdout.log")).write_bytes(proc.stdout)
    (folder / (label + ".stderr.log")).write_bytes(proc.stderr)
    return proc


def response(url, token=None, data=None):
    headers = {"Content-Type":"application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, data=data, headers=headers)
    try:
        with urlopen(request, timeout=3) as result:
            return result.status,json.loads(result.read())
    except HTTPError as error:
        return error.code,json.loads(error.read())


def main():
    started = time.monotonic()
    engineering = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
    root = engineering / "service-rust-20261205"
    assert root.is_dir()
    work = root / "runs"
    work.mkdir(exist_ok=True)
    prefix = "qr_bt_eng_rust_service_"
    store = CentralStore(prefix=prefix, archive_root=root)
    with store.connection() as con,con.cursor() as cur:
        cur.execute("SHOW TABLES")
        assert not [row[0] for row in cur.fetchall() if row[0].startswith(prefix)]
    release = Path(r"D:/cleanup") / ("rust-engineering-smoke-" + uuid.uuid4().hex)
    release.mkdir(exist_ok=False)
    executable = release / "qr-backtest.exe"
    shutil.copyfile(os.environ["QR_RUST_SMOKE_BINARY"], executable)
    build = ref(executable)["sha256"]
    seed = secrets.token_bytes(32)
    signer = Ed25519PrivateKey.from_private_bytes(seed)
    public = signer.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    keyfile = release / "test-signing-key.txt"
    keyfile.write_text(seed.hex(), encoding="ascii")
    token = secrets.token_urlsafe(32)
    tokenfile = release / "client.token"
    tokenfile.write_text(token, encoding="ascii")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    plan = {"schema":"qr-backtest-plan-v1","trial_id":"engineering-smoke-aer", "task_id":"engineering-smoke",
            "lane":"adaptive_etf_rotation","definition_sha256":"a"*64,"plan_revision":"b"*64,
            "build_sha256":build,"principals":["research"],"runner":"aer_reconstruction","execution":{},
            "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal"}],"disclosure":"owner"}
    config = {"schema":"qr-backtest-service-v1","environment":"engineering","store_prefix":prefix,
              "plans":[plan],"tokens":{"research":hashlib.sha256(token.encode("ascii")).hexdigest()}}
    install = {"schema":1,"environment":"engineering","store_prefix":prefix,"archive_root":str(root),
               "work_root":str(work),"build_sha256":build,"port":port,"key_id":"engineering-smoke",
               "key_file":str(keyfile),"public_key_hex":public,
               "rust_engineering_root_identity":{"volume_serial":3896539581,"file_index":6688446}}
    config_path = release / "config.json"
    save(config_path,config)
    save(release / "installation.json",install)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[3] / "src")
    proc = None
    try:
        init = command([str(executable),"initialize",str(config_path)],env,"initialize",release)
        assert init.returncode == 0, init.stderr.decode("utf8",errors="replace")
        idle = command([str(executable),"worker-once",str(config_path),str(release)],env,"worker-once",release)
        assert idle.returncode == 0 and json.loads(idle.stdout)["state"] == "idle"
        server_out = (release / "server.stdout.log").open("xb")
        server_err = (release / "server.stderr.log").open("xb")
        try:
            proc = subprocess.Popen([str(executable),"serve",str(config_path),str(port)],env=env,
                stdout=server_out,stderr=server_err,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            url = f"http://127.0.0.1:{port}"
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("isolated server exited")
                try:
                    unauth = response(url + "/runs/" + "0"*32)
                    break
                except URLError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("isolated server did not start")
            assert unauth[0] == 401
            missing = response(url + "/runs/" + "0"*32,token)
            assert missing[0] == 404 and missing[1]["error"] == "run_not_available"
            client_env = dict(env, QR_BACKTEST_URL=url, QR_BACKTEST_TOKEN_FILE=str(tokenfile))
            client_env.pop("QR_BACKTEST_TOKEN",None)
            client = command([sys.executable,"-s","-B","-m","quant_research.cli","backtest","submit",
                "--trial-id",plan["trial_id"],"--definition-sha256",plan["definition_sha256"],
                "--idempotency-key","engineering-smoke"],client_env,"legacy-client",release)
            assert client.returncode != 0
            error = json.loads(client.stderr.decode("utf8"))
            assert error == {"error":"runner_not_migrated","status":503}
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
            server_out.close()
            server_err.close()
        with store.connection() as con,con.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {prefix}backtest_job WHERE environment=%s",("engineering",))
            assert cur.fetchone()[0] == 0
        evidence = {"schema":"qr-rust-engineering-smoke-v1","status":"passed","environment":"engineering",
                    "build_sha256":build,"archive_root":str(root),"store_prefix":prefix,
                    "checks":{"initialize":"passed","worker_idle":"passed","unauthenticated":unauth[0],
                              "missing_run":missing[0],"old_client_unready_runner":error,"queued_jobs":0},
                    "scope":"isolated normal startup; no financial work, signature, cutover or recovery",
                    "wall_seconds":time.monotonic()-started}
        proof = engineering / "proofs" / ("rust-engineering-smoke-" + uuid.uuid4().hex + ".json")
        save(proof,evidence)
        archive = CentralStore(prefix="qr_bt_eng_rust_mig_",archive_root=engineering)
        files = [proof,executable,config_path,release / "installation.json",Path(__file__).resolve()]
        files += list(release.glob("*.log"))
        refs = [ref(path) for path in files]
        archive.archive_evidence([{"path":item["path"],"sha256":item["sha256"]} for item in refs],release)
        for item in refs:
            checked = ref(archive.resolve(item["sha256"]))
            assert checked["sha256"] == item["sha256"] and checked["bytes"] == item["bytes"]
        print("engineering smoke passed", "proof_sha256",ref(proof)["sha256"],"build_sha256",build)
    finally:
        keyfile.unlink(missing_ok=True)
        tokenfile.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
