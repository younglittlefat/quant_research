"""FIRE46: frozen native-account research, one task writer."""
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
RUN = 'research-504e37ca676f4572b8c3d0f94d402e40'
OUT = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS = {
 'retained_self_funded_capex': ('自筹现金排名的目标延续', '历史改进', 'annual FCF/assets residual top20 retains prior frozen target names then fills top10; direct same-pool FCF top10 parent, not post-fill account holdings'),
 'industry_equal_breadth': ('行业等权市场广度预算', '历史改进', 'momentum names; 75% times mean across eligible industries of each industry positive-momentum fraction; fixed37.5% same-name control and pooled-stock breadth parent'),
 'balance_recurring': ('低债务与经常利润共同韧性', '独立探索', 'minrank(-debt/assets, deducted recurring profit/absolute parent profit) residual top10; nearest industry risk control'),
 'productivity_inventory': ('销售效率与库存克制', '独立探索', 'minrank(revenue/assets, -inventory/assets) residual top10; nearest industry risk control'),
 'distribution_cash': ('分配持续性和现金支持', '灵活', 'minrank(trailing three-year distribution-year frequency, annual operating cash/float-market-value) residual top10; nearest industry risk control'),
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
    return [Experiment(item_id=f'FIRE46-{i:02}', lane='bank_fire_cashflow', round_number=46,
        mechanism=v[0],
        hypothesis=v[0]+'是否在既定百万本金和提款规则下带来可解释的净收益/风险/分配改善；历史疑问、直接父和经济失败边界见收益前plan。',
        falsifier='相对收益前强父或简单控制若无净风险收益/提款改善，则关闭当前规则；组合价值与信号增量分别判断，正式资格仍按原函数。',
        formula=v[2], formula_key='bank_fire_cashflow:fire46:'+k+':v1',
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
    definitions = {
        'balance_recurring': ('balance_resilience', 'recurring_earnings'),
        'productivity_inventory': ('asset_productivity', 'inventory_commitment'),
        'distribution_cash': ('payout', 'cash_distribution'),
    }
    for key, fields in definitions.items():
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
    def retained_fcf():
        rows=[]; receipts=[]; previous=set()
        for day,g in f[f.formation_date.isin(days)].groupby('formation_date',sort=True):
            fields=['self_funded_capex','circ_mv','adv20','beta120','vol120','payout']
            pool=g[g[fields].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)].copy()
            pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
            assert len(pool)>=40,(day,len(pool))
            score=stocks.residual_score(pool,pool.self_funded_capex)
            pool['selection']=score
            ranked=pool.sort_values(['selection','ts_code'],ascending=[False,True])
            top20=set(ranked.head(20).ts_code)
            chosen=[];used=set();count={}
            def add(row):
                if row.ts_code in used or count.get(row.industry,0)>=2:return
                chosen.append(row);used.add(row.ts_code);count[row.industry]=count.get(row.industry,0)+1
            for row in ranked[ranked.ts_code.isin(previous & top20)].itertuples():add(row)
            for row in ranked.itertuples():
                if len(chosen)>=10:break
                add(row)
            assert len(chosen)==10,(day,len(chosen))
            retained_count=len(set(r.ts_code for r in chosen) & previous)
            previous=set(r.ts_code for r in chosen)
            rows.extend({'formation_date':day,'ts_code':r.ts_code,'target_weight':.075,'available_at':r.available_at,
                         'feature':r.self_funded_capex,'industry':r.industry} for r in chosen)
            rows.extend({'formation_date':day,'ts_code':code,'target_weight':weight,'available_at':day,'feature':0.,'industry':'government_fund'}
                        for code,weight in [('511010.SH',.175),('511260.SH',.075)])
            receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':10,
                             'residual_std':float(score.std()),'source_ann_max':pool.source_ann_date.max(),
                             'formation_gross':1.,'retained_prior_target_names':retained_count})
        return pack(pd.DataFrame(rows),pd.DataFrame(receipts))
    def breadth(direction):
        t,details=simple(raw,'momentum',1)
        t=t.copy();receipt=details['receipt'].copy();checks=[]
        for day,g in raw[raw.formation_date.isin(days)].groupby('formation_date',sort=True):
            cols=['momentum','circ_mv','adv20','beta120','vol120','payout']
            valid=g[cols].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
            p=g[valid].copy();p=p[p.groupby('industry').ts_code.transform('size').ge(4)]
            ind=p.groupby('industry').momentum.apply(lambda x:float(x.gt(0).mean()))
            b=float(ind.mean()); pooled=float(p.momentum.gt(0).mean())
            budget=.75*b if direction==1 else .375 if direction==0 else .75*(1-b) if direction==-1 else .75*pooled
            ix=t.formation_date.eq(day);stock=ix&~t.ts_code.isin(['511010.SH','511260.SH'])
            t.loc[stock,'target_weight']=budget/10
            t.loc[ix&t.ts_code.eq('511010.SH'),'target_weight']=(1-budget)*.7
            t.loc[ix&t.ts_code.eq('511260.SH'),'target_weight']=(1-budget)*.3
            checks.append({'formation_date':str(day.date()),'industries':len(ind),'industry_equal_breadth':b,
                           'stock_pooled_breadth':pooled,'budget':budget})
        proof['industry_equal_breadth:'+str(direction)]=checks
        return pack(t,receipt)
    def targets(key,direction):
        if (key,direction) in cache:return cache[key,direction]
        if key=='retained_self_funded_capex':
            ans=retained_fcf() if direction==1 else simple(f,'self_funded_capex',-1 if direction==-1 else 1)
        elif key=='industry_equal_breadth':
            ans=breadth(direction)
        else:
            ans=simple(f,key,0 if direction==2 else direction)
        cache[key,direction]=ans
        return ans
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.input_checks=proof
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'models':MODELS,
      'scope':'million,60sessions,permittedassets; original11roles+parent5+Base5; exposed history for mechanism research only',
      'account_reuse':'native campaign/_accounts sharing by complete identity; actual new/reused events, no invented cache credit'}
    return a

def prepare():
    l=ledger();prepare_session(l,resume=True,run_id=RUN,round_scope='FIRE46: two history improvements, two independent economics, one flexible distribution-cash candidate; five full native comparisons and all account reviews; true Base and inherited 1872 reference. Frozen plan and source checks precede returns.')
    b,_,_=load_session(l);m=l.mandate(l.status()['state']);write_json(REPORT/'receipts/task-start.json',b);write_json(OUT/'actual-mandate.json',m)
    assert b['round_number']==46 and m['constraints']['holding_sessions']==[60,60]
    a=adapter();proof={}
    from quant_research.continuity.implementation import prepare_check
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*value) for role,value in pairs.items()}
        impl={role:prepare_check(a,*value,a.evaluation_sessions,m['constraints']) for role,value in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.) for role,(t,_) in pairs.items()}
        n=int(wide['candidate'].sub(wide['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
        assert n>0,(e.item_id,n)
        proof[e.item_id]={'checks':checks,'implementation':impl,'target_interventions':n,
          'unit':'60-session target allocation differences, not independent source releases/fills/power','returns_observed':False}
        print(e.item_id,'targets passed',n,flush=True)
    hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(OUT/'history-search.json')]
    cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],
      'history_refs':hist,'source_status':'available',
      'coverage':'969 actual cohort sessions,17 actual 60-session decisions; native source and units checked in input-evidence/availability; no independent first-release proof',
      'publication_frequency':'actual formation close; annual statements only after announced visibility, 60-session decisions do not create 17 independent annual releases',
      'effective_events':proof[e.item_id]['target_interventions'],
      'effective_event_unit':'actual target allocation intervention dates vs frozen necessary control, not filled trades or independent power',
      'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
      'reason':'goal, simple/strong control, source and failure boundary frozen before return; exposed window remains descriptive',
      'next_step':'one full comparison then immediate economic review and registration; subsequent candidates remain frozen'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('availability.json',{'sources':a.sources,'checks':a.input_checks,
      'units_ref':reference(REPORT/'input-evidence.md'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in a.specs],
      'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md')})
    print('five frozen; zero candidate returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31');t,d=a.base_targets()
    refroot=PRIOR/'study-representative-v3/reference';manifest=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(manifest)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,
          reference_account={'account_id':manifest.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,
          bindings={'source_identities':a.sources,'scope':'native million Base January2019 engineering only',
                    'reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec);print('representative passed',flush=True)

def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('completed',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','representative','execute']);p.add_argument('--limit',type=int);args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()