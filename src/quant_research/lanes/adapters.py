"""Lane-owned orchestration; the runner consumes this small interface."""
from pathlib import Path
import math
import pandas as pd
from quant_research.adapters.storage import Snapshot, ResearchTiming, timing_context
from quant_research.core.experiment import canonical_hash
from quant_research.adapters.market_inputs import load_stock_market,load_fire_market,add_government_funds
from quant_research.markets import etf_account,cash_account
from quant_research.markets.book import TargetPolicy
from quant_research.core.audit import audit_cash_account,audit_etf_account
from quant_research.core.source_audit import cash_sources,etf_sources
from . import etf,stocks
from .definitions import experiments,keys
from quant_research.core.admission import DecisionClock, allocation_feasibility
from .capital import initial_cash_for
from .conformance import conformance_adapter, check_registry_conformance


class Context:
    def __init__(self,root,*,initial_cash=None):
        self.root=Path(root);self.snapshots={};self.objects={}
        self.explicit_initial_cash=initial_cash
        self.initial_cash=initial_cash_for(None,initial_cash)
    def capital_for(self,lane):
        return initial_cash_for(lane,self.explicit_initial_cash)
    def snapshot(self,name):
        return self._shared(self.snapshots, 'snapshot:'+name, lambda:Snapshot(self.root/name))
    def get(self,name,factory):
        return self._shared(self.objects, name, factory)
    def _shared(self, cache, name, factory):
        context=timing_context()
        if not context.get('timing_path'):
            if name not in cache: cache[name]=factory()
            return cache[name]
        key=canonical_hash({'root':str(self.root.resolve()),'key':str(name)})
        timer=ResearchTiming(context['timing_path'], run_id=context['run_id'], lane=context['lane'])
        if name not in cache:
            with timer.stage('shared_prepare', shared_key=key): cache[name]=factory()
        timer.event('shared_preparation_used',shared_key=key,consumer_lane=context['lane'])
        return cache[name]


class ETFResearch:
    account_tables = ('daily_equity', 'order_ledger', 'holding_ledger', 'corporate_action_ledger',
                      'dividend_entitlements', 'frozen_targets', 'formation_receipt')

    @property
    def evaluation_sessions(self):
        calendar = self.inputs['calendar']
        return calendar[(calendar >= '2021-07-01') & (calendar <= '2026-07-16')]

    def source_projection(self,key):
        from .source_projection import etf_projection
        return etf_projection(self,key)
    computation_dependencies=('lanes/adapters.py','lanes/capital.py','data/trend_backtest.json','lanes/etf.py','markets/etf_account.py','markets/execution_policy.py','core/admission.py')
    def __init__(self,lane,context):
        self.lane=lane;self.context=context;self.is_fire=False
        self.initial_cash=context.capital_for(lane)
        self.specs=experiments(lane);self.keys=keys(lane)
        self.clock=DecisionClock(self.specs[0].decision_time,self.specs[0].execution_time,self.specs[0].timezone)
        self.clock.require_native_open()
        self.snapshot=context.snapshot('etf')
        self.inputs=context.get(('etf_inputs',self.clock),lambda:etf.build(self.snapshot,clock=self.clock))
        self.sources={'etf':self.snapshot.identity}
    def targets(self,key,direction):
        t,d,r=etf.targets(self.inputs,self.lane,key,direction=direction)
        return t,{'decisions':d,'receipt':r, 'implementation':{
            'signal_start':str(pd.Timestamp(t.index[0]).date()), 'required_instruments':[]}}
    def preflight(self,targets,details):
        for day in details['decisions']:
            i=self.inputs['calendar'].searchsorted(day,side='right')
            if i<len(self.inputs['calendar']):self.clock.check_execution(day,self.inputs['calendar'][i])
        return allocation_feasibility(targets,self.inputs['quotes']['close'].loc[targets.index[0]],initial_cash=self.initial_cash)
    def audit(self,result,targets,cost=1.):
        quotes={k:v.reindex(index=targets.index,columns=targets.columns) for k,v in self.inputs['quotes'].items()}
        dividends,splits,basis=etf.actions(self.snapshot,list(targets.columns))
        dividends=dividends[pd.to_datetime(dividends.record_date).isin(targets.index)].copy()
        splits=[e for e in splits if pd.Timestamp(e['record_date']) in targets.index and pd.Timestamp(e['effective_date']) in targets.index]
        audit=audit_etf_account(result,targets,quotes,initial_cash=self.initial_cash)
        audit['sources']=etf_sources(result,dividends,splits,basis)
        return audit
    def replay(self,targets,details,*,cost,delay,withdrawal,account_id):
        quotes={k:v.reindex(index=targets.index,columns=targets.columns) for k,v in self.inputs['quotes'].items()}
        dividends,splits,basis=etf.actions(self.snapshot,list(targets.columns))
        dividends=dividends[pd.to_datetime(dividends.record_date).isin(targets.index)].copy()
        splits=[e for e in splits if pd.Timestamp(e['record_date']) in targets.index and pd.Timestamp(e['effective_date']) in targets.index]
        result=etf_account.replay_account(targets,quotes,dividends=dividends,split_events=splits,dividend_share_actions=basis,
                 item_id=account_id,cost_bps=20 if cost>1 else 5,target_event_dates=details['decisions'],initial_cash=self.initial_cash,execution_lag=delay)
        audit=audit_etf_account(result,targets,quotes,initial_cash=self.initial_cash)
        audit['sources']=etf_sources(result,dividends,splits,basis)
        for table in result.values():
            if isinstance(table,pd.DataFrame) and 'split_ratio' in table:table['split_ratio']=table['split_ratio'].astype('string')
        result['frozen_targets']=targets.rename_axis('formation_date').reset_index()
        result['formation_receipt']=details['receipt']
        return result,audit


class StockResearch:
    account_tables = ('daily_equity', 'orders', 'positions', 'corporate_actions', 'tax_ledger',
                      'accounting', 'targets', 'frozen_targets', 'formation_receipt')

    @property
    def evaluation_sessions(self):
        calendar = self.market.calendar
        return calendar[(calendar >= self.start) & (calendar <= self.end)]

    def source_projection(self,key):
        from .source_projection import stock_projection
        return stock_projection(self,key)
    computation_dependencies=('lanes/adapters.py','adapters/market_inputs.py','markets/cash_account.py','markets/book.py','markets/execution_policy.py','core/admission.py')
    def __init__(self,lane,context):
        self.lane=lane;self.context=context;self.is_fire=lane=='bank_fire_cashflow'
        self.start = '2022-01-04'; self.end = '2025-12-31' if self.is_fire else '2026-09-08'
        self.initial_cash=context.capital_for(lane)
        if self.is_fire:
            self.computation_dependencies = (*self.computation_dependencies, 'lanes/capital.py', 'data/fire_backtest.json')
        self.specs=experiments(lane);self.keys=keys(lane)
        self.clock=DecisionClock(self.specs[0].decision_time,self.specs[0].execution_time,self.specs[0].timezone)
        self.snapshot=context.snapshot('stocks')
        stock_market=context.get('stock_market',lambda:load_stock_market(self.snapshot))
        self.features=context.get('stock_features',lambda:stocks.build(self.snapshot,stock_market.calendar))
        self.market=stock_market
        self.sources={'stocks':self.snapshot.identity}
        if self.is_fire:
            fire_snapshot=context.snapshot('fire')
            fire_market=context.get('fire_market',lambda:load_fire_market(fire_snapshot))
            self.market=context.get('extended_fire_market',lambda:add_government_funds(stock_market,fire_market))
            self.sources['fire']=fire_snapshot.identity
    def targets(self,key,direction):
        t,r=stocks.targets(self.features,self.lane,key,direction=direction,end=self.end)
        return t,{'receipt':r,'decisions':pd.DatetimeIndex(r.formation_date), 'implementation':{
            'signal_start':str(pd.to_datetime(r.formation_date).min().date()),
            'required_instruments':['511010.SH','511260.SH'] if self.is_fire else []}}
    def preflight(self,targets,details):
        day=pd.to_datetime(targets.formation_date).min()
        first=targets[pd.to_datetime(targets.formation_date).eq(day)].set_index('ts_code').target_weight
        marks={c:self.market.quote(day,c)['close'] for c in first.index}
        TargetPolicy(targets,clock=self.clock)
        self.clock.check_execution(day,self.market.next_session(day))
        return allocation_feasibility(first,marks,initial_cash=self.initial_cash,
            required_instruments=['511010.SH','511260.SH'] if self.is_fire else [],reserve_fraction=.08 if self.is_fire else 0.)
    def audit(self,result,targets,cost=1.):
        audit=audit_cash_account(result,initial_cash=self.initial_cash)
        audit['sources']=cash_sources(result,self.market,cost_multiple=cost)
        if self.is_fire:
            held=set(result['positions'].loc[result['positions'].position_after.gt(0),'ts_code'])
            absent=set(['511010.SH','511260.SH'])-held
            if absent:
                from quant_research.core.experiment import EvidenceError
                raise EvidenceError('execution_feasibility','required sleeve never held',instruments=sorted(absent))
        return audit
    def replay(self,targets,details,*,cost,delay,withdrawal,account_id):
        result=cash_account.replay(self.market,TargetPolicy(targets,slot_limit=14 if self.is_fire else 12,clock=self.clock),initial_cash=self.initial_cash,
                 start=self.start,end=self.end,cost_multiple=cost,withdrawal=withdrawal,delay=delay)
        audit=self.audit(result,targets,cost)
        result['frozen_targets']=targets;result['formation_receipt']=details['receipt']
        return result,audit


from .fsta import FSTAResearch
from .dividend_income import DividendIncomeResearch


REGISTRY={
    'a_share_dividend_income':DividendIncomeResearch,
    'adaptive_etf_rotation':ETFResearch,
    'trend_following':ETFResearch,
    'bank_fire_cashflow':StockResearch,
    'equity_market_neutral':StockResearch,
    'financial_sector_tactical_allocation':FSTAResearch,
}
check_registry_conformance(REGISTRY)


def designs_for(lane):
    factory=REGISTRY[lane]
    return factory.designs(lane) if hasattr(factory,'designs') else experiments(lane)
