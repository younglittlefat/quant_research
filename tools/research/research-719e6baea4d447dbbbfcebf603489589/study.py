"""Round8 FIRE: five frozen, distinct accounting conjunction variants."""
from pathlib import Path
import argparse
import json
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, prepare_session, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.core.experiment import Experiment
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-719e6baea4d447dbbbfcebf603489589'
OUT = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS = {
 'collection_cash_support': ('低应收占用与现金分配能力共同支持', ('receivables_quality','cash_distribution'), 'F40-01/F40-14; FIRE-R6-01 is cash_distribution + recurring_earnings, not this pair'),
 'inventory_pricing_support': ('低库存占用与毛利能力共同支持', ('inventory_commitment','pricing_power'), 'F40-15/F40-05; FIRE-R6-04 uses overhead_discipline, not inventory'),
 'research_recurring_support': ('研发经营效率与经常利润共同支持', ('research_productivity','recurring_earnings'), 'F40-04/F40-08; not the closed single R&D definition'),
 'construction_self_funding': ('低在建占比与自筹资本开支共同支持', ('construction_execution','self_funded_capex'), 'F40-10/F40-13; FIRE-R6-03 uses asset_productivity, not construction'),
 'ownership_balance_support': ('归母利润占比与低负债共同支持', ('minority_leakage','balance_resilience'), 'F40-07/F40-09; FIRE-R6-05 uses intangible_fragility, not ownership'),
}

def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)

def designs():
    return [Experiment(item_id=f'FIRE-R8-{i:02}', lane='bank_fire_cashflow', round_number=42,
        mechanism=name, hypothesis=name+'能否减少单指标的经济歧义，并改善真实部署Base的税费后收益风险和提款路径。',
        falsifier='相对真实Base收益风险不改善、反向/行业匹配控制未败或费用提款压力失败即不支持替代；完整比较仍交付。',
        formula=f'min(percentile({a}), percentile({b})); industry/risk residual then top10 cap2 per industry;75% stocks+17.5%511010+7.5%511260;60-session formation',
        formula_key='bank_fire_cashflow:round8:'+key+':minrank-v1',
        sources=('frozen same-fiscal annual financial statements','native raw-price market and corporate actions'),
        timing='max(ann_date,f_ann_date)后首交易日可见；形成日23:59，T+1开盘；current-vintage已暴露历史，不是首次披露PIT认证。',
        universe='原沪深主板PIT形成宇宙；正历史股息率、流通市值及流动性等原过滤；两项会计来源非空。',
        comparison='同969交易日、100万元空仓，原11角色和5个真实每日Base场景；国债既有同周期参考仅为机会成本。',
        historical_delta='variant；直接经济父项为'+parent+'；新增双条件最弱项排序，未声称新独立机制、未重开原单项精确定义。',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,(name,(a,b),parent)) in enumerate(MODELS.items(),1)]

def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.))
    f=a.feature_frame().copy()
    for key,(_,fields,_) in MODELS.items():
        ranks=f.groupby('formation_date')[list(fields)].rank(pct=True)
        f[key]=ranks.min(axis=1).where(ranks.notna().all(axis=1))
    a.feature_frame=lambda:f
    a.keys=list(MODELS); a.specs=designs()
    a.research_policy={'study_ref':reference(Path(__file__)), 'models':MODELS,
                      'scope':'five different accounting conjunction variants; existing native execution unchanged'}
    return a

def prepare():
    l=ledger()
    prepare_session(l,resume=True,run_id=RUN,round_scope='Round8 FIRE: inherited1872 references are unchanged and do not count as candidates. Five newly frozen different accounting conjunction variants on existing available 2022-2025 sources; native11roles + matched deployedBase5roles each; review first completed candidate before computing remaining four; all backtested reviewed; stop after complete5 with truthful risk/source/independent-sample eligibility, no production change.')
    body,_,_=load_session(l)
    write_json(REPORT/'receipts/task-start.json',{'run_id':RUN,'reference_inheritance':body['reference_inheritance'],
        'comparisons_at_start':len(body['comparisons']),'campaigns_at_start':len(body['campaigns']),
        'new_N_M_R_at_start':[0,0,0],'inherited_reference_accounts':1872,'recomputed_reference_accounts':0})
    a=adapter()
    f=a.feature_frame(); d=f[(f.formation_date>=a.start)&(f.formation_date<=a.end)]
    history=[reference(OUT/n) for n in ('history-search.json','history-receivables.json','history-research.json','history-construction.json')]
    old=[ROOT/'reports/second-pass-v1/items'/f'F40-{i:02}.md' for i in (1,4,5,7,8,9,10,13,14,15)]
    history.extend(reference(p) for p in old)
    history.extend([reference(ROOT/'reports/round6-fire/candidates/FIRE-R6-01/review.md'),reference(Path(__file__))])
    availability={'source_identities':a.sources,'sessions':len(a.evaluation_sessions),'start':a.start,'end':a.end,
        'available_feature_rows':{k:int(d[k].notna().sum()) for k in MODELS},
        'actual_feature_formation_dates':{k:int(d.loc[d[k].notna(),'formation_date'].nunique()) for k in MODELS},
        'note':'Counts are available formation dates, not independent releases or statistical power. No candidate target/returns inspected.'}
    write_json(OUT/'availability.json',availability)
    cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][2], 'history_refs':history,
        'source_status':'available','coverage':'2022-01-04 through2025-12-31,969 actual sessions, source identity '+json.dumps(a.sources),
        'publication_frequency':'same-fiscal annual statements; existing60-session formation',
        'effective_events':availability['actual_feature_formation_dates'][k],'vintage_status':'conditional',
        'question':e.hypothesis,'decision':'proceed_historical',
        'reason':'Both distinct inputs exist. Explicit conjunction variant addresses single-feature economic ambiguity; known prior standalone failures retained. No source-PIT or statistical promotion inferred.',
        'next_step':'Freeze all five definitions; complete candidate1 and review actual code/orders/costs first, then remaining4. Keep strict qualification.'}
        for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards)
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in a.specs], 'study_ref':reference(Path(__file__)), 'availability_ref':reference(OUT/'availability.json')})
    print(json.dumps(availability,ensure_ascii=False),flush=True)

def representative():
    l=ledger(); a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets(); refroot=PRIOR/'study-representative-v3/reference'
    manifest=next((refroot/'accounts').glob('*/manifest.json')); old=read_json(manifest)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':manifest.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'unchanged native million FIRE Base,January2019 engineering only',
                'reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec); print(json.dumps(rec),flush=True)

def execute(limit=None):
    l=ledger(); a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('completed comparisons',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','representative','first','remaining']);args=p.parse_args()
    if args.action=='first':execute(1)
    elif args.action=='remaining':execute()
    else:globals()[args.action]()
