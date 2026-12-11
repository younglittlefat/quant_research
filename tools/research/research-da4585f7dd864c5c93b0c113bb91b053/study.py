"""Round8 FSTA: five frozen market mechanisms, native campaign and early review."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch, wide, membership_map
from quant_research.runner import run_campaign

RUN='research-da4585f7dd864c5c93b0c113bb91b053'
LANE='financial_sector_tactical_allocation'
ROOT=Path(__file__).resolve().parents[3]
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAP=Path('D:/git/quant-research/artifacts/research-inputs/round5')
CAMPAIGN=ART/'campaign'
ref=session.reference

CANDIDATES=[
 dict(item_id='FSTA08-01',key='underwater_persistence',name='价格修复滞后回避',
      hypothesis='同子行业内长期未重返局部价格高点的公司可能承受持续供给压力，降低其权重能减少持续性亏损。',
      formula='-mean126(I(adjusted_close < rolling_max63(adjusted_close))); minimum126 observations=84, maximum-window minimum=40; lag one session',
      parent='FSTA02-06 residual_variance',classification='variant',
      delta='旧项度量同业残差波动；本项只度量低于63日局部峰值的时间比例，不使用波动大小，不是原参数调整。'),
 dict(item_id='FSTA08-02',key='signed_amount_pressure',name='带方向成交额积累',
      hypothesis='同子行业内上涨日成交额持续多于下跌日的公司，可能具有更稳定的边际买方需求。',
      formula='sum63(sign(adjusted_close.pct_change()) * raw_amount_cny) / sum63(raw_amount_cny), minimum42 valid observations; lag one session',
      parent='FSTA02-08 volume_confirmation; FSTA05-02 turnover_stability',classification='variant',
      delta='旧项分别为收益与成交额变化相关性及换手稳定度；本项估计上涨/下跌方向成交额不平衡，不能解释为真实买卖主动资金流。'),
 dict(item_id='FSTA08-03',key='residual_predictable_pressure',name='同业残差持续性配置',
      hypothesis='短期相对价格压力若具有可观测持续性，应顺势；若呈均值回归则逆势，避免统一押注反转。',
      formula='corr63(residual_return, residual_return.shift(1)) * sum21(residual_return); minimum42/15 valid observations; residual=stock return minus current PIT subindustry equal-weight return; lag one session',
      parent='FSTA02-07 residual_reversal',classification='variant',
      delta='旧项固定负号押注五日反转；本项用残差一阶自相关确定过去21日相对压力的方向，经济预测改变，不是仅调窗口。'),
 dict(item_id='FSTA08-04',key='downside_impact_asymmetry',name='下跌成交冲击不对称回避',
      hypothesis='同子行业内下跌时单位成交额价格冲击显著大于上涨时的公司更易受到卖出压力，应降低配置。',
      formula='-(mean126(abs(return)/amount on negative-return days)-mean126(abs(return)/amount on positive-return days)); each side minimum30 observations; lag one session',
      parent='FSTA02-09 price_impact',classification='variant',
      delta='旧项是无条件绝对冲击；本项为下跌与上涨两侧冲击之差，测试卖出侧脆弱性，不自动改变执行容量门。'),
 dict(item_id='FSTA08-05',key='overnight_intraday_disagreement',name='隔夜与盘中分歧承接',
      hypothesis='隔夜价格变化与盘中收益倾向反向的公司具有更强日内纠偏，可能比隔夜与盘中同向追价公司更稳健。',
      formula='-corr63(log(adjusted_open/previous_adjusted_close), adjusted_close/adjusted_open-1), minimum42 observations; lag one session',
      parent='FSTA02-03 overnight_premium; FSTA02-04 gap_absorption',classification='variant',
      delta='旧项是隔夜均值或低开条件下盘中均值；本项检验两个交易时段收益的相关性，对隔夜幅度与盘中同向/反向关系排序。'),
]

def ledger(): return MySQLResearchLedger(LANE,workspace=ROOT)

def experiments():
    return [Experiment(item_id=r['item_id'],lane=LANE,round_number=8,
        mechanism=r['name'],hypothesis=r['hypothesis'],formula=r['formula'],
        formula_key=f"{LANE}:{r['key']}:v1",historical_delta=r['delta'],
        sources=('stock_daily','pit_subindustry','execution'),
        falsifier='CAGR improvement below1pp; Sharpe improvement below0.1; worse risk; nonpositive50bps/T+2; unstable fixed/recent periods; reverse/random failure; maxADV20>2%; historical sample cannot confirm.',
        timing='All daily inputs lag one exchange session; formation at23:59 Asia/Shanghai and following-session adjusted opening execution.',
        universe='Historical non-bank PIT Base membership/month-end dates; rank within broker/insurer/other_financial; missing score neutral0.5.',
        comparison='Central research Base fsta_nonbank_equal_weight_control_v1; 100m CNY empty account, same2288-day cohort, native14 roles plus5 actual Base scenario bindings.',
        holding_sessions=21,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.,evidence_stage='exploratory') for r in CANDIDATES]

def adapter():
    a=FSTAResearch(LANE,Context(SNAP,initial_cash=100_000_000.))
    raw=a.snapshot.table('raw_daily').copy()
    raw['adjusted_close']=raw.close_price*raw.adj_factor
    raw['adjusted_open']=raw.open_price*raw.adj_factor
    close=wide(raw,'adjusted_close');op=wide(raw,'adjusted_open').reindex_like(close)
    amount=wide(raw,'amount').reindex_like(close)*1000
    returns=close.pct_change(fill_method=None)
    sectors=membership_map(a.snapshot.table('memberships'),close.index,close.columns)
    peers=pd.DataFrame(np.nan,index=close.index,columns=close.columns)
    for group in ['broker','insurer','other_financial','bank']:
        values=returns.where(sectors.eq(group)).mean(axis=1)
        peers=peers.where(~sectors.eq(group),np.broadcast_to(values.values[:,None],peers.shape))
    residual=returns-peers
    high=close.rolling(63,min_periods=40).max()
    underwater=close.lt(high).astype(float).where(close.notna()&high.notna())
    impact=returns.abs()/amount.where(amount.gt(0))
    overnight=np.log(op/close.shift(1));intraday=close/op-1
    signals={
      'underwater_persistence':-underwater.rolling(126,min_periods=84).mean(),
      'signed_amount_pressure':(np.sign(returns)*amount).rolling(63,min_periods=42).sum()/amount.where(returns.notna()).rolling(63,min_periods=42).sum(),
      'residual_predictable_pressure':residual.rolling(63,min_periods=42).corr(residual.shift(1))*residual.rolling(21,min_periods=15).sum(),
      'downside_impact_asymmetry':-(impact.where(returns.lt(0)).rolling(126,min_periods=30).mean()-impact.where(returns.gt(0)).rolling(126,min_periods=30).mean()),
      'overnight_intraday_disagreement':-overnight.rolling(63,min_periods=42).corr(intraday),
    }
    formed=a.features['formation_features']
    for key,sig in signals.items():
        sig=sig.replace([np.inf,-np.inf],np.nan).shift(1)
        formed[key]=[sig.at[d,c] if d in sig.index and c in sig else np.nan for d,c in zip(formed.formation_date,formed.ts_code)]
    a.features['formation_features']=formed;a.specs=experiments();a.keys=[r['key'] for r in CANDIDATES]
    a.research_policy={**a.research_policy,'round8_scope':'Five distinct exploratory mechanism variants; all historical exposures retained; no confirmatory family or deployment.'}
    return a

def prepare():
    l=ledger();l.preflight()
    with session.session_scope(l) as timer,timer.stage('source_and_design'):
        # Inputs were inspected before defining this code. Freeze formulas before targets or returns.
        RunStore(ART).freeze('designs.json',{'candidates':CANDIDATES,'experiments':[e.to_dict() for e in experiments()],
            'code_ref':ref(Path(__file__)),'source_manifest':ref(SNAP/'fsta/manifest.json'),
            'economic_returns_seen':False,'history_coverage':'15 original plus5 Round5 read; search absence does not establish novelty'})
        a=adapter();ready={};audit={}
        for n,r in enumerate(CANDIDATES,1):
            target,detail=a.targets(r['key'],1);base,_=a.targets(r['key'],0)
            c=target.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            b=base.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
            interventions=int(c.sub(b,fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
            qualified=int(detail['receipt'].source_qualified.gt(0).sum())
            check=a.preflight(target,detail)
            ready[r['item_id']]={'parent_mechanism':r['parent'],'history_refs':[ref(ART/'history'/f'search-{n}.json'),ref(ART/'history/originals-readback.json'),ref(ROOT/'src/quant_research/lanes/fsta_definitions.py')],
                'source_status':'available','coverage':f'{qualified}/{len(detail["receipt"])} monthly formation grids have observed scores;2288 exchange sessions; coverage is not independent power.',
                'publication_frequency':'Daily observed prices/amount, historical PIT membership; fixed monthly allocation decisions.',
                'effective_events':interventions,'effective_event_unit':'Observed monthly candidate-versus-research-Base target allocation interventions: cross-asset L1>1e-8; not fills, return-active days, independent samples or power.',
                'vintage_status':'verified','question':r['hypothesis'],'decision':'proceed_historical',
                'reason':'Complete frozen executable daily inputs and actual return-blind target interventions verified; power and all downstream original gates unchanged.',
                'next_step':'Complete native14-role comparison and trueBase scenarios; immediately review first candidate before later executions.',
                'classification':r['classification']}
            audit[r['item_id']]={'target_interventions':interventions,'qualified_formations':qualified,'total_formations':len(detail['receipt']),'target_rows':len(target),'preflight':check,'returns_computed':False}
            folder=REPORT/'candidates'/r['item_id'];folder.mkdir(parents=True,exist_ok=True)
            (folder/'plan.md').write_text(f"# {r['item_id']} {r['name']}\n\n{r['hypothesis']}\n\n公式：`{r['formula']}`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。\n\n历史：{r['parent']}。分类variant。{r['delta']}\n\n直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。\n",encoding='utf-8')
        RunStore(ART).freeze('feasibility.json',ready);RunStore(ART).freeze('source-audit.json',audit)
        print(json.dumps(audit,ensure_ascii=False))

def validate():
    l=ledger();l.preflight()
    with session.session_scope(l) as timer,timer.stage('representative_validation'):
        a=FSTAResearch(LANE,Context(SNAP,initial_cash=100_000_000.));targets,details=a.targets('broker_activity_elasticity',1)
        old=Path('D:/git/quant-research/artifacts/runs/fsta-round02')
        result=read_json(old/LANE/'items/FSTA02-01/result.json');known=result['accounts']['candidate']
        r=validate_delivery(lambda:{'adapter':a,'targets':targets,'details':details},root=ART/'representative',
            reference_root=old/'_accounts',reference_account=known,cost=known['identity']['cost'],delay=known['identity']['delay'],store=CentralStore(),
            bindings={'snapshot_manifest':ref(SNAP/'fsta/manifest.json'),'study_code':ref(Path(__file__)),
                      'scope':'Current FSTA engine reproduces actual historical FSTA02-01; no new candidate or qualification counted.'})
        session.record_validation(l,r);write_json(REPORT/'receipts/representative.json',r);print(json.dumps(r))

def run(limit):
    l=ledger();l.preflight()
    assert ref(Path(__file__))==read_json(ART/'designs.json')['code_ref']
    with session.session_scope(l) as timer,timer.stage('native_comparisons',metadata={'limit':limit}):
        value=run_campaign(adapter(),CAMPAIGN,limit=limit,feasibility=read_json(ART/'feasibility.json'))
        print(json.dumps({'completed':len(value)}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','validate','run']);p.add_argument('--limit',type=int,default=1);args=p.parse_args()
    if args.action=='run':run(args.limit)
    else:globals()[args.action]()
