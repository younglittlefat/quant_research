from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service import dividend_preparation
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.api import BacktestAPI
from quant_research_backtest_service.dividend_core_satellite import FIRST_STUDY, LANE, RUNNER, V2, matrix, validate_definition
from quant_research_backtest_service.protocol import (
    PLAN_SCHEMA, PlanRegistry, ServiceError, canonical_bytes, dividend_study_file, plan_filename, read_dividend_study,
)
from test_backtest_service import ArchiveFixture, QueueFixture, TEST_BUILD, TOKEN


ROOT = Path(__file__).resolve().parents[1]
STUDY = "dividend-income-preparation-fixture"
RAW = canonical_bytes({"schema": V2, "study_id": STUDY, "core_weight": "0.75",
                       "candidates": {"RANK01": "relative_total_return_126",
                                      "TREND02": "total_return_trend_10_months"}})
OTHER = "b" * 32


def _ops_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "ops/backtest_service" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def sample(tmp_path):
    release = tmp_path / "release"
    plans = release / "plans"
    plans.mkdir(parents=True)
    archive = tmp_path / "archive"
    archive.mkdir()
    store = ArchiveFixture(archive)
    original = (ROOT / "reports/dividend-core-satellite-20261201/definition.json").read_bytes()
    definition = validate_definition(json.loads(original))
    reference = archive_approved_bytes(store, original)
    execution = {"definition_ref": reference, "candidate": "DCS01",
                 "sources": {name: {"sha256": digest, "bytes": 1}
                             for name, digest in definition["source_sha256"].items()}}
    template = dict(schema=PLAN_SCHEMA, trial_id=f"{FIRST_STUDY}:DCS01", task_id=FIRST_STUDY, lane=LANE,
                    runner=RUNNER, definition_sha256=canonical_hash(
                        {"definition_sha256": reference["sha256"], "candidate": "DCS01"}),
                    plan_revision=canonical_hash(execution), execution=execution, build_sha256=TEST_BUILD,
                    disclosure="restricted", principals=["research", "other"], accounts=matrix(definition))
    template_path = plans / plan_filename(template["trial_id"], template["definition_sha256"])
    template_path.write_bytes(canonical_bytes(template))
    settings = {"environment": "engineering", "plan_dir": str(plans),
                "tokens": {"research": sha256(TOKEN.encode()).hexdigest(), "other": sha256(OTHER.encode()).hexdigest()},
                "dividend_prepare": {key: template[key] for key in ("trial_id", "definition_sha256")}}
    settings["dividend_prepare"].update(plan_sha256=canonical_hash(template), principals=["research"])
    registry = PlanRegistry([], plan_dir=plans)
    return release, store, settings, registry, template


def _request(api, raw=RAW, token=TOKEN):
    return api.dispatch("POST", "/dividend-plans", "Bearer " + token, raw)


def test_preparation_inherits_template_and_preserves_exact_bytes(sample):
    release, store, settings, registry, template = sample
    jobs = QueueFixture()
    off = BacktestAPI(jobs, registry, settings["tokens"])
    with pytest.raises(ServiceError, match="run_not_available"):
        _request(off)
    prepare = dividend_preparation.DividendPreparation(settings, registry, store, TEST_BUILD)
    api = BacktestAPI(jobs, registry, settings["tokens"], prepare_dividend=prepare)
    with pytest.raises(ServiceError, match="run_not_available"):
        _request(api, token=OTHER)
    with pytest.raises(ServiceError, match="authentication_required"):
        _request(api, token="wrong")
    with pytest.raises(ServiceError, match="invalid_dividend_variant_fields"):
        _request(api, RAW[:-1] + b',"source":{}}')
    with pytest.raises(ServiceError, match="duplicate_json_field"):
        _request(api, RAW[:-1] + b',"core_weight":"0.80"}')
    with pytest.raises(ServiceError, match="dividend_prepare_requires_v2"):
        _request(api, store.resolve(template["execution"]["definition_ref"]["sha256"]).read_bytes())

    raw = b"\n  " + RAW + b"\r\n"
    status, prepared = _request(api, raw)
    assert status == 200 and len(prepared["plans"]) == 2
    assert jobs.job is None
    assert _request(api, raw) == (200, prepared)
    with pytest.raises(ServiceError, match="dividend_study_conflict") as raised:
        _request(api, RAW)
    assert raised.value.status == 409
    assert store.resolve(prepared["definition_ref"]["sha256"]).read_bytes() == raw
    assert prepared["template_plan_sha256"] == canonical_hash(template)
    for entry in prepared["plans"]:
        plan = registry.get(entry["trial_id"], entry["definition_sha256"], "research")
        assert canonical_hash(plan) == entry["plan_sha256"]
        for key in ("accounts", "principals", "disclosure", "runner", "lane", "build_sha256"):
            assert plan[key] == template[key]
        assert plan["execution"]["sources"] == template["execution"]["sources"]
        assert plan["execution"]["template_plan_sha256"] == prepared["template_plan_sha256"]
        assert plan["execution"]["definition_ref"] == prepared["definition_ref"]

    trial = prepared["plans"][0]
    submission = canonical_bytes({key: trial[key] for key in ("trial_id", "definition_sha256")} |
                                 {"idempotency_key": "prepared-queue-key"})
    status, _ = api.dispatch("POST", "/runs", "Bearer " + TOKEN, submission)
    assert status == 202 and jobs.job["plan_sha256"] == trial["plan_sha256"]
    release_file = release / "installation.json"
    verify = _ops_module("verify")
    release_file.write_bytes(canonical_bytes({"build_sha256": TEST_BUILD, "environment": "engineering"}))
    _, plan = verify.approved_release(release, TEST_BUILD, trial["plan_sha256"], trial["trial_id"],
                                     trial["definition_sha256"])
    assert plan["task_id"] == STUDY


def test_preparation_rejects_unpinned_template(sample):
    _, store, settings, registry, _ = sample
    settings["dividend_prepare"]["plan_sha256"] = "0" * 64
    with pytest.raises(ServiceError, match="dividend_prepare_template_differs"):
        dividend_preparation.DividendPreparation(settings, registry, store, TEST_BUILD)


def test_research_cli_posts_raw_definition_bytes(tmp_path, monkeypatch):
    from quant_research_backtest_service import cli

    raw = b"\n" + RAW + b"\r\n"
    path = tmp_path / "definition.json"
    path.write_bytes(raw)
    monkeypatch.setenv("QR_BACKTEST_TOKEN", TOKEN)

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self):
            return b'{"plans":[]}'

    def open_request(request, timeout):
        assert request.get_method() == "POST"
        assert request.full_url == "http://127.0.0.1:8765/dividend-plans"
        assert request.get_header("Content-type") == "application/json"
        assert request.data == raw
        return Response()

    monkeypatch.setattr(cli, "build_opener", lambda _: SimpleNamespace(open=open_request))
    assert cli.dispatch(SimpleNamespace(action="prepare-dividend", definition=path,
                                        url="http://127.0.0.1:8765")) == {"plans": []}


def test_preparation_conflicts_are_atomic_and_publish_failure_is_recoverable(sample, monkeypatch):
    release, store, settings, registry, _ = sample
    prepare = dividend_preparation.DividendPreparation(settings, registry, store, TEST_BUILD)
    publish = dividend_preparation.publish_once

    def disconnected(*args):
        raise OSError("fixture publication interruption")

    monkeypatch.setattr(dividend_preparation, "publish_once", disconnected)
    with pytest.raises(OSError, match="fixture publication interruption"):
        prepare(RAW, "research")
    path = dividend_study_file(release / "plans", STUDY)
    assert not path.exists()
    monkeypatch.setattr(dividend_preparation, "publish_once", publish)

    def race(raw):
        try:
            return prepare(raw, "research")
        except ServiceError as exc:
            assert exc.status == 409
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(race, (RAW, RAW + b"\n")))
    assert sum(response is not None for response in responses) == 1
    assert len(read_dividend_study(path)["plans"]) == 2


def test_prepared_plans_can_be_listed_archived_and_reopened(sample, capsys, monkeypatch):
    release, store, settings, registry, _ = sample
    prepare = dividend_preparation.DividendPreparation(settings, registry, store, TEST_BUILD)
    expected = prepare(RAW, "research")
    study = dividend_study_file(release / "plans", STUDY)
    archive = store.archive_root
    (release / "installation.json").write_bytes(canonical_bytes(
        {"build_sha256": TEST_BUILD, "environment": "engineering", "store_prefix": "qr_fixture_",
         "key_id": "fixture-key", "public_key_hex": "1" * 64, "parent_commit": "2" * 40,
         "archive_root": str(archive)}))
    for name in ("host.py", "hidden_task_runner.py"):
        (release / name).write_text("# fixture", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["plans.py", str(release), "--lane", LANE])
    _ops_module("plans").main()
    listed = json.loads(capsys.readouterr().out)
    assert {row["trial_id"] for row in listed} == {f"{FIRST_STUDY}:DCS01", *(row["trial_id"] for row in expected["plans"])}

    monkeypatch.setattr("quant_research_backtest_service.worker.runtime_build_sha256", lambda: TEST_BUILD)
    monkeypatch.setattr("quant_research.adapters.central.CentralStore", lambda **_: store)
    dest = archive / "frozen.zip"
    monkeypatch.setattr(sys, "argv", ["freeze_release.py", str(release), str(dest)])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    _ops_module("freeze_release").main()
    descriptor = json.loads(capsys.readouterr().out)
    assert descriptor["plans"] == 3
    member = study.relative_to(release).as_posix()
    reopened = release.parent / "reopened"
    with ZipFile(dest) as bundle:
        assert bundle.read(member) == study.read_bytes()
        bundle.extractall(reopened)
    restored = PlanRegistry([], plan_dir=reopened / "plans")
    for plan in expected["plans"]:
        assert canonical_hash(restored.get(plan["trial_id"], plan["definition_sha256"], "research")) == plan["plan_sha256"]
