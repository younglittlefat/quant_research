"""FSTA09: frozen five-item descriptive study, original economic and accounting model."""
from pathlib import Path
from types import MethodType
import argparse
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch, wide, membership_map
from quant_research.runner import run_campaign

RUN = 'research-0569e0df063a4635a2c1510dca665e11'
LANE = 'financial_sector_tactical_allocation'
ROOT = Path(__file__).resolve().parents[3]
ART = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
SNAP = Path('D:/git/quant-research/artifacts/research-inputs/round5')
CAMPAIGN = ART/'campaign'
ref = session.reference
CANDIDATES = [
 dict(item_id='FSTA09-01', key='residual_downside_semideviation', name='公司特有下行半偏差',
      slot='historical_improvement', parent_key='residual_variance', parent='FSTA02-06 公司特有风险分散', classification='variant',
      hypothesis='公司特有的坏波动可能没有补偿；只压低相对同业的下行半偏差，保留原父策略同时惩罚的上涨波动，可能改善收益风险取舍。',
      formula='-sqrt(mean63(min(stock_return-PIT_peer_equal_weight_return,0)^2)), min40 observations; lag one session',
      delta='原63日残差标准差把正负残差一起惩罚，本项保留同窗口改为相对零的下行二阶矩，直接父按同账户比较；不是只调窗口。',
      history_application='FSTA02-06年化改善1.3560pp但Sharpe只改善0.04927，容量失败；FSTA08-01以回高点耗时替代反而恶化。保留公司风险线索，检验损失方向是否比总波动更有辨别力。'),
 dict(item_id='FSTA09-02', key='relative_downside_impact', name='相对下跌冲击不对称',
      slot='historical_improvement', parent_key='downside_impact_asymmetry', parent='FSTA08-04 下跌成交冲击不对称回避', classification='variant',
      hypothesis='绝对买卖两侧冲击差可能混入规模和总体流动性；以两侧冲击和归一后，更直接识别卖出侧的相对脆弱性。',
      formula='-(D-U)/(D+U), D=mean126(abs(return)/amount_cny|return<0), U=mean126(abs(return)/amount_cny|return>0), each min30; zero denominator missing; lag one session',
      delta='同父126日两侧冲击差改为无量纲比例，移除共同冲击尺度，可能丢失父策略有价值的总体流动性信息；不改变ADV门。',
      history_application='FSTA08-04全期改善0.3204pp、回撤减少2.0667pp，但近两年落后1.3675pp；判断未排除整体流动性暴露。直接父对照测试归一化是否提供额外信息。'),
 dict(item_id='FSTA09-03', key='annual_profitability_level', name='已披露盈利水平',
      slot='independent_exploration', parent_key=None, parent='独立盈利水平假设；历史亲缘FSTA02-14盈利稳定性', classification='variant',
      hypothesis='同金融业务内较高的已披露年度ROE可能反映较强的盈利能力，即使其历史波动不低；盈利水平与稳定性回答不同配置问题。',
      formula='latest known annual ROE; announcement+one exchange session; formation-report_end age<=550 calendar days; missing neutral; no forward fill beyond age cap',
      delta='独立从盈利水平建立配置，非对旧波动信号调参；已知ROE稳定性母机制的level变体，不声称学术首创或未被其他历史试过。',
      history_application='旧FSTA02-14考察四年ROE标准差；本项检验当前已披露盈利水平，并以Base去机制控制，原财务数据供应商修订历史限制保留。'),
 dict(item_id='FSTA09-04', key='positive_session_breadth', name='上涨交易日广度',
      slot='independent_exploration', parent_key=None, parent='独立价格需求持续性；历史亲缘旧正60日动量及FSTA08-03', classification='variant',
      hypothesis='上涨日占比高的公司可能存在渐进且持续的需求，区别于少数大涨驱动的累计动量；不使用收益幅度或残差自相关决定方向。',
      formula='mean126(I(adjusted_close.pct_change()>0)), min84 finite returns, zero return counts as0; lag one session',
      delta='用上涨日频率替代幅度和自相关，独立测试渐进需求；价格持续性母机制的变体，不能把搜索未命中说成新颖性。',
      history_application='旧正60日价格动量已曝光，FSTA08-03残差自相关×21日压力年化落后0.6198pp；本项检验幅度无关的上涨频率，不沿用自相关择方向。'),
 dict(item_id='FSTA09-05', key='dividend_price_trap_filter', name='股息价格下跌陷阱过滤',
      slot='flexible', parent_key='dividend_carry', parent='FSTA02-13 已实现分红收益率', classification='variant',
      hypothesis='高股息收益率可能由持续价格下跌抬高；只有过去126日复权价格未下跌时保留股息carry评分，可能降低价格陷阱。',
      formula='clip(previous_daily_dv_ttm,0,20) * I(adjusted_close/adjusted_close.shift(126)>=1); both inputs measured at same date then lag one session; missing dividend or126-day endpoint stays missing/neutral',
      delta='最新股息收益率父策略增加预定零收益价格门，移除已下跌名称的carry评分；可能只是趋势暴露，直接父与Base均保留，不宣称测量支付事件。',
      history_application='FSTA02-13各阶段有描述性carry优势但收益/Sharpe与容量门未过；最新收益率同时受价格变化驱动。本项检验价格陷阱过滤，与持续派息不可观测的原弃选式分开。'),
]

def ledger():
    return MySQLResearchLedger(LANE, workspace=ROOT)


def experiments():
    return [Experiment(item_id=r['item_id'], lane=LANE, round_number=9,
        mechanism=r['name'], hypothesis=r['hypothesis'], formula=r['formula'],
        formula_key=LANE+':'+r['key']+':v1', historical_delta=r['delta'],
        sources=('stock_daily','daily_basic','financials','pit_subindustry','execution'),
        falsifier='CAGR gap<1pp or Sharpe gap<0.1 or worse vol/DD; nonpositive50bps/T+2; reverse/random or fixed/recent failure; capacity coverage<1 or maxADV>2%; old exposure cannot confirm. No parameter repair after returns.',
        timing='Daily inputs lag one exchange session; annual filing announcement plus one session and550-day report-age cap; formation23:59 and T+1 adjusted open.',
        universe='Original historical nonbank PIT Base membership and113 monthly dates; rank within subindustry; missing score neutral0.5; fixed original subindustry budgets.',
        comparison='1e8CNY empty accounts on2288 original sessions; true researchBase, native14 roles/scenarios, direct parent at20bps/T+1; no deployment or unseen sample.',
        holding_sessions=21, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0., evidence_stage='exploratory') for r in CANDIDATES]


def adapter(checks=False):
    a = FSTAResearch(LANE, Context(SNAP, initial_cash=100_000_000.))
    raw = a.snapshot.table('raw_daily').copy()
    raw['adjusted_close'] = raw.close_price*raw.adj_factor
    close = wide(raw,'adjusted_close')
    returns = close.pct_change(fill_method=None)
    amount = wide(raw,'amount').reindex_like(close)*1000
    sectors = membership_map(a.snapshot.table('memberships'), close.index, close.columns)
    peers = pd.DataFrame(np.nan,index=close.index,columns=close.columns)
    for group in ['broker','insurer','other_financial','bank']:
        mean = returns.where(sectors.eq(group)).mean(axis=1)
        peers = peers.where(~sectors.eq(group),np.broadcast_to(mean.values[:,None],peers.shape))
    residual = returns-peers
    impact = returns.abs()/amount.where(amount.gt(0))
    down = impact.where(returns.lt(0)).rolling(126,min_periods=30).mean()
    up = impact.where(returns.gt(0)).rolling(126,min_periods=30).mean()
    dv = wide(a.snapshot.table('daily_basic'),'dv_ttm').reindex_like(close)
    signals = {
        'residual_downside_semideviation':-np.sqrt(residual.clip(upper=0).pow(2).rolling(63,min_periods=40).mean()),
        'relative_downside_impact':-(down-up)/(down+up).where((down+up).gt(0)),
        'downside_impact_asymmetry':-(down-up),
        'positive_session_breadth':returns.gt(0).astype(float).where(returns.notna()).rolling(126,min_periods=84).mean(),
        'dividend_price_trap_filter':(dv.clip(0,20)*close.div(close.shift(126)).ge(1).astype(float)).where(dv.notna()&close.div(close.shift(126)).notna()),
    }
    formed = a.features['formation_features'].copy()
    for key, signal in signals.items():
        signal = signal.replace([np.inf,-np.inf],np.nan).shift(1)
        formed[key] = [signal.at[d,c] if d in signal.index and c in signal else np.nan for d,c in zip(formed.formation_date,formed.ts_code)]
    financial = a.snapshot.table('financial_indicator').copy()
    for name in ['ann_date','end_date']:
        financial[name] = pd.to_datetime(financial[name],format='%Y%m%d',errors='coerce')
    financial = financial[financial.end_date.dt.month.eq(12)&financial.end_date.dt.day.eq(31)&financial.ann_date.notna()].copy()
    financial['available_at'] = financial.ann_date.map(lambda d: close.index[close.index.searchsorted(d,side='right')] if close.index.searchsorted(d,side='right')<len(close) else pd.NaT)
    groups = {code:g for code,g in financial.groupby('ts_code')}
    values = []
    for day,code in zip(formed.formation_date,formed.ts_code):
        g = groups.get(code)
        visible = g[g.available_at.le(day)].sort_values(['end_date','ann_date']).drop_duplicates('end_date',keep='last') if g is not None else pd.DataFrame()
        if visible.empty or (day-visible.iloc[-1].end_date).days>550:
            values.append(np.nan)
        else:
            values.append(pd.to_numeric(visible.iloc[-1].roe,errors='coerce'))
    formed['annual_profitability_level'] = values
    a.features['formation_features'] = formed
    a.specs = experiments(); a.keys = [r['key'] for r in CANDIDATES]
    a.target_directions = {**a.target_directions,'direct_parent':5}
    a.account_jobs = list(a.account_jobs)+[('direct_parent','direct_parent',1.,1,False)]
    a.research_policy = {**a.research_policy,'round9_design_ref':ref(ART/'designs-v2.json'),
        'required_instruments_reason':'Cross-sectional PIT stock ranking; no named stock or ETF is economically necessary. Actual positive targets and holdings are audited by role; required_instruments is empty, not a participation exemption for a named carrier.'}
    original = a.targets
    mandate = read_json(ART/'mandate.json')
    financial_targets = a.snapshot.table('financial_targets').copy()
    financial_targets.formation_date = pd.to_datetime(financial_targets.formation_date)
    financial_targets = financial_targets[financial_targets.formation_date.isin(a.base.formation_date)]
    a.role_contract_checks = {}
    def targets(this,key,direction):
        row = next(r for r in CANDIDATES if r['key']==key)
        if direction==5:
            target, details = original(row['parent_key'] or key,1 if row['parent_key'] else 0)
        else:
            target, details = original(key,direction)
        details = dict(details)
        details['implementation'] = {'version':2,'signal_start':str(pd.to_datetime(target.formation_date).min().date()),'required_instruments':[],'participation':{}}
        if checks:
            constraints = dict(mandate['constraints'])
            permitted = financial_targets if direction==3 else financial_targets[financial_targets.subindustry.eq('bank')] if direction==4 else this.base
            allowed = pd.MultiIndex.from_frame(permitted[['formation_date','ts_code']].drop_duplicates())
            observed = pd.MultiIndex.from_frame(target.loc[target.target_weight.gt(0),['formation_date','ts_code']])
            assert observed.isin(allowed).all(),'actual role leaves dated PIT source'
            if direction in (3,4):
                constraints['assets'] = sorted(permitted.ts_code.unique())
            check = prepare_check(this,target,details,this.evaluation_sessions,constraints)
            details['_implementation_check'] = check
            this.role_contract_checks[(key,direction)] = {'check':check,'role_assets':constraints['assets'],'dated_pit_passed':True}
        return target, details
    a.targets = MethodType(targets,a)
    return a


def freeze():
    l = ledger(); l.preflight()
    with session.session_scope(l) as timer,timer.stage('design_freeze'):
        RunStore(ART).freeze('designs-v2.json', {'candidates':CANDIDATES,'experiments':[e.to_dict() for e in experiments()],
            'code_ref':ref(Path(__file__)),'source_manifest':ref(SNAP/'fsta/manifest.json'),
            'input_probe_ref':ref(ART/'input-availability.json'),'history_readback_ref':ref(ART/'history/originals-readback.json'),
            'economic_returns_seen':False,'stop':'Five complete distinct comparisons and all actual attempts reviewed; original gates unchanged; no tuning after returns.',
            'supersedes_return_blind_design':ref(ART/'designs.json'),'source_correction_ref':ref(ART/'dividend-source-correction.json'),'selection':'2historical improvements+2independent economic questions+1flexible; all explicit mother-mechanism variants, not claims of novelty.'})
        print('design frozen before target/return inspection')


def prepare():
    l = ledger(); l.preflight()
    assert ref(Path(__file__))==read_json(ART/'designs-v2.json')['code_ref']
    with session.session_scope(l) as timer,timer.stage('frozen_target_preflight'):
        a = adapter(checks=True); ready={}; audit={}
        for n,row in enumerate(CANDIDATES,1):
            sets={role:a.targets(row['key'],d) for role,d in a.target_directions.items()}
            target,detail=sets['candidate']; base,_=sets['control']
            c=target.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            b=base.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            interventions=int(c.sub(b,fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
            qualified=int(detail['receipt'].source_qualified.gt(0).sum())
            checks={role:a.preflight(t,d) for role,(t,d) in sets.items()}
            ready[row['item_id']]={'parent_mechanism':row['parent'],'history_refs':[ref(ART/'history'/('search-'+str(n)+'.json')),ref(ART/'history/originals-readback.json'),ref(ROOT/'src/quant_research/lanes/fsta_definitions.py')],
                'classification':row['classification'],'selection_slot':row['slot'],'history_application':row['history_application'],
                'source_status':'available','coverage':str(qualified)+'/113 monthly grids have observed scores; data from2012 supplies prescribed lookbacks; daily/annual source counts are not independent power.',
                'publication_frequency':'Daily price/dividend values and historical annual filing availability; original monthly allocation decisions.',
                'effective_events':interventions,'effective_event_unit':'candidate-versus-Base monthly target cross-asset L1>1e-8, not independent source events or statistical power.',
                'vintage_status':'verified','question':row['hypothesis'],'decision':'proceed_historical',
                'reason':'Actual source windows, missingness and units inspected; frozen return-blind targets and all required controls executable under original model.',
                'next_step':'Complete all native14+direct-parent roles and trueBase scenarios; review this candidate before next economic execution.'}
            trace=detail['trace']
            audit[row['item_id']]={'target_interventions':interventions,'qualified_formations':qualified,'total_formations':len(detail['receipt']),
                'score_nonmissing':int(trace.score.notna().sum()),'score_missing':int(trace.score.isna().sum()),'preflight':checks,
                'implementation':{role:d['_implementation_check'] for role,(t,d) in sets.items()},'returns_computed':False}
            folder=REPORT/'candidates'/row['item_id'];folder.mkdir(parents=True,exist_ok=True)
            text='# '+row['item_id']+' '+row['name']+'\n\n'+row['hypothesis']+'\n\n公式：`'+row['formula']+'`。\n\n统一同业rank和0.5+rank权重恢复原子行业预算，缺值中性。\n\n'+row['history_application']+'\n\n'+row['delta']+'\n\n选择类别：'+row['slot']+'；历史分类：variant。直接父：'+str(row['parent_key'] or 'Base去机制')+'，20bps/T+1；原14角色和5个真实Base场景全部保留。无固定个股或ETF为必要载体，因本式仅规定同业截面排序；实际目标、持仓与现金仍逐项核验。\n\n统计功效未计算。原门与历史曝光保持，无事后参数搜索。\n'
            (folder/'plan.md').write_text(text,encoding='utf-8')
        RunStore(ART).freeze('feasibility.json',ready);RunStore(ART).freeze('source-audit.json',audit)
        print(json.dumps({k:{x:v[x] for x in ['target_interventions','qualified_formations','score_nonmissing','score_missing']} for k,v in audit.items()}))


def validate():
    l=ledger();l.preflight()
    with session.session_scope(l) as timer,timer.stage('representative_validation'):
        a=FSTAResearch(LANE,Context(SNAP,initial_cash=100_000_000.))
        targets,details=a.targets('broker_activity_elasticity',1)
        old=Path('D:/git/quant-research/artifacts/runs/fsta-round02')
        result=read_json(old/LANE/'items/FSTA02-01/result.json');known=result['accounts']['candidate']
        receipt=validate_delivery(lambda:{'adapter':a,'targets':targets,'details':details},root=ART/'representative',reference_root=old/'_accounts',reference_account=known,
            cost=known['identity']['cost'],delay=known['identity']['delay'],store=CentralStore(),
            bindings={'snapshot_manifest':ref(SNAP/'fsta/manifest.json'),'study_code':ref(Path(__file__)),'scope':'Exact historical FSTA02-01 account reproduction and seven-step delivery validation only; not a new candidate.'})
        session.record_validation(l,receipt);write_json(REPORT/'receipts/representative.json',receipt);print(json.dumps(receipt))


def run(limit):
    l=ledger();l.preflight()
    assert ref(Path(__file__))==read_json(ART/'designs-v2.json')['code_ref']
    if limit>1:
        previous=CANDIDATES[limit-2]['item_id']
        assert (REPORT/'candidates'/previous/'economic-review.json').is_file(),'previous candidate review required'
    with session.session_scope(l) as timer,timer.stage('native_comparisons',metadata={'limit':limit}):
        values=run_campaign(adapter(checks=True),CAMPAIGN,limit=limit,feasibility=read_json(ART/'feasibility.json'))
        print(json.dumps({'completed':len(values)}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','validate','run']);p.add_argument('--limit',type=int,default=1);args=p.parse_args()
    if args.action=='run':run(args.limit)
    else:globals()[args.action]()
