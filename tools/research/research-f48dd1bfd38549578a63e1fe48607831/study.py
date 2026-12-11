"""FIRE45: frozen, single-worker native-account research."""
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
RUN = 'research-f48dd1bfd38549578a63e1fe48607831'
OUT = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS = {
 'momentum_lottery_guard': ('动量的极端上涨约束', '已有改进', 'minrank(momentum, -max20) residual top10 industrycap2; same75%equity; parent plain momentum, reverse negative joint score'),
 'retention_fcf_guard': ('排名保留的资本开支现金约束', '已有改进', 'collection_cash_support residual retained top20 then fill top10 industrycap2; require annual CFO-capital_expenditure>0 when selecting/retaining; same75%equity; parent same retention on identical nonmissing-capex pool without free-cash guard'),
 'liquidity_premium': ('可交易范围内流动性补偿', '独立探索', 'residual illiq60=mean(abs(adjusted daily return)/amount_CNY,60,min50); top10 industrycap2;75%equity; same-industry size/beta/ADV nearest controls'),
 'earnings_change': ('盈利变化后的缓慢反应', '独立探索', 'residual sue=(current fiscal cumulative parent net income - same quarter prior year)/prior-year assets; top10 industrycap2;75%equity; same-industry size/beta/ADV nearest controls'),
 'market_breadth_budget': ('市场广度驱动股票预算', '灵活', 'plain momentum residual top10; equity=.75*fraction(eligible momentum>0); fixed37.5% same-name control; 75%momentum parent; reverse .75*(1-breadth); remaining budget into 511010/511260 at70/30'),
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
    return [Experiment(item_id=f'FIRE45-{i:02}', lane='bank_fire_cashflow', round_number=45,
        mechanism=v[0], hypothesis=v[0]+'能否改善对应已观察的持仓风险或产生不同收益来源；具体经济机会、控制与失败边界见收益前计划。',
        falsifier='相对同源强父/必要控制的收益风险及成本延迟没有改善则关闭本实现；真实Base、现金流和原科学资格另外判断。',
        formula=v[2], formula_key='bank_fire_cashflow:fire45:'+k+':v1',
        sources=('frozen actual formation prices and financial features', 'native raw market and real corporate actions'),
        timing='actual 60-session formations at close; next-session execution, T+2 stress; financial visible strictly before formation; current-vintage history not independent first-release proof',
        universe='dated admitted PIT mainboard size top70%, positive past dividend-year participation; only511010/511260; no gold candidate',
        comparison='same969sessions,1million empty start; native11+parent5+deployedBase5; exact original cash reserve/fees/capacity; no outcome tuning',
        historical_delta='variant; '+v[1]+'; read FIRE44 actual reviews and precise older search; economic delta and missing archive scope in plan; no novelty assertion',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(k,v) in enumerate(MODELS.items(),1)]

def adapter():
    a = FIRERound6(Context(SNAPSHOTS, initial_cash=1_000_000.))
    raw = a.context.snapshot('stocks').table('formation_features').copy()
    raw.formation_date = pd.to_datetime(raw.formation_date)
    raw = raw[raw.formation_date.le(pd.Timestamp(a.end))].copy()
    raw['available_at'] = raw.formation_date
    raw['source_ann_date'] = raw.formation_date
    raw['earnings_change'] = raw.sue
    raw['broad_momentum'] = raw.momentum
    rank = raw.groupby('formation_date')[['momentum','lottery']].rank(pct=True)
    raw['momentum_lottery_guard'] = rank.min(axis=1).where(rank.notna().all(axis=1))
    # Financial source timing belongs to the used signal, rather than a generic close timestamp.
    known=pd.to_datetime(raw.loc[raw.sue.notna(),'sue_visible'])
    raw.loc[raw.sue.notna(),'available_at'] = a.market.calendar[a.market.calendar.searchsorted(known,side='right')].to_numpy()
    raw.loc[raw.sue.notna(),'source_ann_date'] = known
    f = a.feature_frame().copy()
    ranks = f.groupby('formation_date')[['receivables_quality','cash_distribution']].rank(pct=True)
    f['collection_cash_support'] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
    days = pd.DatetimeIndex(sorted(raw.formation_date.unique()))
    days = days[(days>=a.start)&(days<=a.end)][::12]
    cache = {}; proof = {}
    def pack(t, receipt):
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt['economic_policy']='formation60'
        return t, {'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
          'implementation':{'signal_start':str(days[0].date()),'required_instruments':['511010.SH','511260.SH']}}
    def simple(frame, key, direction):
        t,r=stocks.targets(frame,a.lane,key,direction=direction,end=a.end)
        return pack(t,r)
    def targets(key,direction):
        if (key,direction) in cache:return cache[key,direction]
        if key=='retention_fcf_guard':
            rows=[];checks=[];previous=[]
            for day,g in f[f.formation_date.isin(days)].groupby('formation_date',sort=True):
                fields=['collection_cash_support','circ_mv','adv20','beta120','vol120','payout','n_cashflow_act','c_pay_acq_const_fiolta']
                pool=g[g[fields].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)].copy()
                pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
                assert len(pool)>=40
                pool['score']=(-1 if direction==-1 else 1)*stocks.residual_score(pool,pool.collection_cash_support)
                ranked=pool.sort_values(['score','ts_code'],ascending=[False,True]);top20=set(ranked.head(20).ts_code)
                eligible=ranked[(ranked.n_cashflow_act-ranked.c_pay_acq_const_fiolta).gt(0)] if direction in (1,-1) else ranked
                chosen=[];used=set();counts={}
                def add(row):
                    if row.ts_code in used or counts.get(row.industry,0)>=2:return
                    chosen.append(row);used.add(row.ts_code);counts[row.industry]=counts.get(row.industry,0)+1
                for row in eligible[eligible.ts_code.isin(previous)&eligible.ts_code.isin(top20)].itertuples():add(row)
                for row in eligible.itertuples():
                    if len(chosen)>=10:break
                    add(row)
                assert len(chosen)==10,(day,len(chosen))
                previous=[r.ts_code for r in chosen]
                rows.extend({'formation_date':day,'ts_code':r.ts_code,'target_weight':.075,'available_at':r.available_at,'feature':r.collection_cash_support,'industry':r.industry} for r in chosen)
                rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'feature':0.,'industry':'government_fund'} for c,w in [('511010.SH',.175),('511260.SH',.075)])
                checks.append({'formation_date':day,'source_qualified':len(pool),'fcf_positive':int((pool.n_cashflow_act-pool.c_pay_acq_const_fiolta).gt(0).sum()),'selected':10,'min_selected_fcf':float(min(r.n_cashflow_act-r.c_pay_acq_const_fiolta for r in chosen)),'formation_gross':1.})
            ans=pack(pd.DataFrame(rows),pd.DataFrame(checks));proof[key+':'+str(direction)]=checks
        elif key=='market_breadth_budget':
            t,r=simple(raw,'broad_momentum',1)
            t=t.copy();receipt=r['receipt'].copy();checks=[]
            for day,g in raw[raw.formation_date.isin(days)].groupby('formation_date',sort=True):
                valid=g[['momentum','circ_mv','adv20','beta120','vol120','payout']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
                p=g[valid];p=p[p.groupby('industry').ts_code.transform('size').ge(4)]
                breadth=float(p.momentum.gt(0).mean())
                budget=.75*breadth if direction==1 else .75*(1-breadth) if direction==-1 else .375 if direction==0 else .75
                ix=t.formation_date.eq(day);stock=ix&~t.ts_code.isin(['511010.SH','511260.SH'])
                t.loc[stock,'target_weight']=budget/10
                t.loc[ix&t.ts_code.eq('511010.SH'),'target_weight']=(1-budget)*.7
                t.loc[ix&t.ts_code.eq('511260.SH'),'target_weight']=(1-budget)*.3
                checks.append({'date':str(day.date()),'eligible':len(p),'breadth':breadth,'equity_budget':budget})
            ans=pack(t,receipt);proof[key+':'+str(direction)]=checks
        else:
            field='broad_momentum' if key=='momentum_lottery_guard' and direction in (0,2) else key
            d=(1 if key=='momentum_lottery_guard' else 0) if direction==2 else 1 if (key=='momentum_lottery_guard' and direction==0) else direction
            frame=raw[raw.lottery.notna()] if key=='momentum_lottery_guard' else raw
            # Price features use known close; financial surprise uses source publication timing.
            frame=frame.copy()
            if key!='earnings_change':frame['available_at']=frame.formation_date
            ans=simple(frame,field,d)
            proof[key+':'+str(direction)]={'selected_feature_nonmissing':bool(ans[0].loc[ans[0].industry.ne('government_fund'),'feature'].notna().all()),'min_pool':int(ans[1]['receipt'].source_qualified.min())}
        cache[key,direction]=ans
        return ans
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.input_checks=proof
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan-v2.md'),'models':MODELS,
      'scope':'million,60sessions,permittedassets; original11roles+parent5+Base5; current-vintage exposed history, mechanism research only',
      'account_reuse':'native campaign/_accounts shared across all five, complete identity required; actual new/reused counters from event log'}
    return a

def prepare():
    l=ledger();prepare_session(l,resume=True,run_id=RUN,round_scope='FIRE45:2 existing improvements(momentum lottery guard,retention cash-after-capex guard)+2 independent mechanisms(liquidity compensation,earnings change)+1 breadth stock budget. Original positive-CFO-only draft has zero target difference,0accounts and excluded. Atleast5 full comparisons/all accounts reviewed;1872 inherited0rerun; first full review before later candidates. Same969/million/60day/permittedassets,mechanism evidence not qualified promotion; no outcome tuning.')
    b,_,_=load_session(l);m=l.mandate(l.status()['state']);write_json(REPORT/'receipts/task-start.json',b);write_json(OUT/'actual-mandate.json',m)
    assert b['round_number']==45 and m['constraints']['holding_sessions']==[60,60]
    a=adapter();proof={}
    from quant_research.continuity.implementation import prepare_check
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*value) for role,value in pairs.items()}
        impl={role:prepare_check(a,*value,a.evaluation_sessions,m['constraints']) for role,value in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.) for role,(t,_) in pairs.items()}
        n=int(wide['candidate'].sub(wide['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
        assert n>0,(e.item_id,n)
        proof[e.item_id]={'checks':checks,'implementation':impl,'target_interventions':n,'unit':'60session target allocation differences, not independent source releases or fills or power','returns_observed':False}
        print(e.item_id,'targets passed',n,flush=True)
    hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(OUT/'previous-original-readback.json')]
    cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],
      'history_refs':hist,'source_status':'available','coverage':'969cohort sessions,17actual60session decisions; actual windows/missingness/units/availability/contract checked in availability',
      'publication_frequency':'price formation and already-public financial reports; each60session decision; no independent release count claim',
      'effective_events':proof[e.item_id]['target_interventions'],'effective_event_unit':'actual target allocation intervention dates vs frozen necessary control; not fill/intervention blocks/power',
      'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
      'reason':'goal,control,failure boundary and historical delta fixed before target/return; actual inputs available; scientific source/confirmation gaps remain',
      'next_step':'one full comparison then immediate economic review; later candidates unchanged'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('availability.json',{'sources':a.sources,'checks':a.input_checks,'units_ref':reference(REPORT/'input-evidence.md'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in a.specs],'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan-v2.md')})
    print('five frozen; zero candidate returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31');t,d=a.base_targets()
    refroot=PRIOR/'study-representative-v3/reference';manifest=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(manifest)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,
          reference_account={'account_id':manifest.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,
          bindings={'source_identities':a.sources,'scope':'native million Base January2019 engineering only','reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))})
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
