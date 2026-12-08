"""Persistent local client for the installed four-lane Rust service.

Use with ServiceClient() as client, then client.submit_and_wait_batch(spec_paths).
Dictionary specs resolve input files relative to the working directory.
"""
from argparse import Namespace
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import os
from pathlib import Path
import time

from quant_research.adapters.order_timing import link_job, stage, task_timer
from quant_research_backtest_service.daily import RUST_LANES, client_token_path, daily_release
from quant_research_backtest_service.protocol import (
    ServiceError, canonical_bytes, parse_json, run_id_valid, token,
)
from ops.backtest_service.submit_orders import plan_request, validate_spec
from ops.backtest_service.verify import verified_result


class ServiceClient:
    def __init__(self, release=None, *, request_timeout=600):
        self.release = daily_release() if release is None else Path(release).resolve(strict=True)
        self.settings = parse_json((self.release / "installation.json").read_bytes())
        if not (self.release / "qr-backtest.exe").is_file() or "rust_engineering_root_identity" not in self.settings:
            raise ValueError("Expected an installed Rust engineering service")
        pinned = os.environ.get("QR_BACKTEST_EXPECT_SUBMIT_BUILD")
        if pinned and self.settings["build_sha256"] != pinned:
            raise ValueError("Installed Rust build differs from the pinned submission release")
        auth = client_token_path(self.settings).read_text("ascii").strip()
        self._headers = {"Authorization": "Bearer " + auth, "Content-Type": "application/json"}
        self._connection = HTTPConnection("127.0.0.1", self.settings["port"], timeout=request_timeout)

    def __enter__(self):
        return self

    def close(self):
        self._connection.close()

    def __exit__(self, *_):
        self.close()

    def _request(self, path, value=None):
        try:
            self._connection.request("POST" if value is not None else "GET", path,
                                     canonical_bytes(value) if value is not None else None, self._headers)
            response = self._connection.getresponse()
            raw = response.read()
        except (OSError, HTTPException):
            self.close()
            raise
        if response.status >= 300:
            try:
                error = parse_json(raw).get("error")
            except (ValueError, AttributeError):
                error = None
            raise ServiceError(error if token(error) else "service_http_error", response.status)
        return parse_json(raw)

    def prepare_orders(self, spec):
        path = Path(".") if isinstance(spec, dict) else Path(spec)
        if not isinstance(spec, dict):
            spec = parse_json(path.read_bytes())
        validate_spec(spec)
        if spec["lane"] not in RUST_LANES:
            raise ValueError("Expected a four-lane order spec")
        timer = task_timer(spec["task_id"], spec["lane"], spec["trial_id"])
        with stage(timer, "order_register"):
            plan = self._request("/order-plans", plan_request(spec, path))
        return {**plan, "task_id": spec["task_id"], "lane": spec["lane"]}

    def submit(self, plan, *, idempotency_key=None):
        identity = [plan["trial_id"], plan["definition_sha256"], plan["task_id"]]
        key = "orders-" + sha256(canonical_bytes(identity)).hexdigest()
        timer = task_timer(plan["task_id"], plan["lane"], plan["trial_id"])
        with stage(timer, "order_submit"):
            job = self._request("/runs", dict(trial_id=identity[0], definition_sha256=identity[1],
                                              idempotency_key=key if idempotency_key is None else idempotency_key))
            link_job(timer, self.release, job["run_id"])
        return job

    def status(self, run_id):
        if not run_id_valid(run_id):
            raise ValueError("Invalid run ID")
        return self._request(f"/runs/{run_id}")

    def verify(self, run_id, trial_id, definition_sha256, *, tables=False, include_plan=False):
        if not run_id_valid(run_id):
            raise ValueError("Invalid run ID")
        response = self._request(f"/runs/{run_id}/result")
        args = Namespace(run_id=run_id, trial_id=trial_id, definition_sha256=definition_sha256, tables=tables, include_plan=include_plan)
        return verified_result(self.release, response, args, live_settings=self.settings)

    def poll_until_done(self, run_id, *, timeout=3600, initial_delay=.2, max_delay=2.,
                        clock=time.monotonic, sleep=time.sleep):
        if not 0 < initial_delay <= max_delay or timeout <= 0:
            raise ValueError("Expected positive polling bounds")
        deadline = clock() + timeout
        delay = initial_delay
        while True:
            result = self.status(run_id)
            if result["state"] == "succeeded":
                return result
            if result["state"] not in {"queued", "replaying", "verifying", "sealing"}:
                raise RuntimeError(f"Run {run_id} ended in {result['state']}: {result.get('failure')}")
            remaining = deadline - clock()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for {run_id}")
            sleep(min(delay, remaining))
            delay = min(max_delay, 1.5 if delay < 1.5 < delay * 2 else delay * 2)

    def submit_and_wait_batch(self, specs, *, tables=False, **poll_options):
        """Queue in spec order and verify each successful job, including after a peer fails."""
        jobs = []
        for spec in specs:
            plan = self.prepare_orders(spec)
            job = self.submit(plan)
            jobs.append((job["run_id"], plan["trial_id"], plan["definition_sha256"]))
        verified = []
        failures = {}
        for run, trial, definition in jobs:
            try:
                self.poll_until_done(run, **poll_options)
                verified.append(self.verify(run, trial, definition, tables=tables))
            except (OSError, HTTPException, ValueError, RuntimeError) as exc:
                failures[run] = exc
        if failures:
            detail = ", ".join(f"{run} ({error})" for run, error in failures.items())
            raise RuntimeError(f"Verified {len(verified)} of {len(jobs)} jobs. Failed runs: {detail}") from next(iter(failures.values()))
        return verified
