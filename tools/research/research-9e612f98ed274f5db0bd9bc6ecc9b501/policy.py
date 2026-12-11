"""FIRE78 direction-review draft. Targets must await approved frozen study."""
from sources import *
from quant_research.lanes import stocks
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',4:'risk',-1:'reverse'}
CONTROLS={k:['control','parent','extra']+(['risk']if k==KEYS[4]else[])for k in KEYS}
STOCK_N=8;STOCK_W=.0625;BOND_W=(.25,.15)

def moments(x,mask):
    n=mask.sum(0);mean=np.sum(np.where(mask,x,0),0)/n
    centered=np.where(mask,x-mean,0);var=(centered**2).sum(0)/n
    return mean,var,centered

def pool(key,f,day,ev,a,C,O,U,same):
    p,z,st=eligible(f,day,ev,a,C,O,U,same,key)
    if st['warmup']:
        for role in ['candidate',*CONTROLS[key]]:p[role+'_raw']=p.paid_yield_1y
    elif key==KEYS[0]:
        x=z['return'];_,var,c=moments(x,z['valid']);b=z['bondreturns']@np.asarray(BOND_W);bc=b-b.mean()
        p['candidate_raw']=-var;p['control_raw']=-var;p['parent_raw']=-var;p['extra_raw']=-(c*bc[:,None]).mean(0)
        z['centered']=c;z['bondcentered']=bc
    elif key==KEYS[1]:
        g=z['gap'][1:];mask=z['pairs'];events=z['events'];gm,gv,_=moments(g,mask)
        p['candidate_raw']=np.sum(np.where(events,g,0),0)/events.sum(0)
        p['control_raw']=gm;p['parent_raw']=events.sum(0)/mask.sum(0);p['extra_raw']=-gv
        p['conditional_events']=events.sum(0);p['eligible_pairs']=mask.sum(0)
    elif key==KEYS[2]:
        x=z['return'][1:];_,negvar,_=moments(x,z['negative']);_,posvar,_=moments(x,z['positive']);_,unvar,_=moments(x,z['negative']|z['positive'])
        p['candidate_raw']=-(negvar-posvar);p['control_raw']=-negvar;p['parent_raw']=posvar;p['extra_raw']=-unvar
        p['negative_state_variance']=negvar;p['positive_state_variance']=posvar;p['negative_pairs']=z['negative'].sum(0);p['positive_pairs']=z['positive'].sum(0)
    elif key==KEYS[3]:
        p['candidate_raw']=-p.balance78_goodwill/p.balance78_total_assets
        p['control_raw']=-p.balance78_intan_assets/p.balance78_total_assets
        p['parent_raw']=p.cash76_n_cashflow_act/p.prior64_balance_total_assets;p['extra_raw']=p.paid_yield_1y
    elif key==KEYS[4]:
        x=z['return'];_,var,c=moments(x,z['valid']);n=z['valid'].sum(0);m4=(c**4).sum(0)/n
        p['candidate_raw']=-m4/(var**2);p['control_raw']=-var;p['parent_raw']=-m4
        p['extra_raw']=var;p['risk_raw']=-np.max(np.abs(c),axis=0)/np.sqrt(var)
        p['fourth_moment']=m4;p['population_variance']=var;p['valid_count']=n
    else:raise KeyError(key)
    for role in ['candidate',*CONTROLS[key]]:p[role+'_score']=p[role+'_raw']
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=STOCK_N
    assert np.isfinite(p[[r+'_raw'for r in ['candidate',*CONTROLS[key]]]].to_numpy(float)).all()
    return p,z,st

def choose(p,field,reverse=False):
    selected=[];industries={}
    for r in p.sort_values([field,'ts_code'],ascending=[reverse,True]).itertuples():
        if industries.get(r.industry,0)>=2:continue
        selected.append(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
        if len(selected)==STOCK_N:break
    assert len(selected)==STOCK_N
    return selected

def greedy(p,z,role):
    selected=[];industries={};trace=[];aggregate=z['bondcentered'].copy()if role in ('candidate','reverse')else np.zeros(len(z['bondcentered']))
    for step in range(STOCK_N):
        ok=np.asarray([i for i,r in enumerate(p.itertuples())if r.ts_code not in selected and industries.get(r.industry,0)<2])
        obj=((aggregate[:,None]+STOCK_W*z['centered'][:,ok])**2).mean(0)
        order=pd.DataFrame({'idx':ok,'objective':obj,'ts_code':p.iloc[ok].ts_code.to_numpy()}).sort_values(['objective','ts_code'],ascending=[role!='reverse',True])
        row=order.iloc[0];j=int(row.idx);r=p.iloc[j];before=float((aggregate**2).mean());aggregate+=STOCK_W*z['centered'][:,j]
        selected.append(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
        trace.append({'slot':step+1,'ts_code':r.ts_code,'variance_before':before,'variance_after':float((aggregate**2).mean()),'primary':float(row.objective),'equal_primary':int(order.objective.eq(row.objective).sum())})
    return selected,trace

def targets(a,key,direction,f,ev,C,O,U,same,cache):
    role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);parts=[];states=[]
    for day,t in template.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if(key,day)not in cache:cache[key,day]=pool(key,f,day,ev,a,C,O,U,same)
        p,z,st=cache[key,day];field='candidate_score'if role=='reverse'or st['warmup']else role+'_score';trace=[]
        if key==KEYS[0]and not st['warmup']and role in ('candidate','parent','reverse'):
            names,trace=greedy(p,z,role);p=p.copy();p['greedy_feature']=np.nan
            for tr in trace:p.loc[p.ts_code.eq(tr['ts_code']),'greedy_feature']=tr['primary']
            field='greedy_feature'
        else:names=choose(p,field,reverse=role=='reverse'and not st['warmup'])
        selected=p.set_index('ts_code').loc[names]
        r=old.f64._stock_rows(p,day,names,t,field,weights={c:STOCK_W for c in names})
        for c,w in zip(BONDS,BOND_W):r.loc[r.ts_code.eq(c),'target_weight']=w
        if key==KEYS[3]:
            av=selected[['available_at','balance78_available','cash76_available']].max(axis=1)
            r.loc[~r.ts_code.isin(BONDS),'available_at']=r.loc[~r.ts_code.isin(BONDS),'ts_code'].map(av)
        parts.append(r)
        cols=['ts_code','industry','industry_name','end_date','available_at']
        if key==KEYS[3]:cols+=['balance78_goodwill','balance78_intan_assets','balance78_total_assets','balance78_comp_type','balance78_visible','balance78_available','cash76_n_cashflow_act','cash76_comp_type','cash76_visible','cash76_available','prior64_balance_total_assets','prior64_balance_visible','prior64_balance_fiscal_end']
        if key==KEYS[1]and not st['warmup']:cols+=['conditional_events','eligible_pairs']
        if key==KEYS[2]and not st['warmup']:cols+=['negative_state_variance','positive_state_variance','negative_pairs','positive_pairs']
        if key==KEYS[4]and not st['warmup']:cols+=['fourth_moment','population_variance','valid_count']
        states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),'selected':names,'selected_source':selected.reset_index()[cols].to_dict('records'),'selected_main_scores':selected[field].to_dict(),'greedy_trace':trace,**st})
    table=pd.concat(parts).sort_values(['formation_date','ts_code']).reset_index(drop=True);start=next(s['formation']for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding'for c in BONDS}}},states
