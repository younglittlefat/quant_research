"""FIRE58: five frozen capital-admission and actual cash-constraint mechanisms."""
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
RUN='research-eb07bfd254b7436fac6c1fef342cef2d'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
F55=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
F56=ROOT/'tools/research/research-c3171e3edafa4ca8afc1e0bb8ebac48b/study.py'
F57=ROOT/'tools/research/research-1794955741af479ebd122f6c96d10f39/study_v3.py'
FRAME=OUT/'source-frame-v2.parquet'
FRAME_SHA='02fce19dd059d44b6e50af3d113feffe52b91ac83bc079e49818399929a84e7d'

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

f55=load_module('fire55_frozen_dependency',F55)
f56=load_module('fire56_frozen_dependency',F56)
f57=load_module('fire57_frozen_dependency',F57)
BONDS=f55.BONDS
JOBS=f55.JOBS

MODELS={
 'uniform_capital':(
    '收入资本新准入、续存与合法不足时统一约束',
    'FIRE57-01只守旧收入名单且全池fallback会重新纳入无支持者；本规则把同一个可见盈利条件应用于旧名、新付款挑战者和不足后的资本去向。它不是利润率阈值调松或税龄推断。',
    'Old income assignments and paid challengers since prior formation both need visible positive operating profit and nondeclining operating-profit/revenue against prior fiscal year. First formation admits all supported paid names. If fewer than five supported income names, fill remaining 50%-equity ten-name slots from distinct price-momentum names; no unqualified income fallback. Control is exact FIRE57-01 old-only retention gate and full-pool fallback; parent is FIRE56-02 paid challenger gate without profit condition.'),
 'receipt_supported_sales':(
    '新增销售的实际客户收款支持',
    'FIRE57-03新增会计毛利只比同池销售控制略好，且不能证明实收；本项在同财年可见收入增长池用现金流量表实收变化决定资本排名。实收可含税、前期应收或预收，不叫本年收入回款率。',
    'Nonfinancial same-fiscal two-year visible provider income/cashflow/balance, revenue growth at least 5%, positive receipts in each year and prior assets. Candidate ranks delta cash collected from sale of goods/services divided by prior assets; same-pool control ranks delta revenue/prior assets; parent ranks incremental accounting gross margin (delta revenue minus delta operating cost)/delta revenue.'),
 'maturity_liquidity':(
    '一年内到期融资义务与货币资金配合',
    'F40-09低总资产负债率已关闭；本项聚焦报告的一年内到期非流动负债与短债及同日已知货币资金，检验期限匹配，而不把余额当实际偿债或可自由现金。',
    'Nonfinancial visible provider balance: both short-term borrowing and due-within-one-year noncurrent liability reported nonmissing, their sum >1% of assets, positive monetary funds and assets. Candidate ranks money_cap/(st_borr+non_cur_liab_due_1y); same-pool control ranks minus the obligation sum/assets; parent ranks money_cap/assets.'),
 'payroll_tax_cash':(
    '职工及税费实付对经营收款的约束',
    'F40-06低期间费用率不是实际支付；本项看已付职工与税费后经营收款的局部余量，不能把少雇员/少税直接称高质量或可分红现金。',
    'Nonfinancial visible current provider cashflow/balance with positive sales cash receipt, reported nonnegative employee and tax cash paid, current CFO and assets. Candidate ranks (cash receipts-employee cash paid-tax cash paid)/cash receipts; same-pool control ranks receipts/assets; parent ranks CFO/assets.'),
 'supplier_cash_spread':(
    '供应商实付后的经营收款现金增量',
    'F40-02是应付账款余额而FIRE57-03是会计营业成本；本项检验两年度客户收款减采购实付的变化，不能称本年毛利或自由现金。',
    'Nonfinancial visible adjacent provider cashflow/balance, positive receipts both years with current receipts growth, nonnegative goods/services cash paid both years, CFO both years and positive prior assets. Candidate ranks delta(receipts-goods paid)/prior assets; same-pool control ranks delta receipts/prior assets; parent ranks delta CFO/prior assets.'),
}
FACTOR={
 'uniform_capital':{'candidate':'paid_price_common','control':'paid_price_common','parent':'paid_price_common','reverse':'paid_price_common'},
 'receipt_supported_sales':{'candidate':'f58_receipt_delta','control':'f58_sales_delta','parent':'f58_incremental_gross','reverse':'f58_receipt_delta'},
 'maturity_liquidity':{'candidate':'f58_money_due','control':'f58_low_due','parent':'f58_money_asset','reverse':'f58_money_due'},
 'payroll_tax_cash':{'candidate':'f58_payment_surplus','control':'f58_receipts_asset','parent':'f58_cfo_asset','reverse':'f58_payment_surplus'},
 'supplier_cash_spread':{'candidate':'f58_supplier_spread_delta','control':'f58_supplier_receipt_delta','parent':'f58_supplier_cfo_delta','reverse':'f58_supplier_spread_delta'},
}
SOURCE_COLUMNS={
 'receipt_supported_sales':['p_cash_available','prior_p_cash_available','p_income_available','prior_p_income_available','prior_p_balance_available'],
 'maturity_liquidity':['p_balance_available'],
 'payroll_tax_cash':['p_cash_available','p_balance_available'],
 'supplier_cash_spread':['p_cash_available','prior_p_cash_available','p_balance_available','prior_p_balance_available'],
}

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    out=[]
    for i,(key,(name,delta,formula)) in enumerate(MODELS.items(),1):
        out.append(Experiment(item_id=f'FIRE58-{i:02}',lane='bank_fire_cashflow',round_number=58,
          mechanism=name,hypothesis=name+'能否在原生提款和风险约束下改善净财富、已付现金或储备风险。',
          falsifier='若同源必要控制和强参照未获相称收益/风险/提款改善则关闭本实现；已暴露窗口和修订财报不获正式资格。',
          formula=formula+' 60-session formation, native 1m CNY account, fixed 50% equity and 35%/15% government ETF targets.',
          formula_key='bank_fire_cashflow:fire58:'+key+':v1',
          sources=('same-fiscal current-vintage Tushare annual cashflow_vip, balancesheet_vip and income_vip with original page hashes',
                   'prior actual cash/share corporate actions and formation price history',
                   'native 511010/511260 quotes and true daily deployed Base'),
          timing='Each annual statement max(ann_date,f_ann_date) visible next exchange session, prior fiscal year independently visible, fiscal age<=550d; pay_date<formation and close-to-next-open fills',
          universe='PIT-admitted mainboard equities, nonfinancial where defined, and only 511010/511260 government ETFs',
          comparison='2022-01-04 to 2025-12-31 969 sessions, 1m empty start; candidate/control/parent/reverse and true daily deployed Base; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
          historical_delta=delta+' Exposed-window descriptive comparison; original-first-publication vintage and independent future confirmation unresolved.',
          holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return out

def features():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest()==FRAME_SHA,'source-only frame changed'
    f=pd.read_parquet(FRAME).copy()
    assert f[['ts_code','formation_date']].duplicated().sum()==0
    base=(f.f57_source_liquid&f.f57_source_nonfinancial&f.available_at.le(f.formation_date)
          &(f.formation_date-f.end_date).dt.days.between(0,550))
    income=base&f.p_income_available.le(f.formation_date)&f.prior_p_income_available.le(f.formation_date)
    cash=base&f.p_cash_available.le(f.formation_date)&f.prior_p_cash_available.le(f.formation_date)
    balance=base&f.p_balance_available.le(f.formation_date)&f.prior_p_balance_available.le(f.formation_date)
    rev=f.p_income_revenue.combine_first(f.p_income_total_revenue)
    oldrev=f.prior_p_income_revenue.combine_first(f.prior_p_income_total_revenue)
    oldassets=f.prior_p_balance_total_assets.where(f.prior_p_balance_total_assets.gt(0))
    receipts=f.p_cash_c_fr_sale_sg
    oldreceipts=f.prior_p_cash_c_fr_sale_sg
    dcash=receipts-oldreceipts
    drev=rev-oldrev
    dcost=f.p_income_oper_cost-f.prior_p_income_oper_cost
    uniform_income=(f.f57_source_liquid&f.available_at.le(f.formation_date)
       &(f.formation_date-f.end_date).dt.days.between(0,550)
       &f.p_income_available.le(f.formation_date)&f.prior_p_income_available.le(f.formation_date))
    f['f58_uniform_margin_ok']=(uniform_income&rev.gt(0)&oldrev.gt(0)&f.p_income_operate_profit.gt(0)
       &f.prior_p_income_operate_profit.notna()&(f.p_income_operate_profit/rev).ge(f.prior_p_income_operate_profit/oldrev))
    sales=income&cash&balance&oldassets.notna()&oldrev.gt(1e6)&drev.ge(.05*oldrev)
    sales=sales&receipts.gt(0)&oldreceipts.gt(0)&f.p_income_oper_cost.notna()&f.prior_p_income_oper_cost.notna()
    f['f58_receipt_delta']=(dcash/oldassets).where(sales)
    f['f58_sales_delta']=(drev/oldassets).where(sales)
    f['f58_incremental_gross']=((drev-dcost)/drev).where(sales)
    debt=f.p_balance_st_borr+f.p_balance_non_cur_liab_due_1y
    due=(base&f.p_balance_available.le(f.formation_date)&f.p_balance_money_cap.gt(0)
         &f.p_balance_total_assets.gt(0)&f.p_balance_st_borr.notna()
         &f.p_balance_non_cur_liab_due_1y.notna()&debt.gt(.01*f.p_balance_total_assets))
    f['f58_money_due']=(f.p_balance_money_cap/debt).where(due)
    f['f58_low_due']=(-debt/f.p_balance_total_assets).where(due)
    f['f58_money_asset']=(f.p_balance_money_cap/f.p_balance_total_assets).where(due)
    pay=(base&f.p_cash_available.le(f.formation_date)&f.p_balance_available.le(f.formation_date)
         &receipts.gt(0)&f.p_cash_c_paid_to_for_empl.ge(0)&f.p_cash_c_paid_for_taxes.ge(0)
         &f.p_cash_n_cashflow_act.notna()&f.p_balance_total_assets.gt(0))
    f['f58_payment_surplus']=((receipts-f.p_cash_c_paid_to_for_empl-f.p_cash_c_paid_for_taxes)/receipts).where(pay)
    f['f58_receipts_asset']=(receipts/f.p_balance_total_assets).where(pay)
    f['f58_cfo_asset']=(f.p_cash_n_cashflow_act/f.p_balance_total_assets).where(pay)
    supplier=(cash&balance&oldassets.notna()&receipts.gt(oldreceipts)&oldreceipts.gt(0)
        &f.p_cash_c_paid_goods_s.ge(0)&f.prior_p_cash_c_paid_goods_s.ge(0)
        &f.p_cash_n_cashflow_act.notna()&f.prior_p_cash_n_cashflow_act.notna())
    f['f58_supplier_spread_delta']=((receipts-f.p_cash_c_paid_goods_s)-(oldreceipts-f.prior_p_cash_c_paid_goods_s)).div(oldassets).where(supplier)
    f['f58_supplier_receipt_delta']=(dcash/oldassets).where(supplier)
    f['f58_supplier_cfo_delta']=((f.p_cash_n_cashflow_act-f.prior_p_cash_n_cashflow_act)/oldassets).where(supplier)
    for c in [x for x in f if x.startswith('f58_') and x!='f58_uniform_margin_ok']:
        f[c]=f[c].replace([np.inf,-np.inf],np.nan)
    return f

def strict_sleeve(frame,day,template,previous,actions,reverse=False):
    g=frame[frame.formation_date.eq(day)]
    ok=(g.paid_price_common.notna()&g.momentum_price_common.notna()
        &g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
        &g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0))
    pool=g[ok].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['income_score']=stocks.residual_score(pool,pool.paid_price_common)
    pool['price_score']=stocks.residual_score(pool,pool.momentum_price_common)
    new_paid=set()
    if previous is not None:
        paid=actions[(actions.pay_date.ge(previous['date']))&(actions.pay_date.lt(day))&actions.cash_per_share.gt(0)]
        new_paid=set(paid.ts_code)
        admitted=set(previous['income'])|new_paid
        income_pool=pool[pool.ts_code.isin(admitted)&pool.f58_uniform_margin_ok].copy()
    else:
        income_pool=pool[pool.f58_uniform_margin_ok].copy()
    selected=[];income=[];price=[];industries={}
    for row in income_pool.sort_values(['income_score','ts_code'],ascending=[bool(reverse),True]).itertuples():
        if industries.get(row.industry,0)>=2:continue
        income.append(row.ts_code);selected.append(row.ts_code)
        industries[row.industry]=industries.get(row.industry,0)+1
        if len(income)==5:break
    # A rejected old name can be selected into the price sleeve only on its
    # separate price signal; it is never silently re-admitted to income capital.
    for row in pool.sort_values(['price_score','ts_code'],ascending=[False,True]).itertuples():
        if row.ts_code in selected or industries.get(row.industry,0)>=2:continue
        price.append(row.ts_code);selected.append(row.ts_code)
        industries[row.industry]=industries.get(row.industry,0)+1
        if len(selected)==10:break
    assert len(selected)==10,(day,income,price)
    rows=[]
    for code in selected:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,
           'available_at':r.available_at,'industry':r.industry,'feature':r.paid_price_common,
           'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    target=pd.concat([pd.DataFrame(rows),bonds],ignore_index=True)
    state={'date':str(day.date()),'income':income,'price':price,'old_income_count':len(previous['income']) if previous else 0,
      'paid_challenger_codes':len(new_paid),'strict_income_pool':len(income_pool),
      'income_shortfall_filled_by_price':5-len(income),'eligible_pool':len(pool)}
    return target,state

def adapter():
    a=f55.FIRERound6(f55.Context(f55.SNAPSHOTS,initial_cash=1e6))
    f=features();cache={};states={}
    actions=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
    actions.pay_date=pd.to_datetime(actions.pay_date,errors='coerce')
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor=FACTOR[key][role]
        side=-1 if role=='reverse' else 1
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy();records=[];previous=None
        for day,original in list(t.groupby('formation_date')):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day)
            state={'date':str(day.date()),'role':role}
            if key=='uniform_capital':
                if role in ('candidate','reverse'):
                    replacement,detail=strict_sleeve(f,day,original,previous,actions,reverse=role=='reverse')
                else:
                    start=previous
                    if role=='control':
                        start,margin=f57._margin_supported_old(f,day,previous)
                        state.update(margin)
                    replacement,detail=f56._sleeve(f,day,original,refresh=True,previous=start,
                                                    actions=actions,reverse=False)
                t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
                previous={'date':day,'income':detail['income']}
                state.update({k:(str(v.date()) if isinstance(v,pd.Timestamp) else v) for k,v in detail.items()})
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
      'source_frame_ref':reference(FRAME),'source_audit_ref':reference(OUT/'source-audit-income.json'),
      'models':MODELS,'scope':'million/formation60, FIRE58 five frozen actions on exposed 2022-2025 cohort'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==58
    assert task['previous_completed_run_id']=='research-1794955741af479ebd122f6c96d10f39'
    assert task['reference_inheritance']['status']=='inherited'
    refs=[reference(OUT/name) for name in ['source-acquisition-plan.json','provider-probe.json','provider-manifest.json',
       'provider-income-manifest.json','provider-income-manifest-v2.json','source-audit.json','source-consistency.json',
       'source-audit-income.json','candidate-source-pools.json','candidate-source-pools-v2.json',
       'source-frame.parquet','source-frame-v2.parquet'] if (OUT/name).exists()]
    # The first incomplete income manifest is retained as linked error evidence.
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
       'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
       'source_plan_ref':reference(REPORT/'source-acquisition-plan.md'),
       'prior_feature_ref':reference(F55),'previous_sleeve_ref':reference(F56),
       'last_retention_ref':reference(F57),'source_refs':refs,'target_generation_called':False,
       'returns_observed':False,'stopping_rule':'Source or implementation errors retained and repaired; economic disappointment cannot truncate five complete comparisons'})
    print('FIRE58 designs and code frozen before all target generation and returns',flush=True)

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
            source=f[['formation_date','ts_code','end_date','available_at','industry_name','p_cash_available',
                      'prior_p_cash_available','p_balance_available','prior_p_balance_available',
                      'p_income_available','prior_p_income_available','f58_uniform_margin_ok']]
            chosen_info={}
            for role,(t,details) in pairs.items():
                chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(source,on=['formation_date','ts_code'],validate='one_to_one')
                age=(chosen.formation_date-chosen.end_date).dt.days
                assert age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
                if k!='uniform_capital':
                    assert not chosen.industry_name.fillna('').str.contains('银行|证券|保险|多元金融').any()
                    for col in SOURCE_COLUMNS[k]:assert chosen[col].le(chosen.formation_date).all(),(e.item_id,role,col)
                chosen_info[role]={'stock_target_rows':len(chosen),'max_fiscal_age_days':int(age.max()),
                    'future_or_stale':0,'first_signal':str(pd.Timestamp(details['implementation']['signal_start']).date())}
            if k=='uniform_capital':
                for role in ('candidate','reverse'):
                    for state in a.state_receipts[f'{k}:{role}']:
                        day=pd.Timestamp(state['date'])
                        income=f[f.formation_date.eq(day)&f.ts_code.isin(state['income'])]
                        assert income.f58_uniform_margin_ok.all()
                        assert len(state['income'])+len(state['price'])==10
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
    cards={e.item_id:{'classification':'variant' if i<2 else 'new','parent_mechanism':MODELS[k][0],
       'history_refs':[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-1794955741af479ebd122f6c96d10f39/README.md'),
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
    print('FIRE58 target and implementation checks frozen without account returns',flush=True)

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
    print('FIRE58 seven-step representative delivery passed',flush=True)

def execute(limit):
    l=ledger();frozen=read_json(OUT/'designs.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE58 complete comparisons in this call',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
