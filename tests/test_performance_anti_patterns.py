"""Counterexamples for workstation headroom, service polling and LOEO screening."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from unittest.mock import Mock

import numpy as np
import pytest

from ops.backtest_service import service_client
from quant_research.core.evaluation import metrics
from quant_research.core.lookahead_diagnostics import c1_trigger_census, select_critical_loeo_events


def test_persistent_http_client_avoids_powershell(tmp_path, monkeypatch):
    requests = []
    connections = []
    run = "1" * 32
    definition = "a" * 64

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            super().setup()
            connections.append(self.connection)

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/order-plans":
                assert data["accounts"][0]["input_id"] in data["inputs"]
                self.reply({"trial_id": data["trial_id"], "definition_sha256": definition})
            elif self.path == "/runs":
                assert data["definition_sha256"] == definition
                self.reply({"run_id": run, "state": "queued"})
            else:
                self.send_error(404)

        def do_GET(self):
            self.reply({"manifest": {"run_id": run}} if self.path.endswith("/result")
                       else {"state": "succeeded", "run_id": run})

        def reply(self, value):
            requests.append((self.path, self.headers["Authorization"]))
            body = json.dumps(value).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    auth = tmp_path / "client.token"
    auth.write_text("x" * 32)
    settings = {"port": server.server_port, "rust_engineering_root_identity": "fixture",
                "client_token_file": str(auth), "build_sha256": "b" * 64}
    (tmp_path / "installation.json").write_text(json.dumps(settings))
    (tmp_path / "qr-backtest.exe").touch()
    (tmp_path / "input.json").write_text('{"sessions":[]}')
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"trial_id": "trial", "task_id": "task", "lane": "trend_following",
        "accounts": [{"role": "candidate", "cohort": "continuous", "scenario": "normal",
                      "input_file": "input.json", "orders": []}]}))
    spawn = Mock(side_effect=AssertionError("Unexpected subprocess"))
    monkeypatch.setattr("subprocess.run", spawn)
    monkeypatch.delenv("QR_BACKTEST_EXPECT_SUBMIT_BUILD", raising=False)
    verifier = Mock(return_value={"verified_accounts": 1})
    monkeypatch.setattr(service_client, "verified_result", verifier)
    try:
        with service_client.ServiceClient(tmp_path) as client:
            assert client.submit_and_wait_batch([spec], tables=True) == [{"verified_accounts": 1}]
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
    assert len(connections) == 1
    assert requests == [(path, "Bearer " + "x" * 32) for path in
                        ("/order-plans", "/runs", f"/runs/{run}", f"/runs/{run}/result")]
    root, result, args = verifier.call_args.args
    assert (root, result, args.trial_id, args.definition_sha256, args.tables) == (
        tmp_path, {"manifest": {"run_id": run}}, "trial", definition, True)
    assert verifier.call_args.kwargs["live_settings"] == settings
    spawn.assert_not_called()


def test_adaptive_backoff_completes_fast_job_in_under_point_six_seconds():
    sleeps = []
    client = Mock()
    client.status.side_effect = lambda _: {"state": "queued" if sum(sleeps) < .15 else "succeeded"}
    poll = service_client.ServiceClient.poll_until_done
    assert poll(client, "run", clock=lambda: sum(sleeps), sleep=sleeps.append)["state"] == "succeeded"
    assert sum(sleeps) == .2 and 4 - sum(sleeps) > 3.5
    sleeps.clear()
    client.status.side_effect = lambda _: {"state": "queued"}
    with pytest.raises(TimeoutError):
        poll(client, "run", timeout=5, clock=lambda: sum(sleeps), sleep=sleeps.append)
    assert sleeps == pytest.approx([.2, .4, .8, 1.5, 2., .1])


def test_pipeline_submits_all_eight_cohorts_before_polling():
    events = []
    client = Mock()
    client.prepare_orders.side_effect = lambda i: {"trial_id": str(i), "definition_sha256": str(i)}
    def submit(plan):
        events.append(("submit", plan["trial_id"]))
        return {"run_id": plan["trial_id"]}
    client.submit.side_effect = submit
    client.poll_until_done.side_effect = lambda run: events.append(("poll", run))
    client.verify.side_effect = lambda run, *_args, **_kw: run
    results = service_client.ServiceClient.submit_and_wait_batch(client, range(8))
    runs = list(map(str, range(8)))
    assert events == [(action, run) for action in ("submit", "poll") for run in runs]
    assert results == runs

    client.poll_until_done.side_effect = [RuntimeError("verification_failed"), {"state": "succeeded"}]
    client.verify.reset_mock()
    with pytest.raises(RuntimeError, match="Verified 1 of 2"):
        service_client.ServiceClient.submit_and_wait_batch(client, range(2))
    client.verify.assert_called_once_with("1", "1", "1", tables=False)


def test_c1_shortlist_keeps_worst_return_and_drawdown_from_49_events():
    candidate = np.zeros(98)
    candidate[[0, 49, 50, 51, 80]] = [1., -.20, .20, -.35, .04]
    base = np.zeros(98)
    census = c1_trigger_census(candidate, base, triggers=np.tile([1, 0], 49))
    selected = select_critical_loeo_events(census)
    assert len(census["events"]) == 49 and len(selected) == 3
    expected = []
    for i in range(0, 98, 2):
        removed = candidate.copy()
        removed[i] = base[i]
        expected.append(metrics(removed))
    worst_return = min(range(49), key=lambda i: expected[i]["total_return"])
    worst_drawdown = min(range(49), key=lambda i: expected[i]["max_drawdown"])
    assert worst_return != worst_drawdown
    assert [e["start"] for e in selected] == [str(worst_return*2), str(worst_drawdown*2), "80"]
    assert selected[1]["leave_one_out_max_drawdown"] == expected[worst_drawdown]["max_drawdown"]
    assert select_critical_loeo_events(census, top_k=1) == selected[:1]
    assert select_critical_loeo_events(census, top_k=0) == []

def test_cached_benchmark_refs_are_read_once_and_mutation_is_private(tmp_path):
    from quant_research.adapters.readback import FrozenReadback, prefetch_refs
    import pandas as pd
    from hashlib import sha256
    from threading import Lock

    table = tmp_path / "nav.parquet"
    pd.DataFrame({"date": [1, 2], "nav": [10, 11]}).to_parquet(table)
    ref = {"sha256": sha256(table.read_bytes()).hexdigest(), "path": str(table)}
    count = 0
    lock = Lock()

    def resolve(ref):
        nonlocal count
        with lock:
            count += 1
        return ref["path"]

    reader = FrozenReadback(resolve)
    futures = prefetch_refs(reader.table, [ref] * 139, max_workers=12)
    assert futures[ref["sha256"]].result().num_rows == 2
    first = reader.market_panel(ref, date_column="date", start=1, end=1)
    first.loc[0, "nav"] = 0
    assert reader.market_panel(ref, date_column="date", start=1, end=1).nav.tolist() == [10]
    assert count == 1


def test_batch_c3_shares_draws_and_reproduces_scalar_results(monkeypatch):
    from quant_research.core import lookahead_diagnostics as d
    import pandas as pd

    rng = np.random.default_rng(42)
    base = pd.Series(rng.normal(0, .01, 101))
    values = {i: base + rng.normal(0, .001, len(base)) for i in range(12)}
    expected = {i: d.c3_margin_and_stress(x, base, resamples=65) for i, x in values.items()}
    calls = []
    original = d._bootstrap_indices

    def counted(*args):
        calls.append(args)
        yield from original(*args)

    monkeypatch.setattr(d, "_bootstrap_indices", counted)
    assert d.c3_margin_and_stress_batch(values, base, resamples=65) == expected
    assert len(calls) == 1

def test_verified_pack_reuses_one_index_and_rechecks_modified_local_copy(tmp_path, monkeypatch):
    from hashlib import sha256
    import sqlite3
    from quant_research.adapters import cas_pack
    raw = b"shared NAV object"
    digest = sha256(raw).hexdigest()
    packs = tmp_path / "quant_research/objects/packs"
    packs.mkdir(parents=True)
    (packs / "pack.tar").write_bytes(raw)
    index = packs / "index.sqlite"
    conn = sqlite3.connect(index)
    conn.execute("CREATE TABLE pack_object (sha256 TEXT, pack_name TEXT, data_offset INTEGER, byte_size INTEGER)")
    conn.execute("INSERT INTO pack_object VALUES (?, 'pack.tar', 0, ?)", (digest, len(raw)))
    conn.commit()
    conn.close()
    monkeypatch.setenv("QR_PACK_CACHE_DIR", str(tmp_path / "local"))
    connect = Mock(wraps=sqlite3.connect)
    monkeypatch.setattr(cas_pack.sqlite3, "connect", connect)
    try:
        cached = cas_pack.resolve_packed_object(tmp_path, digest)
        assert cas_pack.resolve_packed_object(tmp_path, digest) == cached
        assert cas_pack.cached_packed_path(tmp_path / "different-store", digest) is None
        cached.write_bytes(b"corrupt")
        assert cas_pack.cached_packed_path(tmp_path, digest) is None
        assert cas_pack.resolve_packed_object(tmp_path, digest).read_bytes() == raw
        assert connect.call_count == 1
    finally:
        cas_pack._indexes.pop(index)[1].close()

def test_c3_batch_is_faster_than_replaying_each_draw_stream():
    from time import perf_counter
    from quant_research.core.lookahead_diagnostics import c3_margin_and_stress, c3_margin_and_stress_batch

    rng = np.random.default_rng(81)
    base = rng.normal(0, .005, 1200)
    candidates = {key: base + rng.normal(0, .001, len(base)) for key in range(64)}
    started = perf_counter()
    expected = {key: c3_margin_and_stress(cand, base, resamples=400) for key, cand in candidates.items()}
    scalar_seconds = perf_counter() - started
    started = perf_counter()
    result = c3_margin_and_stress_batch(candidates, base, resamples=400)
    batch_seconds = perf_counter() - started
    assert result == expected
    assert batch_seconds < scalar_seconds


def test_cached_json_returns_private_values_and_respects_each_read_limit(tmp_path):
    from hashlib import sha256
    from quant_research.adapters.readback import FrozenReadback

    raw = b'{"nested":[1,2]}'
    path = tmp_path / "frozen.json"
    path.write_bytes(raw)
    resolve = Mock(return_value=path)
    reader = FrozenReadback(resolve)
    ref = {"sha256": sha256(raw).hexdigest()}
    reader.json(ref)["nested"].append(3)
    assert reader.json(ref) == {"nested": [1, 2]}
    with pytest.raises(ValueError, match="bounded"):
        reader.json(ref, max_bytes=len(raw)-1)
    assert resolve.call_count == 1
