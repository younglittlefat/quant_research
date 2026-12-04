"""Five preregistered accounting-complement variants on the native FIRE book."""
from pathlib import Path
import pandas as pd
import numpy as np

from quant_research.adapters.storage import Snapshot
from quant_research.adapters.market_inputs import load_stock_market
from quant_research.core.admission import allocation_feasibility
from quant_research.core.experiment import Experiment, EvidenceError
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference, DailyCarryPolicy
from quant_research.lanes import stocks
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy, CashMarket

MODELS = {
    'cash_backed_distribution': ('经营现金与经常利润共同支持的分红', ('cash_distribution', 'recurring_earnings')),
    'working_capital_self_funding': ('客户和供应商共同支持的营运融资', ('customer_funding', 'supplier_credit')),
    'productive_self_funded_growth': ('资产周转与现金自筹扩产的结合', ('asset_productivity', 'self_funded_capex')),
    'pricing_cost_retention': ('定价能力和费用约束共同留存利润', ('pricing_power', 'overhead_discipline')),
    'tangible_balance_resilience': ('低负债与少无形资产的偿付韧性', ('balance_resilience', 'intangible_fragility')),
}


def designs():
    return [Experiment(
        item_id=f'FIRE-R6-{i:02}', lane='bank_fire_cashflow', round_number=41,
        mechanism=name, hypothesis=name+'可能提高税费和既定提款后的收益质量。',
        falsifier='相对真实每日Base或行业匹配控制的收益风险不改善、反向控制未败、压力失效即拒绝替代；完整交付后如实复盘。',
        formula='min(cross-sectional percentile('+a+'), percentile('+b+')); same-fiscal annual-report visibility; industry/size/beta/vol/liquidity residual; top10 industry-cap2, each7.5%; 17.5%511010+7.5%511260; 60-session formation;1m cash start',
        formula_key='bank_fire_cashflow:round6:'+key+':complement-minrank-v1',
        sources=('frozen annual financial statements', 'formation_features', 'native raw quotes and actions'),
        timing='财报max(ann_date,f_ann_date)后一交易日起可见；形成日23:59，下一交易日09:30原始开盘；当前版本历史非独立首次披露归档。',
        universe='PIT沪深主板流通市值上70%；正历史股息率；两项来源均完整；国债511010/511260。',
        comparison='真实部署Base、独立同行业风险匹配、反向信息；同cohort普通、2倍费用、延迟及提款。',
        historical_delta='明确为F40单项财务机制的互补组合变体；min秩要求两项经济条件同时成立，非旧单项重跑或调参数；历史已暴露。',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,(name,(a,b))) in enumerate(MODELS.items(),1)]


class FIRERound6(FIREReference):
    """One unchanged native cash engine; economic schedule lives in receipt."""
    def __init__(self, context, *, start='2022-01-04', end='2025-12-31'):
        super().__init__(context, start=start, end=end)
        self.sources['stocks'] = context.snapshot('stocks').identity
        def union_market():
            # The native FIRE export covers its historical selection universe,
            # not every member of the independent annual-financial snapshot.
            # Add only absent real carriers; keep all original FIRE cells/events.
            extra = load_stock_market(context.snapshot('stocks'))
            codes = sorted(set(extra.codes)-set(self.market.codes))
            dates = extra.calendar.get_indexer(self.market.calendar)
            valid = dates>=0
            arrays = {}
            for field, values in self.market.arrays.items():
                added = np.full((len(dates),len(codes)),np.nan)
                added[valid] = extra.arrays[field][np.ix_(dates[valid],[extra.code_index[c] for c in codes])]
                arrays[field] = np.column_stack([values,added])
            selected=set(codes)
            return CashMarket(self.market.calendar,self.market.codes+codes,self.market.stocks|selected,arrays,
                self.market.actions+[e for e in extra.actions if e['ts_code'] in selected],
                self.market.action_issues+[e for e in extra.action_issues if e['ts_code'] in selected],
                self.market.suspensions|{e for e in extra.suspensions if e[1] in selected},
                {**self.market.delisted,**{k:v for k,v in extra.delisted.items() if k in selected}},
                {**self.market.pauses,**{k:v for k,v in extra.pauses.items() if k in selected}})
        self.market=context.get('round6_fire_union_market',union_market)
        self.session = {'start': self.start, 'end': self.end,
                        'required_instruments': list(self.required_instruments)}
        self.keys, self.specs = list(MODELS), designs()
        self.computation_dependencies = (*self.computation_dependencies,
                                         'lanes/fire_complements.py', 'lanes/stocks.py')

    def base_targets(self):
        targets, details = super().base_targets()
        details['receipt']['economic_policy'] = 'deployed_daily_carry'
        details['mode'] = 'deployed_daily_carry'
        return targets, details

    def feature_frame(self):
        def build():
            snap = self.context.snapshot('stocks')
            q = snap.table('quotes')
            calendar = pd.DatetimeIndex(sorted(pd.to_datetime(q.trade_date).unique()))
            f = stocks.build(snap, calendar)
            for key, (_, fields) in MODELS.items():
                ranks = f.groupby('formation_date')[list(fields)].rank(pct=True)
                f[key] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
            return f
        return self.context.get('round6_fire_features', build)

    def targets(self, key, direction):
        targets, receipt = stocks.targets(self.feature_frame(), self.lane, key, direction=direction, end=self.end)
        receipt['economic_policy'] = 'formation60'
        return targets, {'receipt': receipt, 'decisions': pd.DatetimeIndex(receipt.formation_date), 'mode': 'formation60',
                         'implementation':{'signal_start':str(pd.to_datetime(receipt.formation_date).min().date()),
                                           'required_instruments':list(self.required_instruments)}}

    def preflight(self, targets, details):
        if details.get('mode') == 'deployed_daily_carry':
            return super().preflight(targets, details)
        TargetPolicy(targets, clock=self.clock)
        missing = sorted(set(targets.ts_code)-set(self.market.codes))
        if missing:
            raise EvidenceError('source', 'candidate carrier absent from native FIRE market', instruments=missing)
        day = pd.to_datetime(targets.formation_date).min()
        first = targets[pd.to_datetime(targets.formation_date).eq(day)].set_index('ts_code').target_weight.sort_index()
        marks = {code:self.market.quote(day, code)['close'] for code in first.index}
        return allocation_feasibility(first, marks, initial_cash=self.initial_cash,
                                      required_instruments=self.required_instruments, reserve_fraction=.08)

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id, **execution_cost):
        policy = DailyCarryPolicy(targets, clock=self.clock) if details.get('mode') == 'deployed_daily_carry' else TargetPolicy(targets, slot_limit=14, clock=self.clock)
        result = cash_account.replay(self.market, policy, initial_cash=self.initial_cash,
            start=self.start, end=self.end, cost_multiple=cost, delay=delay, withdrawal=withdrawal,
            execution_units=self.execution_units, share_exchange=self.share_exchange,
            **execution_cost)
        audit = self.audit(result, targets, cost, **execution_cost)
        for table in result.values():
            if isinstance(table, pd.DataFrame) and not len(table.columns):
                table.columns = pd.Index([], dtype='object')
        result['frozen_targets'], result['formation_receipt'] = targets, details['receipt']
        return result, audit


def prepare(request):
    config = request['config']
    adapter = FIRERound6(Context(Path(config['snapshot_root']), initial_cash=request['execution']['initial_cash']),
                        **request['window'])
    if adapter.sources != config['source_identities']:
        raise EvidenceError('source', 'frozen FIRE/stock source changed')
    targets, details = adapter.base_targets()
    return {'adapter': adapter, 'targets': targets, 'details': details, 'sessions': adapter.evaluation_sessions}
