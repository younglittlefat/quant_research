"""ABBA on the signed dividend V inputs. Local disposable queue/CAS; no research writes."""
from contextlib import nullcontext
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_backtest_service import QueueFixture, make_worker, plan, submit, validate
from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service import dividend_first_round as mixed, dividend_search as search, stress_reference
from quant_research_backtest_service.worker import RUNNERS
from quant_research_signal_runtime.dividend_search_review import signed_evidence
from quant_research_signal_runtime.dividend_service_results import current_delivery


def main(round_path):
    report = json.loads((round_path / "review.json").read_bytes())
    envelope = json.loads((round_path / "envelope.json").read_bytes())
    _, parent = current_delivery(round_path.parent.parent / "dividend-income-20261201")
    arc = CentralStore(**{k: parent["engineering_storage"][k] for k in ("prefix", "archive_root")})
    manifest, definition, _, execution = signed_evidence(arc, envelope, report["release_sha256"], report["trial_id"],
                                                        report["definition_sha256"], report["run_id"])
    sample = ("DSV03", "control_DSV01", "base")
    full = [*definition["candidates"], "base", *definition["controls"]]
    matrix = mixed.matrix(sample)
    expected = {tuple(row[k] for k in ("role", "cohort", "scenario")):
                {Path(r["path"]).name: r["sha256"] for r in row["evidence"] if r["path"].endswith(".parquet")}
                for row in manifest["accounts"] if row["role"] in sample}
    with search.prepared_adapter(arc, execution, full) as adapter:
        def runner(_archive, _build):
            return (lambda e, out: mixed.replay_accounts(adapter, sample, e, out, accept_gap=search.observed_quote_gap),
                    lambda e, out, receipt: mixed.verify_accounts(adapter, sample, e, out, receipt,
                        accept_gap=search.observed_quote_gap, evaluate=search.evaluate,
                        scope="benchmark", audit_version="benchmark_v1"))
        original = None
        for enabled in (False, True, True, False):
            with TemporaryDirectory(prefix="qr-stress-ab-") as temp, patch.dict(RUNNERS, historical=runner):
                worker, api = make_worker(Path(temp), plan(execution=execution, accounts=matrix), QueueFixture())
                switch = nullcontext() if enabled else patch.object(stress_reference, "collect_reference",
                                                                     lambda _: nullcontext(None))
                with switch:
                    start = perf_counter()
                    submit(api)
                    result = worker.step()
                    assert result["state"] == "succeeded", result["failure"]
                    checked = validate(worker, result["attestation"], accounts=matrix)
                    elapsed = perf_counter() - start
                financial = canonical_hash([checked["accounts"], checked["evaluation"]["accounts"],
                                            checked["evaluation"]["qualification"]])
                assert original in (None, financial)
                original = financial
                actual = {tuple(row[k] for k in ("role", "cohort", "scenario")):
                          {Path(r["path"]).name: r["sha256"] for r in row["evidence"] if r["path"].endswith(".parquet")}
                          for row in checked["accounts"]}
                assert actual == expected
                stress = checked["evaluation"].get("stress_reference")
                assert (stress is not None) == enabled
                if stress:
                    for row in stress["roles"].values():
                        assert row["concentration"]["status"] == "available", row
                        assert row["sector_concentration"]["status"] == "available", row
                        assert len(row["execution"]["samples"]) == 3 and row["execution"]["status"] == "available", row
                print(json.dumps(dict(enabled=enabled, seconds=elapsed, accounts=len(matrix), parity=financial,
                                      stress=stress and canonical_hash(stress))), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

