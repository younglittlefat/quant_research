"""FIRE56: signal refresh, capital sharing, issuer liquidity and book discount."""
from pathlib import Path
import argparse
import importlib.util
import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,record_validation,load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3171e3edafa4ca8afc1e0bb8ebac48b'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
OLD=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec=importlib.util.spec_from_file_location('fire55_study',OLD)
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
BONDS=prior.BONDS
MODELS={
 'shared_capital':('独立信号双袖的共同持仓资本合并',
    'FIRE55-01现金优先且禁止重叠，对纯动量财富仅微弱改善；现金和价格独立选股后，若同一发行人同时入选则两笔5%预算共同投向该持仓，检验少数共同确信是否值得实际集中资本。',
    'positive paid-year and 120-to-20-session momentum common pool; two independently ranked five-name sleeves each with industry cap2; overlap receives 10% of capital, others 5%; same independent sleeves excluding overlap control and pure momentum parent'),
 'paid_event_refresh':('真实新付款才挑战收入袖旧目标',
    'FIRE55-01现金袖每个形成日可因陈旧一年滚动率替换持仓，财富相对纯动量不足；要求挑战者在上次形成后确有新现金付款，保留仍合法的原收入袖候选，检验付款信息更新是否值得真正替换资本。',
    'income sleeve candidate set = still eligible prior income assignments plus issuers with a positive actual payment after previous formation; rank by current paid yield; forced eligibility repair only if fewer than five; price sleeve reselects current momentum; old disjoint sleeve control, pure momentum parent'),
 'post_maintenance_payout':('购建支出与历史付款代理后的经营现金余量',
    'FIRE54-04对FCF/发行人付款覆盖比在高分区饱和，FIRE55-03的CFO降幅筛除又未改善提款财富；本次以全部固定/无形/长期资产购建支出和按形成日股数折算的历史付款代理，从年度CFO作正余量准入，检验现金来源而非调整旧覆盖比上限。两类流量期间并不完全一致，不能称精确维护资本或发行人实际年度总分配。',
    'nonfinancial positive-paid issuer with visible CFO/purchase-of-long-term-assets/assets/market cap and price; scaled historical paid proxy=total_mv*10000/close*share-adjusted past-year paid cash; require CFO-long-term-asset-purchases-scaled-paid-proxy>0 then rank paid yield; common-pool paid-yield control and FCF/assets parent'),
 'working_capital_release':('贸易营运资本账面释放代理',
    'F40-01单看应收、F40-02单看供应商信用都未证明退休现金；本次把双年应收、存货与应付款组合成账面营运资本净占用变化代理，检验其是否预示经营现金能力。减值、处置、并表和重分类仍可能解释账面下降，不能当作实际回款或可分配现金。',
    'nonfinancial visible annual balance sheets; rank (previous AR+inventory-AP minus current AR+inventory-AP)/previous assets; same-pool CFO/assets control and payable-adjusted CFO parent'),
 'discounted_book_payout':('同行账面折价且历史实付的股票替换',
    'FIRE55-01收入袖对纯动量只有微小财富增益，单看高现金率可能买入相对同行账面价值偏贵的股票；本次只有形成日PB不高于同日同业已实付股票中位数且过去365天确已付现金的发行人才可占50%股票预算，并按真实实付率选择十股。测试同行相对折价与现金收入能否共同改善投资者财富；相对折价也可能是资产质量预警。',
    'admitted positive past-365 paid-cash stock with positive formation PB; candidate admits only PB<=same-date same-industry median PB among cash-paid stock peers then residual-ranks paid yield after restricted-pool reranking; common full-pool paid-yield residual control and same full-pool negative-PB residual parent; 50% equities, fixed35/15 government'),
}
FACTOR={
 'shared_capital':{'candidate':'paid_price_common','control':'paid_price_common','parent':'momentum_price_common','reverse':'paid_price_common'},
 'paid_event_refresh':{'candidate':'paid_price_common','control':'paid_price_common','parent':'momentum_price_common','reverse':'paid_price_common'},
 'post_maintenance_payout':{'candidate':'payout_viable_paid','control':'payout_common_paid','parent':'payout_common_fcf','reverse':'payout_viable_paid'},
 'working_capital_release':{'candidate':'wc_release','control':'wc_common_cfo','parent':'wc_common_payable','reverse':'wc_release'},
 'discounted_book_payout':{'candidate':'discounted_book_paid','control':'book_common_paid','parent':'book_common_pb','reverse':'discounted_book_paid'},
}

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    out=[]
    for i,(key,(name,delta,formula)) in enumerate(MODELS.items(),1):
        out.append(Experiment(item_id=f'FIRE56-{i:02}',lane='bank_fire_cashflow',round_number=56,
          mechanism=name,hypothesis=name+'能否在实际提款、税费和价格财富之间提供净替换价值。',
          falsifier='同池强控制、真实每日Base、提款财富/净到账/风险门若未同时改善，关闭本精确定义；已暴露窗口无确认资格。',
          formula=formula+'; formation60, one-million CNY, raw-price native execution, original withdrawal contract.',
          formula_key='bank_fire_cashflow:fire56:'+key+':v1',
          sources=('frozen annual fiscal statement with visible date','actual settled cash and share events strictly before formation','formation raw and adjusted prices; two native government ETF quote series'),
          timing='annual report becomes usable no earlier than next session after maximum disclosed date; fiscal age<=550d; actual pay_date<formation; formation price at close, T+1/T+2 settlement',
          universe='admitted PIT mainboard; only 511010/511260 government ETFs',
          comparison='969 sessions 2022-01-04 to 2025-12-31, 1m CNY empty start; candidate/control/reverse/parent/deployed Base, normal,double-cost,T+2,withdrawal,double-cost withdrawal',
          historical_delta=delta+' Historical exposure is descriptive and first-publication vintage is unresolved.',
          holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return out

def features(a):
    f=prior.features(a).copy()
    snap=a.context.snapshot('stocks')
    valuation=snap.table('formation_features')[['ts_code','formation_date','pb']].copy()
    valuation.formation_date=pd.to_datetime(valuation.formation_date)
    f=f.merge(valuation,on=['ts_code','formation_date'],how='left',validate='one_to_one')
    assets=f.total_assets.where(f.total_assets.gt(0))
    # Issuer dividends use source current-share units. total_mv is in 10,000 CNY.
    shares=f.total_mv*10000/f.close_price.where(f.close_price.gt(0))
    scaled_paid_proxy=shares*f.paid_cash_1y
    paid_pool=(f.paid_yield_1y.gt(0)&f.n_cashflow_act.notna()&f.c_pay_acq_const_fiolta.notna()
               &scaled_paid_proxy.gt(0)&assets.notna()&f.cashflow_visible.le(f.formation_date)
               &~f.industry_name.fillna('').str.contains('银行|证券|保险|多元金融'))
    f['payout_common_paid']=f.paid_yield_1y.where(paid_pool)
    f['payout_common_fcf']=((f.n_cashflow_act-f.c_pay_acq_const_fiolta)/assets).where(paid_pool)
    f['payout_residual_cny']=(f.n_cashflow_act-f.c_pay_acq_const_fiolta-scaled_paid_proxy).where(paid_pool)
    f['payout_viable_paid']=f.paid_yield_1y.where(paid_pool&f.payout_residual_cny.gt(0))
    p=prior._previous(snap,'balance_detail',['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay'],'prior_wc')
    f=f.merge(p,on=['ts_code','end_date'],how='left',validate='many_to_one')
    payable=f.acct_payable.combine_first(f.accounts_pay)
    old_payable=f.prior_wc_acct_payable.combine_first(f.prior_wc_accounts_pay)
    old_assets=f.prior_wc_total_assets.where(f.prior_wc_total_assets.gt(0))
    wc_pool=(f.accounts_receiv.notna()&f.inventories.notna()&payable.notna()
             &f.prior_wc_accounts_receiv.notna()&f.prior_wc_inventories.notna()&old_payable.notna()
             &old_assets.notna()&assets.notna()&f.n_cashflow_act.notna()&f.payable_margin.notna()
             &f.prior_wc_visible.le(f.formation_date)&f.available_at.le(f.formation_date)
             &(f.formation_date-f.end_date).dt.days.between(0,550)
             &~f.industry_name.fillna('').str.contains('银行|证券|保险|多元金融'))
    old_wc=f.prior_wc_accounts_receiv+f.prior_wc_inventories-old_payable
    new_wc=f.accounts_receiv+f.inventories-payable
    f['wc_release']=((old_wc-new_wc)/old_assets).where(wc_pool)
    f['wc_common_cfo']=(f.n_cashflow_act/assets).where(wc_pool)
    f['wc_common_payable']=f.payable_margin.where(wc_pool)
    book_pool=f.paid_yield_1y.gt(0)&f.pb.gt(0)&np.isfinite(f.pb)
    f['book_common_paid']=f.paid_yield_1y.where(book_pool)
    f['book_common_pb']=(-f.pb).where(book_pool)
    f['book_peer_median']=f.pb.where(book_pool).groupby([f.formation_date,f.industry]).transform('median')
    f['discounted_book_paid']=f.paid_yield_1y.where(book_pool&f.pb.le(f.book_peer_median))
    for c in ('payout_common_paid','payout_common_fcf','payout_residual_cny','payout_viable_paid','wc_release','wc_common_cfo','wc_common_payable'):
        f[c]=f[c].replace([np.inf,-np.inf],np.nan)
    return f

def _sleeve(frame,day,template,*,overlap=False,independent=False,refresh=False,previous=None,actions=None,reverse=False):
    g=frame[frame.formation_date.eq(day)]
    ok=(g.paid_price_common.notna()&g.momentum_price_common.notna()
        &g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0))
    pool=g[ok].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['income_score']=stocks.residual_score(pool,pool.paid_price_common)
    pool['price_score']=stocks.residual_score(pool,pool.momentum_price_common)
    new_paid=set()
    if refresh and previous is not None:
        acts=actions[(actions.pay_date.ge(previous['date']))&(actions.pay_date.lt(day))&actions.cash_per_share.gt(0)]
        new_paid=set(acts.ts_code)
    income_pool=pool
    if refresh and previous is not None:
        income_pool=pool[pool.ts_code.isin(set(previous['income'])|new_paid)].copy()
        # If source eligibility disappeared, fill the missing slots from the current source pool.
        if len(income_pool)<5:income_pool=pool
    selected=[];income=[];price=[];industries={};assignments=[]
    for sleeve,score,universe in [('income','income_score',income_pool),('price','price_score',pool)]:
        sleeve_industries={} if independent else industries
        for r in universe.sort_values([score,'ts_code'],ascending=[bool(reverse),True]).itertuples():
            already=r.ts_code in selected
            if sleeve=='income' and already:continue
            if sleeve=='price' and already and not overlap:continue
            if (not already or independent) and sleeve_industries.get(r.industry,0)>=2:continue
            if not already:
                selected.append(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
            if independent:sleeve_industries[r.industry]=sleeve_industries.get(r.industry,0)+1
            (income if sleeve=='income' else price).append(r.ts_code)
            assignments.append({'code':r.ts_code,'sleeve':sleeve,'income_score':float(r.income_score),'price_score':float(r.price_score)})
            if len(income if sleeve=='income' else price)==5:break
    assert len(income)==5 and len(price)==5,(day,income,price)
    rows=[]
    for code in selected:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        count=int(code in income)+int(code in price)
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05*count,
            'available_at':r.available_at,'industry':r.industry,'feature':r.paid_price_common,
            'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    target=pd.concat([pd.DataFrame(rows),bonds],ignore_index=True)
    state={'date':day,'income':income,'price':price,'overlap':sorted(set(income)&set(price)),
           'new_paid_codes_since_prior':len(new_paid),'assignments':assignments,'eligible_pool':len(pool)}
    return target,state

def adapter():
    a=prior.FIRERound6(prior.Context(prior.SNAPSHOTS,initial_cash=1e6))
    f=features(a);cache={};states={}
    actions=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
    actions.pay_date=pd.to_datetime(actions.pay_date,errors='coerce')
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor=FACTOR[key][role]
        side=-1 if role=='reverse' else 1
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy();records=[];prev=None
        for day,original in list(t.groupby('formation_date')):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day)
            state={'date':str(day.date()),'role':role}
            if key in ('shared_capital','paid_event_refresh') and role in ('candidate','control','reverse'):
                replacement,detail=_sleeve(f,day,original,overlap=key=='shared_capital' and role in ('candidate','reverse'),
                    independent=key=='shared_capital',
                    refresh=key=='paid_event_refresh' and role in ('candidate','reverse'),previous=prev,actions=actions,
                    reverse=role=='reverse')
                t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
                if key=='paid_event_refresh' and role in ('candidate','reverse'):
                    prev={'date':day,'income':detail['income']}
                state.update({k:(str(v.date()) if isinstance(v,pd.Timestamp) else v) for k,v in detail.items()})
            else:
                t.loc[mask&~t.ts_code.isin(BONDS),'target_weight']*=.5/.75
            bond1,bond2=.35,.15
            mask=t.formation_date.eq(day)
            t.loc[mask&t.ts_code.eq(BONDS[0]),'target_weight']=bond1
            t.loc[mask&t.ts_code.eq(BONDS[1]),'target_weight']=bond2
            records.append(state)
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
            'implementation':{'version':2,'signal_start':str(pd.Timestamp(receipt.formation_date.min()).date()),
            'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
        states[f'{key}:{role}']=records;cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=prior.JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'models':MODELS,'scope':'million/formation60, FIRE56 five frozen candidate mechanisms on exposed 2022-2025 cohort'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==56 and task['round_scope']
    assert task['previous_completed_run_id']=='research-a2b3ce51afa64d5fb07862f1c71af783'
    assert task['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
       'study_ref':reference(Path(__file__)),'prior_feature_ref':reference(OLD),
       'plan_ref':reference(REPORT/'plan.md'),'source_probe_ref':reference(OUT/'source-probe.json'),
       'action_probe_ref':reference(OUT/'action-probe.json'),
       'prefreeze_manifest_ref':reference(OUT/'prefreeze-after-target-observation/manifest.json'),
       'design_revision_ref':reference(REPORT/'design-revision.md'),
       'target_observed_before_machine_freeze':True,'returns_observed':False})
    print('FIRE56 designs frozen before accounts/returns; earlier target probes preserved as process deviation',flush=True)

def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    source=f[['formation_date','ts_code','end_date','available_at','industry_name','cashflow_visible','prior_wc_visible']]
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','reverse')}
        assert diff['control']>0 and diff['parent']>0,(e.item_id,diff)
        target_source={}
        for role,(t,_) in pairs.items():
            chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(source,on=['formation_date','ts_code'],validate='one_to_one')
            age=(chosen.formation_date-chosen.end_date).dt.days
            assert age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
            if k in ('post_maintenance_payout','working_capital_release'):
                assert not chosen.industry_name.fillna('').str.contains('银行|证券|保险|多元金融').any()
            if k=='working_capital_release':assert chosen.prior_wc_visible.le(chosen.formation_date).all()
            target_source[role]={'stock_targets':len(chosen),'max_age_days':int(age.max()),'future_or_stale':0}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'target_source_age':target_source,'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},
            'returns_observed':False}
        print(e.item_id,'source/target/implementation',diff,flush=True)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    g=f[f.formation_date.isin(days)]
    counts={c:int(g[c].notna().sum()) for c in ('paid_price_common','momentum_price_common','payout_viable_paid',
        'payout_common_paid','payout_common_fcf','wc_release','wc_common_cfo','wc_common_payable',
        'book_common_paid','book_common_pb','discounted_book_paid')}
    cards={e.item_id:{'classification':'variant' if i<3 else 'new','parent_mechanism':MODELS[k][0],
       'history_refs':[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-a2b3ce51afa64d5fb07862f1c71af783/README.md'),
                       reference(ROOT/'reports/fire-ten-rounds-20261001/round-08-guidance.md')],
       'source_status':'available','coverage':'969 sessions/17 formation decisions; source coverage in source-probe; first-publication vintage unresolved',
       'publication_frequency':'annual statement, actual payment events and formation price; formation60',
       'effective_events':proof[e.item_id]['target_interventions']['control'],
       'effective_event_unit':'formation target difference from same-cohort control, not fills/releases/power',
       'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
       'reason':'source/formula/control frozen before account returns; exposed window','next_step':'native comparison and immediate first review'}
       for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('availability.json',{'feature_counts':counts,'formation_rows':len(g),
       'source_probe_ref':reference(OUT/'source-probe.json'),'action_probe_ref':reference(OUT/'action-probe.json'),
       'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    print('FIRE56 target and feasibility checks frozen without account returns',flush=True)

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
    print('FIRE56 seven-step representative delivery passed',flush=True)

def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE56 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
