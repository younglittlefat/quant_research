"""FIRE59: five pre-registered cash-flow and allocation comparisons."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import Experiment
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-b5a04c47f3e54551abb98245e3d6d0d1'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
F55=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
F58=ROOT/'tools/research/research-eb07bfd254b7436fac6c1fef342cef2d/study.py'
FRAME=OUT/'source-frame-financing.parquet'
FRAME_SHA='f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

f55=load_module('fire55_frozen_dependency',F55)
f58=load_module('fire58_frozen_dependency',F58)
f58.FRAME=FRAME
f58.FRAME_SHA=FRAME_SHA
BONDS=f55.BONDS
JOBS=f55.JOBS

MODELS={
 'settled_sleeve_strength':(
    '形成日前已付现金强度决定收入与价格双袖资本',
    'FIRE58-01已把收入准入和不足时价格补位修齐；本项不改变其十股名单，用两袖可见历史实付现金率的相对强度决定资本，直接对照同名等权和固定收入超配。',
    'Same FIRE58-01 ten stocks, income/price labels and 50% equity budget. Candidate income budget is min(0.5*(0.5+0.25*(mean settled yield income-mean settled yield price)/(sum means)),0.075*income count), with equal weights within each sleeve. Control same-name 5% each; parent fixed income budget min(30%,7.5%*income count); reverse flips relative strength. Prior 365-day settled cash/share and known raw formation price only.'),
 'listed_operating_payments':(
    '客户收款扣全部列示经营付款',
    'FIRE58-04只扣已付职工与税费；本项补采购及其他经营相关付款，检验客户资金承担列示经营支出的差异，同分母CFO参照检验遗漏经营收入。',
    'Visible nonfinancial same-fiscal reported positive customer receipts, all four operating payments nonnegative, CFO and positive assets. Candidate ranks (receipts-goods-employees-tax-other operating paid)/receipts; direct old-form control (receipts-employees-tax)/receipts; necessary parent CFO/receipts. Not all operating net cash or distributable FCF.'),
 'mixed_distribution_cover':(
    '再投资后经营现金对股利利润与利息混合实付的覆盖',
    'FIRE54-04用形成日推算股数乘旧每股付款，存在股本和窗口错配；本项改为同财年实际混合支付，但不分辨股东与债权人，也不含债务本金。',
    'Visible nonfinancial same-fiscal positive mixed paid dividends/profits/interest, reported CFO and capital expenditure, positive assets. Candidate (CFO-capex)/mixed payment; parent (CFO-capex)/assets; control -mixed payment/assets. Not dividend guarantee or total debt service.'),
 'borrow_repayment_overlap':(
    '借款实收与综合偿债双向重叠现金规模代理',
    '余额负债变动无法表明真实现金借贷；本项用财报实收借款和综合偿债实付，但两字段口径未证一一配对。',
    'Visible nonfinancial fiscal borrowing receipt and comprehensive debt repayments each >1% of assets. Candidate -min(borrow receipts, debt repayment cash)/assets; control -borrow receipts/assets; parent -repayment cash/assets. Min only measures simultaneous two-way overlap proxy: borrow100/repay1 ranks above borrow10/repay10; not both sides small, net financing, or actual rollover.'),
 'operating_vs_investment_recovery':(
    '经营净现金相对收回投资总现金的规模',
    '既有CFO/资产并不区分报表收回投资总现金；本项探索相对规模，不把净经营现金与总收款之比说成真实来源份额，也不推断必要变现。',
    'Visible nonfinancial same-fiscal investment recovery cash >1% assets and positive CFO. Candidate CFO/(CFO+investment recovery cash); control CFO/assets; parent -investment recovery cash/assets. Investment recovery may include proceeds beyond original principal and repeated treasury rollovers.'),
}
FACTOR={
 'settled_sleeve_strength':{'candidate':'paid_price_common','control':'paid_price_common','parent':'paid_price_common','reverse':'paid_price_common'},
 'listed_operating_payments':{'candidate':'f59_listed_surplus','control':'f59_old_partial_surplus','parent':'f59_cfo_receipts','reverse':'f59_listed_surplus'},
 'mixed_distribution_cover':{'candidate':'f59_mixed_cover','control':'f59_low_mixed_paid','parent':'f59_fcf_assets','reverse':'f59_mixed_cover'},
 'borrow_repayment_overlap':{'candidate':'f59_low_overlap','control':'f59_low_borrow','parent':'f59_low_repay','reverse':'f59_low_overlap'},
 'operating_vs_investment_recovery':{'candidate':'f59_cfo_recovery_ratio','control':'f59_cfo_assets','parent':'f59_low_recovery','reverse':'f59_cfo_recovery_ratio'},
}
SOURCE_COLUMNS={
 'listed_operating_payments':['fin_available','p_balance_available'],
 'mixed_distribution_cover':['fin_available','p_balance_available'],
 'borrow_repayment_overlap':['fin_available','p_balance_available'],
 'operating_vs_investment_recovery':['fin_available','p_balance_available'],
}

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    out=[]
    for i,(key,(name,delta,formula)) in enumerate(MODELS.items(),1):
        out.append(Experiment(item_id=f'FIRE59-{i:02}',lane='bank_fire_cashflow',round_number=59,
          mechanism=name,hypothesis=name+'能否在原生提款和风险约束下改善净财富、已付现金或储备风险。',
          falsifier='若同源必要控制和强参照未获相称收益/风险/提款改善则关闭本实现；已暴露窗口和修订财报不获正式资格。',
          formula=formula+' 60-session formation, native 1m CNY account, fixed 50% equity and 35%/15% government ETF targets.',
          formula_key='bank_fire_cashflow:fire59:'+key+':v1',
          sources=('same-fiscal current-vintage Tushare annual cashflow_vip and balancesheet_vip with original page hashes',
                   'prior actual cash/share corporate actions and formation price history',
                   'native 511010/511260 quotes and true daily deployed Base'),
          timing='Each annual statement max(ann_date,f_ann_date) visible next exchange session, prior fiscal year independently visible, fiscal age<=550d; pay_date<formation and close-to-next-open fills',
          universe='PIT-admitted mainboard equities, nonfinancial where defined, and only 511010/511260 government ETFs',
          comparison='2022-01-04 to 2025-12-31 969 sessions, 1m empty start; candidate/control/parent/reverse and true daily deployed Base; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
          historical_delta=delta+' Exposed-window descriptive comparison; original-first-publication vintage and independent future confirmation unresolved.',
          holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return out

def features():
    # FIRE58's original income admission and price fallback feature construction
    # is run on the SHA-verified inherited source frame plus new cashflow columns.
    f=f58.features()
    assert {'fin_available','fin_c_disp_withdrwl_invest','f58_uniform_margin_ok'}.issubset(f)
    base=(f.f57_source_liquid & f.f57_source_nonfinancial
          & f.available_at.le(f.formation_date)
          & (f.formation_date-f.end_date).dt.days.between(0,550)
          & f.fin_available.le(f.formation_date)
          & f.p_balance_available.le(f.formation_date)
          & f.p_balance_total_assets.gt(0))
    assets=f.p_balance_total_assets
    receipts=f.fin_c_fr_sale_sg
    oper=(base & receipts.gt(0)
          & f.fin_c_paid_goods_s.ge(0)
          & f.fin_c_paid_to_for_empl.ge(0)
          & f.fin_c_paid_for_taxes.ge(0)
          & f.fin_oth_cash_pay_oper_act.ge(0)
          & f.fin_n_cashflow_act.notna())
    f['f59_listed_surplus']=((receipts-f.fin_c_paid_goods_s-f.fin_c_paid_to_for_empl
                             -f.fin_c_paid_for_taxes-f.fin_oth_cash_pay_oper_act)/receipts).where(oper)
    f['f59_old_partial_surplus']=((receipts-f.fin_c_paid_to_for_empl-f.fin_c_paid_for_taxes)/receipts).where(oper)
    f['f59_cfo_receipts']=(f.fin_n_cashflow_act/receipts).where(oper)
    mixed=f.fin_c_pay_dist_dpcp_int_exp
    cap=(base & f.fin_n_cashflow_act.notna()
         & f.fin_c_pay_acq_const_fiolta.ge(0) & mixed.gt(0))
    fcf=f.fin_n_cashflow_act-f.fin_c_pay_acq_const_fiolta
    f['f59_mixed_cover']=(fcf/mixed).where(cap)
    f['f59_low_mixed_paid']=(-mixed/assets).where(cap)
    f['f59_fcf_assets']=(fcf/assets).where(cap)
    borrow=f.fin_c_recp_borrow
    repay=f.fin_c_prepay_amt_borr
    finance=(base & borrow.gt(.01*assets) & repay.gt(.01*assets))
    f['f59_low_overlap']=(-np.minimum(borrow,repay)/assets).where(finance)
    f['f59_low_borrow']=(-borrow/assets).where(finance)
    f['f59_low_repay']=(-repay/assets).where(finance)
    recovery=f.fin_c_disp_withdrwl_invest
    convert=(base & recovery.gt(.01*assets) & f.fin_n_cashflow_act.gt(0))
    f['f59_cfo_recovery_ratio']=(f.fin_n_cashflow_act/(f.fin_n_cashflow_act+recovery)).where(convert)
    f['f59_cfo_assets']=(f.fin_n_cashflow_act/assets).where(convert)
    f['f59_low_recovery']=(-recovery/assets).where(convert)
    for col in (c for c in f if c.startswith('f59_')):
        f[col]=f[col].replace([np.inf,-np.inf],np.nan)
    return f


def allocate_sleeve(frame,day,selected,state,role):
    """Keep FIRE58-01 names and sleeve labels fixed across all four roles."""
    target=selected.copy()
    income=list(state['income']);price=list(state['price'])
    assert len(income)+len(price)==10 and len(price)>=5
    g=frame[frame.formation_date.eq(day)].set_index('ts_code')
    chosen=g.loc[income+price]
    assert chosen.paid_cash_1y.gt(0).all() and chosen.close_price.gt(0).all()
    yields=chosen.paid_cash_1y/chosen.close_price
    assert np.allclose(yields.to_numpy(),chosen.paid_price_common.to_numpy(),rtol=1e-8,atol=1e-12)
    yi=float(yields.loc[income].mean()) if income else 0.
    yp=float(yields.loc[price].mean())
    assert yp>0
    strength=(yi-yp)/(yi+yp) if income else 0.
    if role=='control':
        wi=.05*len(income)
    elif role=='parent':
        wi=min(.30,.075*len(income))
    elif role=='candidate':
        wi=min(.5*(.5+.25*strength),.075*len(income)) if income else 0.
    elif role=='reverse':
        wi=min(.5*(.5-.25*strength),.075*len(income)) if income else 0.
    else:raise ValueError(role)
    wp=.5-wi
    w_in=wi/len(income) if income else 0.
    w_pr=wp/len(price)
    assert 0<=w_in<=.075+1e-12 and 0<w_pr<=.075+1e-12
    target.loc[target.ts_code.isin(income),'target_weight']=w_in
    target.loc[target.ts_code.isin(price),'target_weight']=w_pr
    assert abs(target.loc[~target.ts_code.isin(BONDS),'target_weight'].sum()-.5)<1e-10
    receipt={
      'date':str(day.date()),'role':role,'income':income,'price':price,
      'income_count':len(income),'income_paid_yield_mean':yi,'price_paid_yield_mean':yp,
      'income_paid_cash_per_share_mean':float(chosen.loc[income,'paid_cash_1y'].mean()) if income else 0.,
      'price_paid_cash_per_share_mean':float(chosen.loc[price,'paid_cash_1y'].mean()),
      'income_raw_price_mean':float(chosen.loc[income,'close_price'].mean()) if income else None,
      'price_raw_price_mean':float(chosen.loc[price,'close_price'].mean()),
      'strength':float(strength),'income_budget':float(wi),'price_budget':float(wp),
      'income_weight_each':float(w_in),'price_weight_each':float(w_pr),
      'budget_capped':bool(role in ('candidate','reverse') and len(income)>0 and
                           .5*(.5+(.25 if role=='candidate' else -.25)*strength)>.075*len(income)),
    }
    return target,receipt


def adapter():
    a=f55.FIRERound6(f55.Context(f55.SNAPSHOTS,initial_cash=1e6))
    f=features();cache={};states={};sleeve_cache={}
    actions=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
    actions.pay_date=pd.to_datetime(actions.pay_date,errors='coerce')
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor=FACTOR[key][role]
        side=-1 if role=='reverse' and key!='settled_sleeve_strength' else 1
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy();records=[];previous=None
        for day,original in list(t.groupby('formation_date')):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day)
            state={'date':str(day.date()),'role':role}
            if key=='settled_sleeve_strength':
                if day not in sleeve_cache:
                    selected,label=f58.strict_sleeve(f,day,original,previous,actions,reverse=False)
                    sleeve_cache[day]=(selected,label)
                selected,label=sleeve_cache[day]
                replacement,detail=allocate_sleeve(f,day,selected,label,role)
                t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
                previous={'date':day,'income':label['income']}
                state.update(detail)
            else:
                t.loc[mask&~t.ts_code.isin(BONDS),'target_weight']*=.5/.75
            mask=t.formation_date.eq(day)
            t.loc[mask&t.ts_code.eq(BONDS[0]),'target_weight']=.35
            t.loc[mask&t.ts_code.eq(BONDS[1]),'target_weight']=.15
            records.append(state)
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
           'implementation':{'version':2,'signal_start':str(pd.Timestamp(receipt.formation_date.min()).date()),
           'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
        states[f'{key}:{role}']=records;cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
      'source_frame_ref':reference(FRAME),'source_audit_ref':reference(OUT/'financing-pool-audit-v2.json'),
      'models':MODELS,'scope':'million/formation60, FIRE59 five frozen actions on exposed 2022-2025 cohort'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==59
    assert task['previous_completed_run_id']=='research-eb07bfd254b7436fac6c1fef342cef2d'
    assert task['reference_inheritance']['status']=='inherited'
    source_paths=[OUT/name for name in [
       'source-frame-inherited.parquet','source-frame-financing.parquet','source-audit.json',
       'financing-frame-audit.json','financing-pool-audit.json','financing-pool-audit-v2.json',
       'provider-financing-manifest.json','provider-financing-manifest-v2.json']]
    source_paths.extend(sorted(OUT.glob('history-search-*.json')))
    refs=[reference(path) for path in source_paths if path.exists()]
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
       'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
       'source_plan_ref':reference(REPORT/'plan-draft-v4.md'),
       'prior_feature_ref':reference(F55),'previous_sleeve_ref':reference(F58),
       'source_refs':refs,'target_generation_called':False,
       'returns_observed':False,'stopping_rule':'Source or implementation errors retained and repaired; economic disappointment cannot truncate five complete comparisons'})
    print('FIRE59 designs and code frozen before all target generation and returns',flush=True)

def prepare():
    l=ledger();frozen=read_json(OUT/'designs.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    for ref in frozen['source_refs']:verify_ref(ref,ROOT)
    a=adapter();mandate=l.mandate(l.status()['state']);proof={};f=a.source_frame
    try:
        for e,k in zip(a.specs,a.keys):
            pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
            checks={role:a.preflight(*v) for role,v in pairs.items()}
            impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
            wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
            diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                  for role in ('control','parent','reverse')}
            assert diff['control']>0 and diff['parent']>0,(e.item_id,diff)
            source=f[['formation_date','ts_code','end_date','available_at','industry_name',
                      'fin_available','p_balance_available','f58_uniform_margin_ok']]
            chosen_info={}
            if k!='settled_sleeve_strength':
                factor_cols=list(dict.fromkeys(FACTOR[k].values()))
                pool_masks=[f[c].notna() for c in factor_cols]
                assert all(mask.equals(pool_masks[0]) for mask in pool_masks[1:]),(e.item_id,'role pool masks differ')
            for role,(t,details) in pairs.items():
                chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(source,on=['formation_date','ts_code'],validate='one_to_one')
                age=(chosen.formation_date-chosen.end_date).dt.days
                assert age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
                if k!='settled_sleeve_strength':
                    assert not chosen.industry_name.fillna('').str.contains('银行|证券|保险|多元金融').any()
                    for col in SOURCE_COLUMNS[k]:assert chosen[col].le(chosen.formation_date).all(),(e.item_id,role,col)
                    selected=f[['formation_date','ts_code',FACTOR[k][role]]]
                    selected=chosen[['formation_date','ts_code']].merge(selected,on=['formation_date','ts_code'],validate='one_to_one')
                    assert selected[FACTOR[k][role]].notna().all(),(e.item_id,role,'outside common pool')
                chosen_info[role]={'stock_target_rows':len(chosen),'max_fiscal_age_days':int(age.max()),
                    'future_or_stale':0,'first_signal':str(pd.Timestamp(details['implementation']['signal_start']).date())}
            if k=='settled_sleeve_strength':
                states={role:a.state_receipts[f'{k}:{role}'] for role in pairs}
                for index,state in enumerate(states['candidate']):
                    day=pd.Timestamp(state['date'])
                    income=f[f.formation_date.eq(day)&f.ts_code.isin(state['income'])]
                    assert income.f58_uniform_margin_ok.all()
                    assert len(state['income'])+len(state['price'])==10
                    for role in ('control','parent','reverse'):
                        other=states[role][index]
                        assert (state['income'],state['price'])==(other['income'],other['price'])
                assert len(states['candidate'])==17
                budgets=[round(s['income_budget'],10) for s in states['candidate']]
                assert len(set(budgets))>=3,('dynamic budget collapsed',budgets)
            proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
                 'target_source_age':chosen_info,
                 'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},
                 'returns_observed':False}
            print(e.item_id,'target interventions',diff,flush=True)
    except Exception as exc:
        dest=OUT/'target-preflight-failure.json'
        assert not dest.exists()
        write_json(dest,{'at_utc':datetime.now(timezone.utc).isoformat(),'error':repr(exc),
            'completed_checks':proof,'design_ref':reference(OUT/'designs.json'),
            'study_ref':reference(Path(__file__)),'returns_observed':False})
        raise
    cards={e.item_id:{'classification':'variant' if i<3 else 'new','parent_mechanism':MODELS[k][0],
       'history_refs':[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-eb07bfd254b7436fac6c1fef342cef2d/README.md'),
                      reference(ROOT/'reports/fire-ten-rounds-20261001/round-10-guidance.md')],
       'source_status':'available','coverage':'969 sessions/17 decisions; source rows, original revisions and source clocks in frozen audits',
       'publication_frequency':'annual statements, prior actual cash actions and formation price; formation60',
       'effective_events':proof[e.item_id]['target_interventions']['control'],
       'effective_event_unit':'formation target difference from same-cohort control, not fills/source releases/independent power',
       'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
       'reason':'formulas/code/control frozen before all target generation or account returns; exposed historical window',
       'next_step':'native complete comparison, immediate first review'}
       for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    print('FIRE59 target and implementation checks frozen without account returns',flush=True)

def representative():
    l=ledger();a=f55.FIRERound6(f55.Context(f55.SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=f55.PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,
            'scope':'million Base January2019 representative only','reference_manifest':reference(mp),
            'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE59 seven-step representative delivery passed',flush=True)

def execute(limit):
    l=ledger();frozen=read_json(OUT/'designs.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE59 complete comparisons in this call',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
