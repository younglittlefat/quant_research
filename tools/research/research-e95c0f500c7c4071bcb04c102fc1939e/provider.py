"""Frozen five allocation mechanisms on the admitted seven-asset trend parent."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref


def prepare(request):
    cfg=request['config']; path=verify_ref(cfg['bridge_ref'],request['workspace'])
    bridge=ModuleType('_round5_trend_bridge_'+cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(),str(path),'exec'),bridge.__dict__)
    adapter=bridge.TrendAccount(request); symbols=cfg['symbols']; model=cfg['model']; arm=cfg['arm']
    require(set(symbols)<=set(adapter.assets),'candidate leaves admitted assets')
    require(model in ('class_budget','downside_budget','correlation_budget','strength_budget','phase_ensemble','parent'), 'unknown mechanism')
    require(arm in ('trend','no_trend','cash'),'unknown arm')
    prices=adapter.quotes.pivot(index='trade_date',columns='ts_code',values='adjusted_close')[symbols].sort_index()
    returns=prices.pct_change(fill_method=None); momentum=prices/prices.shift(252)-1
    sigma=returns.rolling(63,min_periods=63).std()*np.sqrt(252)
    downside=np.sqrt(returns.clip(upper=0).pow(2).rolling(63,min_periods=63).mean()*252)

    def cap(weights,day):
        live=weights[weights>0]
        if live.empty:return weights
        history=returns.loc[:day,live.index].tail(63)
        require(len(history)==63 and history.notna().all().all(),'risk history incomplete')
        cov=history.cov().to_numpy()*252; v=float(np.sqrt(max(0.,live.to_numpy()@cov@live.to_numpy())))
        return weights*min(1.,.045/v) if v else weights*0.

    def target(day):
        valid=momentum.loc[day].notna()&sigma.loc[day].gt(0)
        if arm=='trend':valid &= momentum.loc[day].gt(0)
        elif arm=='cash':valid[:]=False
        if model=='downside_budget':valid &= downside.loc[day].gt(0)
        eligible=valid.index[valid]; result=pd.Series(0.,index=symbols)
        if len(eligible)==0:return result
        score=1/sigma.loc[day,eligible]
        if model=='class_budget':
            raw=pd.Series(0.,index=eligible)
            for group in (symbols[:3],symbols[3:]):
                members=[s for s in eligible if s in group]
                if members:raw.loc[members]=.5*score.loc[members]/score.loc[members].sum()
        else:
            if model=='downside_budget':score=1/downside.loc[day,eligible]
            elif model=='correlation_budget':
                history=returns.loc[:day,eligible].tail(63)
                require(history.notna().all().all(),'correlation history incomplete')
                corr=history.corr(); require(np.isfinite(corr.to_numpy()).all(),'invalid correlation')
                score=score/corr.clip(lower=0).sum(axis=1)
            elif model=='strength_budget' and arm=='trend':score=score*momentum.loc[day,eligible]
            raw=score/score.sum()
        result.loc[eligible]=.75*raw.clip(upper=.25)
        return cap(result,day)

    daily=(model=='phase_ensemble' or cfg.get('daily_parent',False))
    decisions=adapter.sessions[:-1] if daily else adapter.sessions[:-1:20]
    weights=pd.DataFrame(np.nan,index=adapter.sessions,columns=symbols)
    sleeves=None
    for i,day in enumerate(decisions):
        current=target(day)
        if model=='phase_ensemble':
            if sleeves is None:sleeves=np.tile(current.to_numpy(),(20,1))
            sleeves[i%20]=current.to_numpy()
            current=cap(pd.Series(sleeves.mean(axis=0),index=symbols),day)
        weights.loc[day]=current
    weights=weights.ffill().fillna(0.)
    result=bridge.assemble(request,weights,decisions)
    result['details']['receipt']['model']=model
    result['details']['receipt']['arm']=arm
    result['details']['receipt']['clock']='T-close observations, next raw-open; no future fitted returns'
    return result
