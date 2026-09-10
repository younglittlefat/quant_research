from __future__ import annotations
import numpy as np
import pandas as pd
from quant_research.core.experiment import EvidenceError
from quant_research.adapters.storage import Snapshot, read_json
from quant_research.markets.etf_account import DIVIDEND_COLUMNS
from .definitions import keys
from quant_research.core.admission import DecisionClock


def align_available(frame, calendar, field, code=None, *, clock=None):
    clock = clock or DecisionClock()
    f=frame if code is None else frame[frame.ts_code.eq(code)]
    f=f[['available_at',field]].dropna().copy()
    f['available_at']=clock.publications(f.available_at)
    f=f.sort_values('available_at').drop_duplicates('available_at',keep='last')
    left=pd.DataFrame({'cutoff':clock.at(calendar)})
    out=pd.merge_asof(left,f,left_on='cutoff',right_on='available_at',direction='backward')
    # A quote or publication gap never receives an infinite forward-fill license.
    stale=(out.cutoff-out.available_at)>pd.Timedelta(days=100 if field=='pmi' else 10)
    return pd.Series(out[field].mask(stale).to_numpy(float),index=calendar)


def build(snapshot:Snapshot, *, clock=None):
    clock = clock or DecisionClock()
    # Every source alignment in this build uses the declared decision clock.
    align = lambda frame, calendar, field, code=None: align_available(frame, calendar, field, code, clock=clock)
    q=snapshot.table('etf_quotes').copy()
    q.trade_date=pd.to_datetime(q.trade_date)
    calendar=pd.DatetimeIndex(sorted(q.trade_date.unique()))
    codes=sorted(q.ts_code.unique())
    def pivot(field):
        return q.pivot(index='trade_date',columns='ts_code',values=field).reindex(index=calendar,columns=codes)
    total=pivot('total_return_index')
    ret=total.pct_change(fill_method=None)
    mom=total/total.shift(63)-1
    mom126=total/total.shift(126)-1
    vol=ret.rolling(63,min_periods=40).std()*np.sqrt(252)
    adv=pivot('adv20_cny')
    eligible=pivot('eligible').eq(True)&mom.notna()&adv.gt(1e6)
    family=q.groupby('ts_code').family.first().reindex(codes)
    features={}
    def expose(values,mapping):
        return pd.DataFrame(np.outer(values.to_numpy(),family.map(mapping).fillna(0).to_numpy()),index=calendar,columns=codes)
    domestic={k:1 for k in family.unique() if k not in ['de_equity','fr_equity','us_equity','jp_equity','hk_equity','gold','govt_10y','govt_5y','soymeal_futures','industrial_futures','energy_chem_futures']}
    duration={'govt_10y':1.,'govt_5y':.5}
    cyclical={k:1. for k in ['coal','steel','metal_equity','property','bank','broker','energy_chem_futures','industrial_futures']}
    cyclical.update({k:-1. for k in ['healthcare','medical','consumption','cn_dividend','govt_10y']})
    real={k:1. for k in ['gold','coal','steel','metal_equity','soymeal_futures','energy_chem_futures','industrial_futures']}
    sh=snapshot.table('shibor')
    rate=align(sh,calendar,'rate_1w')
    slope=align(sh,calendar,'rate_3m')-align(sh,calendar,'rate_on')
    features['funding_duration']=expose(slope,duration)
    features['funding_liquidity']=np.log(adv).sub(np.log(adv).mean(axis=1),axis=0).mul(rate.diff(20),axis=0)
    val=snapshot.table('valuation')
    features['valuation_rotation']=pd.DataFrame(0.,index=calendar,columns=codes)
    for benchmark,fams in {'000016.SH':['cn_large50'], '000300.SH':['cn_large300','cn_dividend'], '000905.SH':['cn_mid500']}.items():
        pe=align(val,calendar,'pe_ttm',benchmark)
        for c in codes:
            if family[c] in fams: features['valuation_rotation'][c]=1/pe.where(pe>0)
    tr=snapshot.table('treasury')
    inflation=align(tr,calendar,'breakeven_10y').diff(20)
    real_rate=align(tr,calendar,'y10_real').diff(20)
    features['inflation_real']=expose(inflation,real)
    features['demand_cycle']=expose(align(snapshot.table('pmi_initial'),calendar,'pmi')-50,cyclical)
    margin=snapshot.table('margin')
    credit=(align(margin,calendar,'rzmre')-align(margin,calendar,'rzche')).rolling(20).sum()/align(margin,calendar,'rzye')
    features['credit_absorption']=expose(credit,{'broker':1.,'bank':.5,**{k:.25 for k in domestic if k not in ['broker','bank']}})
    fx=snapshot.table('fx')
    features['currency_translation']=pd.DataFrame(0.,index=calendar,columns=codes)
    for currency,fams,sign in [('EURUSD.FXCM',['de_equity','fr_equity'],1),('USDJPY.FXCM',['jp_equity'],-1)]:
        value=align(fx,calendar,'mid_close',currency).pct_change(20,fill_method=None)*sign
        for c in codes:
            if family[c] in fams: features['currency_translation'][c]=value
    shares=snapshot.table('shares')
    flow=pd.DataFrame(0.,index=calendar,columns=codes)
    for c in codes:
        observed=shares[shares.ts_code.eq(c)].dropna(subset=['flow_fraction']).copy()
        # Count a published creation fraction once, at its first available close.
        positions=clock.at(calendar).searchsorted(clock.publications(observed.available_at),side='left')
        observed=observed[positions<len(calendar)].copy()
        observed['session']=calendar[positions[positions<len(calendar)]]
        values=observed.groupby('session').flow_fraction.sum()
        flow[c]=values.reindex(calendar,fill_value=0.)
        freshness=align(shares,calendar,'flow_fraction',c).notna()
        flow[c]=flow[c].where(freshness)
    nav=pd.DataFrame({c:align(shares,calendar,'nav',c) for c in codes})
    flow20=flow.rolling(20,min_periods=15).sum()
    r20=total/total.shift(20)-1
    features['creation_diffusion']=flow20
    features['redemption_absorption']=(-flow20).clip(lower=0)*r20.clip(lower=0)
    # Use the price from NAV's underlying date to avoid comparing stale NAV to a later price.
    discount=pd.DataFrame(index=calendar,columns=codes,dtype=float)
    for c in codes:
        f=shares[shares.ts_code.eq(c)].copy()
        f.trade_date=pd.to_datetime(f.trade_date)
        f['discount']=-((f.trade_date.map(pivot('raw_close')[c])/f.nav)-1)
        discount[c]=align(f,calendar,'discount')
        if family[c] in ['de_equity','fr_equity','us_equity','jp_equity','hk_equity']: discount[c]=0.
    features['nav_dislocation']=discount
    producer=r20.loc[:,family.isin(['metal_equity','steel','coal']).to_numpy()].mean(axis=1)
    commodity=r20.loc[:,family.isin(['industrial_futures','energy_chem_futures','soymeal_futures']).to_numpy()].mean(axis=1)
    features['upstream_transmission']=expose(commodity-producer,{'metal_equity':1.,'steel':1.,'coal':1.,'industrial_futures':-1.,'energy_chem_futures':-1.})
    broad=ret.loc[:,family.eq('cn_large300').to_numpy()].mean(axis=1)
    features['hedge_diversification']=-ret.rolling(63,min_periods=40).corr(broad)
    features['liquidity_attention']=np.log(adv/adv.shift(20))*np.sign(r20)
    features['downside_asymmetry']=-ret.rolling(63,min_periods=40).apply(lambda a:np.mean(np.sort(a[np.isfinite(a)])[:max(1,int(np.isfinite(a).sum()*.2))]),raw=True)
    features['carrier_competition']=np.log(adv)-np.log(adv).T.groupby(family).transform('mean').T
    native_nav=nav.copy()
    declarations=read_json(snapshot.root/'actions_share_actions.json')
    for c in {e['ts_code'] for e in declarations}:
        f=shares[shares.ts_code.eq(c)].copy()
        f.trade_date=pd.to_datetime(f.trade_date)
        # Normalize the raw share denomination using issuer-declared events;
        # the effective date is already past whenever this NAV is available.
        f['normalized_nav']=f.nav.copy()
        for event in declarations:
            if event['ts_code']==c:
                f['normalized_nav']*=np.where(f.trade_date>=pd.Timestamp(event['effective_date']),float(event['ratio']),1.)
        native_nav[c]=align(f,calendar,'normalized_nav')
    features.update({
        'creation_confirmation':flow20,'redemption_resilience':features['redemption_absorption'],
        'nav_trend_confirmation':native_nav.pct_change(20,fill_method=None),
        'intraday_participation':(np.log(pivot('raw_close')/pivot('raw_open'))-np.log(pivot('raw_open')/pivot('raw_pre_close'))).rolling(20,min_periods=15).mean(),
        'turnover_confirmation':features['liquidity_attention'],
        'crowding_exit':flow20+(total/total.rolling(20,min_periods=15).max()-1),
        'cross_asset_confirmation':expose(mom.loc[:,family.isin(domestic).to_numpy()].gt(0).mean(axis=1)-.5,domestic),
        'duration_funding':expose(-rate.diff(20),duration),'credit_confirmation':features['credit_absorption'],
        'currency_confirmation':features['currency_translation'],'producer_confirmation':features['upstream_transmission'],
        'valuation_duration':expose(-real_rate,{'cn_growth':1.,'semiconductor':1.,'medical':.5,'us_equity':.5}),
        'inflation_confirmation':features['inflation_real'],'demand_confirmation':features['demand_cycle'],
        'hedge_break':features['hedge_diversification']})
    return {'calendar':calendar,'codes':codes,'family':family,'features':features,'eligible':eligible,'mom':mom,'mom126':mom126,
            'score':mom/vol.clip(lower=.03),'quotes':{n:pivot(n) for n in ['open','close','pre_close','volume']}}


def targets(inputs,lane,key,*,direction=1):
    calendar=inputs['calendar']
    days=calendar[(calendar>='2021-07-01')&(calendar<='2026-07-16')]
    step=5 if lane=='trend_following' else 20
    decisions=days[::step]
    feature=inputs['features'][key].replace([np.inf,-np.inf],np.nan)
    out=pd.DataFrame(0.,index=days,columns=inputs['codes'])
    receipt=[]
    for day in decisions:
        eligible=inputs['eligible'].loc[day]&feature.loc[day].notna()
        values=feature.loc[day,eligible]
        if len(values)<4: raise EvidenceError('source','too few source-qualified ETF carriers',day=str(day),mechanism=key,count=len(values))
        z=(values-values.mean())/max(values.std(),1e-9)
        score=inputs['score'].loc[day,eligible].copy()
        if lane=='trend_following':
            score=score[(inputs['mom'].loc[day,eligible]>0)&(inputs['mom126'].loc[day,eligible]>0)]
            # Confirmation adjusts investable exposure within a positive-trend rule.
            ranked=score.sort_values(ascending=False,kind='stable')
        else:
            ranked=(score+direction*z).sort_values(ascending=False,kind='stable')
        selected=[]
        for c in ranked.index:
            if inputs['family'][c] not in [inputs['family'][x] for x in selected]: selected.append(c)
            if len(selected)==4: break
        for c in selected:
            weight=.25
            if lane=='trend_following' and direction:
                weight*=float(np.clip(1+direction*.5*np.tanh(z[c]),.5,1.))
            out.at[day,c]=weight
        receipt.append({'formation_date':day,'source_qualified':int(eligible.sum()),'feature_std':float(values.std()),'target_count':len(selected),'gross':float(out.loc[day].sum())})
    out.loc[out.index.difference(decisions)]=np.nan
    out=out.ffill().fillna(0)
    return out,decisions,pd.DataFrame(receipt)


def actions(snapshot:Snapshot, codes, *, base=False):
    prefix='base' if base else 'actions'
    cash=read_json(snapshot.root/f'{prefix}_cash_events.json')
    split=read_json(snapshot.root/f'{prefix}_share_actions.json')
    if isinstance(cash,dict): cash=cash.get('events',cash.get('cash_events',[]))
    if isinstance(split,dict): split=split.get('events',split.get('share_actions',[]))
    dividends=pd.DataFrame([{k:r[k] for k in DIVIDEND_COLUMNS} for r in cash if r['ts_code'] in codes],columns=DIVIDEND_COLUMNS)
    split=[r for r in split if r['ts_code'] in codes]
    basis=read_json(snapshot.root/'post_split_dividend_basis.json')
    return dividends,split,basis
