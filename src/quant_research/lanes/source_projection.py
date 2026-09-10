"""Input boundaries for data-change admission, kept outside the scientific core."""
import pandas as pd


def targets_projection(adapter,key):
    values={};dates=None;targets=None
    for name,direction in getattr(adapter,'target_directions',{'candidate':1,'control':0,'reverse':-1}).items():
        target,details=adapter.targets(key,direction)
        values['targets/'+name]=target
        values['receipt/'+name]=details['receipt']
        if name=='candidate':dates=details['decisions'];targets=target
    return values,dates,targets


def fsta_projection(adapter,key):
    values,dates,targets=targets_projection(adapter,key)
    codes=set()
    for name,frame in values.items():
        if name.startswith('targets/'):
            codes.update(frame.loc[frame.target_weight.ne(0),'ts_code'])
    fields=['trade_date','ts_code','open','close','up_limit','down_limit','is_suspended','adv20','is_delisted']
    p=adapter.prices
    p=p[p.trade_date.ge(min(dates))&p.ts_code.isin(codes)]
    values['execution/quotes']=p[[c for c in fields if c in p]].sort_values(['trade_date','ts_code']).reset_index(drop=True)
    return values,dates


def etf_projection(adapter,key):
    from . import etf
    values,dates,targets=targets_projection(adapter,key)
    codes=set()
    for name,frame in values.items():
        if name.startswith('targets/'):codes.update(frame.columns[frame.ne(0).any()])
    for name,frame in adapter.inputs['quotes'].items():
        values['execution/'+name]=frame.reindex(index=targets.index,columns=sorted(codes))
    dividends,splits,basis=etf.actions(adapter.snapshot,sorted(codes))
    values['execution/dividends']=dividends[pd.to_datetime(dividends.record_date).isin(targets.index)].reset_index(drop=True)
    values['execution/splits']=[e for e in splits if pd.Timestamp(e['record_date']) in targets.index and pd.Timestamp(e['effective_date']) in targets.index]
    # Only basis declarations for securities the candidate or a control may hold.
    values['execution/dividend_basis']=[e for e in basis if e['ts_code'] in codes] if isinstance(basis,list) else {c:v for c,v in basis.items() if c in codes}
    return values,dates


def stock_projection(adapter,key):
    values,dates,targets=targets_projection(adapter,key)
    codes=set()
    for name,frame in values.items():
        if name.startswith('targets/'):codes.update(frame.loc[frame.target_weight.ne(0),'ts_code'])
    market=adapter.market
    start=pd.Timestamp('2022-01-04');end=pd.Timestamp('2025-12-31' if adapter.is_fire else '2026-09-08')
    calendar=market.calendar[(market.calendar>=start)&(market.calendar<=end)]
    for name,array in market.arrays.items():
        values['execution/'+name]=pd.DataFrame(array,index=market.calendar,columns=market.codes).reindex(index=calendar,columns=sorted(codes))
    values['execution/actions']=[e for e in market.actions if e['ts_code'] in codes and start<=pd.Timestamp(e['record_date'])<=end]
    values['execution/suspensions']=sorted((str(day),code) for day,code in market.suspensions if code in codes and start<=day<=end)
    values['execution/delisted']={c:str(d) for c,d in market.delisted.items() if c in codes and d<=end}
    values['execution/pauses']={c:str(d) for c,d in market.pauses.items() if c in codes and d<=end}
    values['execution/stocks']=sorted(codes&market.stocks)
    return values,dates
