"""FIRE52: five frozen cash-distribution, allocation and funding mechanisms."""
from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-18e5eaa2bab84e6891066c45788a132e'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CORRECTION = REPORT / 'pretarget-correction.md'
SIGNAL_CORRECTION = REPORT / 'pretarget-signal-correction.md'
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
BONDS = ('511010.SH', '511260.SH')
MODELS = {
    'payout_growth_floor': ('现金实现与已支付现金的共同底线', '历史改进',
        'min(formation percentile of (CFO-positive attributable recurring profit)/assets, formation percentile of log(recent365 paid cash per current share/prior365 paid cash per current share)); same-pool cash gap control'),
    'joint_loss_budget': ('股票与国债共同亏损预算', '历史风险改进',
        'same cash-gap top10 names; 24 completed 5-session returns from full daily raw quotes plus previously ex-dividend cash/share rights; stock gross=clip(.75-1.5*frequency(stock-basket<0 and 70/30 bond-basket<0),.25,.75); remaining to two government ETFs at70/30; same-name fixed50 control'),
    'paid_cash_price': ('历史实付现金对当前买价', '灵活历史扩展',
        'three-year settled cash per current share/(3*formation raw close); same-pool unpriced three-year cash control and 365-day settled cash/raw close historical comparator'),
    'bond_drawdown_state': ('已知债券回撤状态分配防守腿', '独立探索',
        'same cash-gap top10 each5%; compare prior60-session total-return peak-to-trough drawdown on 511010/511260; deeper ten-year drawdown => bonds45/5 else5/45; same-name fixed35/15 control'),
    'funding_cash_margin': ('现金扣负债扩张的资金余量', '独立探索',
        '(CFO-max(change(assets*debt_to_assets/100),0))/assets; same-pool CFO/assets control; balance-sheet funding-pressure proxy, not financing cashflow'),
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
        ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
        ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
        ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
        ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
        ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
        ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]
FACTORS = {
    'payout_growth_floor': {'candidate':('joint_payout',1), 'control':('cash_gap_payout_pool',1),
                            'parent':('joint_payout',0), 'reverse':('joint_payout',-1)},
    'joint_loss_budget': {'candidate':('cash_gap',1), 'control':('cash_gap',1),
                          'parent':('cash_gap',1), 'reverse':('cash_gap',1)},
    'paid_cash_price': {'candidate':('paid_yield_3y',1), 'control':('paid_cash_3y',1),
                        'parent':('paid_yield_1y',1), 'reverse':('paid_yield_3y',-1)},
    'bond_drawdown_state': {'candidate':('cash_gap',1), 'control':('cash_gap',1),
                            'parent':('cash_gap',1), 'reverse':('cash_gap',1)},
    'funding_cash_margin': {'candidate':('funding_margin',1), 'control':('cash_assets_funding_pool',1),
                            'parent':('funding_margin',0), 'reverse':('funding_margin',-1)},
}


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    return [Experiment(item_id=f'FIRE52-{i:02}', lane='bank_fire_cashflow', round_number=52,
        mechanism=v[0], hypothesis=v[0]+'能否改善原提款约束下的净财富、分配到账或坏阶段风险。',
        falsifier='同池必要控制及真实Base的风险收益/提款财富/强卖若不改善，关闭当前实现；已暴露窗口不能晋级。',
        formula=v[2]+'; formation60, one-million CNY, real raw-price execution and unchanged withdrawal rules.',
        formula_key='bank_fire_cashflow:fire52:'+key+':v1',
        sources=('frozen annual same-fiscal financial statement', 'actually paid historical corporate actions including zero-cash share events',
                 'formation raw and adjusted price histories; native government ETF quotes and actions'),
        timing='annual report max announcement after next session, fiscal age<=550d; pay_date and share_available_date<formation; historical price through formation close; T+1/T+2',
        universe='admitted PIT mainboard, actual historical payout participation; only 511010/511260 government ETFs',
        comparison='969 sessions, 1m empty start; native candidate/control/reverse + five-role comparator + deployed daily Base five-role; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
        historical_delta=v[1]+'; exact preceding evidence and distinct economic action in frozen plan; 2022-2025 exposed',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,v) in enumerate(MODELS.items(),1)]


def _previous(snapshot, table, fields, prefix):
    q = stocks.annual_source(snapshot, table, fields).copy()
    q[prefix+'_fiscal_end'] = q.end_date
    q.end_date = q.end_date + pd.DateOffset(years=1)
    return q.rename(columns={table+'_visible':prefix+'_visible',
                              **{field:prefix+'_'+field for field in fields}})


def _payment_features(frame, actions):
    """Use only past payments, translating each old share into current shares."""
    acts = pd.DataFrame(actions).drop_duplicates('event_id').copy()
    for c in ('record_date','pay_date','share_available_date'):
        acts[c] = pd.to_datetime(acts[c],errors='coerce')
    out = pd.DataFrame(index=frame.index, data={c:np.nan for c in
        ('paid_cash_3y','paid_yield_3y','paid_yield_1y','paid_growth')})
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    for day in days:
        g = frame[frame.formation_date.eq(day)]
        # Cash entitlement and the share denominator have separate clocks. A
        # future payment does not erase an already available share issuance.
        paid = acts[acts.cash_per_share.gt(0)&acts.pay_date.lt(day)].copy()
        issued = acts[acts.share_ratio.ne(0)&acts.share_available_date.lt(day)].copy()
        start3 = day-pd.DateOffset(years=3)
        recent = day-pd.Timedelta(days=365)
        earlier = day-pd.Timedelta(days=730)
        values = {}
        for code, cash_all in paid.groupby('ts_code',sort=False):
            cash = cash_all[cash_all.pay_date.ge(start3)]
            if cash.empty: continue
            share = issued[issued.ts_code.eq(code)]
            if (share.share_available_date.isna().any() or share.share_ratio.isna().any() or
                    share.share_ratio.le(-1).any() or cash.record_date.isna().any()):
                continue
            amounts=[]
            for e in cash.itertuples():
                # Cash is quoted on record-date shares. Include the same event's
                # share issuance if available after the record date, plus every
                # later zero-cash or cash-attached share issuance before formation.
                later = share[share.share_available_date.gt(e.record_date)]
                divisor = float((1+later.share_ratio).prod())
                if not np.isfinite(divisor) or divisor<=0: amounts=[]; break
                amounts.append((e.pay_date,float(e.cash_per_share)/divisor))
            if not amounts: continue
            total3=sum(x for _,x in amounts)
            one=sum(x for dt,x in amounts if dt>=recent)
            previous=sum(x for dt,x in amounts if earlier<=dt<recent)
            values[code]=(total3,one,previous)
        vals=g.ts_code.map(values)
        total=vals.map(lambda x:x[0] if isinstance(x,tuple) else np.nan).to_numpy()
        one=vals.map(lambda x:x[1] if isinstance(x,tuple) else np.nan).to_numpy()
        prev=vals.map(lambda x:x[2] if isinstance(x,tuple) else np.nan).to_numpy()
        price=g.close_price.to_numpy(dtype=float)
        good=np.isfinite(price)&(price>0)
        out.loc[g.index,'paid_cash_3y']=total
        out.loc[g.index,'paid_yield_3y']=np.where(good&(one>0),total/(3*price),np.nan)
        out.loc[g.index,'paid_yield_1y']=np.where(good&(one>0),one/price,np.nan)
        growth=np.full(len(g),np.nan)
        both=(one>0)&(prev>0)
        growth[both]=np.log(one[both]/prev[both])
        out.loc[g.index,'paid_growth']=growth
    return out.replace([np.inf,-np.inf],np.nan)


def features(a):
    f=a.feature_frame().copy()
    snap=a.context.snapshot('stocks')
    f=f.merge(_previous(snap,'balance_detail',['total_assets'],'prior_balance'),
              on=['ts_code','end_date'],how='left',validate='many_to_one')
    f=f.merge(_previous(snap,'indicator',['debt_to_assets'],'prior_indicator'),
              on=['ts_code','end_date'],how='left',validate='many_to_one')
    valid=(f.formation_date-f.end_date).dt.days.between(0,550)&f.available_at.le(f.formation_date)
    assets=f.total_assets.where(f.total_assets.gt(0))
    earnings=f.profit_dedt.where(f.profit_dedt.gt(1e6))
    f['cash_gap']=((f.n_cashflow_act-earnings)/assets).where(valid)
    pay=_payment_features(f,a.market.actions)
    for c in pay:
        f[c]=pay[c].where(valid)
    pair=f[['cash_gap','paid_growth']].notna().all(axis=1)
    ranks=f.loc[pair].groupby('formation_date')[['cash_gap','paid_growth']].rank(pct=True)
    f['joint_payout']=ranks.min(axis=1).where(pair)
    f['cash_gap_payout_pool']=f.cash_gap.where(pair)
    paid_pool=f.paid_yield_3y.notna()&f.paid_yield_1y.notna()
    for c in ('paid_cash_3y','paid_yield_3y','paid_yield_1y'):
        f[c]=f[c].where(paid_pool)
    prior_assets=f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    prior_valid=f.prior_balance_visible.le(f.formation_date)&f.prior_indicator_visible.le(f.formation_date)
    prior_valid &= f.prior_indicator_debt_to_assets.gt(0)&f.debt_to_assets.gt(0)
    current_liability=assets*f.debt_to_assets/100
    previous_liability=prior_assets*f.prior_indicator_debt_to_assets/100
    funding_pool=valid&prior_valid&prior_assets.notna()&f.n_cashflow_act.notna()
    f['funding_margin']=((f.n_cashflow_act-(current_liability-previous_liability).clip(lower=0))/assets).where(funding_pool)
    f['cash_assets_funding_pool']=(f.n_cashflow_act/assets).where(f.funding_margin.notna())
    for c in ('cash_gap','joint_payout','cash_gap_payout_pool','funding_margin','cash_assets_funding_pool'):
        f[c]=f[c].replace([np.inf,-np.inf],np.nan)
        assert f.loc[~valid,c].isna().all(),c
    return f


def bond_total_index(a):
    """Observed quote return plus cash already ex-dividend, with no future event."""
    calendar=pd.DatetimeIndex(a.market.calendar)
    acts=pd.DataFrame(a.market.actions)
    acts.ex_date=pd.to_datetime(acts.ex_date)
    result={}
    for code in BONDS:
        e=acts[acts.ts_code.eq(code)].drop_duplicates('event_id')
        assert e.share_ratio.fillna(0).eq(0).all(),code
        cash=e.groupby('ex_date').cash_per_share.sum().reindex(calendar,fill_value=0.)
        close=pd.Series(a.market.arrays['close'][:,a.market.code_index[code]],index=calendar,dtype=float)
        ret=(close+cash)/close.shift(1)-1
        total=(1+ret.fillna(0)).cumprod()
        result[code]={'total':total,'close':close,'cash':cash,
                      'events':len(e),'cash_adjustments':int(e.cash_per_share.gt(0).sum())}
    return result


def stock_risk_history(a):
    """Actual daily raw quotes and dated rights; no sparse formation grid."""
    calendar=pd.DatetimeIndex(a.market.calendar)
    acts=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
    acts.ex_date=pd.to_datetime(acts.ex_date)
    events={code:g for code,g in acts.groupby('ts_code',sort=False)}
    cache={}
    def path(code):
        if code not in cache:
            e=events.get(code,acts.iloc[:0])
            close=pd.Series(a.market.arrays['close'][:,a.market.code_index[code]],index=calendar,dtype=float)
            cash=e.groupby('ex_date').cash_per_share.sum().reindex(calendar,fill_value=0.)
            share=e.groupby('ex_date').share_ratio.sum().reindex(calendar,fill_value=0.)
            cache[code]=(close,cash,share)
        return cache[code]
    return calendar,path


def _risk_budget(stocks_selected, day, stock_source, bond_index):
    calendar,path=stock_source
    h=calendar[calendar<=day][-121:]
    if len(h)!=121 or len(stocks_selected)!=10:
        return .50,{'fallback':'incomplete_stock_price_history','daily_points':len(h),'stock_count':len(stocks_selected)}
    stock_returns=[]
    for code in stocks_selected:
        close,cash,share=path(code)
        raw=close.reindex(h)
        rights=share.reindex(h)
        if raw.isna().any() or raw.le(0).any() or rights.isna().any() or rights.le(-1).any():
            return .50,{'fallback':'incomplete_stock_price_history','carrier':code,'daily_points':len(h)}
        gross=(raw*(1+rights)+cash.reindex(h))/raw.shift(1)
        stock_returns.append([float(gross.iloc[i-4:i+1].prod()-1) for i in range(5,121,5)])
    r=pd.Series(np.mean(stock_returns,axis=0),index=h[5::5])
    endpoints=h[::5]
    b=pd.concat([bond_index[c]['total'].reindex(endpoints) for c in BONDS],axis=1)
    raw=pd.concat([bond_index[c]['close'].reindex(h) for c in BONDS],axis=1)
    if b.isna().any().any() or raw.isna().any().any() or raw.le(0).any().any():
        return .50,{'fallback':'incomplete_bond_price_history','daily_points':len(h)}
    br=b.pct_change(fill_method=None).iloc[1:] @ np.array([.7,.3])
    q=float(((r<0)&(br<0)).mean())
    equity=float(np.clip(.75-1.5*q,.25,.75))
    return equity,{'joint_loss_fraction':q,'daily_points':len(h),'completed_five_session_returns':len(r),'equity_target':equity}


def _bond_state(day,bond_index):
    draw={}
    for c in BONDS:
        h=bond_index[c]['total'].loc[:day].tail(61)
        raw=bond_index[c]['close'].loc[h.index]
        if len(h)!=61 or h.isna().any() or raw.isna().any() or raw.le(0).any():
            return (.35,.15),{'fallback':'incomplete_60_session_bond_history','carrier':c}
        draw[c]=float((h/h.cummax()-1).min())
    weights=(.45,.05) if draw[BONDS[1]]<draw[BONDS[0]] else (.05,.45)
    return weights,{'drawdowns':draw,'bond_targets':dict(zip(BONDS,weights))}


def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    f=features(a)
    stock_source=stock_risk_history(a)
    bond_index=bond_total_index(a)
    cache={};state_receipts={}
    def targets(key,direction):
        token=(key,direction)
        if token in cache: return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor,side=FACTORS[key][role]
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy()
        state=[]
        for day,g in t.groupby('formation_date'):
            day=pd.Timestamp(day)
            names=list(g.loc[~g.ts_code.isin(BONDS),'ts_code'])
            equity=.50;bond_weights=(.35,.15);proof={'date':str(day.date()),'role':role,'names':names}
            if key=='joint_loss_budget':
                dynamic,check=_risk_budget(names,day,stock_source,bond_index)
                equity={'candidate':dynamic,'control':.50,'parent':.75,'reverse':1-dynamic}[role]
                bond_weights=((1-equity)*.7,(1-equity)*.3)
                proof.update(check);proof['equity_target']=equity
            elif key=='bond_drawdown_state':
                dynamic,check=_bond_state(day,bond_index)
                bond_weights={'candidate':dynamic,'control':(.35,.15),'parent':(.45,.05),
                              'reverse':tuple(reversed(dynamic))}[role]
                proof.update(check);proof['bond_targets']=dict(zip(BONDS,bond_weights))
            selected=t.formation_date.eq(day)
            stock_mask=selected&~t.ts_code.isin(BONDS)
            t.loc[stock_mask,'target_weight']=equity/10
            for c,w in zip(BONDS,bond_weights):
                t.loc[selected&t.ts_code.eq(c),'target_weight']=w
            state.append(proof)
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        signal_start=pd.Timestamp(receipt.formation_date.min())
        if key=='joint_loss_budget' and role in ('candidate','reverse'):
            signal_start=next(pd.Timestamp(s['date']) for s in state if 'fallback' not in s)
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
                 'implementation':{'version':2,'signal_start':str(signal_start.date()),'required_instruments':list(BONDS),
                                   'participation':{c:'holding' for c in BONDS}}}
        state_receipts[f'{key}:{role}']=state
        cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=state_receipts;a.bond_index=bond_index
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'correction_ref':reference(CORRECTION),'signal_correction_ref':reference(SIGNAL_CORRECTION),
        'models':MODELS,'scope':'million/formation60; 50% common selection base; role-specific whole-budget or government-sleeve treatment; exposed window'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==52 and task['round_scope']
    assert (OUT/'designs.json').exists(),'initial preregistration must remain intact'
    RunStore(OUT).freeze('designs-v3.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'initial_design_ref':reference(OUT/'designs.json'),'v2_design_ref':reference(OUT/'designs-v2.json'),
        'correction_ref':reference(CORRECTION),'signal_correction_ref':reference(SIGNAL_CORRECTION),
        'source_probe':reference(OUT/'source-probe.json'),'returns_observed':False})
    print('FIRE52 formulas, code, plan and source inventory frozen before targets/accounts',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    stock_rows=f[['formation_date','ts_code','end_date','available_at','prior_balance_visible','prior_indicator_visible']]
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        difference={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                    for role in ('control','parent','reverse')}
        assert difference['control']>0 and difference['parent']>0,(e.item_id,difference)
        ages={}
        for role,(t,_) in pairs.items():
            chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(stock_rows,on=['formation_date','ts_code'],validate='one_to_one')
            age=(chosen.formation_date-chosen.end_date).dt.days
            assert len(chosen)==170 and age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
            if k=='funding_cash_margin':
                assert chosen.prior_balance_visible.le(chosen.formation_date).all()
                assert chosen.prior_indicator_visible.le(chosen.formation_date).all()
            ages[role]={'stock_targets':len(chosen),'max_age_days':int(age.max()),'stale_or_future':0}
        states={role:a.state_receipts[f'{k}:{role}'] for role in pairs}
        if k=='joint_loss_budget':
            assert any(abs(x['equity_target']-.50)>1e-8 for x in states['candidate'])
        if k=='bond_drawdown_state':
            assert len({tuple(x['bond_targets'].values()) for x in states['candidate']})>=2,'bond allocation did not switch'
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':difference,
            'target_source_age':ages,'formation_states':states,'returns_observed':False}
        print(e.item_id,'target/source/implementation',difference,flush=True)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    ff=f[f.formation_date.isin(days)]
    cols=['joint_payout','cash_gap_payout_pool','paid_cash_3y','paid_yield_3y','paid_yield_1y',
          'cash_gap','funding_margin','cash_assets_funding_pool']
    counts={c:int(ff[c].notna().sum()) for c in cols}
    classes=['variant','variant','variant','new','new']
    refs=[reference(REPORT/'plan.md'),reference(CORRECTION),reference(SIGNAL_CORRECTION),reference(ROOT/'reports/research-7144178bc9e640c881c0cd5beac48f7d/candidates/FIRE51-03/review.md'),
          reference(ROOT/'reports/research-b57aa1af112048ba8b0798143f370c4f/candidates/FIRE48-01/review.md'),
          reference(ROOT/'reports/research-8041167d364c420ba638b72fd19bf45e/input-correction.md')]
    cards={e.item_id:{'classification':classes[i],'parent_mechanism':MODELS[k][0],
         'history_refs':refs,'source_status':'available','coverage':'969 sessions/17 formation decisions; source coverage in availability; current-vintage PIT unresolved',
         'publication_frequency':'annual fiscal statements and observed settled cash; formation60; government quotes daily',
         'effective_events':proof[e.item_id]['target_interventions']['control'],
         'effective_event_unit':'target allocation difference from registered same-cohort control; not actual fills, source releases or independent power',
         'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
         'reason':'source/formula/control frozen before account returns; all reference windows exposed',
         'next_step':'complete native comparison and immediate first economic review'}
        for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('availability-v3.json',{'feature_counts':counts,'formation_rows':len(ff),
        'bond_source_adjustments':{c:{'events':a.bond_index[c]['events'],'cash_adjustments':a.bond_index[c]['cash_adjustments']} for c in BONDS},
        'source_probe_ref':reference(OUT/'source-probe.json'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight-v3.json',proof)
    RunStore(OUT).freeze('feasibility-v3.json',cards)
    print('Five source/target/feasibility checks frozen; no account returns read',flush=True)


def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'million Base January2019 representative only',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE52 seven-step representative delivery passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l): result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v3.json'),limit=limit)
    print('FIRE52 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
