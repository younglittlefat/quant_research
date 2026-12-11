"""Return-blind five different financial changes; current stock engine unchanged."""
import argparse, types
import numpy as np
import pandas as pd
from common import *
from quant_research.core.experiment import Experiment,EvidenceError
from quant_research.lanes.stocks import annual_source,residual_score
from quant_research.runner import run_campaign

CANDIDATES=[
 {'item_id':'EMN55-01','key':'cash_conversion_change','name':'利润现金含量改善','hypothesis':'每单位资产的利润与经营现金差额缩小，检验盈利现金质量改善能否形成可投资增益。','formula':'-delta_annual((n_income-n_cashflow_act)/total_assets)','parent':'EMN51-C5 accrual component / E53 cash quality','delta':'年度应计利润占资产的变化；不是当期经营现金/市值或季度CFO惊喜。','parent_formula':'-(n_income-n_cashflow_act)/total_assets'},
 {'item_id':'EMN55-02','key':'capex_coverage_change','name':'投资现金覆盖改善','hypothesis':'经营现金对实际购建长期资产现金支出的覆盖改善，检验投资融资压力减轻。','formula':'delta_annual(n_cashflow_act/c_pay_acq_const_fiolta), both capex>0','parent':'E53-13 self_funded_capex / EMN51-D2','delta':'改变的是经营现金覆盖资本开支的年度比例；不使用销售增长/上年资本开支，也不是自由现金流/资产的水平。','parent_formula':'n_cashflow_act/c_pay_acq_const_fiolta'},
 {'item_id':'EMN55-03','key':'gross_margin_floor','name':'两年毛利率底线','hypothesis':'选择连续两年均能维持较高毛利率的企业，抑制仅一年高毛利产生的排序优势。','formula':'min(gross_margin_t,gross_margin_t-1), gross_margin=(revenue-oper_cost)/revenue','parent':'E53-05 pricing_power','delta':'两年最低毛利率对当年水平构成持续性控制；不是调窗口寻优，不称季度利润率惊喜。','parent_formula':'(revenue-oper_cost)/revenue'},
 {'item_id':'EMN55-04','key':'intangible_release','name':'无形资产占用下降','hypothesis':'无形资产占总资产比例下降可能减少估值及减值暴露，但需要实际账户检验。','formula':'-delta_annual(intan_assets/total_assets)','parent':'E53-12 intangible_fragility / EMN51-D4 intangible growth penalty','delta':'检验资产负债表中无形资产占比的年度下降，不等同于当期无形资产少或真实减值事件。','parent_formula':'-intan_assets/total_assets'},
 {'item_id':'EMN55-05','key':'deleveraging','name':'负债率下降','hypothesis':'负债率的年度下降检验偿债风险改善能否转化为相对收益，不把下降直接称为现金偿债。','formula':'-delta_annual(debt_to_assets)','parent':'E53-09 balance_resilience','delta':'同比负债率变化替代静态负债率水平；资产增长也可造成比例下降，不能归因为主动偿债。','parent_formula':'-debt_to_assets'},
]

def features(adapter,decisions):
    specs={'balance_detail':['total_assets','intan_assets'],'income_detail':['revenue','total_revenue','oper_cost'],
           'income':['n_income'],'cashflow':['n_cashflow_act','c_pay_acq_const_fiolta'],'indicator':['debt_to_assets']}
    reports=None
    for name,fields in specs.items():
        table=annual_source(adapter.snapshot,name,fields)
        reports=table if reports is None else reports.merge(table,on=['ts_code','end_date'],how='outer',validate='one_to_one')
    reports=reports.sort_values(['ts_code','end_date']).reset_index(drop=True)
    reports['revenue']=reports.revenue.combine_first(reports.total_revenue)
    reports['visible']=reports[[c for c in reports if c.endswith('_visible')]].max(axis=1)
    lag=reports.groupby('ts_code').shift(1); contiguous=(reports.end_date.dt.year-lag.end_date.dt.year).eq(1)
    a=reports.total_assets.where(reports.total_assets.gt(0)); pa=lag.total_assets.where(lag.total_assets.gt(0))
    s=reports.revenue.where(reports.revenue.gt(0)); ps=lag.revenue.where(lag.revenue.gt(0))
    current={'cash_conversion_change':-(reports.n_income-reports.n_cashflow_act)/a,
             'capex_coverage_change':reports.n_cashflow_act/reports.c_pay_acq_const_fiolta.where(reports.c_pay_acq_const_fiolta.gt(0)),
             'gross_margin_floor':(s-reports.oper_cost)/s,'intangible_release':-reports.intan_assets/a,'deleveraging':-reports.debt_to_assets}
    previous={'cash_conversion_change':-(lag.n_income-lag.n_cashflow_act)/pa,
             'capex_coverage_change':lag.n_cashflow_act/lag.c_pay_acq_const_fiolta.where(lag.c_pay_acq_const_fiolta.gt(0)),
             'gross_margin_floor':(ps-lag.oper_cost)/ps,'intangible_release':-lag.intan_assets/pa,'deleveraging':-lag.debt_to_assets}
    for key in current:
        valid=contiguous&current[key].notna()&previous[key].notna()
        value=np.minimum(current[key],previous[key]) if key=='gross_margin_floor' else current[key]-previous[key]
        reports[key]=value.where(valid).replace([np.inf,-np.inf],np.nan)
        reports['parent_'+key]=current[key].where(reports[key].notna())
    reports['source_ann_date']=pd.concat([reports.visible,lag.visible],axis=1).max(axis=1)
    calendar=adapter.market.calendar
    reports['available_at']=reports.source_ann_date.map(lambda day:calendar[calendar.searchsorted(day,side='right')] if pd.notna(day) and calendar.searchsorted(day,side='right')<len(calendar) else pd.NaT)
    reports=reports.dropna(subset=['available_at']).sort_values(['ts_code','available_at','end_date'])
    reports=reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    original=adapter.snapshot.table('formation_features').copy();original.formation_date=pd.to_datetime(original.formation_date)
    frames=[]
    for day in decisions:
        prior=original.loc[original.formation_date.le(day),'formation_date'].max()
        if pd.isna(prior) or (day-prior).days>10:raise EvidenceError('source','formation source missing')
        group=original[original.formation_date.eq(prior)][['ts_code','industry','circ_mv','adv20','beta120','vol120']].copy()
        group['formation_date']=day;group['feature_snapshot_date']=prior;frames.append(group)
    cols=['ts_code','end_date','source_ann_date','available_at',*current,*['parent_'+k for k in current]]
    formed=pd.merge_asof(pd.concat(frames).sort_values('formation_date'),reports[cols].sort_values('available_at'),by='ts_code',left_on='formation_date',right_on='available_at',direction='backward')
    valid=(formed.formation_date-formed.end_date).dt.days.le(550)
    for key in current:
        formed[key]=formed[key].where(valid);formed['parent_'+key]=formed['parent_'+key].where(valid)
    if (formed.available_at>formed.formation_date).any():raise EvidenceError('timing','future financial pair')
    adapter.features=formed
    adapter.source_events={r['key']:formed[formed[r['key']].notna()][['ts_code','end_date','source_ann_date']].drop_duplicates().to_dict('records') for r in CANDIDATES}

def targets(self,key,direction):
    rows=[];receipts=[]
    for day,group in self.features.groupby('formation_date',sort=True):
        pool=group[group[key].notna()&group[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&group.circ_mv.gt(0)&group.adv20.gt(1e7)].copy()
        pool=pool[pool.groupby('industry').ts_code.transform('size').ge(14)]
        if len(pool)<100:raise EvidenceError('source','insufficient annual source pool',key=key,day=str(day),count=len(pool))
        score_key='parent_'+key if direction==2 else key
        pool['score']=residual_score(pool,pool[score_key]); sign=1 if direction in (0,1,2) else -1
        order=pool.assign(selection=sign*pool.score).sort_values(['selection','ts_code'],ascending=[False,True]);chosen=[];counts={}
        for row in order.itertuples():
            if counts.get(row.industry,0)>=7:continue
            chosen.append(row);counts[row.industry]=counts.get(row.industry,0)+1
            if len(chosen)==50:break
        if len(chosen)!=50:raise EvidenceError('signal','cannot fill fifty industry-capped slots')
        if direction==0:
            x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120});x=(x-x.mean())/x.std().clip(lower=1e-9)
            used={r.ts_code for r in chosen};matches=[]
            for row in chosen:
                choices=pool[pool.industry.eq(row.industry)&~pool.ts_code.isin(used)]
                if choices.empty:raise EvidenceError('signal','no independent matched control')
                distance=(x.loc[choices.index]-x.loc[row.Index]).pow(2).sum(axis=1)
                other=next(pool.loc[[distance.sort_values(kind='stable').index[0]]].itertuples());matches.append(other);used.add(other.ts_code)
            chosen=matches
        for row in chosen:rows.append({'formation_date':day,'ts_code':row.ts_code,'target_weight':.02,'available_at':row.available_at,'industry':row.industry,'feature':getattr(row,score_key),'beta120':row.beta120,'circ_mv':row.circ_mv,'adv20':row.adv20})
        receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':50,'source_ann_max':pool.source_ann_date.max(),'target_gross':1.})
    return pd.DataFrame(rows),{'decisions':pd.DatetimeIndex([r['formation_date'] for r in receipts]),'receipt':pd.DataFrame(receipts)}

def make_adapter():
    prepared=base();adapter=prepared['adapter'];features(adapter,prepared['details']['decisions'])
    adapter.targets=types.MethodType(targets,adapter);adapter.keys=[r['key'] for r in CANDIDATES]
    adapter.specs=[Experiment(item_id=r['item_id'],lane=LANE,round_number=55,mechanism=r['name'],hypothesis=r['hypothesis'],
        falsifier='Fails real Base +1pp CAGR/+0.1 Sharpe without worse volatility/drawdown, cost/delay, controls, exposure or significance; no future confirmation.',formula=r['formula'],formula_key=LANE+':r8_'+r['key']+':v1',
        sources=('balance_detail','income_detail','income','cashflow','indicator','formation_features'),timing='Max announcement of two annual report states plus next exchange session; formation 23:59, raw open T+1.',
        universe='PIT mainboard fifty names, max seven per industry; same availability mask for direct parent; real research Base keeps original all-board targets.',
        comparison='501 sessions, CNY1m independently funded; seven native roles + direct-parent normal + three real EMN42 Base scenarios, 10bps/min5 plus tax, ADV1%, native board units.',
        historical_delta=r['parent']+'; '+r['delta'],holding_sessions=20,minimum_effect=.01,max_volatility_increment=0,max_drawdown_increment=0) for r in CANDIDATES]
    adapter.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    adapter.account_jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),('parent','parent',1.,1,False),('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False)]
    adapter.research_policy={'scope':'Five different financial variants, no novel mother-mechanism claim. Freeze all before returns; first candidate reviewed before remaining execution.','source_vintage':'retained versions; no fresh confirmation','cohort':WINDOW,'parent_comparator':'Parent formula projected into identical current 50-slot universe/mask; not old E53 10-slot account.','provider_ref':session.reference(Path(__file__)),'multiplicity':'5-candidate family, Bonferroni 5*p at early review; final Holm reported separately; no power calculation.'}
    return adapter

def prepare_design():
    l=ledger()
    scope='五个不同财务机制的固定变体：利润现金含量改善、投资现金覆盖改善、两年毛利率底线、无形资产占用下降、负债率下降；100万元/501同会话/25形成日，8原生角色及3真实Base情景，至少5候选全部复盘；首项先复盘，其余后执行。历史变体与暴露窗口不取得替代资格。'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('source_and_design'):
        adapter=make_adapter();cards={};coverage={}
        refs=[session.reference(p) for p in sorted(OUT.glob('search-*.json'))]+[session.reference(OUT/'history-originals-read.json')]
        for row in CANDIDATES:
            key=row['key'];valid=adapter.features[adapter.features[key].notna()]
            events=adapter.source_events[key]
            coverage[row['item_id']]={'formations':valid.formation_date.nunique(),'min_nonnull':int(valid.groupby('formation_date').size().min()),'company_annual_pair_releases':len(events),'event_unit':'Unique company/fiscal-year/max announcement-date of the financial pair actually available in the formation grid; correlated raw source releases, not independent interventions or power.'}
            cards[row['item_id']]={'parent_mechanism':row['parent'],'history_refs':refs,'source_status':'available','coverage':str(coverage[row['item_id']]),'publication_frequency':'Annual company reports; 25 holding formations are not 25 releases.','effective_events':len(events),'event_unit':coverage[row['item_id']]['event_unit'],'vintage_status':'conditional','question':row['hypothesis'],'decision':'proceed_historical','reason':row['delta']+' Different fixed financial definition, legacy exact closures remain closed.','next_step':'Freeze all five then first complete comparison and review before later candidates; keep all failures.','classification':'variant'}
            folder=REPORT/'candidates'/row['item_id'];folder.mkdir(parents=True,exist_ok=True)
            (folder/'plan.md').write_text('# '+row['item_id']+' '+row['name']+'\n\n'+row['hypothesis']+'\n\n公式：`'+row['formula']+'`；直接父公式：`'+row['parent_formula']+'`。\n\n历史分类 variant：'+row['parent']+'。'+row['delta']+'\n\n'+scope+'\n',encoding='utf8')
        store=__import__('quant_research.adapters.storage',fromlist=['RunStore']).RunStore(OUT)
        store.freeze('designs.json',[e.to_dict() for e in adapter.specs]);store.freeze('feasibility.json',cards)
        store.freeze('source-events.json',adapter.source_events);store.freeze('source-preflight.json',{'identities':adapter.sources,'coverage':coverage,'returns_inspected':False,'provider_ref':session.reference(Path(__file__))})
        print(coverage)

def run(limit):
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('candidate_execution',requested_limit=limit):
        adapter=make_adapter();result=run_campaign(adapter,OUT/'campaign',limit=limit,feasibility=read_json(OUT/'feasibility.json'))
        print({'completed':len(result)})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);p.add_argument('--limit',type=int,default=5);a=p.parse_args()
    prepare_design() if a.action=='prepare' else run(a.limit)
