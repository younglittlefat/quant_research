"""FIRE47 corrected source-expiry implementation for candidates 02–05."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, prepare_session, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-86d186bef13247ffa385a733c7843416'
OUT = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS = {
 'sector_diversified_breadth': ('行业分散的广度预算', '历史改进', 'industry-equal positive momentum breadth b; budget .75*b; one stock per sector by residual momentum; parent FIRE47-02 two-per-sector; static .375 same-name control'),
 'cash_covered_resilience': ('经营现金覆盖的偿债与经常利润', '历史改进', 'minrank(-debt/assets, deducted/abs(parent profit), operating cash/assets); parent FIRE47-03 first two'),
 'net_working_capital': ('净营运资本资金占用', '独立探索', '-(accounts receivable+inventory-coalesced accounts payable)/assets; nearest industry-risk control'),
 'operating_margin': ('已实现经营利润率', '独立探索', 'operating profit/positive revenue; nearest industry-risk control'),
 'recurring_earnings_yield': ('扣非盈利收益率', '灵活探索', 'deducted recurring earnings/(float market value in 10k CNY *10000); profit/assets strong control'),
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
 ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
 ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
 ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
 ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
 ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
 ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]

def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)

def designs():
    return [Experiment(item_id=f'FIRE47-{i:02}', lane='bank_fire_cashflow', round_number=47,
        mechanism=v[0],
        hypothesis=v[0]+'是否在既定百万本金和提款规则下带来可解释的净收益/风险/分配改善；历史疑问、直接父和经济失败边界见收益前plan。',
        falsifier='相对收益前强父或简单控制若无净风险收益/提款改善，则关闭当前规则；组合价值与信号增量分别判断，正式资格仍按原函数。',
        formula=v[2], formula_key='bank_fire_cashflow:fire47:'+k+':v1',
        sources=('frozen actual formation prices and annual financial features', 'native raw market and actual corporate actions'),
        timing='actual 60-session formation close; next-session normal execution and T+2 stress; annual source visible strictly before formation; current-vintage history not independent first-release proof',
        universe='dated admitted PIT mainboard float-cap top70%, positive past dividend-year participation; only511010/511260; no candidate gold',
        comparison='same969sessions,1million empty start; native11+parent5+daily deployed Base5; full fee/capacity/reserve/withdrawal; no outcome tuning',
        historical_delta='known-family variant; '+v[1]+'; FIRE45 original reviews and precise earlier storage search read; material formula/parent and uncertainty in frozen plan, no novelty claim',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(k,v) in enumerate(MODELS.items(),1)]

def adapter():
    a = FIRERound6(Context(SNAPSHOTS, initial_cash=1_000_000.))
    raw = a.context.snapshot('stocks').table('formation_features').copy()
    raw.formation_date = pd.to_datetime(raw.formation_date)
    raw = raw[raw.formation_date.le(pd.Timestamp(a.end))].copy()
    raw['available_at'] = raw.formation_date
    raw['source_ann_date'] = raw.formation_date
    f = a.feature_frame().copy()
    # Native build masks built-in factors after 550 calendar days. Apply the
    # same source horizon to every additional raw annual factor BEFORE ranking.
    source_age = (f.formation_date - f.end_date).dt.days
    annual_valid = source_age.between(0, 550) & f.available_at.le(f.formation_date)
    assert not f.available_at.gt(f.formation_date).any()
    f['operating_cash_assets'] = (f.n_cashflow_act / f.total_assets.where(f.total_assets.gt(0))).where(annual_valid)
    revenue = f.revenue.combine_first(f.total_revenue)
    f['operating_margin'] = (f.operate_profit / revenue.where(revenue.gt(0))).where(annual_valid)
    payable = f.acct_payable.combine_first(f.accounts_pay)
    f['net_working_capital'] = (-(f.accounts_receiv + f.inventories - payable) / f.total_assets.where(f.total_assets.gt(0))).where(annual_valid)
    f['recurring_earnings_yield'] = (f.profit_dedt / (f.circ_mv * 10000).where(f.circ_mv.gt(0))).where(annual_valid)
    f['profit_asset_control'] = (f.profit_dedt / f.total_assets.where(f.total_assets.gt(0))).where(annual_valid)
    for key, fields in {
        'cash_covered_resilience': ('balance_resilience','recurring_earnings','operating_cash_assets'),
        'resilience_parent': ('balance_resilience','recurring_earnings')
    }.items():
        ranks = f.groupby('formation_date')[list(fields)].rank(pct=True)
        f[key] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
    days = pd.DatetimeIndex(sorted(raw.formation_date.unique()))
    days = days[(days>=a.start)&(days<=a.end)][::12]
    cache = {}; proof = {}
    def pack(t, receipt):
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt['economic_policy']='formation60'
        return t, {'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
          'implementation':{'version':2,'signal_start':str(days[0].date()),
            'required_instruments':['511010.SH','511260.SH'],
            'participation':{'511010.SH':'holding','511260.SH':'holding'}}}
    def simple(frame, key, direction):
        t,r=stocks.targets(frame,a.lane,key,direction=direction,end=a.end)
        return pack(t,r)
    def breadth(which):
        parent,rd=stocks.targets(raw,a.lane,'momentum',direction=1,end=a.end)
        rows=[];checks=[]
        for day,g in raw[raw.formation_date.isin(days)].groupby('formation_date',sort=True):
            cols=['momentum','circ_mv','adv20','beta120','vol120','payout']
            valid=g[cols].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
            pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)]
            assert pool.industry.nunique()>=10,(day,pool.industry.nunique())
            breadth=float(pool.groupby('industry').momentum.apply(lambda x:float(x.gt(0).mean())).mean())
            score=stocks.residual_score(pool,pool.momentum)
            pool['selection']=score
            ranked=pool.sort_values(['selection','ts_code'],ascending=[False,True])
            selected=[];used_industries=set()
            for row in ranked.itertuples():
                if row.industry in used_industries:continue
                selected.append(row);used_industries.add(row.industry)
                if len(selected)==10:break
            assert len(selected)==10
            budget=.75*breadth if which==1 or which==2 else .375 if which==0 else .75*(1-breadth)
            names=parent[parent.formation_date.eq(day)] if which==2 else None
            if names is None:
                rows.extend({'formation_date':day,'ts_code':r.ts_code,'target_weight':budget/10,'available_at':r.available_at,
                    'feature':r.momentum,'industry':r.industry} for r in selected)
                names=[('511010.SH',(1-budget)*.7),('511260.SH',(1-budget)*.3)]
                rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'feature':0.,'industry':'government_fund'} for c,w in names)
            else:
                names=names.copy();stock=~names.ts_code.isin(['511010.SH','511260.SH'])
                names.loc[stock,'target_weight']=budget/10
                names.loc[names.ts_code.eq('511010.SH'),'target_weight']=(1-budget)*.7
                names.loc[names.ts_code.eq('511260.SH'),'target_weight']=(1-budget)*.3
                rows.extend(names.to_dict('records'))
            checks.append({'formation_date':str(day.date()),'industry_breadth':breadth,'budget':budget,
                'eligible_industries':int(pool.industry.nunique()),'chosen_industries':10})
        proof['sector_diversified_breadth:'+str(which)]=checks
        return pack(pd.DataFrame(rows),rd.copy())
    def targets(key,direction):
        if (key,direction) in cache:return cache[key,direction]
        if key=='sector_diversified_breadth':
            ans=breadth(direction)
        elif key=='cash_covered_resilience' and direction==2:
            ans=simple(f,'resilience_parent',1)
        elif key=='recurring_earnings_yield' and direction==2:
            ans=simple(f,'profit_asset_control',1)
        else:
            ans=simple(f,key,0 if direction==2 else direction)
        cache[key,direction]=ans
        return ans
    # The entire eligible pool, not just winners, must have valid source ages.
    formation = f[f.formation_date.isin(days)].copy()
    formation_age = (formation.formation_date - formation.end_date).dt.days
    base_mask = (formation[['circ_mv','adv20','beta120','vol120','payout']].notna().all(axis=1)
        & formation.circ_mv.gt(0) & formation.adv20.gt(1e7) & formation.payout.gt(0))
    source_checks = {'all_formation_rows':len(formation),'base_eligible_rows':int(base_mask.sum()),
        'sessions':len(days),'fields':{},'by_formation':{}}
    for key in list(MODELS)[1:]:
        col = formation[key]
        invalid = col.notna() & ~formation_age.between(0,550)
        assert not invalid.any(),(key,int(invalid.sum()))
        source_checks['fields'][key] = {'base_pool_nonmissing':int((col.notna() & base_mask).sum()),
            'base_pool_missing':int((col.isna() & base_mask).sum()),
            'base_pool_nonmissing_stale':int((invalid & base_mask).sum())}
        source_checks['by_formation'][key] = [
            {'formation_date':str(day.date()),'base_pool':int((base_mask & formation.formation_date.eq(day)).sum()),
             'signal_nonmissing':int((base_mask & col.notna() & formation.formation_date.eq(day)).sum()),
             'signal_stale':int((invalid & base_mask & formation.formation_date.eq(day)).sum())}
            for day in days]
    a.source_checks=source_checks
    a.targets=targets;a.keys=list(MODELS)[1:];a.specs=designs()[1:];a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.input_checks=proof
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'source-expiry-correction-plan.md'),'models':MODELS,
      'scope':'million,60sessions,permittedassets; original11roles+parent5+Base5; exposed history for mechanism research only',
      'account_reuse':'native campaign/_accounts sharing by complete identity; actual new/reused events, no invented cache credit'}
    return a

def prepare():
    l=ledger();prepare_session(l,resume=True,run_id=RUN,round_scope='FIRE47 source-expiry correction of four affected original mechanisms; preserve old accounts and reviews as invalid implementation evidence, repeat complete native comparisons without retuning or changing economic contracts.')
    b,_,_=load_session(l);m=l.mandate(l.status()['state']);write_json(REPORT/'receipts/task-start-correction-continued.json',b);write_json(OUT/'actual-mandate-correction-confirmed.json',m)
    assert b['round_number']==47 and m['constraints']['holding_sessions']==[60,60]
    a=adapter();proof={}
    from quant_research.continuity.implementation import prepare_check
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*value) for role,value in pairs.items()}
        impl={role:prepare_check(a,*value,a.evaluation_sessions,m['constraints']) for role,value in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.) for role,(t,_) in pairs.items()}
        n=int(wide['candidate'].sub(wide['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
        assert n>0,(e.item_id,n)
        target_ages={}
        source=a.feature_frame()[['formation_date','ts_code','end_date','available_at']].copy()
        source=source[source.formation_date.isin(pd.to_datetime(pairs['candidate'][0].formation_date.unique()))]
        for role,(t,_) in pairs.items():
            stock=t[~t.ts_code.isin(['511010.SH','511260.SH'])][['formation_date','ts_code']]
            merged=stock.merge(source,on=['formation_date','ts_code'],how='left',validate='one_to_one')
            age=(merged.formation_date-merged.end_date).dt.days
            # Candidate, industry matched, reverse and strong-parent baskets all
            # have annual financial source; their whole selection is checked.
            assert len(stock)==170 and age.between(0,550).all() and merged.available_at.le(merged.formation_date).all(),(e.item_id,role)
            target_ages[role]={'stock_targets':len(stock),'max_age_days':int(age.max()),
                'stale_or_missing':int((~age.between(0,550)).sum()),'future':int(merged.available_at.gt(merged.formation_date).sum())}
        proof[e.item_id]={'checks':checks,'implementation':impl,'target_interventions':n,
          'target_source_age':target_ages,
          'unit':'60-session target allocation differences, not independent source releases/fills/power','returns_observed':False}
        print(e.item_id,'targets passed',n,flush=True)
    hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(OUT/'history-search.json')]
    cards={e.item_id:{'classification':'variant','parent_mechanism':'FIRE46 mechanism or independent simple control:'+MODELS[k][0],
      'history_refs':hist,'source_status':'available',
      'coverage':'969 actual cohort sessions,17 actual 60-session decisions; native source and units checked in input-evidence/availability; no independent first-release proof',
      'publication_frequency':'actual formation close; annual statements only after announced visibility, 60-session decisions do not create 17 independent annual releases',
      'effective_events':proof[e.item_id]['target_interventions'],
      'effective_event_unit':'actual target allocation intervention dates vs frozen necessary control, not filled trades or independent power',
      'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
      'reason':'goal, simple/strong control, source and failure boundary frozen before return; exposed window remains descriptive',
      'next_step':'one full comparison then immediate economic review and registration; subsequent candidates remain frozen'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('corrected-v2-availability.json',{'sources':a.sources,'checks':a.input_checks,'source_age_checks':a.source_checks,
      'units_ref':reference(REPORT/'input-evidence.md'),'returns_observed':False})
    RunStore(OUT).freeze('corrected-v2-target-preflight.json',proof)
    RunStore(OUT).freeze('corrected-v2-feasibility.json',cards)
    RunStore(OUT).freeze('corrected-v2-designs.json',{'experiments':[e.to_dict() for e in a.specs],
      'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'source-expiry-correction-plan.md')})
    print('four corrected attempts frozen; zero corrected returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31');t,d=a.base_targets()
    refroot=PRIOR/'study-representative-v3/reference';manifest=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(manifest)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative-correction-runtime',reference_root=refroot,
          reference_account={'account_id':manifest.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,
          bindings={'source_identities':a.sources,'scope':'native million Base January2019 engineering only',
                    'reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative-correction-runtime.json',rec);print('representative passed',flush=True)

def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign-corrected',feasibility=read_json(OUT/'corrected-v2-feasibility.json'),limit=limit)
    print('completed',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','representative','execute']);p.add_argument('--limit',type=int);args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()