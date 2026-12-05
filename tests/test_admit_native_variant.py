from hashlib import sha256
import json
import sys

import pytest

from engineering.listed_cash_fixture import DEFINITION, fixture_documents
from ops.backtest_service import admit
from quant_research.adapters import central
from quant_research_backtest_service.protocol import (
    ACCOUNT_KEY, PLAN_SCHEMA, PlanRegistry, canonical_bytes, plan_filename,
)
from test_backtest_service import ArchiveFixture


def template(archive):
    definition_sha = sha256(canonical_bytes(DEFINITION)).hexdigest()
    rows = []
    for country, cohort, scenario in (("CN", "CN-annual", "normal"), ("US", "US-annual", "treaty"),
                                     ("US", "US-annual", "non-treaty")):
        definition, history, market = fixture_documents(country, treaty=scenario == "treaty")
        source = {"schema": "qr-listed-cash-native-source-v1", "definition_ref": archive.save_input(definition),
                  "history_ref": archive.save_input(history)}
        market["signal_ref"] = archive.save_input(source)
        rows.append(dict(role="candidate", cohort=cohort, scenario=scenario, input_ref=archive.save_input(market),
                         signal_definition_sha256=definition_sha))
    return dict(schema=PLAN_SCHEMA, trial_id="template", task_id="task", lane="listed_cash",
                definition_sha256=definition_sha, plan_revision="1" * 64, build_sha256="2" * 64,
                principals=["research"], runner="listed_cash_native", disclosure="restricted",
                execution={"schema": "qr-listed-cash-group-v1", "accounts": rows},
                accounts=[{key: row[key] for key in ACCOUNT_KEY} for row in rows])


@pytest.mark.parametrize("shared_client", [False, True])
def test_admits_only_the_variant_and_preserves_every_frozen_market_and_matrix(tmp_path, monkeypatch, capsys, shared_client):
    archive = ArchiveFixture(tmp_path / "archive")
    original = template(archive)
    release = tmp_path / "release"
    directory = release / "plans"
    directory.mkdir(parents=True)
    settings = {"environment": "engineering", "archive_root": str(archive.archive_root),
                "store_prefix": "fixture", "build_sha256": original["build_sha256"]}
    source = release / "src"
    if shared_client:
        source = tmp_path / "client" / "src"
        source.mkdir(parents=True)
        settings["client_release"] = "client"
    (release / "installation.json").write_bytes(canonical_bytes(settings))
    original_path = directory / plan_filename("template", original["definition_sha256"])
    original_path.write_bytes(canonical_bytes(original))
    raw = json.dumps({**DEFINITION, "gross_weight": "0.4"}, indent=2).encode("utf-8")
    path = tmp_path / "definition.json"
    path.write_bytes(raw)
    monkeypatch.setattr(central, "CentralStore", lambda **config: archive)
    monkeypatch.setattr(sys, "argv", ["admit.py", str(release), "native-variant", "--template-trial-id", "template",
                                     "--template-definition-sha256", original["definition_sha256"], "--trial-id", "variant",
                                     "--definition", str(path), "--definition-sha256", sha256(raw).hexdigest()])
    monkeypatch.setattr(sys, "path", list(sys.path))
    admit.main()
    assert sys.path[0] == str(source)
    registered, = json.loads(capsys.readouterr().out)
    admit.main()
    assert json.loads(capsys.readouterr().out) == [registered]
    draft = PlanRegistry([], plan_dir=directory).get("variant", registered["definition_sha256"], "research")
    assert original_path.read_bytes() == canonical_bytes(original)
    assert draft["accounts"] == original["accounts"]
    assert draft["task_id"] == original["task_id"]
    assert draft["principals"] == original["principals"] and draft["disclosure"] == original["disclosure"]
    read = lambda ref: json.loads(archive.resolve(ref["sha256"]).read_bytes())
    proof = read(registered["admission_ref"])
    assert registered["admission_ref"]["sha256"] == draft["plan_revision"]
    assert archive.resolve(proof["submitted_definition_ref"]["sha256"]).read_bytes() == raw
    assert read(proof["template_plan_ref"]) == original
    assert proof["template_plan_ref"]["sha256"] == sha256(canonical_bytes(original)).hexdigest()
    for old, new, refs in zip(original["execution"]["accounts"], draft["execution"]["accounts"],
                              proof["inputs"], strict=True):
        assert refs["original_market_ref"] == old["input_ref"]
        assert refs["variant_market_ref"] == new["input_ref"]
        old_market, new_market = read(old["input_ref"]), read(new["input_ref"])
        old_signal, new_signal = read(old_market.pop("signal_ref")), read(new_market.pop("signal_ref"))
        assert old_market == new_market
        assert old_signal["history_ref"] == new_signal["history_ref"] == refs["signal_history_ref"]
        assert read(new_signal["definition_ref"]) == json.loads(raw)


@pytest.mark.parametrize("changes", ({"targets": []}, {"open_price": "1"}, {"nav": "100"},
                                    {"entrypoint": "operator.py"}, {"mechanism": "another"}, {"lookback_sessions": 252}))
def test_rejects_non_contract_inputs_or_unusable_signal_without_writing(tmp_path, changes):
    archive = ArchiveFixture(tmp_path / "archive")
    original = template(archive)
    raw = canonical_bytes({**DEFINITION, **changes})
    with pytest.raises(ValueError):
        admit.native_variant(original, "variant", raw, sha256(raw).hexdigest(), store=archive,
                             archive_bytes=lambda _: pytest.fail("wrote an archive object for an invalid definition"))


def test_rejects_counted_controls_and_a_wrong_submitted_digest(tmp_path):
    archive = ArchiveFixture(tmp_path / "archive")
    original = template(archive)
    original["execution"]["accounts"][1]["role"] = original["accounts"][1]["role"] = "base:candidate"
    raw = canonical_bytes({**DEFINITION, "gross_weight": "0.6"})
    options = {"store": archive, "archive_bytes": lambda _: pytest.fail("unexpected archive write")}
    with pytest.raises(ValueError, match="digest differs"):
        admit.native_variant(original, "variant", raw, "0" * 64, **options)
    with pytest.raises(ValueError, match="no Base, controls"):
        admit.native_variant(original, "variant", raw, sha256(raw).hexdigest(), **options)
