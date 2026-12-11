"""Evidence-backed onboarding drafts for the three non-continuous lanes.

These records deliberately stop short of a continuity mandate.  In particular,
they do not invent shared budget/statistical fields and they never turn a
mechanism control into a replacement Base.
"""
from copy import deepcopy


LANES = (
    "bank_fire_cashflow",
    "equity_market_neutral",
    "financial_sector_tactical_allocation",
)

ARCHIVES = {
    "initial-v1": {
        "path": "D:/bt_shared_data/quant_research/initial-v1/evidence.zip",
        "sha256": "1f3c2b048da96d4996f71c45b556ca84ca37421b00eb09f151b4ca8490204362",
        "snapshot_prefixes": (
            "artifacts/snapshots-v2/stocks/",
            "artifacts/snapshots-v2/fire/",
        ),
        "account_prefixes": tuple(
            "artifacts/verification/native_parity/accounts/" + name + "/"
            for name in (
                "fire_base_study_investment",
                "fire_base_study_withdrawal",
                "fire_base_full_investment",
                "fire_base_full_withdrawal",
            )
        ),
    },
    "fsta-round02": {
        "path": "D:/bt_shared_data/quant_research/fsta-round02/evidence.zip",
        "sha256": "4f90d6bb0e982517b7891db82ff79501c48b0cf6c67c7bfe702ae239e5696235",
        "snapshot_prefixes": ("artifacts/snapshots-fsta-v4/fsta/",),
        "result_member": "artifacts/runs/fsta-round02/financial_sector_tactical_allocation/items/FSTA02-01/result.json",
        "accounts_prefix": "artifacts/runs/fsta-round02/_accounts/accounts/",
    },
}

CENTRAL_DOCUMENTS = {
    "bank_fire_cashflow": (
        ("20260909_fire_iter39_broad_preparation", "deployment_base_identity.json",
         "1a43ebcafff34e9322d545436cf5350465e29d15555a54a7ed3b96a290cfff80"),
        ("20260909_fire_iter39_seven_formal", "artifact_paths/base_signal_parity",
         "15ae0a9411459f28f5c797a7d02af3a1e756d743622e8aece601e984c9c9c0d2"),
        ("20260909_fire_iter39_seven_formal", "artifact_paths/lane_study_contract",
         "7803266499e02d660b25d5ea572fed9bd872519ad08a67e636cb1c273e48b554"),
        ("20260909_fire_iter39_seven_formal", "artifact_paths/execution_contract",
         "6be9fe8697d7d08d0186e8bb613f3ef99006b920d0b383372fee612107e1813e"),
        ("20260909_fire_iter39_seven_formal", "artifact_paths/window_contract",
         "bad20e98773a8a2993750110d4850562a415ad13fc8d38f3e40651a634ecaac0"),
        ("20260909_fire_iter39_seven_formal", "summary.json",
         "da2140d838caacf5dd191deb8c225416b7f323f0c0aa652f9ed0f79fa1f5bcf9"),
    ),
    "equity_market_neutral": (
        ("20260909_equity_market_neutral_emn52_broad_mainboard_formal", "artifact_paths/production_base_comparability",
         "18f1d58c7a80d0215a5cd924af4112f6d82c39331dd30d769380371ade1ce158"),
        ("20260909_equity_market_neutral_emn52_broad_mainboard_formal", "artifact_paths/native_study_contract",
         "f4982f1aa89ddcf9189e49a817c4c0a4f0f9b174e3c7f7c6381a0f00597eb43d"),
        ("20260909_equity_market_neutral_emn52_broad_mainboard_formal", "research_memory.json",
         "8acda19011a2e2ea91214940f037368f3cbcdab909ab231512838534e712e611"),
        ("20260627_equity_market_neutral_iter42_report_rc_frozen_validation", "summary.json",
         "bf08f0e18e28c5b69ed39f13fd7dfb5cdad77b8dfcc490b34b918394bb2be945"),
        ("20260627_equity_market_neutral_iter42_report_rc_frozen_validation", "readiness_gate_ledger.json",
         "4ab5cd7ba18b87f3c07ce32d11d9689ce070491124fe5cb0f90502acfba6ecb6"),
        ("20260629_equity_market_neutral_iter48_source_gate", "frontier_anchor_contract.json",
         "3aa4c2d400673791044d645589e8dbd95edabba4d226695eb6cb903532602636"),
        ("20260629_equity_market_neutral_iter48_source_gate", "shadow_artifact_profile.json",
         "2489a013bb9f794679c7cbf60eaddf5fc84a0b0177facf3918bdbc27d27ad37e"),
    ),
    "financial_sector_tactical_allocation": (
        ("20260711_fsta_2017_insight_cheap_smoke_v4", "method_contract.json",
         "c5ce78b7ae428788eb0f5cea455d3476ed9ecc1e3c6a17d35e6ed2139b3beb58"),
        ("20260711_fsta_2017_insight_cheap_smoke_v4", "summary.json",
         "da5facaa744cfdb944d0f1c8385747a292ed9c132eb7e6ebc6ca1ea46d46cf4d"),
        ("20260711_fsta_2017_insight_cheap_smoke_v4", "decision_index.json",
         "e8acd78b3c7bb60b2946928febfa85424b1211baffaf745a0f0800948bc6395c"),
    ),
}

FIRE_JOBS = (
    "candidate", "control", "reverse", "candidate_cost", "control_cost",
    "candidate_delay", "control_delay", "candidate_withdrawal",
    "control_withdrawal", "candidate_withdrawal_cost", "control_withdrawal_cost",
)

FSTA_JOBS = (
    "candidate", "control", "reverse", "candidate_cost", "control_cost",
    "candidate_delay", "control_delay", "candidate_cost5", "control_cost5",
    "candidate_cost10", "control_cost10", "random", "financial", "bank",
)

_DRAFTS = {
    "bank_fire_cashflow": {
        "lane": "bank_fire_cashflow",
        "central_ledger": "must_be_empty_before_parent_initialization",
        "published_history_count": 15,
        "replacement_target": "deployed",
        "base": {
            "role": "deployed",
            "strategy_id": "bank_fire_i9a3_exdiv_reentry_margin_veto",
            "engine": "bank_fire_i9a3_daily_signal",
            "initial_cash_cny": 50_000,
            "evidence_status": "certified_current_identity_and_four_date_target_parity",
        },
        "execution": {
            "window": ["2019-01-02", "2025-12-31"],
            "normal_cost_bps": 10,
            "minimum_order_commission_cny": 5,
            "lot_size": 100,
            "adv20_participation_cap": 0.01,
            "decision_execution": "formation close; following-session raw open",
            "cashflow_stress": {
                "initial_reserve_cny": 4_000,
                "year_one_withdrawal_cny": 2_000,
                "annual_inflation": 0.02,
            },
            "required_account_roles": list(FIRE_JOBS),
        },
        "qualification": {
            "family_size": 21,
            "alpha": 0.05,
            "block_sessions": 20,
            "bootstrap_draws": 2_000,
            "seed": 39_001,
            "promotion_requires_future_evidence": True,
            "native_gates": [
                "objective", "risk_budget", "spending_and_reserve_coverage",
                "withdrawal_stress", "cashflow_reconciliation", "same_risk_return_uplift",
            ],
        },
        "provider": "recoverable_after_snapshot_restore",
        "central_init_ready": False,
        "blockers": [
            "continuity execution currently hard-codes withdrawal=False and three variants; it cannot deliver the eleven-role FIRE contract",
            "current StockResearch replay begins 2022-01-04, while the certified Base contract begins 2019-01-02",
            "a frozen qualification provider and parent-approved central resource budget are still required",
        ],
    },
    "equity_market_neutral": {
        "lane": "equity_market_neutral",
        "central_ledger": "must_be_empty_before_parent_initialization",
        "published_history_count": 15,
        "replacement_target": None,
        "base": {
            "deployed": None,
            "research_champion": None,
            "frontier_anchor": "EMN42-B1",
            "frontier_anchor_status": "historical_research_candidate_only",
            "mechanism_controls": "15 per-item same-source same-cost same-calendar deterministic controls",
            "control_is_replacement_base": False,
        },
        "execution": {
            "latest_formal_window": ["2022-01-04", "2026-09-08"],
            "latest_formal_initial_cash_cny": 1_000_000,
            "normal_slippage_bps": 10,
            "stress_slippage_bps": 20,
            "model": "long-only residual alpha; lane name does not authorize shorting",
        },
        "qualification": {
            "maximum_industry_weight": 0.15,
            "maximum_paired_beta_gap": 0.1,
            "maximum_conditional_log_cap_gap": 0.5,
            "maximum_fill_adv_fraction": 0.010001,
            "minimum_stress_return_gap": 0.0,
            "requires_long_only_residual_contract": True,
        },
        "provider": None,
        "central_init_ready": False,
        "blockers": [
            "no same-contract deployed portfolio is certified",
            "EMN42-B1 has research-candidate and shadow-signal evidence, but its frozen run declares no executable strategy base/class and no production-validation queue",
            "latest formal controls are per-item comparators, not a deployed or research-champion replacement Base",
            "a frozen executable research-champion provider, exact same-contract accounts, qualification provider and parent-approved central resource budget are absent",
        ],
    },
    "financial_sector_tactical_allocation": {
        "lane": "financial_sector_tactical_allocation",
        "central_ledger": "must_be_empty_before_parent_initialization",
        "published_history_count": 15,
        "replacement_target": "research_base",
        "base": {
            "role": "research_base",
            "strategy_id": "fsta_nonbank_equal_weight_control_v1",
            "initial_cash_cny": 100_000_000,
            "evidence_status": "certified_original_research_base; comparison_only; not_deployed_or_research_champion",
        },
        "execution": {
            "window": ["2017-01-03", "2026-06-09"],
            "primary_one_way_cost_bps": 20,
            "cost_ladder_bps": [5, 10, 20, 50],
            "decision_execution": "month-end close; T+1 next tradable adjusted open",
            "position_model": "adjusted-price continuous-unit weight account",
            "withdrawal": False,
            "required_account_roles": list(FSTA_JOBS),
            "native_tables": ["daily_equity", "holdings", "trade_ledger", "frozen_targets", "formation_receipt"],
        },
        "qualification": {
            "annual_return_gap_min": 0.01,
            "sharpe_gap_min": 0.1,
            "volatility_increment_max": 0.0,
            "drawdown_increment_max": 0.0,
            "cost50_gap_positive": True,
            "delayed_gap_positive": True,
            "recent_2y_gap_positive": True,
            "adv20_participation_max": 0.02,
            "family_size": 15,
            "block_sessions": 20,
            "bootstrap_draws": 2_000,
            "seed": 731,
            "multiplicity": "Holm",
        },
        "provider": "recoverable_after_snapshot_restore",
        "central_init_ready": True,
        "blockers": [],
        "initialization_preconditions": [
            "use the final merged main runtime identity",
            "confirm or project the restored snapshot path without changing its manifest identity",
            "do not reclassify the research Base as deployed or research champion",
        ],
    },
}


def lane_drafts():
    """Return isolated drafts so callers cannot mutate the evidence constants."""
    return deepcopy(_DRAFTS)


def validate_drafts(drafts):
    assert set(drafts) == set(LANES)
    fire = drafts["bank_fire_cashflow"]
    assert fire["base"]["role"] == "deployed"
    assert fire["execution"]["cashflow_stress"] == {
        "initial_reserve_cny": 4_000,
        "year_one_withdrawal_cny": 2_000,
        "annual_inflation": 0.02,
    }
    assert len(fire["execution"]["required_account_roles"]) == 11
    emn = drafts["equity_market_neutral"]
    assert emn["replacement_target"] is None
    assert emn["base"]["research_champion"] is None
    assert emn["base"]["control_is_replacement_base"] is False
    fsta = drafts["financial_sector_tactical_allocation"]
    assert fsta["base"]["initial_cash_cny"] == 100_000_000
    assert fsta["replacement_target"] == "research_base"
    assert fsta["base"]["role"] == "research_base"
    assert len(fsta["execution"]["required_account_roles"]) == 14
    assert fsta["central_init_ready"] is True
    assert not fire["central_init_ready"] and not emn["central_init_ready"]
    return drafts
