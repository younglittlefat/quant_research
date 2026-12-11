"""EMN56 fixed economic hypotheses on the native funded stock account."""
import argparse
import types
import numpy as np
import pandas as pd
from common import *
from quant_research.core.experiment import Experiment, EvidenceError
from quant_research.lanes.stocks import annual_source, residual_score
from quant_research.runner import run_campaign

CANDIDATES = [
 {'item_id':'EMN56-01','key':'net_cash_yield','name':'投资后现金估值','slot':'historical_improvement','classification':'variant',
  'hypothesis':'经营现金扣除购建长期资产现金支出后，再与流通市值比较，检验低估值是否被投资需求吞噬。',
  'formula':'(n_cashflow_act-c_pay_acq_const_fiolta)/(circ_mv*10000)',
  'parent_formula':'n_cashflow_act/(circ_mv*10000)','parent':'E53-14 cash_distribution; E53-13 self_funded_capex',
  'delta':'E53-14原文指出现金未扣投资。按实际资本支出现金扣除，而非EMN55覆盖比同比；它仍非股权自由现金流，因为没有分离维持性投资、净借款及归母份额。',
  'falsifier':'若扣投资后不能胜同池CFO收益率且无风险收益改善，则该现金桥接实现被削弱；不否定所有现金价值。',
  'source_kind':'annual','needed':['n_cashflow_act','c_pay_acq_const_fiolta']},
 {'item_id':'EMN56-02','key':'solvent_tangible','name':'盈利现金约束的低无形资产','slot':'historical_improvement','classification':'variant',
  'hypothesis':'低无形资产可能选到亏损重资产公司；先要求合并利润和经营现金均为正，再检验低无形资产选择的组合价值。',
  'formula':'-intan_assets/total_assets, invest only n_income>0 and n_cashflow_act>0',
  'parent_formula':'-intan_assets/total_assets without the profitability/cash eligibility gate','parent':'E53-12 intangible_fragility; EMN55-04',
  'delta':'收益前盈利与现金符号约束是资产池改变，非追认历史赢家。直接父保留同源非缺值池但去掉经济筛选，匹配/反向使用通过筛选池。',
  'falsifier':'若盈利现金筛选未改善直接父风险收益，则不能以规避困境解释收益；筛选改变池与残差分布，不能声称纯无形资产信息。',
  'source_kind':'annual','needed':['intan_assets','total_assets','n_income','n_cashflow_act']},
 {'item_id':'EMN56-03','key':'persistent_momentum','name':'分散路径动量','slot':'independent_exploration','classification':'variant',
  'hypothesis':'相同中期涨幅中，由较多同向交易日形成的趋势比少数跳涨更可能体现渐进信息吸收。',
  'formula':'expm1(sum(log(close/pre_close)[t-119:t-20])) * abs(mean(sign(log(close/pre_close))[t-119:t-20]))',
  'parent_formula':'expm1(sum(log(close/pre_close)[t-119:t-20]))','parent':'EMN52D-08 momentum; EMN09 technical path family',
  'delta':'保留120减20的中期窗口，加入已发生路径正负日差的幅度；不是调窗口。它是已知动量家族内独立选题，不宣称新母机制；父为相同返回链定义的端点动量。',
  'falsifier':'若路径加权不胜端点动量或风险更差，否定本持续性实现；不能据参数不同认为有新alpha。',
  'source_kind':'price','needed':[]},
 {'item_id':'EMN56-04','key':'overnight_absorption','name':'隔夜压力后的日内承接','slot':'independent_exploration','classification':'variant',
  'hypothesis':'20日隔夜价格压力若由同段日内上涨承接，可能反映暂时卖压而非持续基本面恶化。',
  'formula':'-sum20(log(open/pre_close)), eligible only sum20(log(close/open))>0',
  'parent_formula':'-sum20(log(open/pre_close)) without intraday sign eligibility','parent':'independent session-decomposition exploration; EMN52D-09 is volume reversal, not this formula',
  'delta':'用原始开盘/除权昨收和收盘/开盘分解交易时段；无成交额权重、无5/60到20/120窗口替换。历史查询有界，未证明首创。父控制去掉日内承接筛选，匹配/反向保留筛选。',
  'falsifier':'若承接条件不胜无条件隔夜反转或成本/风险恶化，则未支持暂时压力吸收；20日历史模式并不保证当日开盘成交。',
  'source_kind':'price','needed':[]},
 {'item_id':'EMN56-05','key':'customer_receivable_bridge','name':'客户融资覆盖应收','slot':'flexible','classification':'variant',
  'hypothesis':'客户预付融资与客户欠款应联合看；按收入衡量的净客户融资高，可能减少外部营运资本需求。',
  'formula':'(coalesce(contract_liab,adv_receipts)-accounts_receiv)/revenue',
  'parent_formula':'-accounts_receiv/revenue','parent':'E53-01 receivables_quality; E53-03 customer_funding; EMN51-C3; EMN54-01',
  'delta':'客户融资减应收的当年收入标准化桥，不是总营运资本同比释放，也不是预收天数变化与CFO拼分；父为去客户融资的同单位应收负担。',
  'falsifier':'若增加客户融资端未胜纯应收负担，或高值只是行业/困境暴露，则本客户侧桥不支持净收益改善。',
  'source_kind':'annual','needed':['contract_liab','adv_receipts','accounts_receiv','revenue']}
]

def usable_financial_mask(f):
    age=(f.formation_date-f.end_date).dt.days
    return age.between(0,550) & f.available_at.notna() & f.available_at.le(f.formation_date)

def price_statistics(close, pre_close, opening):
    valid=close.gt(0)&pre_close.gt(0)&opening.gt(0)
    logret=np.log(close/pre_close).where(valid).replace([np.inf,-np.inf],np.nan)
    overnight=np.log(opening/pre_close).where(valid).replace([np.inf,-np.inf],np.nan)
    intraday=np.log(close/opening).where(valid).replace([np.inf,-np.inf],np.nan)
    endpoint=np.expm1(logret.shift(20).rolling(100,min_periods=100).sum())
    persistence=np.sign(logret).shift(20).rolling(100,min_periods=100).mean().abs()
    return {'persistent_momentum':endpoint*persistence,'parent_persistent_momentum':endpoint,
            'overnight_absorption':-overnight.rolling(20,min_periods=20).sum(),
            'parent_overnight_absorption':-overnight.rolling(20,min_periods=20).sum(),
            'intraday20':intraday.rolling(20,min_periods=20).sum()}

def features(adapter,decisions):
    specs={'balance_detail':['total_assets','intan_assets','accounts_receiv','contract_liab','adv_receipts'],
           'income_detail':['revenue','total_revenue'],'income':['n_income'],
           'cashflow':['n_cashflow_act','c_pay_acq_const_fiolta']}
    reports=None
    for name,fields in specs.items():
        t=annual_source(adapter.snapshot,name,fields)
        reports=t if reports is None else reports.merge(t,on=['ts_code','end_date'],how='outer',validate='one_to_one')
    reports['revenue']=reports.revenue.combine_first(reports.total_revenue)
    reports['customer']=reports.contract_liab.combine_first(reports.adv_receipts)
    reports['source_ann_date']=reports[[c for c in reports if c.endswith('_visible')]].max(axis=1)
    cal=adapter.market.calendar;idx=cal.searchsorted(reports.source_ann_date.to_numpy(),side='right')
    reports['available_at']=pd.to_datetime([cal[i] if i<len(cal) else pd.NaT for i in idx])
    reports=reports.dropna(subset=['available_at']).sort_values(['ts_code','available_at','end_date'])
    reports=reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    original=adapter.snapshot.table('formation_features').copy();original.formation_date=pd.to_datetime(original.formation_date)
    frames=[]
    for day in decisions:
        prior=original.loc[original.formation_date.le(day),'formation_date'].max()
        if pd.isna(prior) or (day-prior).days>10:raise EvidenceError('source','formation source missing')
        g=original[original.formation_date.eq(prior)][['ts_code','industry','circ_mv','adv20','beta120','vol120']].copy()
        g['formation_date']=day;g['feature_snapshot_date']=prior;frames.append(g)
    f=pd.merge_asof(pd.concat(frames).sort_values('formation_date'),reports.sort_values('available_at'),by='ts_code',left_on='formation_date',right_on='available_at',direction='backward')
    legal=usable_financial_mask(f)
    # Mask raw and derived financial inputs before any selection or rank, including parent/reverse/control.
    for c in ['total_assets','intan_assets','accounts_receiv','customer','revenue','n_income','n_cashflow_act','c_pay_acq_const_fiolta']:
        f[c]=pd.to_numeric(f[c],errors='coerce').where(legal).replace([np.inf,-np.inf],np.nan)
    a=f.total_assets.where(f.total_assets.gt(0));rev=f.revenue.where(f.revenue.gt(0));mv=f.circ_mv.where(f.circ_mv.gt(0))*10000
    f['net_cash_yield']=(f.n_cashflow_act-f.c_pay_acq_const_fiolta.where(f.c_pay_acq_const_fiolta.ge(0)))/mv
    f['parent_net_cash_yield']=(f.n_cashflow_act/mv).where(f.net_cash_yield.notna())
    f['solvent_tangible']=(-f.intan_assets.where(f.intan_assets.ge(0))/a).where(f.n_income.notna()&f.n_cashflow_act.notna())
    f['parent_solvent_tangible']=f.solvent_tangible
    f['customer_receivable_bridge']=(f.customer.where(f.customer.ge(0))-f.accounts_receiv.where(f.accounts_receiv.ge(0)))/rev
    f['parent_customer_receivable_bridge']=(-f.accounts_receiv/rev).where(f.customer_receivable_bridge.notna())
    market=adapter.market
    close=pd.DataFrame(market.arrays['close'],index=cal,columns=market.codes)
    previous=pd.DataFrame(market.arrays['pre_close'],index=cal,columns=market.codes)
    opening=pd.DataFrame(market.arrays['open'],index=cal,columns=market.codes)
    price=price_statistics(close,previous,opening)
    for key,frame in price.items():
        # exact formation-session closing information, known before 23:59 and raw-open T+1
        f[key]=[frame.at[d,c] if c in frame.columns else np.nan for d,c in zip(f.formation_date,f.ts_code)]
    f.replace([np.inf,-np.inf],np.nan,inplace=True)
    adapter.features=f
    adapter.source_events={}
    for row in CANDIDATES:
        v=f[f[row['key']].notna()&f['parent_'+row['key']].notna()]
        cols=['ts_code','end_date','source_ann_date'] if row['source_kind']=='annual' else ['ts_code','formation_date']
        adapter.source_events[row['key']]=v[cols].drop_duplicates().to_dict('records')
    return f

def pool_for(group,key,direction):
    required=[key,'parent_'+key,'circ_mv','adv20','beta120','vol120']
    pool=group[group[required].notna().all(axis=1)&group.circ_mv.gt(0)&group.adv20.gt(1e7)&group.industry.notna()].copy()
    if direction!=2:
        if key=='solvent_tangible':pool=pool[pool.n_income.gt(0)&pool.n_cashflow_act.gt(0)]
        if key=='overnight_absorption':pool=pool[pool.intraday20.gt(0)]
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(2)].copy()
    if len(pool)<100:raise EvidenceError('source','insufficient legal source pool',key=key,count=len(pool))
    return pool

def targets(self,key,direction):
    rows=[];receipts=[]
    for day,group in self.features.groupby('formation_date',sort=True):
        pool=pool_for(group,key,direction);score_key='parent_'+key if direction==2 else key
        slot_limits=(pool.groupby('industry').size()//2).clip(upper=7).to_dict()
        pool['score']=residual_score(pool,pool[score_key]);sign=-1 if direction==-1 else 1
        order=pool.assign(selection=sign*pool.score).sort_values(['selection','ts_code'],ascending=[False,True]);chosen=[];counts={}
        for row in order.itertuples():
            if counts.get(row.industry,0)>=slot_limits[row.industry]:continue
            chosen.append(row);counts[row.industry]=counts.get(row.industry,0)+1
            if len(chosen)==50:break
        if len(chosen)!=50:raise EvidenceError('signal','cannot fill fifty industry-capped slots')
        if direction==0:
            x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120});x=(x-x.mean())/x.std().clip(lower=1e-9)
            used={r.ts_code for r in chosen};matches=[]
            for row in chosen:
                choices=pool[pool.industry.eq(row.industry)&~pool.ts_code.isin(used)]
                if choices.empty:raise EvidenceError('signal','no independent matched control')
                dist=(x.loc[choices.index]-x.loc[row.Index]).pow(2).sum(axis=1)
                other=next(pool.loc[[dist.sort_values(kind='stable').index[0]]].itertuples());matches.append(other);used.add(other.ts_code)
            chosen=matches
        financial=next(r for r in CANDIDATES if r['key']==key)['source_kind']=='annual'
        for r in chosen:
            rows.append({'formation_date':day,'ts_code':r.ts_code,'target_weight':.02,'available_at':r.available_at if financial else day,'industry':r.industry,'feature':getattr(r,score_key),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
        receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':50,'source_ann_max':pool.source_ann_date.max() if financial else day,'target_gross':1.})
    return pd.DataFrame(rows),{'decisions':pd.DatetimeIndex([r['formation_date'] for r in receipts]),'receipt':pd.DataFrame(receipts),
        'implementation':{'version':2,'signal_start':str(pd.Timestamp(receipts[0]['formation_date']).date()),'required_instruments':[],'participation':{}}}

def make_adapter():
    p=base();a=p['adapter'];features(a,p['details']['decisions']);a.targets=types.MethodType(targets,a)
    a.keys=[r['key'] for r in CANDIDATES]
    a.specs=[Experiment(item_id=r['item_id'],lane=LANE,round_number=56,mechanism=r['name'],hypothesis=r['hypothesis'],
        falsifier=r['falsifier']+' Original real-Base return/risk/cost/control/capacity/significance and prospective gates remain unchanged.',
        formula=r['formula'],formula_key=LANE+':emn56_'+r['key']+':v1',sources=('balance_detail','income_detail','income','cashflow','formation_features','quotes','quote_supplement'),
        timing='Financial max announcement plus next session; fiscal age 0..550 days. Prices exact formation close, 100 sessions ending t-20 or 20 current sessions. All signals 23:59; raw open T+1.',
        universe='PIT mainboard source cohort; 50 names/2%/max7 per industry; selected profitability/intraday gate removed only for declared parent control; original all-board Base preserved.',
        comparison='CNY1m empty start, 501 sessions; candidate/matched/reverse/parent + cost2/delay2 controls and 3 true EMN42 Base scenarios.',
        historical_delta=r['parent']+'; '+r['delta'],holding_sessions=20,minimum_effect=.01,max_volatility_increment=0,max_drawdown_increment=0) for r in CANDIDATES]
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.account_jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),('parent','parent',1.,1,False),('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False)]
    a.research_policy={'scope':'2 history improvements +2 independent economic explorations +1 flexible; exploration means selection origin, not mother-mechanism novelty. No source/threshold retuning after returns.',
        'source_vintage':'retained snapshots, historically exposed window; no fresh confirmation','cohort':WINDOW,'parent_comparator':'Frozen necessary parent/simple controls; ordinary direct comparisons use identical source availability; gated items change admissible economic pool explicitly.',
        'provider_ref':session.reference(Path(__file__)),'private_dependencies':[session.reference(Path(__file__).with_name('common.py'))],
        'multiplicity':'5 fixed hypotheses, early Bonferroni 5*p and final Holm; significance only, no power computed.',
        'empty_required_instruments_reason':'Cross-sectional stock selection has no mandatory named stock; realized full 50-slot target and holdings audited; no ETF or single-security sleeve claimed.'}
    return a

def design():
    l=ledger();scope='2已有改进(投资后现金估值、盈利现金条件低无形资产)+2独立探索(路径持续性、隔夜压力/日内承接)+1灵活客户融资桥；至少5个不同完整比较，全部实际账户/失败逐项复盘；第一项先复盘，原EMN42 Base、100万元、501会话、原科学门不变。'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('source_feasibility_and_design'):
        a=make_adapter();cards={};coverage={}
        refs=[session.reference(p) for p in sorted(OUT.glob('search-*.json'))]+[session.reference(OUT/'history-originals-read-v2.json'),session.reference(OUT/'history-selected-originals.json'),session.reference(OUT/'source-probe.json')]
        for r in CANDIDATES:
            key=r['key'];v=a.features[a.features[key].notna()]
            counts=[len(pool_for(g,key,d)) for _,g in a.features.groupby('formation_date') for d in [1,2]]
            events=a.source_events[key]
            unit='unique company/fiscal-period/actual maximum source announcement' if r['source_kind']=='annual' else 'unique company/formation-session price-path observation with complete fixed lookback; overlapping paths are not independent events'
            coverage[r['item_id']]={'formations':int(v.formation_date.nunique()),'minimum_eligible_pool':min(counts),'source_observations':len(events),'event_unit':unit,'nonnull_rows':len(v),
                'window':'financial latest same-year report age 0..550; momentum 100 complete observations t-119..t-20; overnight/intraday 20 complete observations t-19..t',
                'units':'financial CNY; circ_mv 10000 CNY; all return logs dimensionless; percent signs never confused with fractions',
                'missing_policy':'NaN or nonfinite excluded before rank for every role; no zero-fill, no backfill, positive denominators; economic sign filters are explicit mechanisms.'}
            cards[r['item_id']]={'parent_mechanism':r['parent'],'history_refs':refs,'source_status':'available','coverage':str(coverage[r['item_id']]),'publication_frequency':'Annual reports or observed exchange-session bars as declared','effective_events':len(events),'event_unit':unit,'vintage_status':'conditional','question':r['hypothesis'],'decision':'proceed_historical','reason':r['delta'],'next_step':'Frozen family; execute one comparison then immediate economic review before next; no parameter search','classification':r['classification'],'selection_slot':r['slot'],'history_application':r['delta'],'falsifier':r['falsifier']}
            folder=REPORT/'candidates'/r['item_id'];folder.mkdir(parents=True,exist_ok=True)
            path=folder/'plan.md';assert not path.exists()
            path.write_text('# '+r['item_id']+' '+r['name']+'\n\n'+r['hypothesis']+'\n\n'+r['slot']+' / '+r['classification']+'。公式 `'+r['formula']+'`；必要父/去机制控制 `'+r['parent_formula']+'`。\n\n'+r['delta']+'\n\n'+r['falsifier']+'\n\n'+scope+'\n\n'+str(coverage[r['item_id']])+'\n',encoding='utf8')
        freeze(OUT/'designs.json',[e.to_dict() for e in a.specs]);freeze(OUT/'feasibility.json',cards);freeze(OUT/'source-events.json',a.source_events)
        freeze(OUT/'source-preflight.json',{'identities':a.sources,'coverage':coverage,'returns_inspected':False,'targets_inspected':False,'provider_ref':session.reference(Path(__file__))})
        print(coverage)

def run(limit):
    l=ledger()
    for r in CANDIDATES[:max(0,limit-1)]:
        if not (REPORT/'candidates'/r['item_id']/'economic-review.json').exists():raise RuntimeError('previous economic review required')
    with session.session_scope(l) as timer,timer.stage('candidate_execution',requested_limit=limit):
        l.preflight();a=make_adapter();result=run_campaign(a,OUT/'campaign_repair1',limit=limit,feasibility=read_json(OUT/'feasibility_v4.json'))
        print({'completed':len(result)})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['design','run']);parser.add_argument('--limit',type=int,default=1);args=parser.parse_args()
    design() if args.action=='design' else run(args.limit)
