"""FIRE50 preregistered portfolio concentration and cashflow comparisons."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-810cc2b08fa9420cae4ecaa419e3599f'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS = {
    'covariance_minvar': ('49-02名单的协动风险有界最小方差', '历史改进',
                          '49-02 same ten stocks; adjusted-close 24 five-session returns, pairwise>=12, 50% off-diagonal shrink, PSD projection; long-only bounded min variance, .75 stock budget'),
    'industry_capital': ('49-04名单的行业资本等额', '历史改进',
                         '49-04 same ten stocks; .75 equity equally across represented industries, then equally within industry; direct parent same stocks equally weighted'),
    'paid_quarters': ('历史实付现金的季度覆盖', '独立探索',
                      'distinct calendar quarters with actual positive cash pay_date in prior three years divided by four; no future scheduled payments; .75 equity'),
    'cash_persistence': ('相邻财政年经营现金资产生产率下限', '独立探索',
                         'min(current CFO/current assets, prior-fiscal CFO/prior-fiscal assets); both reports visibly available, same company/consecutive year; .75 equity'),
    'deleveraging': ('相邻财政年资产负债率下降', '灵活',
                     'prior-fiscal debt_to_assets minus current-fiscal debt_to_assets in percentage points; both visible same company/consecutive year; .75 equity'),
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
        ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
        ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
        ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
        ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
        ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
        ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]
BONDS = {'511010.SH': .175, '511260.SH': .075}


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    return [Experiment(item_id=f'FIRE50-{i:02}', lane='bank_fire_cashflow', round_number=50,
        mechanism=v[0],
        hypothesis=v[0] + '在冻结同cohort控制下检验净财富、风险、净实付分配和提款强卖；详细历史问题见收益前plan。',
        falsifier='若不能相对直接父或必要强控制共同改善净收益风险及提款韧性，关闭当前实现；不把配置差当纯选股alpha。',
        formula=v[2], formula_key='bank_fire_cashflow:fire50:' + k + ':v1',
        sources=('native annual feature_frame and prior fiscal report visibility',
                 'actual past cash payment events and formation adjusted closes',
                 'raw native cash account market and corporate actions'),
        timing='formation60 close known, T+1/T+2; current annual available_at<=formation and age<=550; prior annual table visible<=formation; past pay_date<formation; adjusted prices<=formation',
        universe='admitted PIT mainboard top70% float cap; payout participation>0; source-valid pool; government ETFs 511010/511260 only',
        comparison='969 sessions,1m empty start; native11+parent5+deployed daily Base5; cost delay withdrawal fixed',
        historical_delta=v[1] + '; FIRE49/48/47 and F40 original unresolved problem and exact parent/control in frozen plan; exposed sample, novelty bounded',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i, (k, v) in enumerate(MODELS.items(), 1)]


def _prior_report(snapshot, table, fields, prefix):
    q = stocks.annual_source(snapshot, table, fields).copy()
    q[prefix + '_fiscal_end'] = q.end_date
    q.end_date = q.end_date + pd.DateOffset(years=1)
    return q.rename(columns={table + '_visible': prefix + '_visible',
                              **{x: prefix + '_' + x for x in fields}})


def features(a):
    f = a.feature_frame().copy()
    snap = a.context.snapshot('stocks')
    for t, fields, name in [('cashflow', ['n_cashflow_act'], 'prior_cash'),
                            ('balance_detail', ['total_assets'], 'prior_balance'),
                            ('indicator', ['debt_to_assets'], 'prior_indicator')]:
        f = f.merge(_prior_report(snap, t, fields, name), on=['ts_code','end_date'],
                    how='left', validate='many_to_one')
    age = (f.formation_date - f.end_date).dt.days
    valid = age.between(0,550) & f.available_at.le(f.formation_date)
    revenue = f.revenue.combine_first(f.total_revenue)
    earnings = pd.concat([f.operate_profit, f.profit_dedt], axis=1).min(axis=1, skipna=False)
    f['recurring_margin'] = (earnings/revenue.where(revenue.gt(0))).where(valid).replace([np.inf,-np.inf],np.nan)
    f['residual_payout'] = (f.payout*(f.n_cashflow_act-f.c_pay_acq_const_fiolta) /
                             (f.circ_mv*1e4).where(f.circ_mv.gt(0))).where(valid).replace([np.inf,-np.inf],np.nan)

    pay = pd.DataFrame(a.market.actions)
    pay.pay_date = pd.to_datetime(pay.pay_date)
    pay = pay[pay.cash_per_share.gt(0)].drop_duplicates('event_id')
    days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days = days[(days >= a.start) & (days <= a.end)][::12]
    f['paid_quarters'] = np.nan
    for day in days:
        past = pay[pay.pay_date.ge(day - pd.DateOffset(years=3)) & pay.pay_date.lt(day)]
        span = past.groupby('ts_code').pay_date.apply(lambda v: v.dt.quarter.nunique()/4)
        mask = f.formation_date.eq(day)
        f.loc[mask,'paid_quarters'] = f.loc[mask,'ts_code'].map(span).to_numpy()
    f['paid_quarters'] = f.paid_quarters.where(valid)
    f['payout_same_pool'] = f.payout.where(valid & f.paid_quarters.notna())

    current_assets = f.total_assets.where(f.total_assets.gt(0))
    prior_assets = f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    prior_cash_valid = f.prior_cash_visible.le(f.formation_date) & f.prior_balance_visible.le(f.formation_date)
    f['cash_current2'] = (f.n_cashflow_act/current_assets).where(valid & prior_cash_valid & prior_assets.notna())
    f['cash_persistence'] = pd.concat([f.n_cashflow_act/current_assets,
        f.prior_cash_n_cashflow_act/prior_assets], axis=1).min(axis=1, skipna=False).where(
            valid & prior_cash_valid).replace([np.inf,-np.inf],np.nan)
    # Keep the exact candidate pool for the single-period control.
    f['cash_current2'] = f.cash_current2.where(f.cash_persistence.notna())

    prior_debt_valid = f.prior_indicator_visible.le(f.formation_date) & f.prior_indicator_debt_to_assets.gt(0)
    current_debt_valid = f.debt_to_assets.gt(0)
    f['deleveraging'] = (f.prior_indicator_debt_to_assets - f.debt_to_assets).where(
        valid & prior_debt_valid & current_debt_valid).replace([np.inf,-np.inf],np.nan)
    f['debt_current2'] = (-f.debt_to_assets).where(f.deleveraging.notna())
    assert all(f.loc[~valid,k].isna().all() for k in ['recurring_margin','residual_payout','paid_quarters','cash_persistence','deleveraging'])
    return f


def _bounded_inverse_sd(diag):
    if not np.isfinite(diag).all() or np.any(diag <= 0):
        return np.full(10,.1), 'equal_nonfinite_diagonal'
    inv = 1/np.sqrt(diag)
    lo,hi = 0.,1.
    while np.clip(hi*inv,.05,.15).sum() < 1:
        hi *= 2
    for _ in range(100):
        mid=(lo+hi)/2
        if np.clip(mid*inv,.05,.15).sum() < 1: lo=mid
        else: hi=mid
    return np.clip(hi*inv,.05,.15), 'inverse_sd_fallback'


def _solve(cov):
    diag=np.diag(cov)
    if not np.isfinite(cov).all() or np.any(diag<=0):
        return _bounded_inverse_sd(diag)
    x0=np.full(10,.1)
    result=minimize(lambda w: float(1e4*w@cov@w), x0, method='SLSQP',
                    jac=lambda w: 2e4*cov@w, bounds=[(.05,.15)]*10,
                    constraints=[{'type':'eq','fun':lambda w: float(np.sum(w)-1),
                                  'jac':lambda w: np.ones(10)}],
                    options={'maxiter':1000,'ftol':1e-10})
    if not result.success or not np.isfinite(result.x).all() or abs(result.x.sum()-1)>1e-7 or \
       result.x.min()<.05-1e-7 or result.x.max()>.15+1e-7:
        return _bounded_inverse_sd(diag)
    return result.x, 'slsqp'


def _risk_weights(day, chosen, price_returns, feature_lookup):
    stocks_only = chosen[~chosen.ts_code.isin(BONDS)].copy()
    codes = list(stocks_only.ts_code)
    assert len(codes)==10
    r = price_returns.loc[:day,codes].tail(24)
    if r.notna().sum().max()<12:
        return np.full(10,.1),np.full(10,.1),{'date':str(day.date()),'method':'no_12_observation_preheat',
                'raw_min_eigenvalue':None,'projected_min_eigenvalue':None,'negative_eigenvalue_count':0}
    cov=np.zeros((10,10)); counts=[]
    for i,c in enumerate(codes):
        sample=r[c].dropna()
        if len(sample)>=12: v=float(sample.var(ddof=1))
        else:
            vol=float(feature_lookup.loc[(day,c),'vol120'])
            v=vol*vol*5/252
        cov[i,i]=max(v,1e-12); counts.append(int(len(sample)))
    for i in range(10):
        for j in range(i+1,10):
            pair=r[[codes[i],codes[j]]].dropna()
            if len(pair)>=12:
                cov[i,j]=cov[j,i]=float(pair.cov().iloc[0,1])*.5
    eig,vec=np.linalg.eigh(cov)
    projected=(vec*np.maximum(eig,0))@vec.T
    projected=(projected+projected.T)/2
    candidate,candidate_method=_solve(projected)
    control,control_method=_solve(np.diag(np.diag(projected)))
    if candidate_method!='slsqp' or control_method!='slsqp':
        shared,reason=_bounded_inverse_sd(np.diag(projected))
        candidate=shared.copy();control=shared.copy()
        candidate_method=control_method='shared_'+reason
    receipt={'date':str(day.date()),'method':'pairwise_24_grid_50pct_shrink_psd',
             'valid_returns_by_stock':dict(zip(codes,counts)),
             'raw_min_eigenvalue':float(eig.min()),
             'projected_min_eigenvalue':float(np.linalg.eigvalsh(projected).min()),
             'negative_eigenvalue_count':int((eig<0).sum()),
             'candidate_solver':candidate_method,'control_solver':control_method,
             'candidate_weights':dict(zip(codes,map(float,candidate))),
             'control_weights':dict(zip(codes,map(float,control)))}
    return candidate,control,receipt


def _reweight(targets, weights_by_date):
    t=targets.copy()
    for day,g in t[~t.ts_code.isin(BONDS)].groupby('formation_date'):
        weight=weights_by_date[day]
        for code,w in weight.items():
            t.loc[t.formation_date.eq(day)&t.ts_code.eq(code),'target_weight']=.75*float(w)
    return t


def _industry_equal(t):
    t=t.copy()
    for day,g in t[~t.ts_code.isin(BONDS)].groupby('formation_date'):
        n=g.industry.nunique()
        counts=g.groupby('industry').ts_code.transform('size')
        t.loc[g.index,'target_weight']=(.75/n/counts).to_numpy()
    return t


def adapter():
    a=FIRERound6(Context(SNAPSHOTS, initial_cash=1e6))
    f=features(a);cache={};risk_receipts={}
    grid=a.context.snapshot('stocks').table('formation_features')
    grid.formation_date=pd.to_datetime(grid.formation_date)
    prices=grid.pivot(index='formation_date',columns='ts_code',values='adjusted_close').sort_index()
    price_returns=prices.pct_change(fill_method=None)
    feature_lookup=f.set_index(['formation_date','ts_code'])[['vol120']]

    def pack(t, receipt, signal_start='2022-01-04'):
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        return t,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
                  'implementation':{'version':2,'signal_start':signal_start,
                    'required_instruments':list(BONDS),
                    'participation':{k:'holding' for k in BONDS}}}

    def targets(key,direction):
        cache_key=(key,direction)
        if cache_key in cache:return cache[cache_key]
        if key=='covariance_minvar':
            if direction==-1:
                t,receipt=stocks.targets(f,a.lane,'recurring_margin',direction=-1,end=a.end)
                ans=pack(t,receipt)
            else:
                t,receipt=stocks.targets(f,a.lane,'recurring_margin',direction=1,end=a.end)
                if direction==2: ans=pack(t,receipt)
                else:
                    cweights={};dweights={}
                    for day,g in t.groupby('formation_date'):
                        cw,dw,info=_risk_weights(day,g,price_returns,feature_lookup)
                        names=list(g[~g.ts_code.isin(BONDS)].ts_code)
                        cweights[day]=dict(zip(names,cw));dweights[day]=dict(zip(names,dw))
                        risk_receipts[str(day.date())]=info
                    ans=pack(_reweight(t,cweights if direction==1 else dweights),receipt,'2022-04-07')
        elif key=='industry_capital':
            match={1:1,0:0,-1:-1,2:1}[direction]
            t,receipt=stocks.targets(f,a.lane,'residual_payout',direction=match,end=a.end)
            ans=pack(t if direction==2 else _industry_equal(t),receipt)
        else:
            roles={
                'paid_quarters':{1:('paid_quarters',1),0:('payout_same_pool',1),-1:('paid_quarters',-1),2:('paid_quarters',0)},
                'cash_persistence':{1:('cash_persistence',1),0:('cash_current2',1),-1:('cash_persistence',-1),2:('cash_persistence',0)},
                'deleveraging':{1:('deleveraging',1),0:('debt_current2',1),-1:('deleveraging',-1),2:('deleveraging',0)}}
            factor,side=roles[key][direction]
            t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
            ans=pack(t,receipt)
        cache[cache_key]=ans
        return ans

    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.risk_receipts=risk_receipts
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'models':MODELS,'scope':'million formation60, native11+parent5+deployed Base5; exposed historical mechanisms; no OOS claim'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==50
    RunStore(OUT).freeze('designs-v2.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_probe':reference(OUT/'source-probe.json'),
        'supersedes':reference(OUT/'designs.json'),
        'implementation_correction_ref':reference(REPORT/'implementation-correction.md'),
        'returns_observed':False})
    print('FIRE50 formula/code/plan frozen before targets, orders or returns',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    from quant_research.continuity.implementation import prepare_check
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        interventions={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                       for role in ['control','parent','reverse']}
        assert interventions['control']>0 and interventions['parent']>0, (e.item_id,interventions)
        source_ages={}
        for role,(t,_) in pairs.items():
            selected=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(
                f[['formation_date','ts_code','end_date','available_at','prior_cash_visible','prior_balance_visible','prior_indicator_visible']],
                on=['formation_date','ts_code'],validate='one_to_one')
            age=(selected.formation_date-selected.end_date).dt.days
            assert len(selected)==170 and age.between(0,550).all() and selected.available_at.le(selected.formation_date).all()
            if k=='cash_persistence':
                assert selected.prior_cash_visible.le(selected.formation_date).all()
                assert selected.prior_balance_visible.le(selected.formation_date).all()
            if k=='deleveraging':assert selected.prior_indicator_visible.le(selected.formation_date).all()
            source_ages[role]={'stock_targets':len(selected),'max_age_days':int(age.max()),
                               'stale_or_missing':0,'future':0}
        proof[e.item_id]={'preflight':checks,'implementation':impl,
                          'target_interventions':interventions,'target_source_age':source_ages,
                          'returns_observed':False}
        print(e.item_id,'source/target/implementation checked',interventions,flush=True)
    proof['FIRE50-01']['covariance_receipts']=a.risk_receipts
    risk=list(a.risk_receipts.values())
    assert len(risk)==17 and all(x['projected_min_eigenvalue'] is None or x['projected_min_eigenvalue']>=-1e-10 for x in risk)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
    ff=f[f.formation_date.isin(days)]
    valid=(ff.formation_date-ff.end_date).dt.days.between(0,550)&ff.available_at.le(ff.formation_date)
    cols=['recurring_margin','residual_payout','paid_quarters','payout_same_pool','cash_persistence','cash_current2','deleveraging','debt_current2']
    counts={k:{'nonmissing':int(ff[k].notna().sum()),'invalid_nonmissing':int((ff[k].notna()&~valid).sum())} for k in cols}
    assert all(x['invalid_nonmissing']==0 for x in counts.values())
    refs=[reference(REPORT/'plan.md'),reference(REPORT/'plan-before-psd.md'),
          reference(ROOT/'reports/research-0d4f356739444377a9715bd929d3f4c9/plan.md'),
          reference(ROOT/'reports/research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-02/review.md'),
          reference(ROOT/'reports/research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-04/review.md'),
          reference(ROOT/'reports/research-86d186bef13247ffa385a733c7843416/candidates/FIRE47-01/review.md')]
    cards={e.item_id:{'classification':'new' if i in (3,4) else 'variant',
        'parent_mechanism':MODELS[k][0], 'history_refs':refs,'source_status':'available',
        'coverage':'969 sessions/17 target decision dates; financial/end_date, prior visible, paid event and adjusted-price source limits verified; not independent releases',
        'publication_frequency':'annual report after release; past paid corporate event; five-session observed adjusted price; formation60 decision',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'actual target allocation differences versus frozen necessary control, not fills or independent power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'source/formula/falsifier/parent/control frozen before returns; prior sample exposed',
        'next_step':'full native comparison and immediate first economic review'}
        for i,(e,k) in enumerate(zip(a.specs,a.keys),1)}
    RunStore(OUT).freeze('availability.json',{'sources':a.sources,'whole_pool':counts,
        'all_rows':len(ff),'annual_valid':int(valid.sum()),
        'source_probe_ref':reference(OUT/'source-probe.json'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    print('FIRE50 all five source/target/feasibility checks frozen, zero account returns',flush=True)


def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'million Base January2019 engineering only',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE50 representative seven-step delivery passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE50 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
