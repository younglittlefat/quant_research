"""Fixed511010 first-session buy/hold reference; blocked cells remain blocked."""
from pathlib import Path
import math
import json
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference
from quant_research.markets import cash_account
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.runner import account_identity, execute_account, computation_identity

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round6-fire/treasury-matrix'
SNAPSHOT=ROOT/'artifacts/round6-fire/reference-snapshot-v2'
CODE='511010.SH'
SCENARIOS={'normal':(1.,1,False),'cost':(2.,1,False),'delay':(1.,2,False),
           'withdrawal':(1.,1,True),'withdrawal_cost':(2.,1,True),'withdrawal_delay':(1.,2,True)}


class EntryHold:
    slot_limit=1
    def __init__(self, clock):self.clock=clock;self.started=False
    def requests(self,formation,day,quantities):
        self.clock.check_execution(formation,day)
        if self.started:return {}
        self.started=True
        return {CODE:{'target_weight':1.,'reason':'first_session_full_cash_buy_hold','priority':0}}
    def on_fill(self,*_):pass


class TreasuryReference(FIREReference):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,required_instruments=(CODE,),**kwargs)
        self.session['policy']='first_session_buy_hold_dividends_cash_v1'
    def base_targets(self):
        day=self.market.prior_session(self.evaluation_sessions[0],delay=2)
        targets=pd.DataFrame([{'formation_date':day,'ts_code':CODE,'target_weight':1.}])
        receipt=pd.DataFrame([{'formation_date':day,'source_qualified':1,'target_gross':1.,'policy':'initial_buy_hold_no_dividend_reinvestment'}])
        return targets,{'decisions':pd.DatetimeIndex([day]),'receipt':receipt}
    def entry_check(self,cost,withdrawal):
        day=self.evaluation_sessions[0]; q=self.market.quote(day,CODE)
        reason=self.market.execution_block(day,CODE,q)
        if reason:raise EvidenceError('execution','treasury first session unavailable',reason=reason)
        price=q['open'];budget=self.initial_cash*(.92 if withdrawal else 1.)
        target=math.floor(budget/price/100)*100
        while target and target*price+cash_account.transaction_cost(target*price,day,False,False,cost)>budget+1e-8:
            target-=100
        capacity=math.floor(q['adv20']*.01/price/100)*100
        if target>capacity:
            raise EvidenceError('capacity','full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute',
                day=str(day.date()),required_shares=target,capacity_shares=capacity,initial_budget=budget,adv20_cny=q['adv20'])
        return target
    def replay(self,targets,details,*,cost,delay,withdrawal,account_id):
        required=self.entry_check(cost,withdrawal)
        result=cash_account.replay(self.market,EntryHold(self.clock),initial_cash=self.initial_cash,
            start=self.start,end=self.end,cost_multiple=cost,delay=delay,withdrawal=withdrawal,execution_units=self.execution_units)
        first=result['orders'].iloc[0]
        if first.fill_quantity!=required:
            raise EvidenceError('execution','treasury initial fill differs from legal full entry',expected=required,actual=first.fill_quantity)
        audit=self.audit(result,targets,cost)
        for table in result.values():
            if isinstance(table,pd.DataFrame) and not len(table.columns):table.columns=pd.Index([],dtype='object')
        result['frozen_targets'],result['formation_receipt']=targets,details['receipt']
        return result,audit


def main():
    store=RunStore(OUT);context=Context(SNAPSHOT)
    cohorts=read_json(ROOT/'artifacts/round6-fire/base-matrix/plan.json')['cohorts']
    store.freeze('plan.json',{'instrument':CODE,'selection_reason':'Earliest-listed currently available actual government bond ETF; full old calendar, no return-based product selection.',
        'capital':1_000_000,'cohorts':cohorts,'scenarios':SCENARIOS,'policy_sha256':file_hash(__file__),
        'ordinary':'All affordable cash into one first-session trade;100share lots/cost remainder retained; dividends remain cash.',
        'withdrawal':'Original8%reserve and4%annual spending2%growth, forced ETF sales only; same independent cohort start.',
        'not_guaranteed_rate':'Government bond ETF has duration/market-price/drawdown risk; observed reference, not a guaranteed risk-free cash rate.',
        'capacity_failure':'Record incomplete. Do not delay entry silently or substitute partial investment.'})
    results=[]
    for cohort in cohorts:
        a=TreasuryReference(context,start=cohort['actual_start'],end=cohort['actual_end'])
        targets,details=a.base_targets()
        for scenario,(cost,delay,withdrawal) in SCENARIOS.items():
            p=OUT/'cells'/cohort['cohort_id']/(scenario+'.json')
            if p.exists():results.append(read_json(p));continue
            try:
                a.preflight(targets,details);a.entry_check(cost,withdrawal)
                ident=account_identity(a,targets,details,cost=cost,delay=delay,withdrawal=withdrawal,
                    computation_files={**computation_identity(a),'treasury_policy':file_hash(__file__)})
                values,ref=execute_account(a,store,store,canonical_hash(ident),ident,targets,details,cost=cost,delay=delay,withdrawal=withdrawal)
                d=values['daily_equity']
                row={'status':'completed','cohort':cohort,'scenario':scenario,'account':ref,'metrics':metrics(d.daily_return),
                    'terminal_nav_cny':float(d.nav_cny.iloc[-1]),'total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),
                    'withdrawn_cny':float(d.withdrawal_cny.sum()),'cost_cny':float(d.cost_cny.sum()),
                    'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),'reserve_breaches':int(d.reserve_breach.sum())}
            except Exception as exc:
                row={'status':'blocked','cohort':cohort,'scenario':scenario,'error_type':type(exc).__name__,'reason':str(exc)}
            write_json(p,row);results.append(row);write_json(OUT/'results.json',results)
            print(cohort['cohort_id'],scenario,row['status'],flush=True)
    write_json(OUT/'results.json',results)
    print(json.dumps({'planned':len(cohorts)*6,'completed':sum(r['status']=='completed' for r in results),'blocked':sum(r['status']=='blocked' for r in results)}))


if __name__=='__main__':main()
