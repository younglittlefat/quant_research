"""Independent million-capital deployed Base across every recovered cohort."""
from pathlib import Path
import json
import time
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference
from quant_research.continuity.session import reference
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.runner import account_identity, execute_account

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round6-fire/base-matrix'
SNAPSHOT=ROOT/'artifacts/round6-fire/reference-snapshot-v2'
SCENARIOS={'normal':(1.,1,False),'cost':(2.,1,False),'delay':(1.,2,False),
           'withdrawal':(1.,1,True),'withdrawal_cost':(2.,1,True),'withdrawal_delay':(1.,2,True)}


def main():
    context=Context(SNAPSHOT)
    cohorts=read_json(ROOT/'artifacts/round6-fire/cohorts.json')['cohorts']
    store=RunStore(OUT)
    probe=FIREReference(context,start='2019-01-02',end='2026-09-18')
    actual=[]
    for row in cohorts:
        days=probe.market.calendar[(probe.market.calendar>=row['start'])&(probe.market.calendar<=row['end'])]
        actual.append({**row,'actual_start':str(days.min().date()),'actual_end':str(days.max().date()),'sessions':len(days)})
    store.freeze('plan.json',{'identity':'bank_fire_i9a3_exdiv_reentry_margin_veto','role':'deployed',
        'capital':1_000_000,'cohorts':actual,'scenarios':SCENARIOS,'source':probe.sources,
        'source_ref':reference(SNAPSHOT/'fire/manifest.json'),
        'ranking':'No candidate return selection. Top10 and Treasury completion separately reported. Base performance does not alter fixed Calmar/Sharpe/cost historical ranking rule.',
        'definition_ref':reference(ROOT/'src/quant_research/lanes/fire_reference.py'),
        'cashflow':'8%reserve/4%initial annual spending,2%annual escalation, reset each cohort',
        'new_research_quota':False})
    results=[]
    for cohort in actual:
        adapter=FIREReference(context,start=cohort['actual_start'],end=cohort['actual_end'])
        targets,details=adapter.base_targets()
        for scenario,(cost,delay,withdrawal) in SCENARIOS.items():
            path=OUT/'cells'/cohort['cohort_id']/(scenario+'.json')
            if path.exists():
                row=read_json(path)
                if row['status']=='completed':
                    store.load_account(row['account']['account_id'],row['account']['identity'],required=True)
                results.append(row)
                continue
            started=time.monotonic()
            try:
                adapter.preflight(targets,details)
                identity=account_identity(adapter,targets,details,cost=cost,delay=delay,withdrawal=withdrawal)
                account_id=canonical_hash(identity)
                value,ref=execute_account(adapter,store,store,account_id,identity,targets,details,
                    cost=cost,delay=delay,withdrawal=withdrawal)
                tables,_=store.load_account(account_id,identity,required=True)
                daily=value['daily_equity']; orders=tables['orders']; filled=orders[orders.fill_quantity.ne(0)]
                rounding=[]
                for order in filled[filled.trade_date.gt(pd.Timestamp('2025-12-31')) & ~filled.ts_code.isin(adapter.market.stocks)].itertuples():
                    cap=adapter.market.quote(order.trade_date,order.ts_code)['adv20']*.01
                    rounding.append(cap-abs(order.fill_quantity)*order.execution_price)
                row={'status':'completed','cohort':cohort,'scenario':scenario,'account':ref,
                    'metrics':metrics(daily.daily_return),'terminal_nav_cny':float(daily.nav_cny.iloc[-1]),
                    'total_wealth_cny':float(daily.total_wealth_cny.iloc[-1]),'cost_cny':float(daily.cost_cny.sum()),
                    'withdrawn_cny':float(daily.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(daily.unmet_withdrawal_cny.sum()),
                    'reserve_breaches':int(daily.reserve_breach.sum()),'forced_sales':int(daily.forced_sale_count.sum()),
                    'new_fund_min_capacity_headroom_cny':min(rounding) if rounding else None,
                    'quantity_capacity_robust_to_SQL_rounding':min(rounding)>.05 if rounding else True}
            except Exception as exc:
                row={'status':'blocked','cohort':cohort,'scenario':scenario,'error_type':type(exc).__name__,'reason':str(exc)}
            row['seconds']=time.monotonic()-started
            write_json(path,row);results.append(row)
            write_json(OUT/'results.json',results)
            print(cohort['cohort_id'],scenario,row['status'],flush=True)
    write_json(OUT/'results.json',results)
    print(json.dumps({'planned':len(actual)*len(SCENARIOS),'completed':sum(r['status']=='completed' for r in results),
        'blocked':sum(r['status']=='blocked' for r in results)}))


if __name__=='__main__':main()
