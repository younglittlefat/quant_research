from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import paired_metrics,metrics
root=Path(__file__).resolve().parents[1];run=root/'artifacts/runs/initial-v2';cache=RunStore(run/'_accounts');base_store=RunStore(root/'artifacts/verification/native_parity')
out=[]
for lane,reference in [('adaptive_etf_rotation','aer_base_cost5'),('bank_fire_cashflow','fire_base_study_investment')]:
    base,_=base_store.load_account(reference)
    for path in sorted((run/lane/'items').glob('*/result.json')):
        r=read_json(path);a,_=cache.load_account(r['accounts']['candidate']['account_id'],r['accounts']['candidate']['identity'])
        p=paired_metrics(a['daily_equity'],base['daily_equity'])
        row={'item_id':r['item_id'],'reference':reference,'comparison':p,'same_initial_cash_dates_account_rules':True,'universe_and_cadence':'preregistered treatment; separate pool matched comparison retained','deployment_allowed':False}
        if lane=='bank_fire_cashflow':
            withdrawal,_=base_store.load_account('fire_base_study_withdrawal')
            d=withdrawal['daily_equity'];c=r['household']['candidate_withdrawal']
            row['withdrawal_base']={'withdrawal_cny':float(d.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),'forced_sales':int(d.forced_sale_count.sum()),'reserve_breaches':int(d.reserve_breach.sum()),'terminal_nav':float(d.nav_cny.iloc[-1])}
            row['candidate_household']=c
        out.append(row)
trend=pd.read_parquet(root/'artifacts/legacy/references/trend_v2_continuous_daily_account/continuous_daily_account.parquet')
trend.trade_date=pd.to_datetime(trend.trade_date)
trend['daily_return']=trend.reported_nav.pct_change(fill_method=None)
selected=trend[trend.trade_date.between('2021-07-01','2026-07-16')]
context={'base_id':'DeployedTrendBase-20260909-v2','initial_cash':10000,'continuous_account_metrics_on_research_dates':metrics(selected.daily_return),
         'comparison_status':'context_only','reasons':['10000 versus 50000 starting capital changes minimum-fee/lot effects','continuous reference entered before study start','reference asset universe and executable policy differ from expanded-pool study'],'cohorts_certified':17}
write_json(root/'reports/initial-v1/deployment_references.json',{'paired_native_references':out,'trend_reference':context,'equity_market_neutral_deployment_reference':'No same-contract deployed long-only stock portfolio reference certified; matched controls only.'})
print('AER Base',out[0]['comparison']['control'])
print('FIRE Base',next(r for r in out if r['item_id'].startswith('F'))['comparison']['control'])
print('Trend contextual reference',context['continuous_account_metrics_on_research_dates'])
