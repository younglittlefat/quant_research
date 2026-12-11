from common import *
p=CODE/'provider.py';s=p.read_text(encoding='utf-8-sig');a=s.index('def adjusted_share_intervals(');b=s.index('\ndef rate_intervals',a)
s=s[:a]+'''def adjusted_share_intervals(shares,returns,actions,code,date):
 z=known(shares,date,code).copy();z['previous_date']=z.trade_date.shift();z['total_share_previous']=z.total_share.shift();z=z.set_index('trade_date');z['total_share_current']=z.total_share;z['split_factor']=1.;calendar_previous=pd.Series(returns.index,index=returns.index).shift();r=returns[code].reindex(z.index);valid=z.previous_date.eq(calendar_previous.reindex(z.index))&np.isfinite(r)&r.gt(-1)&np.isfinite(z.total_share)&z.total_share.gt(0)&np.isfinite(z.total_share_previous)&z.total_share_previous.gt(0)
 for e in actions:
  if e['ts_code']!=code:continue
  d=pd.Timestamp(e['effective_date']);interval=z.previous_date.lt(d)&(z.index>=d)
  if pd.Timestamp(e['known_date'])>date or e.get('status')!='confirmed' or float(e['ratio'])<=0:valid&=~interval
  else:z.loc[interval,'split_factor']*=float(e['ratio'])
 z['y']=np.log(z.total_share/z.total_share_previous)-np.log(z.split_factor);z['x']=np.log1p(r);z['available_at']=pd.concat([z.available_at,z.available_at.shift()],axis=1).max(axis=1)
 return z.loc[valid,['previous_date','y','x','split_factor','available_at','total_share_previous','total_share_current']]
''' +s[b:];p.write_text(s,encoding='utf8',newline='\n')
