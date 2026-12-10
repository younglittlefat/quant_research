import json
from contextlib import nullcontext
from hashlib import sha256
from types import SimpleNamespace

import pandas as pd
import pytest

from ops.blind_oracle.closeout_batch import closeout
from quant_research_blind_oracle.schema import OracleError


def test_closeout_resumes_phase_and_keeps_failed_holdout(tmp_path):
    path = tmp_path / "equity"
    pd.DataFrame({"trade_date": pd.date_range("2020-01-01", periods=2),
                  "daily_return": [.1, -.1]}).to_parquet(path)
    ref = dict(name="daily_equity.parquet", path=str(path), bytes=path.stat().st_size,
               sha256=sha256(path.read_bytes()).hexdigest())
    vaults = [dict(name=v, view="", exposure_status="contaminated_retest")
              for v in ("V1", "V3-Early", "V3-Recent")]
    state = dict(phase="open", finalists=["t"], counts={"V1": 1, "V2": 1, "V3": 2},
                 config=dict(c5_baseline=9, vaults=vaults))
    trials = [dict(id="t", vault="V1", status="done", receipt="r1/artifact"),
              dict(id="e", vault="V3-Early", finalist="t", status="done", receipt="r2/artifact"),
              dict(id="l", vault="V3-Recent", finalist="t", status="failed", error="EVALUATION_FAILED")]
    audit = dict(campaign=state, trials=trials)
    phases = []
    def seal(cid):
        phases.append("seal")
        state["phase"] = "sealed"
    def unseal(cid):
        phases.append("unseal")
        state.update(phase="unsealed", holm={"e": .5, "l": 1.})
    oracle = SimpleNamespace(ledger=SimpleNamespace(state=lambda _:state, audit=lambda _:audit),
                             seal_finalists=seal, unseal_v3=unseal)
    def verify(run, trial, definition, *, tables):
        assert tables and trial == "trial" and definition == "definition"
        return dict(run_id=run, artifact={"sha256": "artifact"}, scope="engineering", verified_accounts=1,
                    formation_authenticated=True, build_sha256="build", accounts=[dict(role="candidate",
                    scenario="normal", cohort="blind_vault", tables=[ref])])
    client = SimpleNamespace(verify=verify, status=lambda _:dict(trial_id="trial", definition_sha256="definition"))
    out = tmp_path / "report"
    def export():
        return closeout(oracle, "sample", out, client_factory=lambda:nullcontext(client))
    assert export() == export()
    assert phases == ["seal", "unseal"]
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary["C5"] == 13 and summary["trials"][2]["p_holm"] == 1.
    assert summary["trials"][0]["accounts"][0]["net_return"] == pytest.approx(-.01)
    assert json.loads((out / "audit-export.json").read_bytes()) == audit
    assert "V3-Recent | failed" in (out / "README.md").read_text(encoding="utf8")
    trials[0]["receipt"] = "r1/wrong"
    with pytest.raises(OracleError, match="VERIFIED_RECEIPT_REQUIRED"):
        export()
