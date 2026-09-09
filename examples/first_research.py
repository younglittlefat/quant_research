"""One offline hypothesis-to-ledger example; synthetic prices, no alpha claim."""
from pathlib import Path
import pandas as pd
from quant_research.core.experiment import Experiment
from quant_research.markets.etf_account import replay_account,DIVIDEND_COLUMNS
from quant_research.core.audit import audit_etf_account
from quant_research.core.evaluation import metrics
from quant_research.adapters.storage import RunStore

definition=Experiment(item_id='EXAMPLE-1',lane='example',round_number=1,mechanism='holding through a known cash distribution',
    hypothesis='A sourced cash entitlement preserves value when the price falls mechanically on ex-date.',falsifier='NAV loses the dividend amount or cash arrives before its payment date.',
    formula='hold 40 percent in one cash security',formula_key='example:cash_distribution:v1',sources=('synthetic_fixture',),timing='previous close target; next open fill',
    universe='one fictional ETF',comparison='explicit accounting identity',historical_delta='documentation example only',holding_sessions=5,minimum_effect=0,max_volatility_increment=0,max_drawdown_increment=0)
days=pd.bdate_range('2024-01-02',periods=10)
price=[10.,10.,10.,9.8,9.8,9.8,9.8,9.8,9.8,9.8]
quotes={k:pd.DataFrame({'ETF':price},index=days) for k in ['open','close','pre_close']}
quotes['volume']=pd.DataFrame({'ETF':1e6},index=days)
targets=pd.DataFrame({'ETF':.4},index=days)
dividends=pd.DataFrame([{'event_id':'example_cash','ts_code':'ETF','record_date':days[2],'ex_date':days[3],'pay_date':days[6],
                         'cash_per_share':.2,'status':'confirmed','action_type':'cash_dividend'}],columns=DIVIDEND_COLUMNS)
account=replay_account(targets,quotes,dividends=dividends,item_id=definition.item_id,cost_bps=5,target_event_dates=days[:1])
audit=audit_etf_account(account,targets,quotes,initial_cash=50000)
print({'definition':definition.design_hash,'audit':audit['status'],'cash_receivable_on_ex_date':float(account['daily_equity'].iloc[3].receivable_cny),'metrics':metrics(account['daily_equity'].daily_return),'claim':'synthetic demonstration only'})
