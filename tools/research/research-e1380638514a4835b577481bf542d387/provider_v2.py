"""Five frozen R58 mechanisms on admitted OHLC/turnover, T-close only."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref

def prepare(request):
    cfg=request['config']; path=verify_ref(cfg['bridge_ref'],request['workspace'])
    bridge=ModuleType('_r58_bridge_'+cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(),str(path),'exec'),bridge.__dict__)
    adapter=bridge.TrendAccount(request)
    symbols,model,arm=cfg['symbols'],cfg['model'],cfg['arm']
    require(model in ('volume_corr','volume_magnitude','volatility_relief','session_absorption','range_location'),'unknown model')
    require(arm in ('trend','no_trend','cash','reverse','unweighted'),'unknown arm')
    def pivot(c):return adapter.quotes.pivot(index='trade_date',columns='ts_code',values=c)[symbols].sort_index()
    p=pivot('adjusted_close'); r=p.pct_change(fill_method=None); amount=pivot('amount_cny')
    sig=r.rolling(63,min_periods=63).std()*np.sqrt(252)
    signed=(np.sign(r)*amount).rolling(63,min_periods=63).sum()/amount.rolling(63,min_periods=63).sum()
    magnitude=(r*amount).rolling(63,min_periods=63).sum()/amount.rolling(63,min_periods=63).sum()
    raw_open,close,high,low=(pivot(c) for c in ('open','close','high','low'))
    gap=np.log(raw_open*p/close/p.shift(1)); intraday=np.log(close/raw_open)
    absorption=-gap.rolling(63,min_periods=63).corr(intraday)
    relief=r.shift(21).rolling(63,min_periods=63).std()-r.rolling(21,min_periods=21).std()
    spread=high-low
    location=((2*close-high-low)/spread.where(spread>0)).where(spread>0,0.)
    location=location.where(close.notna() & high.notna() & low.notna())
    weighted_location=(location*amount).rolling(63,min_periods=63).sum()/amount.rolling(63,min_periods=63).sum()
    signal={'volume_corr':signed,'volume_magnitude':magnitude,'volatility_relief':relief,'session_absorption':absorption,'range_location':weighted_location}[model]
    if arm=='unweighted':signal=r.rolling(63,min_periods=63).mean() if model=='volume_magnitude' else location.rolling(63,min_periods=63).mean()
    def cov(day,chosen):
        h=r.loc[:day,chosen].tail(63)
        require(len(h)==63 and h.notna().all().all(),'risk window unavailable')
        return h.cov().to_numpy()*252
    def risk_cap(w,day):
        live=w[w>0]
        if live.empty:return w
        risk=np.sqrt(max(0.,live.to_numpy()@cov(day,live.index)@live.to_numpy()))
        return w*min(1.,.045/risk) if risk else w*0.
    def allocate(day,chosen):
        w=pd.Series(0.,index=symbols); chosen=chosen.index[chosen]
        if not len(chosen):return w
        score=1/sig.loc[day,chosen]
        if model=='volume_corr':score/=r.loc[:day,chosen].tail(63).corr().clip(lower=0).sum(axis=1)
        w.loc[chosen]=.75*(score/score.sum()).clip(upper=.25)
        return risk_cap(w,day)
    weights=pd.DataFrame(np.nan,index=adapter.sessions,columns=symbols);dates=[];trace=[]
    for i,day in enumerate(adapter.sessions[:-1]):
        if i%20:continue
        valid=sig.loc[day].gt(0)&signal.loc[day].notna()
        chosen=valid&(signal.loc[day].lt(0) if arm=='reverse' else signal.loc[day].gt(0))
        w=allocate(day,chosen)
        if arm=='cash':w*=0
        if arm=='no_trend':
            neutral=allocate(day,valid)
            w=risk_cap((neutral*w.sum()/neutral.sum()).clip(upper=.1875),day) if neutral.sum()>0 else neutral
        weights.loc[day]=w;dates.append(day)
        trace.append({'date':day,'target_gross':float(w.sum()),'selected_assets':int((w>0).sum()),'valid_assets':int(valid.sum()),'signal':signal.loc[day].to_dict()})
    result=bridge.assemble(request,weights.ffill().fillna(0.),pd.DatetimeIndex(dates))
    result['details']['formation_trace']=pd.DataFrame(trace)
    result['details']['implementation']={'signal_start':str(adapter.sessions[0].date()),'required_instruments':[]}
    for key,value in {'model':model,'arm':arm,'signal_clock':'T close information, next raw open; no Base warm-up','optional_assets_reason':'Each rule selects any qualifying macro7 carrier; no individual ETF or asset class is an indispensable leg. No fixed allocation or hedge claims.'}.items():result['details']['receipt'][key]=value
    return result
