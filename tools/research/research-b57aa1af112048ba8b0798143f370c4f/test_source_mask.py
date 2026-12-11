import pandas as pd
from study import features
class Source:
 def feature_frame(self):
  f=pd.DataFrame({'formation_date':pd.to_datetime(['2024-06-01']*4),'end_date':pd.to_datetime(['2023-12-31','2023-12-31','2020-12-31','2023-12-31']),'available_at':pd.to_datetime(['2024-04-01','2024-04-01','2021-04-01','2024-07-01'])})
  for k in ['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay','revenue','total_revenue','n_cashflow_act','turnover_rate','beta120','vol120','c_pay_acq_const_fiolta','debt_to_assets']:f[k]=[1e8,2e8,1e8,1e8]
  f['operate_profit']=[1e7,2e7,1e12,1e13]
  return f

def test_stale_and_future_extremes_cannot_enter_cross_sectional_rank():
 f=features(Source())
 assert f.loc[[2,3],['cash_conversion','operating_margin','cash_margin','low_beta','low_turnover','debt_cash']].isna().all().all()
 assert f.loc[:1,'cash_margin'].tolist()==[.75,.75]

def test_negative_debt_and_small_profit_are_missing_not_zero():
 s=Source();f=s.feature_frame();f.loc[0,'debt_to_assets']=-1;f.loc[1,'operate_profit']=1e6;s.feature_frame=lambda:f
 result=features(s)
 assert pd.isna(result.loc[0,'debt_cash'])
 assert pd.isna(result.loc[1,'cash_margin'])
