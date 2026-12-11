"""Five preregistered annual operating-change candidates, native EMN delivery."""
from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment,EvidenceError
from quant_research.core.evaluation import paired_metrics,block_evidence,holm
from quant_research.lanes.stocks import annual_source,residual_score
from quant_research.runner import run_campaign
from provider import prepare as base_prepare,WINDOW

ROOT=Path(__file__).resolve().parents[3]
SETUP=ROOT/'artifacts/research-sessions/round6-emn'
LANE='equity_market_neutral'
CANDIDATES=[
 {'item_id':'EMN54-01','key':'working_capital_release','name':'经营周转资金释放',
  'hypothesis':'应收、存货扣除经营融资后的资产占用下降，表示经营现金循环改善，可能优于只看某一项资产比例。',
  'formula':'-delta_annual((accounts_receiv+inventories-payables-customer_funding)/total_assets)',
  'parent':'EMN51-C1/C2/C3 and E53 supplier/customer/inventory level factors',
  'delta':'Combines the actual net operating funding requirement and its annual change; not an isolated receivables/inventory-days veto or static supplier/customer level.'},
 {'item_id':'EMN54-02','key':'capacity_monetization','name':'固定产能变现改善',
  'hypothesis':'固定资产与在建工程所支撑的收入周转提升，反映已有产能开始兑现，而不是仅看扩产规模。',
  'formula':'delta_annual(revenue/(fix_assets+cip))',
  'parent':'E53 construction_execution and asset_productivity',
  'delta':'Measures annual realization of fixed/capital-work-in-progress capacity, not current CIP ratio or sales/total-assets level.'},
 {'item_id':'EMN54-03','key':'operating_scalability','name':'经营增量利润兑现',
  'hypothesis':'扣除按上年利润率自然增长应得利润后，新增营业利润代表经营效率兑现。',
  'formula':'(delta_annual(operate_profit)-delta_annual(revenue)*lag1(operate_profit/revenue))/lag1(total_assets)',
  'parent':'EMN51-A3 operating_margin_surprise and E53 overhead_discipline',
  'delta':'Annual incremental profit in CNY relative to the previously funded asset base, after expected constant-margin growth; no quarterly surprise standardization or event-decay retuning.'},
 {'item_id':'EMN54-04','key':'shareholder_capture_change','name':'归母利润份额改善',
  'hypothesis':'少数股东分走的盈利比例下降，使普通股东实际获得的盈利份额改善。',
  'formula':'delta_annual(n_income_attr_p/n_income), both years n_income>1e6',
  'parent':'E53 minority_leakage',
  'delta':'Tests change in ownership capture between two disclosed fiscal years; the closed level-ratio design and its historical failure remain unchanged.'},
 {'item_id':'EMN54-05','key':'lagged_research_payoff','name':'前期研发的利润兑现',
  'hypothesis':'上年研发投入在本年转化为新增营业利润，可能比当前投入比例更接近研发商业化。',
  'formula':'delta_annual(operate_profit)/lag1(rd_exp), lagged rd_exp>0',
  'parent':'E53 research_productivity and EMN05 intangible/innovation family',
  'delta':'Matches this year incremental operating profit with prior-year disclosed R&D; not current R&D/sales multiplied by current margin.'},
]


def task_paths():
    ledger=MySQLResearchLedger(LANE,workspace=ROOT)
    body,_,_=session.load_session(ledger)
    return ledger,body,ROOT/'artifacts/research-sessions'/body['run_id']


def add_features(adapter, decisions):
    specs={
      'balance_detail':['total_assets','accounts_receiv','inventories','contract_liab','adv_receipts','acct_payable','accounts_pay','fix_assets','cip'],
      'income_detail':['revenue','total_revenue','operate_profit','n_income_attr_p','rd_exp'],
      'income':['n_income'],
    }
    reports=None
    for name,fields in specs.items():
        table=annual_source(adapter.snapshot,name,fields)
        reports=table if reports is None else reports.merge(table,on=['ts_code','end_date'],how='outer',validate='one_to_one')
    reports=reports.sort_values(['ts_code','end_date']).reset_index(drop=True)
    reports['revenue']=reports.revenue.combine_first(reports.total_revenue)
    reports['payables']=reports.acct_payable.combine_first(reports.accounts_pay)
    reports['customer_funding']=reports.contract_liab.combine_first(reports.adv_receipts)
    reports['visible']=reports[[c for c in reports if c.endswith('_visible')]].max(axis=1)
    lag=reports.groupby('ts_code').shift(1)
    contiguous=(reports.end_date.dt.year-lag.end_date.dt.year).eq(1)
    assets=reports.total_assets.where(reports.total_assets.gt(0));prior_assets=lag.total_assets.where(lag.total_assets.gt(0))
    sales=reports.revenue.where(reports.revenue.gt(0));prior_sales=lag.revenue.where(lag.revenue.gt(0))
    nwc=(reports.accounts_receiv+reports.inventories-reports.payables-reports.customer_funding)/assets
    prior_nwc=(lag.accounts_receiv+lag.inventories-lag.payables-lag.customer_funding)/prior_assets
    capacity=(reports.fix_assets+reports.cip).where(lambda v:v>0)
    prior_capacity=(lag.fix_assets+lag.cip).where(lambda v:v>0)
    values={
      'working_capital_release':-(nwc-prior_nwc),
      'capacity_monetization':sales/capacity-prior_sales/prior_capacity,
      'operating_scalability':(reports.operate_profit-lag.operate_profit-(sales-prior_sales)*lag.operate_profit/prior_sales)/prior_assets,
      'shareholder_capture_change':reports.n_income_attr_p/reports.n_income.where(reports.n_income>1e6)-lag.n_income_attr_p/lag.n_income.where(lag.n_income>1e6),
      'lagged_research_payoff':(reports.operate_profit-lag.operate_profit)/lag.rd_exp.where(lag.rd_exp>0),
    }
    for key,value in values.items():reports[key]=value.where(contiguous).replace([np.inf,-np.inf],np.nan)
    reports['source_ann_date']=pd.concat([reports.visible,lag.visible],axis=1).max(axis=1)
    calendar=adapter.market.calendar
    reports['available_at']=reports.source_ann_date.map(lambda day:calendar[calendar.searchsorted(day,side='right')] if pd.notna(day) and calendar.searchsorted(day,side='right')<len(calendar) else pd.NaT)
    reports=reports.dropna(subset=['available_at']).sort_values(['ts_code','available_at','end_date'])
    reports=reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    feature=adapter.snapshot.table('formation_features').copy()
    feature.formation_date=pd.to_datetime(feature.formation_date)
    frames=[]
    for day in decisions:
        previous=feature.loc[feature.formation_date.le(day),'formation_date'].max()
        if pd.isna(previous) or (day-previous).days>10:
            raise EvidenceError('source','no recent original formation snapshot',day=str(day))
        group=feature[feature.formation_date.eq(previous)][['ts_code','industry','circ_mv','adv20','beta120','vol120']].copy()
        group['formation_date']=day;group['feature_snapshot_date']=previous;frames.append(group)
    formed=pd.concat(frames,ignore_index=True)
    cols=['ts_code','end_date','source_ann_date','available_at',*[r['key'] for r in CANDIDATES]]
    formed=pd.merge_asof(formed.sort_values('formation_date'),reports[cols].sort_values('available_at'),
        by='ts_code',left_on='formation_date',right_on='available_at',direction='backward')
    valid=(formed.formation_date-formed.end_date).dt.days.le(550)
    for row in CANDIDATES:formed[row['key']]=formed[row['key']].where(valid)
    if (formed.available_at>formed.formation_date).any():raise EvidenceError('timing','annual pair became visible after decision')
    adapter.features=formed


def candidate_targets(self,key,direction):
    rows=[];receipts=[]
    for day,group in self.features.groupby('formation_date',sort=True):
        pool=group[group[key].notna()&group[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&group.circ_mv.gt(0)&group.adv20.gt(1e7)].copy()
        pool=pool[pool.groupby('industry').ts_code.transform('size').ge(14)]
        if len(pool)<100:raise EvidenceError('source','insufficient complete annual source pool',key=key,day=str(day),count=len(pool))
        pool['score']=residual_score(pool,pool[key])
        order=pool.assign(selection=(direction or 1)*pool.score).sort_values(['selection','ts_code'],ascending=[False,True])
        chosen=[];counts={}
        for row in order.itertuples():
            if counts.get(row.industry,0)>=7:continue
            chosen.append(row);counts[row.industry]=counts.get(row.industry,0)+1
            if len(chosen)==50:break
        if len(chosen)!=50:raise EvidenceError('signal','cannot fill fifty slots within industry cap',key=key,day=str(day))
        if direction==0:
            x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120},index=pool.index)
            x=(x-x.mean())/x.std().clip(lower=1e-9)
            used={row.ts_code for row in chosen};matches=[]
            for row in chosen:
                choices=pool[pool.industry.eq(row.industry)&~pool.ts_code.isin(used)]
                if choices.empty:raise EvidenceError('signal','no independent matched control',key=key,day=str(day))
                distance=(x.loc[choices.index]-x.loc[row.Index]).pow(2).sum(axis=1)
                other=next(pool.loc[[distance.sort_values(kind='stable').index[0]]].itertuples())
                matches.append(other);used.add(other.ts_code)
            chosen=matches
        for row in chosen:
            rows.append({'formation_date':day,'ts_code':row.ts_code,'target_weight':.02,'available_at':row.available_at,
                'industry':row.industry,'feature':getattr(row,key),'beta120':row.beta120,'circ_mv':row.circ_mv,'adv20':row.adv20})
        receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':50,'source_ann_max':pool.source_ann_date.max(),'target_gross':1.})
    return pd.DataFrame(rows),{'decisions':pd.DatetimeIndex([r['formation_date'] for r in receipts]),'receipt':pd.DataFrame(receipts)}


def make_adapter():
    import types
    prepared=base_prepare(read_json(SETUP/'base-reconstruction-request.json'));adapter=prepared['adapter']
    add_features(adapter,prepared['details']['decisions'])
    adapter.targets=types.MethodType(candidate_targets,adapter)
    adapter.keys=[r['key'] for r in CANDIDATES]
    adapter.specs=[Experiment(item_id=r['item_id'],lane=LANE,round_number=54,mechanism=r['name'],hypothesis=r['hypothesis'],
        falsifier='Fails +1pp CAGR/+0.1 Sharpe without higher vol/drawdown, cost/T+2/control, exposure or capacity gates; historical window cannot confirm deployment.',
        formula=r['formula'],formula_key=LANE+':r6_'+r['key']+':v1',sources=('balance_detail','income_detail','income','formation_features'),
        timing='Both annual reports max announcement date plus one exchange session, formation 23:59; next raw open 09:30.',
        universe='Retained PIT mainboard formation membership, prior available five-session feature snapshot, fifty names max seven per industry; original full-board frontier is a distinct research Base.',
        comparison='501 same sessions, one million CNY independent empty accounts, native board-aware units/50slots/10bps commission plus tax/min5/ADV1%; normal,cost2x,T+2,matched and reverse plus exact EMN42 Base.',
        historical_delta=r['parent']+'; '+r['delta'],holding_sessions=20,minimum_effect=.01,max_volatility_increment=0,max_drawdown_increment=0)
        for r in CANDIDATES]
    adapter.research_policy={'scope':'Five distinct variants of different economic parent mechanisms; no claim of five new mother mechanisms; fixed formulas, no parameter search.',
        'history_coverage':'177 legacy runs; bounded search incomplete (two external original gaps); prior exact closed designs not rerun',
        'vintage':'Retained financial versions, max announcement plus next session; source-vintage limitation prohibits confirmation',
        'cohort':WINDOW,'candidate_script_ref':session.reference(Path(__file__))}
    return adapter


def prepare():
    _,_,out=task_paths();adapter=make_adapter();cards={};checks={}
    history=[session.reference(SETUP/'direction-search-accrual.json'),session.reference(SETUP/'direction-search-inventory.json'),
        session.reference(SETUP/'direction-search-asset_growth.json'),session.reference(SETUP/'direction-search-RandD.json'),
        session.reference(SETUP/'history/EMN51-research-item-contracts.json')]
    for row in CANDIDATES:
        target,details=adapter.targets(row['key'],1);check=adapter.preflight(target,details)
        checks[row['item_id']]={'formations':len(details['decisions']),'min_qualified':int(details['receipt'].source_qualified.min()),'rows':len(target),'preflight':check}
        cards[row['item_id']]={'parent_mechanism':row['parent'],'history_refs':history,'source_status':'available',
            'coverage':f"25 actual formations; minimum source pool {checks[row['item_id']]['min_qualified']}; two contiguous annual reports, no future values or zero fill.",
            'publication_frequency':'Annual disclosures; 25 portfolio formations are not 25 independent information releases.',
            'effective_events':25,'vintage_status':'conditional','question':row['hypothesis'],'decision':'proceed_historical',
            'reason':row['delta']+' This is a new frozen variant, not reopening the exact old formula or declaring novel mother mechanism.',
            'next_step':'Complete all seven native roles plus three real Base scenarios; review every result; retain scientific failures.',
            'classification':'variant'}
    write_json(out/'designs.json',[r.to_dict() for r in adapter.specs]);write_json(out/'feasibility.json',cards)
    write_json(out/'source-preflight.json',{'source_identities':adapter.sources,'cohort':WINDOW,'returns_inspected':False,'candidates':checks})
    print(json.dumps({k:{a:v for a,v in row.items() if a!='preflight'} for k,row in checks.items()}))


def run():
    ledger,_,out=task_paths();adapter=make_adapter()
    with session.session_scope(ledger):
        results=run_campaign(adapter,out/'campaign',feasibility=read_json(out/'feasibility.json'))
    print(json.dumps({'completed':len(results)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','run']);args=parser.parse_args()
    {'prepare':prepare,'run':run}[args.action]()
