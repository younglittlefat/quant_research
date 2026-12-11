"""FIRE57: five frozen capital-retention and operating-response mechanisms."""
from pathlib import Path
import argparse
import importlib.util
import json
import hashlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,record_validation,load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import Experiment
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-1794955741af479ebd122f6c96d10f39'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
OLD=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
LAST=ROOT/'tools/research/research-c3171e3edafa4ca8afc1e0bb8ebac48b/study.py'

def _load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

prior=_load('fire55_frozen_dependency',OLD)
last=_load('fire56_frozen_dependency',LAST)
BONDS=prior.BONDS
JOBS=prior.JOBS
FRAME=OUT/'source-frame-v2.parquet'
FRAME_SHA='49426ce33ef81e56af9102289c8854fe579dc2b8d37773b04c5293922165c66c'

MODELS={
 'margin_retention':(
    '付款事件收入袖的经营利润率续存门',
    'FIRE56-02的付款挑战门改善旧双袖的描述性财富，但旧收入目标继续保留时未检验已可见经营盈利是否仍支持占用资本；本规则只对旧目标续存施加正营业利润且本年营业利润率不低于前年的条件，新付款挑战者仍按真实付款门准入。不是股龄/少换手或付款期间调参。',
    'Prior income assignments survive only if same-fiscal visible operating profit>0 and current operating-profit/revenue >= prior operating-profit/prior-revenue. New paid challengers since prior formation still enter. If fewer than five legal income names, use the same full-pool eligibility repair as FIRE56-02. Price sleeve reselects each formation; compare exact FIRE56-02 paid-event gate and pure-momentum parent.'),
 'earning_book':(
    '同行相对低PB池中的ROE改善排序',
    'FIRE56-05低于同业已实付PB中位数有描述性增益，但账面相对便宜可能是资产受损；前版硬性ROE同比改善后首形成日同业过滤仅35行而不能生成目标。改为在同一可见两年ROE、相对低PB、历史实付源池内按ROE变化排序，问更愿意把低价收入资本配置给盈利能力改善的发行人是否有价值。排序不保证每个入选者ROE为正或改善；不声称验证股数稀释。',
    'Positive actual paid cash past365 and formation PB>0, with both fiscal ROEs visible. Candidate admits PB<=same-day same-industry median among cash-paid peers then residual-ranks delta ROE (current minus prior, source percent-point units). Control ranks actual paid yield in the exact same low-PB/ROE-observed pool; parent ranks delta ROE in the full positive-PB paid/ROE-observed pool. No hard ROE-improvement admission.'),
 'incremental_gross':(
    '新增销售的营业成本后留存比例',
    'FIRE53-03要求收入、经营利润及CFO共同增长，未分辨新增销售被直接营业成本吸收的比例；本项在双年收入增长至少5%的同池中比较增量毛利率与销售/经营利润各单项。',
    'Nonfinancial visible two annual statements, revenue growth>=5%, prior assets>0, operating cost/profit in both periods. Candidate rank (delta revenue-delta operating cost)/delta revenue; same-pool sales growth/prior assets control and operating-profit growth/prior assets parent.'),
 'customer_obligation':(
    '收入增长时客户预收义务的账面兑现',
    'F40客户预收余额水平及FIRE56-04广义贸易营运资本释放未单独检验同一客户义务科目减少伴随收入上升；本项仅作交付/重分类代理，不能叫现金回款、净融资或分红。',
    'Nonfinancial positive prior customer advance and positive revenue growth, with same-column two-year contract_liab if both non-null (including zero), else same-column adv_receipts if both non-null. Candidate requires current advance<prior and ranks (prior-current)/prior. Control ranks sales delta/prior assets in broad same-column pool; parent ranks sales delta/prior assets in the narrowed release pool.'),
 'sales_after_capex':(
    '旧资本购建后的新增销售响应',
    'FIRE53-05检验资本投入后固定资产和CFO双兑现，本项问真实销售能力是否随前一年长期资产购建及净固定资产增长出现，而非把CFO更换资产分母。收入增加不是已收到现金或增量利润。',
    'Nonfinancial visible adjacent annual revenue/fixed assets/CFO and prior capex. Prior long-term-asset cash purchases>=1% prior assets, fixed assets grew, revenue grew. Candidate ranks delta revenue/prior cash purchases; same-pool sales delta/prior assets control and CFO delta/prior purchases parent.'),
}

FACTOR={
 'margin_retention':{'candidate':'paid_price_common','control':'paid_price_common','parent':'momentum_price_common','reverse':'paid_price_common'},
 'earning_book':{'candidate':'f57_book_roe_delta','control':'f57_book_low_paid','parent':'f57_wide_roe_delta','reverse':'f57_book_roe_delta'},
 'incremental_gross':{'candidate':'f57_incremental_gross','control':'f57_gross_sales_control','parent':'f57_gross_profit_parent','reverse':'f57_incremental_gross'},
 'customer_obligation':{'candidate':'f57_customer_release','control':'f57_customer_sales_control','parent':'f57_customer_narrow_sales','reverse':'f57_customer_release'},
 'sales_after_capex':{'candidate':'f57_capex_sales','control':'f57_capex_sales_control','parent':'f57_capex_cash_parent','reverse':'f57_capex_sales'},
}

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    out=[]
    for i,(key,(name,delta,formula)) in enumerate(MODELS.items(),1):
        out.append(Experiment(item_id=f'FIRE57-{i:02}',lane='bank_fire_cashflow',round_number=57,
          mechanism=name,hypothesis=name+'是否改善真实提款约束下的净财富、风险或实付覆盖。',
          falsifier='若主控制、强参照与真实Base的净收益/风险/提款财富没有相称改善，关闭该精确定义；已暴露窗口及当前修订财报不获正式资格。',
          formula=formula+' 60-session formation, 1m CNY native execution, fixed 50% equity and 35%/15% government ETF targets.',
          formula_key='bank_fire_cashflow:fire57:'+key+':v1',
          sources=('frozen same-fiscal annual current-vintage statement and individually visible preceding annual statement',
                   'strictly previous actual cash/share corporate actions',
                   'formation-date raw price, adjusted price history and two native government ETF quotes'),
          timing='Annual report max disclosed date available next session, fiscal age<=550d; prior report visible before formation; pay_date<formation, formation price at close; T+1/T+2 opening fills',
          universe='PIT-admitted mainboard equities and only 511010/511260 government ETFs; nonfinancial screens where declared',
          comparison='2022-01-04 to 2025-12-31 969 sessions, 1m empty start; candidate/control/parent/reverse plus true daily deployed Base; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
          historical_delta=delta+' Exposed-window descriptive comparison only; first-publication statement vintage and independent future confirmation unresolved.',
          holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return out

def features():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest()==FRAME_SHA,'source-only frame changed'
    f=pd.read_parquet(FRAME).copy()
    assert f[['ts_code','formation_date']].duplicated().sum()==0
    # Relative PB is computed on exactly the paid, positive-PB peer set used in FIRE56-05.
    book=f.paid_yield_1y.gt(0)&f.pb.gt(0)&np.isfinite(f.pb)
    median=f.pb.where(book).groupby([f.formation_date,f.industry]).transform('median')
    observed=book&f.f57_roe_two_year
    low=observed&f.pb.le(median)
    f['f57_book_low_paid']=f.paid_yield_1y.where(low)
    f['f57_book_roe_delta']=(f.roe-f.prior57_indicator_roe).where(low)
    f['f57_wide_roe_delta']=(f.roe-f.prior57_indicator_roe).where(observed)
    old_assets=f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    rev=f.f57_revenue;oldrev=f.f57_prior_revenue
    drev=rev-oldrev; doper=f.operate_profit-f.prior57_income_detail_operate_profit
    dcost=f.oper_cost-f.prior57_income_detail_oper_cost
    gross=f.f57_income_two_year&drev.ge(.05*oldrev)&oldrev.gt(1e6)
    f['f57_incremental_gross']=((drev-dcost)/drev).where(gross)
    f['f57_gross_sales_control']=(drev/old_assets).where(gross)
    f['f57_gross_profit_parent']=(doper/old_assets).where(gross)
    # Never splice contract liabilities from one year to advance receipts in another.
    c=f.contract_liab.notna()&f.prior57_balance_detail_contract_liab.notna()
    a=f.adv_receipts.notna()&f.prior57_balance_detail_adv_receipts.notna()
    newer=f.contract_liab.where(c,f.adv_receipts.where(a))
    older=f.prior57_balance_detail_contract_liab.where(c,f.prior57_balance_detail_adv_receipts.where(a))
    customer=f.f57_customer_two_year&(c|a)&older.gt(0)&drev.gt(0)
    release=customer&newer.lt(older)
    f['f57_customer_release']=((older-newer)/older).where(release)
    f['f57_customer_sales_control']=(drev/old_assets).where(customer)
    f['f57_customer_narrow_sales']=(drev/old_assets).where(release)
    capex=f.prior_cash_c_pay_acq_const_fiolta
    commercialization=(f.f57_fixed_two_year&f.prior_cash_visible.le(f.formation_date)
      &old_assets.gt(0)&capex.ge(.01*old_assets)
      &f.fix_assets.gt(f.prior_balance_fix_assets)&drev.gt(0)
      &f.n_cashflow_act.notna()&f.prior_cash_n_cashflow_act.notna())
    f['f57_capex_sales']=(drev/capex).where(commercialization)
    f['f57_capex_sales_control']=(drev/old_assets).where(commercialization)
    f['f57_capex_cash_parent']=((f.n_cashflow_act-f.prior_cash_n_cashflow_act)/capex).where(commercialization)
    for c in [c for c in f if c.startswith('f57_') and c not in ('f57_source_liquid','f57_source_nonfinancial','f57_income_two_year','f57_roe_two_year','f57_customer_two_year','f57_fixed_two_year')]:
        if pd.api.types.is_numeric_dtype(f[c]):f[c]=f[c].replace([np.inf,-np.inf],np.nan)
    return f

def _margin_supported_old(frame,day,previous):
    if previous is None:return None,{'old_count':0,'supported_old_count':0,'removed_old_count':0}
    g=frame[frame.formation_date.eq(day)].set_index('ts_code')
    kept=[]
    for code in previous['income']:
        if code not in g.index:continue
        row=g.loc[code]
        rev=row.f57_revenue;oldrev=row.f57_prior_revenue
        ok=(np.isfinite(rev) and np.isfinite(oldrev)
            and rev>0 and oldrev>0 and row.prior57_income_detail_visible<=day
            and row.available_at<=day and pd.notna(row.end_date)
            and 0<=(day-row.end_date).days<=550
            and np.isfinite(row.operate_profit)
            and np.isfinite(row.prior57_income_detail_operate_profit)
            and row.operate_profit>0
            and row.operate_profit/rev >= row.prior57_income_detail_operate_profit/oldrev)
        if ok:kept.append(code)
    revised={'date':previous['date'],'income':kept}
    return revised,{'old_count':len(previous['income']),'supported_old_count':len(kept),
                    'removed_old_count':len(previous['income'])-len(kept)}

def _refresh_pool_evidence(frame,day,previous,actions):
    g=frame[frame.formation_date.eq(day)]
    ok=(g.paid_price_common.notna()&g.momentum_price_common.notna()
        &g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
        &g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0))
    pool=g[ok].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)]
    if previous is None:
        return {'new_paid_codes_in_pool':0,'old_codes_in_pool':0,
                'income_pool_before_fallback':len(pool),'fallback_full_pool':False}
    paid=actions[(actions.pay_date.ge(previous['date']))&(actions.pay_date.lt(day))&actions.cash_per_share.gt(0)]
    news=set(paid.ts_code)
    old=set(previous['income'])
    legal=set(pool.ts_code)
    admitted=legal&(old|news)
    return {'new_paid_codes_in_pool':len(legal&news),'old_codes_in_pool':len(legal&old),
            'income_pool_before_fallback':len(admitted),'fallback_full_pool':len(admitted)<5}

def adapter():
    a=prior.FIRERound6(prior.Context(prior.SNAPSHOTS,initial_cash=1e6))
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
            if key=='margin_retention' and role in ('candidate','control','reverse'):
                start=previous
                if role in ('candidate','reverse'):
                    start,margin=_margin_supported_old(f,day,previous)
                    state.update(margin)
                state.update(_refresh_pool_evidence(f,day,start,actions))
                replacement,detail=last._sleeve(f,day,original,refresh=True,
                     previous=start,actions=actions,reverse=role=='reverse')
                t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
                previous={'date':day,'income':detail['income']}
                state.update({k:(str(v.date()) if isinstance(v,pd.Timestamp) else v) for k,v in detail.items()})
            else:
                # Freeze 50% stocks, 35/15 government targets across all roles.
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
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan-revision-v3.md'),
        'source_frame_ref':reference(FRAME),'source_pair_ref':reference(OUT/'source-pair-supplement-v2.json'),
        'models':MODELS,'scope':'million/formation60, FIRE57 five frozen actions on exposed 2022-2025 cohort'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==57
    assert task['previous_completed_run_id']=='research-c3171e3edafa4ca8afc1e0bb8ebac48b'
    assert task['reference_inheritance']['status']=='inherited'
    names=['source-probe.json','source-checkpoint-audit.json','source-pair-supplement.json',
           'source-checkpoint-audit-v2.json','source-pair-supplement-v2.json',
           'source-timing-supplement.json','target-preflight-failure.json',
           'target-preflight-failure-v2.json']
    evidence=[reference(OUT/x) for x in names]+[reference(FRAME)]
    RunStore(OUT).freeze('designs-v3.json',{'experiments':[e.to_dict() for e in designs()],
       'study_ref':reference(Path(__file__)),'prior_feature_ref':reference(OLD),
       'previous_sleeve_ref':reference(LAST),'plan_ref':reference(REPORT/'plan-revision-v3.md'),
       'original_plan_ref':reference(REPORT/'plan.md'),
       'original_design_ref':reference(OUT/'designs.json'),
       'v2_design_ref':reference(OUT/'designs-v2.json'),
       'source_refs':evidence,'v3_target_generation_called':False,
       'prior_target_preflights_observed_and_failed':True,
       'prior_failure_refs':[reference(OUT/'target-preflight-failure.json'),
                             reference(OUT/'target-preflight-failure-v2.json')],
       'returns_observed':False,
       'stopping_rule':'source/implementation failure preserved and repaired; economic disappointment does not truncate five full comparisons'})
    print('FIRE57 v3 code frozen before v3 targets and any returns; v1/v2 target failures preserved',flush=True)

def prepare():
    l=ledger();frozen=read_json(OUT/'designs-v3.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    for ref in frozen['source_refs']:verify_ref(ref,ROOT)
    a=adapter();mandate=l.mandate(l.status()['state']);proof={};f=a.source_frame
    counts={}
    decisions=pd.DatetimeIndex(sorted(f.formation_date.unique()))[::12]
    observed=f[f.formation_date.isin(decisions)]
    for c in ['f57_book_low_paid','f57_book_roe_delta','f57_wide_roe_delta',
      'f57_incremental_gross','f57_gross_sales_control','f57_gross_profit_parent',
      'f57_customer_release','f57_customer_sales_control','f57_customer_narrow_sales',
      'f57_capex_sales','f57_capex_sales_control','f57_capex_cash_parent']:
        by=observed[c].notna().groupby(observed.formation_date).sum()
        counts[c]={'nonnull_at_decisions':int(observed[c].notna().sum()),
                   'per_decision_min':int(by.min()),'per_decision_max':int(by.max())}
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
                     'prior57_income_detail_visible','prior57_balance_detail_visible','prior57_indicator_visible']]
            target_source={}
            for role,(t,_) in pairs.items():
                chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(source,on=['formation_date','ts_code'],validate='one_to_one')
                age=(chosen.formation_date-chosen.end_date).dt.days
                assert age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
                if k in ('incremental_gross','customer_obligation','sales_after_capex'):
                    assert not chosen.industry_name.fillna('').str.contains('银行|证券|保险|多元金融').any()
                if k in ('incremental_gross','customer_obligation','sales_after_capex'):
                    assert chosen.prior57_income_detail_visible.le(chosen.formation_date).all()
                if k=='earning_book' and role in ('candidate','parent','reverse'):
                    assert chosen.prior57_indicator_visible.le(chosen.formation_date).all()
                if k in ('customer_obligation','sales_after_capex'):
                    assert chosen.prior57_balance_detail_visible.le(chosen.formation_date).all()
                target_source[role]={'stock_target_rows':len(chosen),'max_fiscal_age_days':int(age.max()),'future_or_stale':0}
            proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
              'target_source_age':target_source,
              'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},
              'returns_observed':False}
            print(e.item_id,'target interventions',diff,flush=True)
    except Exception as exc:
        dest=OUT/'target-preflight-failure-v3.json'
        assert not dest.exists()
        write_json(dest,{'at_utc':datetime.now(timezone.utc).isoformat(),'error':repr(exc),
            'completed_checks':proof,'design_ref':reference(OUT/'designs-v3.json'),
            'study_ref':reference(Path(__file__)),'returns_observed':False})
        raise
    cards={e.item_id:{'classification':'variant' if i<2 else 'new','parent_mechanism':MODELS[k][0],
       'history_refs':[reference(REPORT/'plan.md'),reference(REPORT/'plan-revision.md'),
                       reference(REPORT/'plan-revision-v3.md'),reference(ROOT/'reports/research-c3171e3edafa4ca8afc1e0bb8ebac48b/README.md'),
                       reference(ROOT/'reports/fire-ten-rounds-20261001/round-09-guidance.md')],
       'source_status':'available','coverage':'969 sessions/17 decisions; source row counts and source-vintage limitations in frozen source checks',
       'publication_frequency':'annual statements, prior actual cash actions and formation price; formation60',
       'effective_events':proof[e.item_id]['target_interventions']['control'],
       'effective_event_unit':'formation target difference from same-cohort control, not actual fills/source releases/independent power',
       'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
       'reason':'v3 formulas/code/control frozen before v3 target generation or any account returns; v1/v2 target preflight failures preserved; exposed window',
       'next_step':'native complete comparison, immediate first review'}
       for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('availability-v3.json',{'feature_counts':counts,'source_frame_ref':reference(FRAME),
       'source_pair_ref':reference(OUT/'source-pair-supplement-v2.json'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight-v3.json',proof)
    RunStore(OUT).freeze('feasibility-v3.json',cards)
    print('FIRE57 target and implementation checks frozen without account returns',flush=True)

def representative():
    l=ledger();a=prior.FIRERound6(prior.Context(prior.SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=prior.PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,
            'scope':'million Base January2019 representative only','reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE57 seven-step representative delivery passed',flush=True)

def execute(limit):
    l=ledger();frozen=read_json(OUT/'designs-v3.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v3.json'),limit=limit)
    print('FIRE57 complete comparisons in this call',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
