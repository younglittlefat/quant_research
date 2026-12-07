"""Operator-approved dividend search on a pinned market revision and cash-account contract."""
from contextlib import contextmanager
from hashlib import sha256

import pandas as pd

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.dividend_income import DividendIncomeResearch, LANE
from . import dividend_first_round as mixed
from .protocol import digest, exact_fields, parse_json, require


RUNNER = "dividend_search"
SCHEMA = "qr-dividend-search-v1"
NARROW_POOL = "710e22446652c9fd3f2e5972a435e78bc700f654e4a94362e4a9b63a0b0c8917"
BROAD_POOL = "cd06f4eb738184b642ef978192a71b476411280fa1d9a660149856e5e2926afe"
SECTOR_POOL = "1c7d95917e568c737b2b03f5dbae2c0921c4258f507c330488fcc2d57daaa762"
NARROW_POOL_R1 = "487302f057a8bf2ca97b7afc9e09ec6d01d8b8dd416177d22daeee84327acd99"
BROAD_POOL_R1 = "55deddb97e32934c568c498696f150107ae6f5587f6a25ee126420770072546b"
SECTOR_POOL_R1 = "d7d9c4f8446148a36591df7102f3e45489c28fe243c78b36e0f343fcff910272"
INCOME_RISK = "38d411f4d35f304059c36b23ab50a72e9f7148a03621391dbc311dd596f23f7c"
ACTIVE_CHALLENGER = "e60d78e24e4d31ddb9d815358cb007663372674ea189130d8842cc7a094a857f"
DIVIDEND_COMPETITION = "93b837db7960fb9976052b2a113c0ff4534fe8abaa8519c4e0c2f0f65662b809"
RECORD_CALENDAR = "9a20bd76f4d478d44099bb796820497acdd712c0d5b88d2c2000c0a06c150544"
SECTOR_LEADERSHIP = "824768b8abd0d3be0882cf887de10755c6f256be0f254638ca32e2536ea68612"
INTRAMONTH_RISK = "973c60c2d5c556c31e8e69c978ca1d453217ccfaba7d429656628098bd5c1791"
CAPITAL_QUALITY = "5cf5ff2697b7e6458dfffaa8b684ab32fbfc17cc382f202886431d5cc11690d1"
RELATIVE_VALUE = "14b69fd03162783182f8fab6f4a771d962759eba0bb0eaf1194bb8d9776c130a"
PROFIT_LEADERS = "1510d334d74bbe7789b32196092ffc22b84c9906e455ae7f9a541e1ae842e56b"
LEADER_CONFIRMATION = "0bdd5e1fd6ca4b8d75b7f1bf398e72f9010341bd73fd4c836f26ebdf501a4eac"
INDEX_INCOME = "a674c0ad05628817e14c793925d0e9e3046a0db19f32267c829d136b56564d95"
PROFIT_LEADERS_R3 = "d65a488dd0518be9905f04ca5985a3c4c6db561fb9e6e1ab91ee5ef13705993c"
LEADER_CONFIRMATION_R3 = "0d1a4223209cc49d53b9a0cbbc16b7c645d4a2cbc42124bdebfe250494a3e626"
SLEEVE_LEADERSHIP = "c560ca6fb33fa3f9979b9975b3f43e769614ed294b58fa58cd438da19644a417"
GROWTH_BUDGET = "c0d544121479e89d35f92df6f966240be313feb08a6bc3f03fcfd4abfe940fb4"
TREND_DIVERSIFICATION = "c6b7f0287fa5fd02fec49a1b3a01ce68943cb742e84dad98c84fd61c378c2574"
CORE_RISK_BUDGET = "5b7061e3eb7092fbd02ea914fcacae9a0dab190eddf1416a46b4c59820476f79"
CASH_COVERAGE = "0e9f84b28329b0af0115bf8ed7b4fc8b83a8e42939d3b35b75268b33f5be2444"
DEFENSIVE_DIVERSIFICATION = "120052a8fae72cf0d304af329728f41a48a083b3160422f558797c2b68c9b791"
TRAILING_RISK = "5b737061b5809edb375e251a85ba75bd2d5eafd68bc56b425a54f323870d6656"
INCOME_FRONTIER = "3699d3efaed0ec70e5a5b3b0587ced077a552bd4789a4793f6e17c208a2eafdc"
RISK_FRONTIER = "ec3998c182888e6b09df9ba95f99a90daa9ea750f0e2f1421411230cc94da6a0"
BREADTH_FRONTIER = "2a71f3890c72998ec75cdec3cd0ac3bf2246e5c644d12871c877b7260000bf4d"
ORIGINAL_MARKET = (mixed.INPUT, mixed.PACKET)
REVISED_MARKET = (
    "8ebe40421b30e4a594fc3f5413ec6c7a2be682b6aad5f62503f6c0304e11a64b",
    "2cc2d857801380e8518efb6570e82a07fc891849d17c06e18d500613bd2de54a",
)
LEADER_MARKET = (
    "d5d230edb7f24f5ad79485bb4e96e7fc1bcd2ab860a626b24ec0f664c0ddfb49",
    "a4ed3f0b433465c2c9a44d35db16dbb0c0a63e16a990a491468275146aabd734",
)
CORRECTED_LEADER_MARKET = (
    "f1a599fb50b16ef79b5894eea44452243c142d2e3538d7ea7891e518ba1a1be0",
    "8fd04f8e3b3f97fe333594cb4d22e87216da4a7efd9011c2895725a76f30a32c",
)
CANDIDATES = {
    BREADTH_FRONTIER: ("DSZ01", "DSZ02", "DSZ03", "DSZ04", "DSZ05"),
    RISK_FRONTIER: ("DSY01", "DSY02", "DSY03", "DSY04", "DSY05"),
    INCOME_FRONTIER: ("DSX01", "DSX02", "DSX03", "DSX04", "DSX05"),
    NARROW_POOL: ("DSS01", "DSS02", "DSS03", "DSS04", "DSS05"),
    BROAD_POOL: ("DSB01", "DSB02", "DSB03", "DSB04", "DSB05"),
    SECTOR_POOL: ("DSC01", "DSC02", "DSC03", "DSC04", "DSC05"),
    INCOME_RISK: ("DSD01", "DSD02", "DSD03", "DSD04", "DSD05"),
    ACTIVE_CHALLENGER: ("DSF01", "DSF02", "DSF03", "DSF04", "DSF05"),
    DIVIDEND_COMPETITION: ("DSG01", "DSG02", "DSG03", "DSG04", "DSG05"),
    RECORD_CALENDAR: ("DSH01", "DSH02", "DSH03", "DSH04", "DSH05"),
    SECTOR_LEADERSHIP: ("DSI01", "DSI02", "DSI03", "DSI04", "DSI05"),
    INTRAMONTH_RISK: ("DSJ01", "DSJ02", "DSJ03", "DSJ04", "DSJ05"),
    CAPITAL_QUALITY: ("DSK01", "DSK02", "DSK03", "DSK04", "DSK05"),
    RELATIVE_VALUE: ("DSL01", "DSL02", "DSL03", "DSL04", "DSL05"),
    PROFIT_LEADERS: ("DSM01", "DSM02", "DSM03", "DSM04", "DSM05"),
    LEADER_CONFIRMATION: ("DSN01", "DSN02", "DSN03", "DSN04", "DSN05"),
    INDEX_INCOME: ("DSO01", "DSO02", "DSO03", "DSO04", "DSO05"),
    SLEEVE_LEADERSHIP: ("DSP01", "DSP02", "DSP03", "DSP04", "DSP05"),
    GROWTH_BUDGET: ("DSQ01", "DSQ02", "DSQ03", "DSQ04", "DSQ05"),
    TREND_DIVERSIFICATION: ("DSR01", "DSR02", "DSR03", "DSR04", "DSR05"),
    CORE_RISK_BUDGET: ("DST01", "DST02", "DST03", "DST04", "DST05"),
    CASH_COVERAGE: ("DSU01", "DSU02", "DSU03", "DSU04", "DSU05"),
    DEFENSIVE_DIVERSIFICATION: ("DSV01", "DSV02", "DSV03", "DSV04", "DSV05"),
    TRAILING_RISK: ("DSW01", "DSW02", "DSW03", "DSW04", "DSW05"),
}
APPROVED = {
    BREADTH_FRONTIER: ("dividend-frontier-20261202-z", BREADTH_FRONTIER, CORRECTED_LEADER_MARKET),
    RISK_FRONTIER: ("dividend-frontier-20261202-y", RISK_FRONTIER, CORRECTED_LEADER_MARKET),
    INCOME_FRONTIER: ("dividend-frontier-20261202-x", INCOME_FRONTIER, CORRECTED_LEADER_MARKET),
    NARROW_POOL: ("dividend-advantage-search-20261201-a", NARROW_POOL, ORIGINAL_MARKET),
    BROAD_POOL: ("dividend-advantage-search-20261201-b", BROAD_POOL, ORIGINAL_MARKET),
    SECTOR_POOL: ("dividend-advantage-search-20261201-c", SECTOR_POOL, ORIGINAL_MARKET),
    NARROW_POOL_R1: ("dividend-advantage-search-20261201-a-r1", NARROW_POOL, REVISED_MARKET),
    BROAD_POOL_R1: ("dividend-advantage-search-20261201-b-r1", BROAD_POOL, REVISED_MARKET),
    SECTOR_POOL_R1: ("dividend-advantage-search-20261201-c-r1", SECTOR_POOL, REVISED_MARKET),
    INCOME_RISK: ("dividend-advantage-search-20261201-d", INCOME_RISK, REVISED_MARKET),
    ACTIVE_CHALLENGER: ("dividend-active-challenger-20261201-f", ACTIVE_CHALLENGER, REVISED_MARKET),
    DIVIDEND_COMPETITION: ("dividend-active-challenger-20261201-g", DIVIDEND_COMPETITION, REVISED_MARKET),
    RECORD_CALENDAR: ("dividend-active-challenger-20261201-h", RECORD_CALENDAR, REVISED_MARKET),
    SECTOR_LEADERSHIP: ("dividend-active-challenger-20261201-i", SECTOR_LEADERSHIP, REVISED_MARKET),
    INTRAMONTH_RISK: ("dividend-active-challenger-20261201-j", INTRAMONTH_RISK, REVISED_MARKET),
    CAPITAL_QUALITY: ("dividend-active-challenger-20261201-k", CAPITAL_QUALITY, REVISED_MARKET),
    RELATIVE_VALUE: ("dividend-active-challenger-20261201-l", RELATIVE_VALUE, REVISED_MARKET),
    PROFIT_LEADERS: ("dividend-active-challenger-20261201-m", PROFIT_LEADERS, LEADER_MARKET),
    LEADER_CONFIRMATION: ("dividend-active-challenger-20261201-n", LEADER_CONFIRMATION, LEADER_MARKET),
    INDEX_INCOME: ("dividend-active-challenger-20261201-o", INDEX_INCOME, LEADER_MARKET),
    PROFIT_LEADERS_R3: ("dividend-active-challenger-20261201-m-r3", PROFIT_LEADERS, CORRECTED_LEADER_MARKET),
    LEADER_CONFIRMATION_R3: ("dividend-active-challenger-20261201-n-r3", LEADER_CONFIRMATION, CORRECTED_LEADER_MARKET),
    SLEEVE_LEADERSHIP: ("dividend-active-challenger-20261201-p-r3", SLEEVE_LEADERSHIP, CORRECTED_LEADER_MARKET),
    GROWTH_BUDGET: ("dividend-active-challenger-20261201-q", GROWTH_BUDGET, CORRECTED_LEADER_MARKET),
    TREND_DIVERSIFICATION: ("dividend-active-challenger-20261201-r", TREND_DIVERSIFICATION, CORRECTED_LEADER_MARKET),
    CORE_RISK_BUDGET: ("dividend-active-challenger-20261201-t", CORE_RISK_BUDGET, CORRECTED_LEADER_MARKET),
    CASH_COVERAGE: ("dividend-active-challenger-20261201-u", CASH_COVERAGE, CORRECTED_LEADER_MARKET),
    DEFENSIVE_DIVERSIFICATION: ("dividend-active-challenger-20261201-v", DEFENSIVE_DIVERSIFICATION,
                                CORRECTED_LEADER_MARKET),
    TRAILING_RISK: ("dividend-active-challenger-20261201-w", TRAILING_RISK, CORRECTED_LEADER_MARKET),
}


def _contract(freeze):
    require(digest(freeze) and freeze in APPROVED, "unapproved_dividend_search_contract")
    return APPROVED[freeze]


def approved_sources(freeze):
    _, _, (source, packet) = _contract(freeze)
    return {"input_zip_sha256": source, "packet_sha256": packet}


def validate_definition(definition):
    exact_fields(definition, ("schema", "study_id", "candidates", "controls", "freeze_sha256"),
                 "invalid_dividend_search_definition")
    study, family, _ = _contract(definition["freeze_sha256"])
    candidates = CANDIDATES[family]
    require(definition["schema"] == SCHEMA and definition["study_id"] == study
            and definition["candidates"] == list(candidates)
            and definition["controls"] == ["control_" + name for name in candidates],
            "unapproved_dividend_search_contract")
    return definition


def _approved_bytes(store, ref):
    exact_fields(ref, ("sha256", "bytes"), "invalid_dividend_search_ref")
    require(digest(ref["sha256"]) and type(ref["bytes"]) is int and ref["bytes"] > 0, "invalid_dividend_search_ref")
    raw = store.resolve(ref["sha256"]).read_bytes()
    require(len(raw) == ref["bytes"] and sha256(raw).hexdigest() == ref["sha256"], "dividend_search_input_differs")
    return raw


def approved_roles(archive, plan):
    execution = plan["execution"]
    fields = ["definition_ref", "freeze_ref", "input_zip_sha256", "packet_sha256"]
    if "opening_clock" in execution:
        require(execution["opening_clock"] in ("legacy_v1", "pre_open_v2"), "invalid_dividend_opening_clock")
        fields.append("opening_clock")
    exact_fields(execution, fields,
                 "invalid_dividend_search_execution")
    definition = validate_definition(parse_json(_approved_bytes(archive, execution["definition_ref"])))
    _approved_bytes(archive, execution["freeze_ref"])
    roles = [*definition["candidates"], "base", *definition["controls"]]
    require(plan["lane"] == LANE and plan["task_id"] == definition["study_id"]
            and plan["trial_id"] == definition["study_id"] + ":batch"
            and plan["definition_sha256"] == execution["definition_ref"]["sha256"]
            and plan["plan_revision"] == canonical_hash(execution)
            and execution["freeze_ref"]["sha256"] == definition["freeze_sha256"]
            and plan["accounts"] == mixed.matrix(roles), "dividend_search_plan_differs")
    require(all(execution[key] == value for key, value in approved_sources(definition["freeze_sha256"]).items()),
            "dividend_search_market_differs")
    return roles


@contextmanager
def prepared_adapter(archive, execution, roles):
    from quant_research_signal_runtime.dividend_broader_features import BroaderFormations
    from quant_research_signal_runtime.dividend_income_risk_features import IncomeRiskFormations
    from quant_research_signal_runtime.dividend_search_features import SearchFormations
    from quant_research_signal_runtime.dividend_sector_features import SectorFormations

    observers = {NARROW_POOL: SearchFormations, BROAD_POOL: BroaderFormations,
                 SECTOR_POOL: SectorFormations, INCOME_RISK: IncomeRiskFormations}
    _, family, market = _contract(execution["freeze_ref"]["sha256"])
    if family == ACTIVE_CHALLENGER:
        from quant_research_signal_runtime.dividend_challenger_features import ChallengerFormations

        observers[ACTIVE_CHALLENGER] = ChallengerFormations
    elif family == DIVIDEND_COMPETITION:
        from quant_research_signal_runtime.dividend_competition_features import DividendCompetitionFormations

        observers[DIVIDEND_COMPETITION] = DividendCompetitionFormations
    elif family == RECORD_CALENDAR:
        from quant_research_signal_runtime.dividend_calendar_income_features import DividendCalendarIncomeFormations

        observers[RECORD_CALENDAR] = DividendCalendarIncomeFormations
    elif family == SECTOR_LEADERSHIP:
        from quant_research_signal_runtime.dividend_sector_leadership_features import DividendSectorLeadershipFormations

        observers[SECTOR_LEADERSHIP] = DividendSectorLeadershipFormations
    elif family == INTRAMONTH_RISK:
        from quant_research_signal_runtime.dividend_intramonth_features import DividendIntramonthFormations

        observers[INTRAMONTH_RISK] = DividendIntramonthFormations
    elif family == CAPITAL_QUALITY:
        from quant_research_signal_runtime.dividend_capital_quality_features import DividendCapitalQualityFormations

        observers[CAPITAL_QUALITY] = DividendCapitalQualityFormations
    elif family == RELATIVE_VALUE:
        from quant_research_signal_runtime.dividend_relative_value_features import DividendRelativeValueFormations

        observers[RELATIVE_VALUE] = DividendRelativeValueFormations
    elif family == PROFIT_LEADERS:
        from quant_research_signal_runtime.dividend_profit_leader_features import DividendProfitLeaderFormations

        observers[PROFIT_LEADERS] = DividendProfitLeaderFormations
    elif family == LEADER_CONFIRMATION:
        from quant_research_signal_runtime.dividend_leader_confirmation_features import DividendLeaderConfirmationFormations

        observers[LEADER_CONFIRMATION] = DividendLeaderConfirmationFormations
    elif family == INDEX_INCOME:
        from quant_research_signal_runtime.dividend_index_income_features import DividendIndexIncomeFormations

        observers[INDEX_INCOME] = DividendIndexIncomeFormations
    elif family == SLEEVE_LEADERSHIP:
        from quant_research_signal_runtime.dividend_sleeve_leadership_features import DividendSleeveLeadershipFormations

        observers[SLEEVE_LEADERSHIP] = DividendSleeveLeadershipFormations
    elif family == GROWTH_BUDGET:
        from quant_research_signal_runtime.dividend_growth_budget_features import DividendGrowthBudgetFormations

        observers[GROWTH_BUDGET] = DividendGrowthBudgetFormations
    elif family == TREND_DIVERSIFICATION:
        from quant_research_signal_runtime.dividend_trend_diversification_features import DividendTrendDiversificationFormations

        observers[TREND_DIVERSIFICATION] = DividendTrendDiversificationFormations
    elif family == CORE_RISK_BUDGET:
        from quant_research_signal_runtime.dividend_core_risk_budget_features import DividendCoreRiskBudgetFormations

        observers[CORE_RISK_BUDGET] = DividendCoreRiskBudgetFormations
    elif family == CASH_COVERAGE:
        from quant_research_signal_runtime.dividend_cash_coverage_features import DividendCashCoverageFormations

        observers[CASH_COVERAGE] = DividendCashCoverageFormations
    elif family == DEFENSIVE_DIVERSIFICATION:
        from quant_research_signal_runtime.dividend_defensive_diversification_features import (
            DividendDefensiveDiversificationFormations,
        )

        observers[DEFENSIVE_DIVERSIFICATION] = DividendDefensiveDiversificationFormations
    elif family == TRAILING_RISK:
        from quant_research_signal_runtime.dividend_trailing_risk_features import DividendTrailingRiskFormations

        observers[TRAILING_RISK] = DividendTrailingRiskFormations
    if family == INCOME_FRONTIER:
        from quant_research_signal_runtime.dividend_frontier_features import DividendFrontierFormations

        observers[INCOME_FRONTIER] = DividendFrontierFormations
    if family == RISK_FRONTIER:
        from quant_research_signal_runtime.dividend_frontier_y_features import DividendFrontierYFormations

        observers[RISK_FRONTIER] = DividendFrontierYFormations
    if family == BREADTH_FRONTIER:
        from quant_research_signal_runtime.dividend_frontier_z_features import DividendFrontierZFormations

        observers[BREADTH_FRONTIER] = DividendFrontierZFormations
    observer = observers[family]
    sources = {k: execution[k] for k in ("input_zip_sha256", "packet_sha256")}
    with mixed.inputs(archive, sources, approved=market) as root:
        adapter = DividendIncomeResearch(LANE, Context(root))
        if "opening_clock" in execution:
            adapter.market = adapter.market.with_opening_clock(execution["opening_clock"])
        targets, yields = mixed._signals(root, observer)
        require(set(targets.role) == set(roles) and set(targets.ts_code) <= set(adapter.market.codes),
                "dividend_search_target_universe_differs")
        if family == RELATIVE_VALUE:
            require(not targets.ts_code.eq("511010.SH").any(), "unexpected_dividend_observation_bond_target")
        days = set(targets.loc[targets.role.eq("base"), "formation_date"])
        if family in (INTRAMONTH_RISK, TRAILING_RISK):
            check_intramonth_calendar(targets, days, adapter.market.calendar, family=family)
        else:
            require(all(set(group.formation_date) == days for _, group in targets.groupby("role")),
                    "dividend_search_formation_calendar_differs")
        adapter.packet.update(targets=targets, yields=yields)
        adapter.stress_industry_path = root / "input/industry.parquet"
        yield adapter


def check_intramonth_calendar(targets, month_ends, calendar, *, family=INTRAMONTH_RISK):
    """Check each frozen intramonth formation calendar before any account runs."""
    monthly_roles = {
        INTRAMONTH_RISK: {"base", "control_DSJ01", "control_DSJ02", "control_DSJ03"},
        TRAILING_RISK: {"base", "control_DSW01", "control_DSW05"},
    }[family]
    require(len(month_ends) == 84 and month_ends <= set(calendar), "dividend_intramonth_anchors_differ")
    first, last = min(month_ends), max(month_ends)
    sessions = set(calendar[(calendar >= first) & (calendar <= last)])
    require(not targets.duplicated(["role", "formation_date", "ts_code"]).any()
            and not targets.duplicated(["role", "formation_date", "priority"]).any(),
            "duplicate_dividend_intramonth_targets")
    streams = {}
    for role, group in targets.groupby("role"):
        dates = set(group.formation_date)
        require(month_ends <= dates <= sessions and (role not in monthly_roles or dates == month_ends),
                "dividend_intramonth_formation_calendar_differs")
        stream = {}
        previous = None
        for day, target in group.groupby("formation_date", sort=True):
            ordered = target.sort_values("priority")
            symbols = list(ordered.ts_code)
            require(list(ordered.priority) == list(range(len(symbols)))
                    and symbols == sorted(symbols, key=lambda code: (code == "510880.SH", code)),
                    "dividend_intramonth_target_order_differs")
            weights = tuple(zip(symbols, ordered.target_weight))
            require(day in month_ends or weights != previous, "repeated_dividend_intramonth_target")
            stream[day] = weights
            previous = weights
        streams[role] = stream
    if family == INTRAMONTH_RISK:
        require(streams["DSJ02"] == streams["control_DSJ04"] == streams["control_DSJ05"],
                "dividend_intramonth_control_targets_differ")
    else:
        weekly_dates = set(streams["DSW05"]) - month_ends
        require(all(day.weekday() == 4 for day in weekly_dates), "dividend_intramonth_weekly_calendar_differs")


def observed_quote_gap(row, exc):
    return (row["role"] != "base" and exc.layer == "valuation" and exc.reason == "unexplained held quote gap"
            and set(exc.context) == {"day", "instrument"})


def check_orders(row, tables, target, calendar):
    """Match every declared signal weight and delay to the actual account's order requests."""
    start, end = mixed.bounds(row["cohort"])
    rank = calendar.get_indexer(target.formation_date)
    require((rank >= 0).all(), "dividend_search_formation_outside_calendar")
    execution_rank = rank + mixed.SCENARIOS[row["scenario"]][1]
    active = execution_rank < len(calendar)
    expected = target.loc[active, ["formation_date", "ts_code", "target_weight"]].copy()
    expected["trade_date"] = calendar.take(execution_rank[active])
    expected = expected.loc[expected.trade_date.between(start, end)].rename(columns={"formation_date": "formation"})
    actual = tables["targets"]
    require(len(expected) > 0 and not actual.empty, "missing_dividend_search_target_requests")
    declared = actual.loc[actual.reason.eq("frozen_formation")]
    exits = actual.loc[~actual.reason.eq("frozen_formation")]
    require(exits.reason.eq("target_out_exit").all() and exits.target_weight.eq(0).all(),
            "unexpected_dividend_search_order")
    keys = ["formation", "trade_date", "ts_code"]
    want = expected.set_index(keys).target_weight.sort_index()
    got = declared.set_index(keys).target_weight.sort_index()
    pd.testing.assert_series_equal(got, want, check_exact=True, check_dtype=False)
    # Every target request goes through the engine and produces one order, including an unfilled request.
    orders = tables["orders"]
    require(actual.target_id.is_unique and orders.target_id.is_unique and
            set(actual.target_id) == set(orders.target_id), "dividend_search_order_ids_differ")
    paired = actual.set_index("target_id")[keys].sort_index()
    pd.testing.assert_frame_equal(paired, orders.set_index("target_id")[keys].sort_index(), check_exact=True)
    if len(exits):
        scheduled = pd.MultiIndex.from_frame(expected[["formation", "trade_date"]].drop_duplicates())
        sold = orders.set_index("target_id").loc[exits.target_id]
        require(pd.MultiIndex.from_frame(exits[["formation", "trade_date"]]).isin(scheduled).all()
                and sold.old_quantity.gt(0).all() and sold.requested_quantity.eq(-sold.old_quantity).all(),
                "invalid_dividend_search_exit")


def evaluate(row, tables, target, calendar):
    check_orders(row, tables, target, calendar)
    try:
        return mixed.verified_summary(row, tables, target, calendar)
    except EvidenceError as exc:
        if row["role"] == "base" or (exc.layer, exc.reason) != ("corporate_action", "held corporate action unresolved"):
            raise
        # All eight tables, including the held event and its valuation evidence, stay in the signed bundle.
        return {**row, "status": "unavailable", "reason": str(exc)}


def runner(archive, _build, plan):
    roles = approved_roles(archive, plan)
    revision = plan["plan_revision"]

    def replay(execution, output):
        require(canonical_hash(execution) == revision, "dividend_search_execution_differs")
        with prepared_adapter(archive, execution, roles) as adapter:
            return mixed.replay_accounts(adapter, roles, execution, output, accept_gap=observed_quote_gap)

    def verify(execution, output, receipt):
        require(canonical_hash(execution) == revision, "dividend_search_execution_differs")
        with prepared_adapter(archive, execution, roles) as adapter:
            return mixed.verify_accounts(adapter, roles, execution, output, receipt, accept_gap=observed_quote_gap,
                                         evaluate=evaluate, scope="dividend_search_history",
                                         audit_version="dividend_search_account_v1")

    return replay, verify
