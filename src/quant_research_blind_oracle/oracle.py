"""Admission, causal validation and one-way feedback for a single registered lane per campaign."""
from dataclasses import asdict
import math

import numpy as np

from quant_research.core.evaluation import holm

from .anonymizer import asset_halves, blind, keyed, real_scores
from .adapters.market import FIELDS, MarketAdapter, Targets
from .feedback import feedback, public_report, rank_ic, threshold_report
from .evaluator import RustEvaluator
from .ledger import identity
from .sandbox import run_signal, validate_submission_signal
from .schema import (ConstructionMenu, FUNDAMENTALS, MARKET_FEATURES, OracleError, PREDICTIONS, SubmissionSpec,
                     VAULTS, VaultSpec, fields_ok, require)


class BlindOracle:
    def __init__(self, ledger, adapters, evaluator, master_key):
        require(isinstance(master_key, bytes) and len(master_key) >= 32, "SEED_REQUIRED")
        self.ledger, self.adapters, self.evaluate, self.key = ledger, adapters, evaluator, master_key

    def init_campaign(self, campaign_id, *, adapter, tags, features, menu, vaults, budgets,
                      finalist_limit, threshold, noise_scale, c5_baseline, asset_split=True,
                      pit_evidence=None, finalist_rank_by="excess_sharpe", base_policy="coupled",
                      construction_version=None):
        self.adapters.resolve(adapter)
        fields_ok(features)
        require(finalist_rank_by in ("excess_sharpe", "excess_cagr_band"), "INVALID_FINALIST_RANK")
        require(base_policy in ("coupled", "broad_liquid_20"), "INVALID_BASE_POLICY")
        require(len(set(features)) == len(features), "DUPLICATE_FEATURE")
        choices = {"asset_class": ("equity", "etf", "futures"),
                   "market": ("cn_a_main", "cn_etf", "us_eq", "hk_eq", "cn_fut"),
                   "universe_type": ("cross_sectional", "time_series")}
        require(set(tags) == set(choices) and all(tags[k] in v for k, v in choices.items()), "INVALID_TAG")
        require(not (set(features) & FUNDAMENTALS) or
                (pit_evidence and not adapter.startswith("trend")), "PIT_EVIDENCE_REQUIRED")
        require(type(asset_split) is bool and (asset_split or tags["asset_class"] == "etf"), "ASSET_SPLIT_REQUIRED")
        require(set(budgets) == {"V1", "V2"} and all(type(v) is int and v > 0 for v in budgets.values())
                and budgets["V1"] <= 60 and budgets["V2"] <= 10
                and type(finalist_limit) is int and 1 <= finalist_limit <= 5 and type(c5_baseline) is int
                and c5_baseline >= 0 and math.isfinite(threshold) and math.isfinite(noise_scale)
                and noise_scale > 0, "INVALID_BUDGET_RULE")
        vaults = [asdict(VaultSpec(**v)) for v in vaults]
        require({v["name"] for v in vaults} == set(VAULTS) and
                len({(v["name"], v["view"]) for v in vaults}) == len(vaults) and
                all(not v["view"] for v in vaults if not v["name"].startswith("V3")), "INVALID_VAULTS")
        choices = ConstructionMenu(**menu)
        version_ok = (
            construction_version is None and choices.cash_gate is None and choices.correlation_limit is None or
            construction_version == "cash_gate_v1" and choices.cash_gate is not None
            and choices.correlation_limit is None or
            construction_version == "correlation_v1" and choices.correlation_limit is not None
            and choices.cash_gate is None or
            construction_version == "cash_gate_correlation_v1" and choices.correlation_limit is not None
            and choices.cash_gate is not None
        )
        require(version_ok, "INVALID_CONSTRUCTION")
        if choices.correlation_limit is not None:
            require(adapter == "aer_etf" and tags["asset_class"] == "etf", "INVALID_CONSTRUCTION")
        require(not choices.cash_gate or "positive_score" not in choices.cash_gate or
                base_policy == "broad_liquid_20", "INVALID_BASE_POLICY")
        config = dict(adapter=adapter, tags=tags, features=sorted(features), menu=choices.record(),
                      vaults=vaults, budgets=budgets, finalist_limit=finalist_limit, threshold=threshold,
                      finalist_rank_by=finalist_rank_by, base_policy=base_policy,
                      noise_scale=noise_scale, c5_baseline=c5_baseline, asset_split=asset_split,
                      pit_evidence=pit_evidence, key_id=keyed(self.key, "identity", campaign_id).hex())
        if construction_version is not None:
            config["construction_version"] = construction_version
        self.ledger.initialize(campaign_id, config)

    def describe_schema(self, campaign_id):
        c = self.ledger.state(campaign_id)["config"]
        return {**{k: c[k] for k in ("features", "menu", "budgets")},
                "tags": {k: v for k, v in c["tags"].items() if k != "market"}, "predictions": PREDICTIONS,
                "vaults": ["V0", "V1", "V2"], "V0_counted": False,
                "signal_operators": {
                    "cs_mean": "cs_mean(x) or x.cs_mean(): T x N input, asset axis=1; ignore NaN, "
                               "all-NaN row gives NaN, reject infinity; broadcast each row mean to T x N. "
                               "Sorted reduction is column-permutation invariant. Use fillna explicitly.",
                    "mean/std": "Rejected on new submissions (including method calls) before reservation: "
                                "SIGNAL_PermissionError:<line>. Historical definitions retain the original "
                                "NumPy whole-panel scalar reductions, not per-date cross-sectional statistics.",
                },
                "feedback_schema": {
                    "excess_cagr_band": ["point_estimate_bin_lower", "point_estimate_bin_upper",
                                         "interval_lower", "interval_upper"],
                    "excess_cagr_band_rank_index": 0,
                }}

    def budget_status(self, campaign_id):
        state = self.ledger.state(campaign_id)
        c, counts = state["config"], state["counts"]
        return {"remaining": {v: n-counts[v] for v, n in c["budgets"].items()},
                "C5": c["c5_baseline"]+sum(counts.values()), "V0": "unlimited"}

    def _key(self, cid, config):
        require(config["key_id"] == keyed(self.key, "identity", cid).hex(), "SEED_MISMATCH")
        return keyed(self.key, "campaign", cid)

    def _run(self, cid, c, vault, spec, seed):
        adapter = self.adapters.resolve(c["adapter"])
        outer = vault
        if vault.name == "V2":
            outer = VaultSpec(**next(v for v in c["vaults"] if v["name"] == "V1"))
        entities = tuple(sorted(adapter.universe(cid, outer)))
        if c["asset_split"] and vault.name in ("V1", "V2"):
            half = asset_halves(entities, seed)[vault.name == "V2"]
            entities = tuple(e for e in entities if e in half)
        raw = adapter.features(cid, vault, entities, seed)
        fields_ok(raw)
        make_panel = getattr(adapter, "blind_panel", blind)
        if set(raw) != set(c["features"]):
            # Previously frozen bundled campaigns retain their original 14-channel input.
            require(isinstance(adapter, MarketAdapter) and set(raw) == set(FIELDS)
                    and set(c["features"]) == set(FIELDS) - set(MARKET_FEATURES), "FEATURE_CONTRACT")
            raw = {k: raw[k] for k in c["features"]}
            make_panel = blind
        tensor, order = make_panel(raw, entities, seed)
        def number(domain):
            return int.from_bytes(keyed(seed, domain, identity(spec.record()))[:8], "big")
        scores = run_signal(spec.signal_code, tensor, number("canary"))
        if vault.name == "V0":
            return {"feedback": public_report({"status": "valid"}).public()}
        canonical = real_scores(scores, order)
        base_policy = c.get("base_policy", "coupled")
        if isinstance(adapter, MarketAdapter) and base_policy != "coupled":
            weights = adapter.target_weights(cid, vault, entities, canonical, dict(spec.construction),
                                             base_policy=base_policy)
        else:
            weights = adapter.target_weights(cid, vault, entities, canonical, dict(spec.construction))
        ic = None
        if vault.name == "V1" and type(self.evaluate) is RustEvaluator and isinstance(weights, Targets):
            data, ic = self.evaluate.evaluate_v1(cid, vault, weights)
        else:
            data = self.evaluate(cid, vault, weights)
        require(isinstance(data.get("receipt"), str) and data["receipt"].strip(), "VERIFIED_RECEIPT_REQUIRED")
        result = {"receipt": data["receipt"]}
        cash_gate = spec.construction.get("cash_gate") == "positive_score"
        if cash_gate and "private_exposure" in data:
            result["private_exposure"] = data["private_exposure"]
        if vault.name == "V2":
            report = threshold_report(data["net"], c["threshold"], c["noise_scale"],
                                      np.random.default_rng(number("threshold")), cash_gate=cash_gate)
        elif vault.name.startswith("V3"):
            p = data.get("p_value")
            require(type(p) in (float, int) and 0 <= p <= 1, "INVALID_P_VALUE")
            return dict(result, p_value=p)
        else:
            require("asset_returns" in data, "MISSING_DIAGNOSTIC")
            if ic is None:
                ic = rank_ic(canonical, data["asset_returns"], entities,
                             cache=weights.cache if isinstance(weights, Targets) else None)
            report = feedback({**data, **ic}, spec.regime_prediction, number("bootstrap"),
                              value_certified="value_rank" in c["features"], cash_gate=cash_gate)
        return dict(result, feedback=report.public())

    def _execute(self, cid, tid, config, vault, spec, seed):
        try:
            result = self._run(cid, config, vault, spec, seed)
        except Exception as exc:
            error = exc if isinstance(exc, OracleError) else OracleError("EVALUATION_FAILED")
            self.ledger.finish(cid, tid, status="failed", error=str(error))
            raise OracleError(error.public_code()) from None
        self.ledger.finish(cid, tid, status="done", **result)
        return result

    def submit(self, campaign_id, signal_code, construction, hypothesis, regime_prediction, vault="V1"):
        require(vault in ("V0", "V1", "V2"), "VAULT_SEALED")
        c = self.ledger.state(campaign_id)["config"]
        seed = self._key(campaign_id, c)
        ConstructionMenu(**c["menu"]).validate(construction)
        # Explicit off is the old definition, including its noise seed and order identity.
        construction = {k: v for k, v in construction.items()
                        if not (k in ("cash_gate", "correlation_limit") and v == "off")}
        spec = SubmissionSpec(signal_code, construction, hypothesis, regime_prediction)
        validate_submission_signal(spec.signal_code)
        v = VaultSpec(**next(v for v in c["vaults"] if v["name"] == vault))
        tid = self.ledger.reserve(campaign_id, vault, spec.record())
        self._execute(campaign_id, tid, c, v, spec, seed)
        return {"trial_id": tid}

    def get_feedback(self, campaign_id, trial_id):
        trial = self.ledger.get(campaign_id, trial_id)
        require(trial["vault"] in ("V0", "V1", "V2"), "VAULT_SEALED")
        require(trial["status"] == "done", "FEEDBACK_UNAVAILABLE")
        return public_report(trial["feedback"]).public()

    def seal_finalists(self, campaign_id):
        return self.ledger.seal(campaign_id)

    def unseal_v3(self, campaign_id):
        c = self.ledger.state(campaign_id)["config"]
        seed = self._key(campaign_id, c)
        jobs = self.ledger.open_batch(campaign_id)
        pvalues = []
        for tid, vault, spec in jobs:
            try:
                r = self._execute(campaign_id, tid, c, VaultSpec(**vault), SubmissionSpec(**spec), seed)
                pvalues.append(r["p_value"])
            except OracleError:
                pvalues.append(1.)  # a failed evaluation remains in the precommitted family
        adjusted = {job[0]: float(p) for job, p in zip(jobs, holm(pvalues))}
        with self.ledger.locked(campaign_id) as (state, _):
            state["holm"] = adjusted
        return adjusted
