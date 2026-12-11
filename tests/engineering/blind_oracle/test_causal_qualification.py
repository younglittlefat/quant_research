import ast
from contextlib import closing
import json
import sys

import numpy as np
import pytest

from quant_research_blind_oracle import BlindTensor, OracleError
from quant_research_blind_oracle.sandbox import cs_mean, run_signal, score, validate_submission_signal
from test_sandbox_and_budget import CAMPAIGN, SUBMIT, config, factory, oracle, oracle_scratch


def evaluate(code, x):
    return score(ast.parse(code).body[0], {"vol_scaled_return": x}, x.shape)


@pytest.mark.parametrize("expression", ["mean(x)", "x.mean()", "std(x)", "x.std()"])
@pytest.mark.parametrize("vault", ["V0", "V1", "V2"])
def test_new_admission_rejects_global_reductions_before_reservation(oracle, expression, vault):
    before = oracle.ledger.audit(CAMPAIGN)
    code = f"def f(X):\n x = X['return_rank']\n return x + {expression}"
    with pytest.raises(OracleError, match="^SIGNAL_PermissionError:3$") as failure:
        oracle.submit(CAMPAIGN, **(SUBMIT | {"signal_code": code}), vault=vault)
    assert failure.value.public_code() == "SIGNAL_PermissionError:3"
    assert oracle.ledger.audit(CAMPAIGN) == before


def test_legacy_mean_counterexample_and_frozen_semantics_remain():
    code = "def f(X):\n x = X['vol_scaled_return']\n return where(fillna(mean(x), -999.0) > 0, x, -999.0)"
    x = np.ones((8, 3))
    later = x.copy()
    later[4:] = -10
    assert (evaluate(code, x)[:4] == 1).all()
    assert (evaluate(code, later)[:4] == -999).all()  # Finite future changes historical scores.
    x[0, 0] = np.nan
    # One persistent NaN masks that dependency even from the existing future canary.
    out = run_signal(code, BlindTensor(0, {"vol_scaled_return": x}), 8)
    np.testing.assert_array_equal(out, np.full(x.shape, -999.0))
    parent = "def f(X):\n x = X['vol_scaled_return']\n return fillna(x, -999.0)"
    open_gate = code.replace(" > 0, x, -999.0", " > 0, -999.0, fillna(x, -999.0)")
    assert evaluate(open_gate, x).tobytes() == evaluate(parent, x).tobytes()
    legacy = "def f(X):\n x = X['vol_scaled_return']\n return (x - mean(x)) / std(x)"
    assert evaluate(legacy, later).tobytes() == ((later - np.mean(later)) / np.std(later)).tobytes()


def test_cross_sectional_mean_prefix_permutation_missingness_and_broadcast():
    x = np.random.default_rng(21).normal(size=(16, 7))
    x[2, 0] = np.nan
    x[3] = np.nan
    original = x.copy()
    out = cs_mean(x)
    assert out.shape == x.shape
    assert np.isnan(out[3]).all()
    np.testing.assert_allclose(out[2], np.mean(x[2, 1:]))
    assert out[:8].tobytes() == cs_mean(x[:8]).tobytes()
    later = x.copy()
    later[8:] = 12345
    assert cs_mean(later)[:8].tobytes() == out[:8].tobytes()
    perm = np.array([3, 0, 6, 2, 5, 1, 4])
    assert cs_mean(x[:, perm]).tobytes() == out[:, perm].tobytes()
    missing = x.copy()
    missing[5, 1] = np.nan
    assert cs_mean(missing)[np.arange(16) != 5].tobytes() == out[np.arange(16) != 5].tobytes()
    assert cs_mean(missing)[5].tobytes() != out[5].tobytes()  # Same-row positive control.
    np.testing.assert_array_equal(x, original)
    for expression in ("cs_mean(X['vol_scaled_return'])", "X['vol_scaled_return'].cs_mean()"):
        code = f"def f(X):\n return fillna({expression}, -999.0)"
        validate_submission_signal(code)
        actual = run_signal(code, BlindTensor(0, {"vol_scaled_return": x}), 8)
        assert actual.tobytes() == np.where(np.isnan(out), -999.0, out).tobytes()
    with pytest.raises(ValueError):
        cs_mean(np.array([[1., np.inf]]))
    with pytest.raises(ValueError):
        cs_mean(np.ones(3))


def test_unaffected_parent_keeps_exact_scores():
    x = np.random.default_rng(3).normal(size=(48, 7))
    x[27, 2] = np.nan
    code = ("def f(X):\n s = X['vol_scaled_return']\n"
            " q = minimum(s, s - rolling_mean(s, 20))\n return fillna(q, -999.0)")
    validate_submission_signal(code)
    trailing = np.full(x.shape, np.nan)
    trailing[19:] = np.lib.stride_tricks.sliding_window_view(x, 20, axis=0).mean(axis=-1)
    expected = np.minimum(x, x - trailing)
    expected = np.where(np.isnan(expected), -999.0, expected)
    assert run_signal(code, BlindTensor(0, {"vol_scaled_return": x}), 8).tobytes() == expected.tobytes()


@pytest.mark.parametrize("rank_by,expected", [("excess_cagr_band", [1, 2]), ("excess_sharpe", [2, 1])])
def test_operator_exclusion_preserves_history_budget_and_frozen_rank(oracle_scratch, monkeypatch, capsys,
                                                                   rank_by, expected):
    from ops.blind_oracle import cli
    instance = factory(oracle_scratch / "qualifications.sqlite")
    instance.init_campaign(CAMPAIGN, **(config() | {"budgets": {"V1": 4, "V2": 4},
                                                  "finalist_rank_by": rank_by}))
    with closing(instance.ledger.store):
        ledger = instance.ledger
        ids = []
        for i, (sharpe, point, interval) in enumerate(((5, .3, -.9), (1, .2, -.8), (2, .1, .9), (9, .9, 1.))):
            spec = SUBMIT | {"hypothesis": f"Fixture mechanism {i}"}
            tid = ledger.reserve(CAMPAIGN, "V1", spec)
            ids.append(tid)
            ledger.finish(CAMPAIGN, tid, status="done", receipt=f"fixture://v1/{i}", feedback={"metrics": {
                "excess_sharpe": [sharpe, 0, 0], "excess_cagr_band": [point, point+.05, interval, 1.]}})
            tid = ledger.reserve(CAMPAIGN, "V2", spec)
            ledger.finish(CAMPAIGN, tid, status="done", receipt=f"fixture://v2/{i}",
                          feedback={"threshold": "pass" if i < 3 else "fail"})
        before = ledger.audit(CAMPAIGN)
        budget = instance.budget_status(CAMPAIGN)
        digest = ledger.get(CAMPAIGN, ids[0])["definition"]
        reason, evidence = "Global reduction is not the declared causal mechanism", "fixture://counterexample"
        monkeypatch.setattr(cli, "load_oracle", lambda factory: instance)
        monkeypatch.setattr(sys, "argv", ["cli", "--campaign", CAMPAIGN, "disqualify-definition", digest,
                                         "--reason", reason, "--evidence-ref", evidence])
        cli.main()
        assert json.loads(capsys.readouterr().out) == {"reason": reason, "evidence_ref": evidence}
        ledger.disqualify_definition(CAMPAIGN, digest, reason, evidence)  # Idempotent retry.
        with pytest.raises(OracleError, match="QUALIFICATION_CONFLICT"):
            ledger.disqualify_definition(CAMPAIGN, digest, "overwrite", evidence)
        with pytest.raises(OracleError, match="UNKNOWN_DEFINITION"):
            ledger.disqualify_definition(CAMPAIGN, "0"*64, reason, evidence)
        with pytest.raises(OracleError, match="EVIDENCE_REQUIRED"):
            ledger.disqualify_definition(CAMPAIGN, digest, reason, " ")
        assert ledger.audit(CAMPAIGN)["campaign"] == before["campaign"] | {
            "qualification_exclusions": {digest: {"reason": reason, "evidence_ref": evidence}}}
        assert ledger.seal(CAMPAIGN) == [ids[i] for i in expected]
        with pytest.raises(OracleError, match="CAMPAIGN_SEALED"):
            ledger.disqualify_definition(CAMPAIGN, digest, reason, evidence)
        assert ledger.audit(CAMPAIGN)["trials"] == before["trials"]
        assert instance.budget_status(CAMPAIGN) == budget

