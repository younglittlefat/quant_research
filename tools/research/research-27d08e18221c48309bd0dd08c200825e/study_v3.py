"""FIRE61: five frozen native dividend-information and risk-capital actions."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, Snapshot, read_json, write_json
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
RUN = 'research-27d08e18221c48309bd0dd08c200825e'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
F55 = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
BONDS = ('511010.SH', '511260.SH')


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


f55 = _module('fire55_frozen_dependency', F55)
JOBS = f55.JOBS
MODELS = {
    'proposal_event_refresh': ('新预案挑战旧收入袖', 'historical_improvement',
        'Prior income sleeve retains legal names; first positive proposal since previous formation admits challenger; compare full refresh, actual-paid challenger and reverse.'),
    'annual_zero_veto': ('明确年度零现金预案退出收入袖', 'independent',
        'Latest visible annual first proposal exactly zero after adjacent prior annual first positive; veto income sleeve only; compare no-veto, pure-price and reverse.'),
    'bond_downside_risk': ('双债已知下行风险分担', 'historical_improvement',
        'Known ex-date entitlement total-return 60-session downside semideviation inverse-risk weight versus same-input symmetric volatility, fixed 35/15 and reverse.'),
    'annual_proposal_growth': ('相邻年度首预案名义现金增长排序', 'proposal_family_variant',
        'Adjacent annual positive first proposals visible before formation, both per formation-share; rank log nominal growth against current proposal yield, actual paid growth and reverse.'),
    'paid_cash_decline_exit': ('股东实付现金下降后的逐股资本退出', 'flexible',
        'Fixed two-year-paid ten stock list; if actual past365 per-formation-share cash below prior365, move each weak 5% stock weight equally to two bonds; compare same-name price momentum exit, fixed and reverse.'),
}
ITEM_IDS = {'proposal_event_refresh':'FIRE61-02','annual_zero_veto':'FIRE61-03',
            'bond_downside_risk':'FIRE61-04','annual_proposal_growth':'FIRE61-06',
            'paid_cash_decline_exit':'FIRE61-07'}


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    result = []
    for key, (title, classification, formula) in MODELS.items():
        result.append(Experiment(item_id=ITEM_IDS[key], lane='bank_fire_cashflow', round_number=61,
            mechanism=title, hypothesis=title+'能否改善原生提款后净财富、真实现金或风险。',
            falsifier='若源不足、没有真实目标干预或同源必要控制/真实Base未见相称财富与风险改善，关闭本实现；已暴露窗口不得正式确认。',
            formula=formula+' Exact executable rules in frozen plan; formation60, native CNY1m.',
            formula_key='bank_fire_cashflow:fire61:'+key+(':v3' if key in ('annual_proposal_growth','paid_cash_decline_exit') else ':v1'),
            sources=('Current-vintage Tushare dividend first proposal-stage rows and original page hashes',
                     'native settled corporate actions and quote/ETF snapshots', 'deployed daily FIRE Base'),
            timing='First proposal ann_date strictly before formation; latest visible fiscal period age<=550d; actual pay_date<formation and economic ex-date clocks separated; current vendor vintage is not original PIT',
            universe='FIRE55 legal/liquid mainboard paid-cash and momentum pool or its fixed stock list, plus 511010/511260',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/reverse/true Base in native normal, double-cost, T+2, withdrawal and withdrawal-cost scenarios',
            historical_delta=classification+'; FIRE53/54/55/56, I12A5 and related originals reviewed; first frozen 01/05 source failures retained; exposed descriptive cohort only.',
            holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.))
    return result


def _actions(market):
    acts = pd.DataFrame(market.actions).drop_duplicates('event_id').copy()
    for c in ('record_date', 'ex_date', 'pay_date', 'share_available_date'):
        acts[c] = pd.to_datetime(acts[c], errors='coerce')
    return acts


def _proposals():
    raw = Snapshot(SNAPSHOTS/'stocks').table('dividend').copy()
    for c in ('ann_date', 'end_date'):
        raw[c] = pd.to_datetime(raw[c], format='%Y%m%d', errors='coerce')
    raw['cash_div_tax'] = pd.to_numeric(raw.cash_div_tax, errors='coerce')
    return (raw[raw.div_proc.eq('预案') & raw.ann_date.notna()]
            .sort_values(['ts_code', 'end_date', 'ann_date'], kind='stable')
            .drop_duplicates(['ts_code', 'end_date'], keep='first').copy())


def _proposal_states(days, first, actions):
    annual = first[first.end_date.dt.month.eq(12) & first.end_date.dt.day.eq(31)].copy()
    prior = annual[['ts_code', 'end_date', 'cash_div_tax', 'ann_date']].copy()
    prior.end_date += pd.DateOffset(years=1)
    result = {}
    shares = actions[actions.share_ratio.ne(0) & actions.ex_date.notna()].copy()
    for day in days:
        active = first[(first.ann_date < day) & ((day-first.end_date).dt.days.between(0,550))]
        latest = (active.sort_values(['ts_code', 'end_date', 'ann_date'], kind='stable')
                  .drop_duplicates('ts_code', keep='last').copy())
        # Proposal price and nominal cash are expressed in formation shares.
        adjusted = {}
        for row in latest.itertuples():
            after = shares[shares.ts_code.eq(row.ts_code) & shares.ex_date.gt(row.ann_date) & shares.ex_date.lt(day)]
            divisor = float((1+after.share_ratio).prod())
            adjusted[row.ts_code] = float(row.cash_div_tax)/divisor if (pd.notna(row.cash_div_tax) and divisor>0 and np.isfinite(divisor)) else np.nan
        latest['cash_formation_share'] = latest.ts_code.map(adjusted)
        latest = latest.set_index('ts_code')
        current = annual[(annual.ann_date < day) & ((day-annual.end_date).dt.days.between(0,550))]
        current = (current.sort_values(['ts_code', 'end_date', 'ann_date'], kind='stable')
                   .drop_duplicates('ts_code', keep='last'))
        paired = current.merge(prior, on=['ts_code','end_date'], how='left', suffixes=('', '_prior'))
        zero = set(paired.loc[paired.cash_div_tax.eq(0) & paired.cash_div_tax_prior.gt(0)
                              & paired.ann_date_prior.lt(paired.ann_date)
                              & paired.ann_date_prior.lt(day), 'ts_code'])
        result[day] = {'latest':latest, 'zero':zero}
    return result


def _common_pool(frame, day):
    g = frame[frame.formation_date.eq(day)]
    ok = (g.paid_price_common.notna() & g.momentum_price_common.notna()
          & g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
          & g.circ_mv.gt(0) & g.adv20.gt(1e7) & g.payout.gt(0))
    pool = g[ok].copy()
    pool = pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40, (day, len(pool))
    pool['income_score'] = stocks.residual_score(pool, pool.paid_price_common)
    pool['price_score'] = stocks.residual_score(pool, pool.momentum_price_common)
    return pool


def _choose(pool, score, selected, industries, count, reverse=False, excluded=frozenset()):
    result=[]
    for r in pool.sort_values([score,'ts_code'], ascending=[bool(reverse),True]).itertuples():
        if r.ts_code in selected or r.ts_code in excluded or industries.get(r.industry,0)>=2:
            continue
        result.append(r.ts_code);selected.add(r.ts_code)
        industries[r.industry]=industries.get(r.industry,0)+1
        if len(result)==count:break
    assert len(result)==count, (score, len(result), count)
    return result


def _stock_rows(pool, day, codes, template):
    rows=[]
    for code in codes:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,
                     'available_at':r.available_at,'industry':r.industry,'feature':r.paid_price_common,
                     'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    return pd.concat([pd.DataFrame(rows),bonds], ignore_index=True)


def _new_proposal_codes(first, latest, previous_day, day):
    if previous_day is None:return set()
    events = first[(first.ann_date>=previous_day) & (first.ann_date<day) & first.cash_div_tax.gt(0)]
    codes = set(events.ts_code)
    # An older fiscal proposal cannot displace a later visible fiscal state.
    return {c for c in codes if c in latest.index and latest.loc[c,'cash_div_tax']>0
            and latest.loc[c,'ann_date']>=previous_day}


def _sleeve(pool, day, template, *, role, key, previous, first, state, actions):
    selected=set();industries={};old=[] if previous is None else previous['income']
    income_pool=pool
    event=set()
    if key=='proposal_event_refresh':
        if role in ('candidate','reverse') and previous is not None:
            event=_new_proposal_codes(first,state['latest'],previous['date'],day)
        if role=='parent' and previous is not None:
            paid=actions[(actions.pay_date>=previous['date']) & (actions.pay_date<day) & actions.cash_per_share.gt(0)]
            event=set(paid.ts_code)
        if role!='control' and previous is not None:
            admitted=set(old)|event
            income_pool=pool[pool.ts_code.isin(admitted)].copy()
    if key=='annual_zero_veto':
        zero=state['zero']
        if role=='candidate':income_pool=pool[~pool.ts_code.isin(zero)].copy()
        elif role=='reverse':
            income_pool=pool.copy()
            income_pool['zero_first']=income_pool.ts_code.isin(zero).astype(int)
            income_pool['income_score']=income_pool.zero_first*1e6+income_pool.income_score
        elif role=='parent':
            income=_choose(pool,'price_score',selected,industries,5)
            price=_choose(pool,'price_score',selected,industries,5)
            return _stock_rows(pool,day,income+price,template),{'income':income,'price':price,'zero':sorted(zero),'event':[],'fallback':False}
    reverse=role=='reverse' and key=='proposal_event_refresh'
    income=[]
    if not income_pool.empty:
        # A legal restricted pool can have fewer than five names; fill only the
        # missing slots from the full pool in the same frozen score order.
        n=min(5,len(income_pool))
        try:income=_choose(income_pool,'income_score',selected,industries,n,reverse=reverse)
        except AssertionError:
            # Industry caps can reduce viable count below n.
            income=[];selected=set();industries={}
            for r in income_pool.sort_values(['income_score','ts_code'],ascending=[reverse,True]).itertuples():
                if industries.get(r.industry,0)>=2:continue
                income.append(r.ts_code);selected.add(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
                if len(income)==5:break
    fallback=len(income)<5
    if fallback:
        refill=income_pool if key=='annual_zero_veto' and role=='candidate' else pool
        income+=_choose(refill,'income_score',selected,industries,5-len(income),reverse=reverse)
    price=_choose(pool,'price_score',selected,industries,5,reverse=reverse)
    return _stock_rows(pool,day,income+price,template),{'income':income,'price':price,
        'zero':sorted(state['zero']) if key=='annual_zero_veto' else [],
        'event':sorted(event),'old_legal':len(set(old)&set(pool.ts_code)),
        'restricted_income_count':len(income_pool),'fallback':fallback}


def _bond_returns(market, actions, day):
    dates=market.calendar[market.calendar<=day][-61:]
    assert len(dates)==61,(day,len(dates))
    returns={}
    for code in BONDS:
        price=np.array([market.quote(dt,code)['close'] for dt in dates],dtype=float)
        assert np.isfinite(price).all() and (price>0).all(),(day,code)
        entitlement=actions[(actions.ts_code.eq(code)) & actions.ex_date.isin(dates[1:])
            & actions.ex_date.le(day) & actions.cash_per_share.gt(0)]
        cash=np.zeros(60)
        for e in entitlement.itertuples():
            idx=np.searchsorted(dates.values, np.datetime64(e.ex_date))-1
            if 0<=idx<60:cash[idx]+=float(e.cash_per_share)
        returns[code]=np.log((price[1:]+cash)/price[:-1])
    return returns


def _bond_weights(returns,mode):
    if mode=='down':risk={c:float(np.sqrt(np.square(np.minimum(v,0)).sum()/60)) for c,v in returns.items()}
    else:risk={c:float(np.std(v,ddof=1)) for c,v in returns.items()}
    inv={c:1/max(risk[c],1e-4) for c in BONDS}
    w=float(np.clip(.5*inv[BONDS[0]]/sum(inv.values()),.05,.45))
    return (w,.5-w),risk


def _stock_loss(market, actions, code, day):
    dates=market.calendar[market.calendar<=day][-61:]
    assert len(dates)==61,(day,len(dates))
    start=dates[0]
    prices=np.array([market.quote(dt,code)['close'] for dt in dates],dtype=float)
    assert np.isfinite(prices).all() and (prices>0).all(),(day,code)
    p0=float(prices[0]);p1=float(prices[-1])
    share=actions[(actions.ts_code.eq(code)) & actions.share_ratio.ne(0)
                  & actions.ex_date.gt(start) & actions.ex_date.le(day)]
    assert share.ex_date.notna().all() and share.share_ratio.gt(-1).all()
    p0/=float((1+share.share_ratio).prod())
    paid=0.
    cash=actions[(actions.ts_code.eq(code)) & actions.ex_date.gt(start) & actions.ex_date.le(day)
                 & actions.pay_date.lt(day) & actions.cash_per_share.gt(0)]
    for e in cash.itertuples():
        assert pd.notna(e.record_date),(day,code,e.event_id)
        # cash_per_share is quoted on record-date shares. Include this same
        # event's share issue when it takes economic effect on the ex-date.
        after=share[share.ex_date.gt(e.record_date)]
        paid+=float(e.cash_per_share)/float((1+after.share_ratio).prod())
    return max(p0-p1,0.),paid,{'start':str(start.date()),'price_start_adjusted':p0,
        'price_end':p1,'paid_window':paid,'share_issues':len(share),'paid_events':len(cash)}


def _annual_growth_pool(frame, day, first, actions):
    pool=_common_pool(frame,day)
    annual=first[first.end_date.dt.month.eq(12)&first.end_date.dt.day.eq(31)].copy()
    active=annual[(annual.ann_date<day)&((day-annual.end_date).dt.days.between(0,550))]
    latest=(active.sort_values(['ts_code','end_date','ann_date'],kind='stable')
            .drop_duplicates('ts_code',keep='last'))
    prior=annual[['ts_code','end_date','cash_div_tax','ann_date']].copy()
    prior.end_date+=pd.DateOffset(years=1)
    paired=latest.merge(prior,on=['ts_code','end_date'],how='left',suffixes=('', '_prior'))
    paired=paired[paired.cash_div_tax.gt(0)&paired.cash_div_tax_prior.gt(0)
                  &paired.ann_date_prior.lt(paired.ann_date)&paired.ann_date_prior.lt(day)]
    pool=pool.merge(paired[['ts_code','ann_date','ann_date_prior','cash_div_tax','cash_div_tax_prior']],
                    on='ts_code',how='inner',validate='one_to_one')
    pool=pool[pool.paid_cash_1y.gt(0)&pool.paid_cash_prior_1y.gt(0)&pool.paid_growth.notna()].copy()
    share=actions[actions.share_ratio.ne(0)&actions.ex_date.notna()].copy()
    now=[];old=[];actual_growth=[]
    for r in pool.itertuples():
        c=share[share.ts_code.eq(r.ts_code)&share.ex_date.lt(day)]
        div0=float((1+c.loc[c.ex_date.gt(r.ann_date),'share_ratio']).prod())
        div1=float((1+c.loc[c.ex_date.gt(r.ann_date_prior),'share_ratio']).prod())
        assert np.isfinite(div0) and np.isfinite(div1) and div0>0 and div1>0
        now.append(float(r.cash_div_tax)/div0)
        old.append(float(r.cash_div_tax_prior)/div1)
        recent_paid,prior_paid,_=_paid_pair(actions,r.ts_code,day)
        actual_growth.append(float(np.log(recent_paid/prior_paid)))
    pool['annual_cash_current_share']=now;pool['annual_cash_prior_share']=old
    pool['proposal_growth']=np.log(pool.annual_cash_current_share/pool.annual_cash_prior_share)
    pool['proposal_yield']=pool.annual_cash_current_share/pool.close_price
    pool['paid_growth_formation_share']=actual_growth
    assert np.isfinite(pool[['proposal_growth','proposal_yield','paid_growth_formation_share']].to_numpy()).all()
    pool['growth_score']=stocks.residual_score(pool,pool.proposal_growth)
    pool['proposal_level_score']=stocks.residual_score(pool,pool.proposal_yield)
    pool['paid_growth_score']=stocks.residual_score(pool,pool.paid_growth_formation_share)
    assert len(pool)>=10,(day,len(pool))
    return pool


def _paid_pair(actions,code,day):
    year=day-pd.Timedelta(days=365);prior=day-pd.Timedelta(days=730)
    cash=actions[(actions.ts_code.eq(code))&actions.cash_per_share.gt(0)
                 &actions.pay_date.ge(prior)&actions.pay_date.lt(day)].copy()
    share=actions[(actions.ts_code.eq(code))&actions.share_ratio.ne(0)
                  &actions.ex_date.lt(day)].copy()
    assert cash.record_date.notna().all() and cash.ex_date.notna().all()
    assert share.ex_date.notna().all() and share.share_ratio.gt(-1).all()
    recent=0.;older=0.;recent_n=0;older_n=0
    for e in cash.itertuples():
        after=share[share.ex_date.gt(e.record_date)]
        divisor=float((1+after.share_ratio).prod())
        assert np.isfinite(divisor) and divisor>0
        amount=float(e.cash_per_share)/divisor
        if e.pay_date>=year:recent+=amount;recent_n+=1
        else:older+=amount;older_n+=1
    assert recent>0 and older>0,(day,code,recent,older)
    return recent,older,{'recent_paid':recent,'prior_paid':older,
                         'recent_events':recent_n,'prior_events':older_n}


def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    f=f55.features(a)
    acts=_actions(a.market);first=_proposals()
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    states=_proposal_states(days,first,acts)
    cache={};receipts={};growth_pools={}
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor=('capex_realization' if key=='bond_downside_risk' else
                'paid_floor_common' if key=='paid_cash_decline_exit' else 'paid_price_common')
        base,receipt=stocks.targets(f,a.lane,factor,direction=1,end=a.end)
        t=base.copy();records=[];previous=None
        for day,group in list(base.groupby('formation_date')):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day)
            rec={'date':str(day.date()),'role':role}
            if key=='annual_proposal_growth':
                if day not in growth_pools:growth_pools[day]=_annual_growth_pool(f,day,first,acts)
                p=growth_pools[day]
                selected=set();industries={}
                score={'candidate':'growth_score','control':'proposal_level_score',
                       'parent':'paid_growth_score','reverse':'growth_score'}[role]
                chosen=_choose(p,score,selected,industries,10,reverse=role=='reverse')
                replacement=_stock_rows(p,day,chosen,group)
                rec.update({'source_pool':len(p),'stocks':chosen})
            elif key in ('proposal_event_refresh','annual_zero_veto'):
                pool=_common_pool(f,day)
                replacement,detail=_sleeve(pool,day,group,role=role,key=key,previous=previous,
                                           first=first,state=states[day],actions=acts)
                previous={'date':day,'income':detail['income']}
                rec.update(detail);rec['source_pool']=len(pool)
            else:
                replacement=group.copy()
                replacement.loc[~replacement.ts_code.isin(BONDS),'target_weight']*=.5/.75
                if key=='bond_downside_risk':
                    r=_bond_returns(a.market,acts,day)
                    down,drisk=_bond_weights(r,'down');sym,srisk=_bond_weights(r,'sym')
                    pair={'candidate':down,'control':sym,'parent':(.35,.15),'reverse':down[::-1]}[role]
                    rec.update({'downside_risk':drisk,'symmetric_risk':srisk,'bond_weights':pair})
                elif key=='paid_cash_decline_exit':
                    codes=replacement.loc[~replacement.ts_code.isin(BONDS),'ts_code'].tolist()
                    fg=f[f.formation_date.eq(day)].set_index('ts_code')
                    exited=[];paid_pairs={}
                    for code in codes:
                        recent,prior,detail=_paid_pair(acts,code,day)
                        momentum=float(fg.loc[code,'momentum'])
                        assert np.isfinite(momentum),(day,code)
                        out={'candidate':recent<prior,'control':momentum<0,
                             'parent':False,'reverse':recent>=prior}[role]
                        if out:exited.append(code)
                        paid_pairs[code]={**detail,'momentum':momentum}
                    replacement.loc[replacement.ts_code.isin(exited),'target_weight']=0.
                    pair=(.35+.025*len(exited),.15+.025*len(exited))
                    rec.update({'exited':exited,'paid_pairs':paid_pairs,'bond_weights':pair})
                for code,w in zip(BONDS,pair):
                    replacement.loc[replacement.ts_code.eq(code),'target_weight']=w
            if key in ('annual_proposal_growth','proposal_event_refresh','annual_zero_veto'):
                for code,w in zip(BONDS,(.35,.15)):
                    replacement.loc[replacement.ts_code.eq(code),'target_weight']=w
            t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
            records.append(rec)
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
            'implementation':{'version':2,'signal_start':str(pd.Timestamp(receipt.formation_date.min()).date()),
                              'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
        receipts[f'{key}:{role}']=records;cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=receipts
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'replacement-plan.md'),
        'original_plan_ref':reference(REPORT/'plan.md'),
        'models':MODELS,'scope':'FIRE61 frozen 1m/formation60/exposed descriptive cohort'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==61 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs-v3.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'replacement-plan.md'),
        'original_plan_ref':reference(REPORT/'plan.md'),
        'source_audit_ref':reference(OUT/'replacement-source-audit.json'),
        'targets_generated_before_this_revision':{'FIRE61-02':True,'FIRE61-03':True,
            'FIRE61-04':True,'FIRE61-06':False,'FIRE61-07':False},
        'returns_observed':False})
    print('FIRE61 code, formulas, source and controls frozen before targets/returns',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},'returns_observed':False}
        print(e.item_id,'target checks',diff,flush=True)
    RunStore(OUT).freeze('target-preflight-v3.json',proof)
    cards={e.item_id:{'classification':MODELS[k][1],'parent_mechanism':MODELS[k][0],
        'history_refs':[reference(REPORT/'replacement-plan.md'),reference(REPORT/'plan.md')], 'source_status':'available',
        'coverage':'969 sessions/17 formations; current-vintage PIT unresolved',
        'publication_frequency':'proposal event / settled cash / daily price; formation60',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference from same-cohort control, not release/fill/power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'frozen before account returns; window exposed','next_step':'native comparison and immediate review'}
        for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility-v3.json',cards)
    print('FIRE61 target/implementation preflight complete without account returns',flush=True)


def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE61 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE61 seven-step representative passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v3.json'),limit=limit)
    print('FIRE61 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
