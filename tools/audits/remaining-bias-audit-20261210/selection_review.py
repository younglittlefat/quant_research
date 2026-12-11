"""Build the read-only selection-bias review against the Root-frozen scope files."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SCOPE_BINDINGS = {
    "trend_following": {
        "sha256": "1474c322bf732a40f6d8d8afc0ef6cb5b2d8fb464749e3d0df3f663fb9c48d3f",
        "count": 759,
    },
    "a_share_dividend_income": {
        "sha256": "005742b62eb05d7563e5e1af232f633805c3cc21d33db2b80a4d73d56892a7cf",
        "count": 115,
    },
    "equity_market_neutral": {
        "sha256": "a8e2b24905e76f3bd3084434f0ffd95a630bfe6fdeba73972dac12085a95412c",
        "count": 311,
    },
    "financial_sector_tactical_allocation": {
        "sha256": "ec32f07e49ae47ddc0317368d9dc96bbadce4747697764d1d58e19d57f233181",
        "count": 60,
    },
}

CENTRAL_SEARCHES = {
    "trend_following": {
        "query": "TS88-09",
        "result_sha256": "cd8d4dedc731b5b0cf086a4841fa77cbcdc4e9c3a3c03bd3cde41e0c61808910",
        "registered_legacy_runs": 190,
        "legacy_matches": 0,
        "searched_selected_legacy_documents": 40,
        "eligible_legacy_documents": 42,
        "skipped_legacy_documents": 2,
        "scope_complete": False,
    },
    "a_share_dividend_income": {
        "query": "DSK02",
        "result_sha256": "82fea86e284ab6a533382b8e1e1140cb7d899a4d278497583a5a7b52638fec67",
        "registered_legacy_runs": 0,
        "legacy_matches": 0,
        "searched_selected_legacy_documents": 0,
        "eligible_legacy_documents": 0,
        "skipped_legacy_documents": 0,
        "scope_complete": True,
    },
    "equity_market_neutral": {
        "query": "EMN55-01",
        "result_sha256": "b4f81857b2dcb44b1aca0a348d06a0afb726546358430cb5903cf04298e9e61c",
        "registered_legacy_runs": 177,
        "legacy_matches": 0,
        "searched_selected_legacy_documents": 79,
        "eligible_legacy_documents": 79,
        "skipped_legacy_documents": 0,
        "scope_complete": True,
    },
    "financial_sector_tactical_allocation": {
        "query": "FSTA09-01",
        "result_sha256": "a031fd121d19b51bad2643b569df6a871b972db2dd511c1b91ead6e43b9ff0f3",
        "registered_legacy_runs": 7,
        "legacy_matches": 0,
        "searched_selected_legacy_documents": 0,
        "eligible_legacy_documents": 0,
        "skipped_legacy_documents": 0,
        "scope_complete": True,
    },
}

EVIDENCE = {
    "trend_following": {
        "TS75-02": ["trend_counterexample"],
        "TS82-05": ["trend_targeted_patch_chain"],
        "TS85-09": ["trend_targeted_patch_chain"],
        "TS86-02": ["trend_targeted_patch_chain"],
        "TS87-06": ["trend_targeted_patch_chain"],
        "TS88-08": ["trend_targeted_patch_chain", "trend_same_round_control"],
        "TS88-09": ["trend_targeted_patch_chain", "trend_survivor_pool_limit"],
    },
    "a_share_dividend_income": {
        "DSH04": ["dividend_known_calendar_history"],
        "DSK02": ["dividend_inherited_known_rule"],
        "DSV03": ["dividend_transparent_rank_selection", "dividend_parent_data_exposure"],
        "DSZ01": ["dividend_z_cohort_selection"],
        "DSZ02": ["dividend_z_cohort_selection"],
        "DSZ03": ["dividend_z_cohort_selection"],
        "DSZ04": ["dividend_z_cohort_selection", "dividend_selected_winner", "dividend_parent_data_exposure"],
        "DSZ05": ["dividend_z_cohort_selection"],
    },
    "equity_market_neutral": {
        "E53-04": ["emn_control_sensitivity_counterexample"],
        "E53-12": ["emn_surviving_signal_counterexample"],
        "EMN55-01": ["emn_exposed_window"],
    },
    "financial_sector_tactical_allocation": {
        **{f"FSTA02-{number:02d}": ["fsta_15_candidate_family"] for number in range(1, 16)},
        "FSTA09-01": ["fsta_adaptive_followup", "fsta_diagnostic_window_counterexample"],
    },
}

FINDINGS = {
    "trend_targeted_patch_chain": {
        "classification": "direct_result_informed_adaptation; not a blanket strategy-level selection-bias verdict",
        "summary": (
            "The contemporaneous audit traces four changes to already-read results: TS82-05 substitutes "
            "one industrial instrument with 512400; TS85-09 exempts that ETF after its 2025 path was read; "
            "TS87-06 adds a two-instrument jump-reduction rule after the 2021-10-19—2022-07-15 loss; "
            "TS88-09 adds a 0.95 multiplier after the parent missed the drawdown limit by 0.182 pp. "
            "This is direct evidence of adaptive reuse of exposed history. It does not establish that each "
            "local feature is invalid, nor that the rule read future data during formation."
        ),
        "window": "2020-01-02—2026-12-02 for TS88-09 continuous; prior rounds reuse the same exposed 2020–2026 history",
        "evidence": [
            {"path": "reports/lookahead-audit-20261207/README.md", "lines": "72-81", "date": "2026-12-07", "quote": "The report identifies the result-read sequence, rule additions, 2021-10-19—2022-07-15 industrial loss, 30.182% parent drawdown, and 0.95 industrial-leg patch."},
            {"path": "reports/trend-ts88-09-debiased-20261207/README.md", "lines": "3-5,52,83-89", "date": "2026-12-07", "quote": "TS88-09 has a 31.50% historical annualized return and 28.81% drawdown; ablations, nomination failures, the four patch levels, N=253 lower bound, DSR/PBO and zero matched prospective pairs are disclosed."},
        ],
    },
    "trend_survivor_pool_limit": {
        "classification": "asset_pool_coverage_limit; not proof of strategy-specific survivor selection",
        "summary": "Base20 and Old95 are retrospective fixed lists; delisted/merged competing ETFs are missing. The review labels universe coverage as unknown. A pool limitation cannot be propagated as a kill label to every strategy without proving that strategy's exposure to the pool and the omitted assets.",
        "window": "fixed retrospective lists used for historical periods beginning in 2019/2020; complete delisted/merged coverage not established",
        "evidence": [
            {"path": "reports/lookahead-audit-20261207/README.md", "lines": "61-70", "date": "2026-12-07", "quote": "The audit says Base20/Old95 are retrospective lists and the full exchange-wide set of delisted or merged ETFs is unavailable."},
            {"path": "docs/research-framework/anti-lookahead-governance-requirements.md", "lines": "115,141", "date": "2026-12-08", "quote": "A fixed historical roster requires universe_coverage_unknown; the missing full ETF universe remains a data-source dependency."},
        ],
    },
    "trend_counterexample": {
        "classification": "mechanism_attribution_counterexample; selection label alone would overstate evidence",
        "summary": "TS75-02 has causal formation rules, but the same-risk control without its US-momentum gate also met the drawdown improvement and had 0.1391 pp higher annualized return. This weakens attribution to the named mechanism; it does not by itself show post-result selection or invalidate the complete portfolio comparison.",
        "window": "R63–R75 historic spiral comparison; same exposed historical cohort",
        "evidence": [{"path": "reports/lookahead-audit-20261207/README.md", "lines": "83", "date": "2026-12-07", "quote": "The report records the same-risk direct control as passing and 0.1391 pp higher annualized return than TS75-02."}],
    },
    "dividend_known_calendar_history": {
        "classification": "directly_disclosed_prior_result_knowledge; informed hypothesis, not proof of hidden cherry-picking",
        "summary": "The H freeze explicitly says the author had inspected 510880's archived history and knew its January distributions before defining DSH04. That is direct evidence the hypothesis was informed by known historical behavior. It is not evidence that DSH04 was selected after seeing its own result; the freeze says it preceded F/G candidate outcomes.",
        "window": "84 monthly decisions over the repeatedly exposed 2020-01-02—2026-11-30 period",
        "evidence": [{"path": "reports/dividend-active-challenger-20261201/round-h/freeze.md", "lines": "3,8,13", "date": "2026-12-01", "quote": "The author had seen 510880 archive history and knew its January distributions; the H design was frozen before F/G candidate outcomes."}],
    },
    "dividend_inherited_known_rule": {
        "classification": "result_informed_followup; distinguish acknowledged adaptation from undisclosed winner reporting",
        "summary": "K was admitted after F–J did not produce a fully qualified candidate; its author had seen F/G/H. DSK02 applies the H04 seasonal transformation S. This proves inherited knowledge and adaptation, but the five K designs were frozen before K accounts and the report retains all candidates.",
        "window": "2020-01-02—2026-11-30; 84 monthly decisions and repeated historical evidence",
        "evidence": [
            {"path": "reports/dividend-active-challenger-20261201/round-k/freeze.md", "lines": "3,5,11", "date": "2026-12-01", "quote": "K follows observed F/G/H and defines DSK02 by applying S based on H04; all historic tests remain on the same sample."},
            {"path": "reports/dividend-active-challenger-20261201/README.md", "lines": "39-43,50", "date": "2026-12-01", "quote": "The report publishes all five H and K candidates, followed by later batches whose eligibility conditions are disclosed."},
        ],
    },
    "dividend_z_cohort_selection": {
        "classification": "predefined_adaptive_cohort_after_prior_exposure; current cohort is frozen before its own account results",
        "summary": "Z explicitly uses already-seen T control results, and only proceeds after X/Y fail the stated DSV03 dual path. However, Z's five candidates and controls are frozen before Z accounts; the README timestamps criteria at 13:32:57 and result receipt at 14:25:58 on 2026-12-02. The report retains all 15 X/Y/Z outcomes. This is legitimate exploratory adaptation plus multiple-testing exposure, not evidence that Z candidates were silently deleted after their own results.",
        "window": "2020-01-02—2026-11-30; 84 monthly decisions; same historic window across X/Y/Z",
        "evidence": [
            {"path": "reports/dividend-frontier-20261202/round-z/freeze.md", "lines": "4,11,15-17,24", "date": "2026-12-02", "quote": "Z admission condition, known T controls (including DST05), original 84-month replay, and candidate definitions are recorded before Z account results."},
            {"path": "reports/dividend-frontier-20261202/README.md", "lines": "42,45", "date": "2026-12-02", "quote": "All 15 candidates are reported; freeze criteria were submitted at 13:32:57 and the Z signed result arrived at 14:25:58."},
        ],
    },
    "dividend_selected_winner": {
        "classification": "observed_winner_within_declared_search_family; no evidence of unreported alternatives",
        "summary": "DSZ04 was the sole hit among 15 declared candidates. Its advantage over DSV03 was +2.60485 pp annualized, but only +0.121 pp versus its direct T parent; drawdown was 1.83 bp inside the limit and both doubled-cost and one-day-delay cases missed the gain condition. The result is a selected historical winner and should carry winner's-curse/multiplicity limitations, while the publication of all 15 outcomes and frozen gates argue against calling it an undisclosed cherry-pick.",
        "window": "2020-01-02—2026-11-30 continuous account; seven independent annual cohorts; same window previously exposed",
        "evidence": [
            {"path": "reports/dividend-frontier-20261202/results.md", "lines": "1-7,13-15,43-48", "date": "2026-12-02", "quote": "Unique threshold hit among 15; +2.605 pp versus DSV03 but about +0.121 pp versus T; only 1.83 bp drawdown margin and both pressure cases miss."},
            {"path": "reports/dividend-frontier-20261202/README.md", "lines": "42,45", "date": "2026-12-02", "quote": "The report declares Z the only successful candidate and reports the complete cohort and pre-result freeze/result timestamps."},
        ],
    },
    "dividend_parent_data_exposure": {
        "classification": "inherited_data-vintage_exposure; separate from winner-selection evidence",
        "summary": "The audit reports that DSZ04's last step only reallocates the already-held banks, but its parent sleeves inherit the seven-industry profit-leader universe. That path used the 2021-07-30 industry taxonomy retrospectively before publication, affecting 18 formation months and 72 leader seats; the audit identifies real DSV03/DSZ04 orders. This is a data-vintage validity issue and must not be conflated with evidence that DSZ04 was cherry-picked after its own outcome.",
        "window": "2019-12 through 2021-05 formations; source taxonomy release 2021-07-30",
        "evidence": [{"path": "reports/lookahead-audit-20261207/README.md", "lines": "17,43-49,97", "date": "2026-12-07", "quote": "The report links the retroactive 2021 industry taxonomy to 18 months/72 seats and actual DSV03/DSZ04 orders, while noting DSZ04's final reweight only acts within the inherited bank holdings."}],
    },
    "dividend_transparent_rank_selection": {
        "classification": "predeclared_selection_rule_with_multiplicity; not evidence of hidden selection",
        "summary": "The DSV03/DSV01 ordering rule was stated as a fixed score among jointly qualified candidates, with the report saying it was recorded before the first N-R3/Q/P outcomes. This is still selection among exposed historical outcomes and does not create prospective confirmation; it is a counterexample to equating any selected winner with undisclosed cherry-picking.",
        "window": "same repeated 2020–2026 historical cohorts",
        "evidence": [{"path": "reports/dividend-active-challenger-20261201/README.md", "lines": "7-21,25", "date": "2026-12-01", "quote": "The candidate ranking rule and thresholds are declared before later outcomes; the report retains the all-candidate family."}],
    },
    "emn_control_sensitivity_counterexample": {
        "classification": "false_positive_guard; apparent high uplift attenuates against a stronger persistent control",
        "summary": "E53-04 showed +8.31 pp against its original control, but persistent matching reduced the increment to +0.36 pp, below 1 pp, and the candidate itself remained negative. This counsels against interpreting a large raw uplift as proof of selection bias or a robust winner without matched controls.",
        "window": "2017–2026 historical evaluation; 57 actual formation interventions",
        "evidence": [
            {"path": "reports/initial-v1/equity_market_neutral.md", "lines": "53-61", "date": "2026-09-09", "quote": "E53-04's original gain was +8.31 pp, with an explicitly retained prospective-validation clue rather than a winner claim."},
            {"path": "reports/second-pass-v1/equity_market_neutral.md", "lines": "3,10", "date": "2026-09-09", "quote": "The persistent matched comparison reduced E53-04's gain to +0.36 pp and the item was closed."},
        ],
    },
    "emn_surviving_signal_counterexample": {
        "classification": "false_kill_guard; mechanism evidence can survive a control without becoming OOS confirmation",
        "summary": "E53-12 retained a +5.25 pp advantage against a persistent control, unlike E53-04. This weakens a blanket claim that the whole EMN family is selected noise, while remaining exposed historical evidence that cannot qualify as independent future confirmation.",
        "window": "2017–2026 historical evaluation; same exposed stock universe and report family",
        "evidence": [{"path": "reports/second-pass-v1/equity_market_neutral.md", "lines": "3,18", "date": "2026-09-09", "quote": "E53-12's matched persistent-control gain remains +5.25 pp; its exact design was nevertheless closed without prospective confirmation."}],
    },
    "emn_exposed_window": {
        "classification": "historically_exposed; no genuine future window found in cited record",
        "summary": "EMN55-01's custom campaign ran 2024-03-26—2026-04-21, while its task started 2026-09-21; the report calls the window exposed and denies independent future confirmation. A later report/start timestamp is not a prospective test if all return dates precede it.",
        "window": "2024-03-26—2026-04-21; 501 sessions and 25 formation dates",
        "evidence": [
            {"path": "reports/research-3eb15588c5a74c969b83dd79908c5d3d/README.md", "lines": "7,24-30", "date": "2026-09-21", "quote": "The custom sample is declared exposed; EMN55-01 failed relative to Base and has no independent future confirmation."},
            {"path": "reports/remaining-bias-audit-20261210/equity_market_neutral/scope.json", "locator": "strategies[].aliases contains EMN55-01; comparisons[].item_id=EMN55-01", "date": "2026-12-10", "quote": "Central comparison started 2026-09-21 and ends 2026-04-21."},
        ],
    },
    "fsta_15_candidate_family": {
        "classification": "declared_15_candidate_family_and_multiplicity_adjustment; not individual evidence of post-result choice",
        "summary": "FSTA02 examined and reported 15 designs. FSTA02-06 had the strongest reported annualized increment (+1.356 pp) and Holm p=0.029985, but Sharpe uplift was only 0.04927 and capacity failed; the exact design was closed. The multiplicity-adjusted result and full table reduce the case for silent winner-only reporting. No record inspected here proves a genuine future window.",
        "window": "2017-01-03—2026-06-09; 2288 sessions; 113 monthly formation dates",
        "evidence": [
            {"path": "reports/fsta-round02/README.md", "lines": "3,5,16-20,28,32-36", "date": "2026-07-11", "quote": "All 15 designs were reviewed, no design qualified, Holm-adjusted significance is reported with the pre-set criteria, and the historical sample is not independent OOS."},
            {"path": "reports/fsta-round02/items/FSTA02-06.md", "lines": "1-3,15-18,41-44", "date": "2026-07-11", "quote": "FSTA02-06 has +1.356 pp annualized, Holm p=0.029985, Sharpe +0.04927, capacity failure, and no economic/deployment promotion."},
        ],
    },
    "fsta_adaptive_followup": {
        "classification": "transparent_result_informed_followup; no demonstrated tuning of the five current candidates after their own outcomes",
        "summary": "FSTA09-01's plan explicitly cites prior FSTA02-06 (+1.356 pp but low Sharpe) and FSTA08-01, then freezes a downside-semideviation variant and a five-candidate family. Its 2017–2026 outcome is exploratory, the direct-parent increment is negative, and no independent prospective return is reported. This is a visible adaptive lineage, not evidence that the new candidate was secretly selected from its own results.",
        "window": "2017-01-03—2026-06-09; 113 monthly formations; first signal 2017-01-26; T+1 execution",
        "evidence": [
            {"path": "reports/research-0569e0df063a4635a2c1510dca665e11/candidates/FSTA09-01/plan.md", "lines": "3,9-15", "date": "2026-09-26", "quote": "The plan cites prior FSTA02-06 and FSTA08-01 outcomes and records a new formula, parent and no parameter search before the current account."},
            {"path": "reports/research-0569e0df063a4635a2c1510dca665e11/candidates/FSTA09-01/review.md", "lines": "3,23,27,31-37", "date": "2026-09-26", "quote": "The new rule's window is exposed, the parent increment is negative, and a future pre-registered window is described as a next test rather than an existing result."},
        ],
    },
    "fsta_diagnostic_window_counterexample": {
        "classification": "outcome_selected_diagnostic_window; explicitly not a signal-selection event",
        "summary": "The best/worst windows are chosen post hoc by relative return for diagnosis and can overlap; the report explicitly says later prices do not feed signals and windows are not independent samples. Such labels must not be counted as strategy-level selection evidence without a link to a formation/selection decision.",
        "window": "FSTA09-01 best_active/defensive_success: 2024-01-11—2024-02-07; windows may overlap",
        "evidence": [{"path": "reports/research-0569e0df063a4635a2c1510dca665e11/candidates/FSTA09-01/review.md", "lines": "46-57", "date": "2026-09-26", "quote": "Windows are selected by realized returns for diagnosis, can overlap, and later price paths do not feed the signal."}],
    },
}

LANE_SEARCH_BOUNDARIES = {
    "trend_following": [
        "Central storage search for TS88-09 (shared_mysql; memory revision 956d30a23ccd8012e4c2ebfbd7336a14888e6f7d9ae7f4d6f439aaaf0c928d16); 190 legacy runs, 40/42 selected documents verified, two archived documents missing, incomplete scope.",
        "Read reports/lookahead-audit-20261207/README.md, reports/trend-ts88-09-debiased-20261207/README.md, docs/research-framework/trend-offensive-spiral.md and lane-specific cited reports; local rg limited to reports/docs.",
        "No lane-specific prospective commitment row or realized return beginning strictly after a commitment was found in the reviewed evidence; C7 has zero matched prospective pairs for TS88-09. This is a bounded search, not proof none exist elsewhere.",
    ],
    "a_share_dividend_income": [
        "Central storage search for DSK02 returned no legacy/current/document matches and reports zero legacy runs for this lane; local historical source reports were inspected directly.",
        "Read dividend-active-challenger-20261201 H/K/T/V source reports and dividend-frontier-20261202 X/Y/Z README, freeze and results, plus the 2026-12-07 lookahead audit.",
        "All cited results are historical 2020–2026 windows; no lane-specific commitment record tied to a genuinely later return interval was found. Central lexical absence does not establish absence from all history.",
    ],
    "equity_market_neutral": [
        "Central storage search for EMN55-01: 177 legacy runs, 79/79 eligible legacy objects searched; lexical current/document matches are bounded and not a full definition census.",
        "Read reports/initial-v1/equity_market_neutral.md, reports/second-pass-v1/equity_market_neutral.md and the complete local task README plus EMN55-01 plan/review.",
        "EMN55-01 ends 2026-04-21 and its campaign started 2026-09-21; no strictly future return interval or commitment record is present in that evidence. No claim that all lane history lacks one.",
    ],
    "financial_sector_tactical_allocation": [
        "Central storage search for FSTA09-01: current memory returned five related FSTA02 records; document search returned 14 matches; seven legacy runs registered and zero legacy objects eligible for external scan.",
        "Read reports/fsta-round02 README, metrics and FSTA02-06 item; reports/research-0569e0df063a4635a2c1510dca665e11 README, candidate plan/review; and reports/all-lane-period-coverage-20261006/fsta-source-admission.md.",
        "FSTA02/FSTA09 windows end 2026-06-09 and 2026-06-09 respectively; no genuine future realized window or lane-specific commitment row was found in the reviewed records. This does not prove absence in unsearched central objects.",
    ],
}


def item_aliases(strategy: dict) -> list[str]:
    aliases = list(strategy.get("aliases") or [])
    aliases.extend(strategy.get("item_ids") or [])
    if strategy.get("item_id"):
        aliases.append(strategy["item_id"])
    return list(dict.fromkeys(str(alias) for alias in aliases if alias))


def build_strategy_map(lane: str, strategies: list[dict]) -> list[dict]:
    mapped = []
    for strategy in strategies:
        aliases = item_aliases(strategy)
        attached = []
        for alias in aliases:
            attached.extend(EVIDENCE.get(lane, {}).get(alias, []))
        attached = list(dict.fromkeys(attached))
        mapped.append(
            {
                "strategy_id": strategy.get("candidate_id") or strategy.get("id"),
                "scope_id": strategy.get("id"),
                "candidate_id": strategy.get("candidate_id"),
                "item_ids_and_aliases": aliases,
                "review_status": "linked_to_direct_evidence" if attached else "no_strategy_specific_direct_selection_record_established",
                "finding_ids": attached,
                "scope_search_boundary": "lane_search_boundary",
            }
        )
    return mapped


def main() -> None:
    lane_results = {}
    scope_manifest = {}
    total = 0
    for lane, binding in SCOPE_BINDINGS.items():
        path = ROOT / lane / "scope.json"
        payload = path.read_bytes()
        actual_sha = hashlib.sha256(payload).hexdigest()
        if actual_sha != binding["sha256"]:
            raise SystemExit(f"Frozen scope SHA mismatch for {lane}: {actual_sha}")
        scope = json.loads(payload.decode("utf-8-sig"))
        if len(scope["strategies"]) != binding["count"]:
            raise SystemExit(f"Frozen scope count mismatch for {lane}")
        lane_results[lane] = {
            "scope_sha256": actual_sha,
            "source_revision": scope.get("source_revision"),
            "central_index_token": scope.get("central_index_token"),
            "strategy_count": len(scope["strategies"]),
            "comparison_count": len(scope["comparisons"]),
            "central_search": CENTRAL_SEARCHES[lane],
            "search_boundary": LANE_SEARCH_BOUNDARIES[lane],
            "strategy_id_map": build_strategy_map(lane, scope["strategies"]),
        }
        scope_manifest[lane] = {
            "scope_sha256": actual_sha,
            "source_revision": scope.get("source_revision"),
            "central_index_token": scope.get("central_index_token"),
            "strategy_count": len(scope["strategies"]),
            "comparison_count": len(scope["comparisons"]),
        }
        total += len(scope["strategies"])

    output = {
        "schema_version": 1,
        "title": "Independent counterexample review: historical strategy selection",
        "review_date": "2026-12-10",
        "read_only": True,
        "scope_binding_note": "The Root-frozen scope.json files were read and SHA-verified; none were modified. Trend SHA is the formal Root-provided SHA.",
        "total_strategy_count": total,
        "total_comparison_count": 4940,
        "scope_bindings": scope_manifest,
        "decision_rules": {
            "direct_selection_evidence_requires": [
                "A dated record that the relevant result/rank was visible before a later strategy, asset-pool, parameter, window or publication choice.",
                "The actual choice and affected strategy IDs are identified; a label or a high result alone is insufficient.",
                "All searched candidates, controls, retries, and period overlap are accounted for when making a winner-selection claim.",
            ],
            "not_sufficient_to_kill_a_strategy": [
                "A strategy was evaluated on an already-exposed historical window, without evidence that the result changed that strategy's design or selection.",
                "A targeted/survivor label, a low p-value, a negative result, or a missing prospective receipt by itself.",
                "Overlapping diagnostic windows selected after the fact, if no evidence shows they fed a formation or reporting decision.",
            ],
            "prospective_confirmation": "Requires a frozen definition identity/commitment timestamp strictly before the first return session, plus realized returns from that later interval. No such complete record was established in this review; unverified does not mean failed or nonexistent.",
        },
        "findings": FINDINGS,
        "lanes": lane_results,
        "overall_conclusion": [
            "Trend has direct evidence that several local rules were added after reading prior results; the older targeted label is meaningful for this lineage but is not a uniform per-strategy selection verdict. Fixed ETF rosters establish coverage uncertainty, not quantified survivor selection for every strategy.",
            "Dividend shows repeated adaptation to prior winners and one transparent winner among 15 declared Z candidates. All cited outcomes remain on the same exposed 2020–2026 history; the full family is disclosed, but multiplicity and limited stress margin remain material.",
            "EMN evidence supports neither a lane-wide selection-bias kill nor a future-confirmation claim. E53-04 attenuates under a stronger matched control, while E53-12 retains a historical mechanism signal; EMN55-01 is fully historical relative to its run date.",
            "FSTA demonstrates a visible 15-candidate multiplicity-adjusted round and an explicitly result-informed FSTA09 follow-up. Significant historical evidence is separated from the pre-set economic/capacity gates; post-hoc diagnostic windows are not counted as signal selection.",
            "The central/local search did not identify a verified lane-specific precommitment followed by a genuinely future return cohort in the reviewed sources. This is a bounded finding and not a claim that no such record exists anywhere.",
        ],
    }
    (ROOT / "selection_review.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
