"""One frozen auction-calendar study after source63's conditional input check."""
from copy import deepcopy
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT=Path(__file__).resolve().parents[1]
READY=ROOT/'artifacts/aer-ready-base-v3'
OBSERVED=ROOT/'artifacts/aer-day-night-data-v1'
CALENDAR=ROOT/'artifacts/aer-treasury-announced-input-v2'
OUT=ROOT/'artifacts/aer-treasury-auction-development-v1'
TRIAL='AER-TREASURY-AUCTION-DEVELOPMENT-64'
DIRECTION='sovereign-original-auction-inventory-pressure'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state'];original=deepcopy(ledger.mandate(state));m=deepcopy(original)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    source=read_json(CALENDAR/'review.json')
    assert source['conditional_input_ready'] and source['ordinary_coupon_rows']==441 and source['quarters']==21
    assert not source['first_vintage_qualified'] and not source['actual_issuance_qualified']
    assert read_json(READY/'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED/'result.json')['candidate_design_allowed']
    assert state['used']['trials']==63 and m['budget']['trials']==64
    assert m['plan_allocation']=={'engineering':50,'research':14}
    history=CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v24')
    m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-treasury-auction-development.md')
    assert {k:v for k,v in m.items() if k!='requirements_ref'}=={k:v for k,v in original.items() if k!='requirements_ref'}
    ledger.revise({'mandate':m,'reason':'Bind A204 to the source63 conditional original-coupon schedule input and frozen one-day pre-auction rule; preserve all budgets, exposure, capital, execution and admission criteria.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:assert state[key]==revised[key]
    providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
    for role in ['information','fixed_weekday']:
        provider=deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_treasury_auction_provider.py'),strategy_id='A204/original-coupon-auction/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role,risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'),auction_queries_ref=ref(CALENDAR/'two-session-input-queries.json'))
        providers[role]=provider
    delta=read_json(ROOT/'artifacts/aer-history-v24/history-application.json')['difference']
    delta+=' Only bounded exact-history distinction is claimed;10 external document gaps and all prior definitions/failures remain. Initial ordinary-coupon plans do not identify actual issuance, dealer positions or an immutable first vintage.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'普通附息国债原公告招标前的承销库存压力',
        'difference':delta,'scope':{'assets':m['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Insufficient target/implemented activity or power, no after-cost increment beyond weekday timing, or worse realized risk.',
        'priority_reason':'Source63 completed441 original coupon rows and1222 publication-aware two-session reads before strategy design;511260.SH already source-qualified.',
        'memory_query':'招标','memory_application':delta})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'One frozen source-ready sovereign auction hypothesis and fixed weekday deletion control, with unchanged original gates.',
        'next_action':'Apply unchanged20-session sampled target gate and required511260 capital/participation checks before development power.'})
    experiment=Experiment(item_id='A204-01',lane=m['lane'],round_number=ledger.handoff(compact=True)['next_round'],
        mechanism=DIRECTION,
        hypothesis='Dealer inventory pressure before an announced ordinary-coupon auction may make a one-day reduction of the deployed bond ETF improve after-cost performance beyond fixed weekday timing.',
        falsifier='Too little activity or power, no after-cost increment beyond fixed weekday timing or worse risk; the ETF may not transmit inventory pressure and turnover, cash drag or earlier pricing may dominate.',
        formula='Formationt afterclose;executee=t+1;plannedauctiondaya=t+2. If original ordinarycoupon schedule for a was known by15:00t and contains anyevent,informationraw halves ONLY Base511260 to cash;controlraw halves iff a weekdayWed/Fri. Sameknownmask;unknown/horizon/63riskwarmup/unobservedbond=>Base. Eachraw independently Cov63 downscales to <=Base risk,noamplification,gross<=Base. Daily update,nextsessionfirstprint.',
        formula_key='a204_original_coupon_auction_one_day_v1',
        sources=('official_initial_ordinary_coupon_auction_schedule','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Original notice publication precision end must precede15:00 Asia/Shanghai formation date;after-close formation and next-session first tradable print. Unknown is not an empty event list.',
        universe='43 source-qualified ETFs; only Base511260.SH bond sleeve is reduced to cash before individual risk capping.',
        comparison='Actual deployed daily Base and fixed Wed/Fri timing; identical source availability mask, capital, costs and execution; each role separately capped by Base exante risk.',
        historical_delta=delta,holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[history,ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')],
        'history_application':delta,'mechanism_difference':experiment.formula,
        'data_availability':{'etf_ready_ref':ref(READY/'artifact_bundle.json'),'calendar_ready_ref':ref(CALENDAR/'artifact_bundle.json'),
            'observed_ref':ref(OBSERVED/'artifact_bundle.json'),'permission_ref':ref(READY/'permission-receipts.json')},
        'matched_controls':'FixedWed/Fri deletes event content;both halve the bond sleeve and share availability and Base upper risk limit. Daily exposures and realized risk need not match; no frequency fitting.',
        'observations':'609 exposed development sessions; repeated auctions and overlapping pre-event holdings are not independent daily experiments.',
        'active_risk_assumptions':'Initial plans omit quantities, changes and realized auctions. Timing, cash holdings and residual bond duration may explain performance; original-vintage and opening-depth qualifications remain unresolved.',
        'required_sleeve_rule':'511260 required for both roles;first-positive close/50000 lot screen before accounts,buy fills and positive holdings before statistics.',
        'effect_threshold':.01,'power_method':'Unchanged20-session sampled target gate;20-day blocks,alpha.05/4,1ppannual MDE,80%power,12effectiveinterventions and42activedays.',
        'falsifier':experiment.falsifier,'stop_condition':'Any necessary original gate failure stops full returns; no fraction,lead-day,tenor,weekday,phase or threshold tuning.'}
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development',
        'window':{'start':'2021-07-01','end':'2023-12-29'},
        'expected':'Announced pre-auction bond timing may contain inventory-pressure information;weekday effects,low bond exposure and turnover may prevent useful evidence.',
        'falsifier':experiment.falsifier,'resources':{'seconds':600.,'data_calls':0,'storage_bytes':33554432},
        'memory_application':delta,'experiment':experiment.to_dict(),'candidate':providers['information'],
        'controls':{'fixed_weekday':providers['fixed_weekday']},
        'required_instruments':{role:['511260.SH'] for role in ['information','fixed_weekday']},
        'data_refs':[ref(CALENDAR/'artifact_bundle.json'),ref(READY/'legacy-return-library.parquet'),ref(OBSERVED/'artifact_bundle.json'),
            m['requirements_ref'],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'selection_card':selection,'diagnostic_code_ref':ref(__file__)}
    ledger.plan(plan);OUT.mkdir()
    write_json(OUT/'budget-preservation.json',{'before':state['used'],'after_revision':revised['used'],'budget_unchanged':m['budget']==original['budget'],'plan_allocation':m['plan_allocation']})
    write_json(OUT/'selection.json',selection);write_json(OUT/'experiment.json',experiment.to_dict())
    write_json(OUT/'design.json',{'plan':plan,'providers':providers,'mandate':m})
    result,bundle,development,review=evaluate(ledger,ROOT,OUT,m,providers,plan,'fixed_weekday')
    write_json(ROOT/'reports/aer-treasury-auction-development.json',{'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
    print(json.dumps({'result':result,'development_metrics':development,'evidence_ref':bundle},ensure_ascii=False))


if __name__=='__main__':main()
