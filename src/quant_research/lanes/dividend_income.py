"""Mainland cash-dividend lane with the shared, board-aware cash account."""
from pathlib import Path

import pandas as pd

from quant_research.core.admission import DecisionClock
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import Experiment
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy
from quant_research.markets.trading_units import BOARD
from quant_research_signals.dividend_income import after_tax_switch


LANE = "a_share_dividend_income"
INITIAL_CASH = 1_000_000.
MECHANISMS = {
    "DIV01": ("持续派息", "持续派现并分散行业可以改善实收现金的稳定性", "三年最低实付股息率，行业最多四席", "sector_ttm"),
    "DIV02": ("股息覆盖", "由已披露利润和现金或资本支持的派息有较少本金损失", "同财年利润和经营现金流或资本缓冲覆盖", "same_sector"),
    "DIV03": ("税后换股", "用新增收入补偿补税与交易费可以降低无效换手", "持仓级一年股息增量大于 FIFO 补税及双边成本", "ttm"),
    "DIV04": ("基金派现", "有持续实付分配的股票 ETF 能改善现金收入", "实付年数和 TTM 派现率前三位", "etf_equal"),
    "DIV05": ("分散股息来源", "约束间接重叠暴露可以降低最大行业的减派风险", "50/50 双篮子，穿透后发行人 7.5%、行业 25%", "fixed_mix"),
}


class DividendTargets(TargetPolicy):
    """Keep each formation's declared order when several buys compete for cash."""
    def __init__(self, targets, *, clock=None):
        super().__init__(targets, clock=clock)
        if "priority" in targets:
            if targets.priority.isna().any() or targets.duplicated(["formation_date", "priority"]).any():
                raise ValueError("missing or repeated dividend formation priority")
            self.groups = {day: rows.sort_values("priority") for day, rows in self.groups.items()}


class PassiveDividendFund(DividendTargets):
    """Hold all existing ETF units and invest only available cash on decision dates."""
    def __init__(self, targets):
        super().__init__(targets)
        if set(targets.ts_code) != {"510880.SH"} or not targets.target_weight.eq(1.).all():
            raise ValueError("passive dividend Base requires only a full budget for 510880.SH")

    def requests(self, formation, day, quantities):
        requests = super().requests(formation, day, quantities)
        if requests:
            requests["510880.SH"]["invest_available_cash"] = True
        return requests


class TaxAwarePolicy(DividendTargets):
    def __init__(self, targets, yields, multiple):
        super().__init__(targets)
        self.yields = yields
        self.multiple = multiple

    def requests_with_account(self, formation, day, observation):
        if formation not in self.groups:
            return {}
        if observation.as_of != formation:
            raise ValueError("tax observation is not from the requested formation")
        self.clock.check_execution(formation, day)
        ordinary = self.groups[formation]
        target = dict(zip(ordinary.ts_code, ordinary.target_weight))
        target = {s: w for s, w in target.items() if w > 0}
        trailing = self.yields[formation]

        def tax(code):
            return sum(lot.quantity * lot.taxable_per_share * cash_account.tax_rate(lot.acquired, formation)
                       for lot in observation.lots[code])

        def switch_cost(value):
            slip = .0005 * self.multiple
            return (value * 2 * slip + cash_account.transaction_cost(value*(1-slip), formation, True, True,
                        self.multiple, statutory_fixed=True) + cash_account.transaction_cost(value*(1+slip),
                        formation, True, False, self.multiple, statutory_fixed=True))

        weights = after_tax_switch(target, trailing, observation, estimated_cost=switch_cost, potential_tax=tax)
        result = {c: dict(target_weight=w, priority=i, reason="after_tax_formation")
                  for i, (c, w) in enumerate(weights.items())}
        # An incumbent retained because replacement is uneconomic receives no sale or top-up.
        for incumbent in weights.keys() - target.keys():
            result.pop(incumbent)
        result.update({c: dict(target_weight=0., reason="target_out_exit")
                       for c in observation.held if c not in weights})
        return result


class DividendIncomeResearch:
    # Full production publication requires an independent service plan for this new mixed account.
    engineering_entry = "python -m quant_research_signal_runtime.dividend_research"
    computation_dependencies = ("lanes/dividend_income.py", "markets/dividend_income.py",
        "markets/cash_account.py", "markets/book.py", "markets/trading_units.py", "markets/execution_policy.py")
    account_tables = ("daily_equity", "orders", "positions", "tax_ledger", "corporate_actions",
                      "corporate_action_issues", "accounting", "targets", "frozen_targets", "formation_receipt")
    is_fire = False
    execution_units = BOARD

    @staticmethod
    def designs(lane):
        if lane != LANE:
            raise ValueError("unexpected dividend lane")
        return [Experiment(key, lane, 1, name, claim, "同窗净现金、总收益和回撤未同时改善则保留取舍。",
                           formula, key, ("stock_dividend", "fund_div", "raw_market", "published_reports"),
                           "月末收盘后形成，次交易日开盘交易。", "沪深 A 股、核实底层指数的股票 ETF",
                           f"510880、股票 TTM 及机制对照 {control}", "继承已付现金历史，首轮检验跨行业个人红利税账户。",
                           21, 0., 0., 0.) for key, (name, claim, formula, control) in MECHANISMS.items()]

    def __init__(self, lane, context):
        from quant_research_signal_runtime.dividend_research import load_packet
        self.lane = lane
        self.specs = self.designs(lane)
        self.keys = list(MECHANISMS)
        self.clock = DecisionClock()
        self.initial_cash = context.capital_for(lane)
        self.packet = context.get("dividend_income_packet", lambda: load_packet(Path(context.root)))
        self.market = self.packet["market"]
        self.sources = self.packet["sources"]
        self.start = "2020-01-01"
        self.end = str(self.market.calendar[-1].date())

    @property
    def evaluation_sessions(self):
        return self.market.calendar[(self.market.calendar >= self.start) & (self.market.calendar <= self.end)]

    def role_targets(self, role):
        frame = self.packet["targets"]
        result = frame.loc[frame.role.eq(role), ["formation_date", "ts_code", "target_weight", "priority"]].copy()
        if result.empty:
            raise ValueError("missing frozen role " + role)
        return result

    def preflight(self, targets, details):
        DividendTargets(targets, clock=self.clock)
        if details["role"] not in set(self.packet["targets"].role):
            raise ValueError("undeclared dividend-income role")
        decisions = pd.DatetimeIndex(details["decisions"])
        if decisions.has_duplicates or not decisions.isin(self.market.calendar).all():
            raise ValueError("formation calendar differs from packet")
        return {"status":"passed", "formation_count":len(decisions), "source":self.sources}

    def targets(self, key, direction):
        role = {"candidate": key, "base": "base", "control": MECHANISMS[key][-1]}.get(direction, direction)
        if role not in set(self.packet["targets"].role):
            raise ValueError(f"unregistered dividend role {direction}")
        targets = self.role_targets(role)
        decisions = targets.formation_date.drop_duplicates().sort_values()
        return targets, {"role": role, "receipt": targets.copy(), "decisions": list(decisions)}

    @staticmethod
    def account_policy(role):
        return {"base": PassiveDividendFund, "DIV03": TaxAwarePolicy}.get(role, DividendTargets)

    def prepare_accounts(self, role, targets):
        """Bind one frozen role's market and target rules. Every call opens a new cash account."""
        market = self.market
        schedule = cash_account.DividendSchedule(market)
        policy_type = DividendIncomeResearch.account_policy(role)
        policies = {}

        def account(*, start, end, initial_cash, multiple, delay, execution_fault=None):
            cost_key = multiple if policy_type is TaxAwarePolicy else None
            if cost_key not in policies:
                policies[cost_key] = (policy_type(targets, self.packet["yields"], multiple)
                                      if policy_type is TaxAwarePolicy else policy_type(targets))
            return cash_account.replay(market, policies[cost_key], initial_cash=initial_cash, start=start, end=end,
                                       cost_multiple=multiple, delay=delay, dividend_income=True,
                                       dividend_schedule=schedule, execution_units=BOARD, execution_fault=execution_fault)
        return account

    def account(self, role, targets, *, start, end, initial_cash, multiple, delay):
        run = DividendIncomeResearch.prepare_accounts(self, role, targets)
        return run(start=start, end=end, initial_cash=initial_cash, multiple=multiple, delay=delay)

    def audit(self, result, targets, cost=1.):
        return audit_cash_account(result, initial_cash=self.initial_cash, execution_units=BOARD)

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        if withdrawal:
            raise ValueError("withdrawal scenario not part of the dividend contract")
        result = self.account(details["role"], targets, start=self.start, end=self.end,
                              initial_cash=self.initial_cash, multiple=cost, delay=delay)
        result["frozen_targets"] = targets
        result["formation_receipt"] = details["receipt"]
        return result, self.audit(result, targets, cost)
