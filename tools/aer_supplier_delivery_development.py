"""Register A200 only after source45 certified the complete release-vintage panel."""
from copy import deepcopy
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT=Path(__file__).resolve().parents[1]
READY=ROOT/'artifacts/aer-ready-base-v3'
OBSERVED=ROOT/'artifacts/aer-day-night-data-v1'
VINTAGES=ROOT/'artifacts/aer-pmi-release-vintages-v2'
OUT=ROOT/'artifacts/aer-supplier-delivery-development-v1'
TRIAL='AER-SUPPLIER-DELIVERY-DEVELOPMENT-46'
DIRECTION='demand-conditioned-supplier-delivery'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state'];m=deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(VINTAGES/'result.json')['source_ready_for_development']
    assert read_json(READY/'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED/'result.json')['candidate_design_allowed']
    m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-supplier-delivery-development.md')
    ledger.revise({'mandate':m,'reason':'Freeze one supplier-delivery information proposition after complete original release-vintage and ETF source certification; all old usage and scientific gates retained.',
                  'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    history=CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v13')
    providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
    for role in ['information','raw_delivery']:
        p=deepcopy(providers['deployed']);p.update(entrypoint=ref(ROOT/'tools/aer_supplier_delivery_provider.py'),
            strategy_id='A200/supplier-delivery/'+role,dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role,risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'),pmi_vintages_ref=ref(VINTAGES/'pmi_release_vintages.parquet'))
        providers[role]=p
    delta=('Supplier-delivery delays conditional on demand introduce a physical supply-friction proxy, compared with raw delivery delay. '
        'Known iter32/181 orders-inventory and iter95 production-orders rules are retained; H02 source restoration was not new alpha. '
        'No inventory/production factor, closed price-statistic variant, globally novel mechanism claim or causal shock certification. '
        'Full legacy history remains incomplete; exact available contracts, original summaries and current retained code were reviewed.')
    ledger.direction({'direction_id':DIRECTION,'mechanism':'需求条件下的供应商交付延迟与股票生产风险',
        'difference':delta,'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Demand conditioning adds no actual same-risk information value versus raw-delivery control, or original intervention/power/return-risk gates fail.',
        'priority_reason':'All63 release-vintage tables and43 ETF inputs were source-qualified before this definition; no new data request or payoff fitting is required.',
        'memory_query':'supplier delivery; PMI','memory_application':delta})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'One new supply-friction information definition with raw-delivery matched control and complete source inputs.',
        'next_action':'Apply unchanged target activity gate, then only eligible native development accounts and four fixed power contrasts.'})
    e=Experiment(item_id='A200-01',lane=m['lane'],round_number=ledger.handoff()['next_round'],
        mechanism='demand-conditioned-supplier-delivery',
        hypothesis='Slower supplier delivery than predicted by contemporaneous orders may justify transferring part of domestic equity exposure to gold, beyond a raw-delay rule, at equal forecast risk.',
        falsifier='No incremental after-cost information benefit or insufficient actual interventions/power; realized risk or later qualification may also fail.',
        formula='Latest available original release: fit y=50-delivery on[1,new_orders-50] using its previous12 printed monthly rows; constant x predicts mean y. Information flag=(current y-predicted y)>1e-12; raw_delivery flag=current y>1e-12. Flags update at first full Cov63 sample then ordinal%20==0. Protected role transfers50% of nine predeclared domestic Base ETF targets to518880.SH. Both raw vectors scaled only down to min(Cov63 risk of Base,information,raw_delivery), gross<=Base. Missing risk/gold observation/latest release =>exact Base. All vintage rows available only at their own release20:00, formation23:59, next-session first print.',
        formula_key='a200_demand_conditioned_supplier_delivery_v1',
        sources=('official_NBS_original_manufacturing_release','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Original release20:00 Asia/Shanghai known at formation23:59; fixed20-session signal checkpoints; next-session first tradable print.',
        universe='43 source-qualified ETF carriers; protection applies to nine predetermined domestic Base ETFs and518880.SH.',
        comparison='Actual deployed daily Base plus raw supplier-delivery matched control; all same capital, costs, risk cap, calendar and source timing.',
        historical_delta=delta,holding_sessions=20,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[history,ref(ROOT/'artifacts/aer-history-v12/artifact_bundle.json')],
        'history_application':delta,'mechanism_difference':e.formula,
        'data_availability':{'etf_ready_ref':ref(READY/'artifact_bundle.json'),'pmi_vintage_ready_ref':ref(VINTAGES/'artifact_bundle.json'),
            'observed_ref':ref(OBSERVED/'artifact_bundle.json'),'permission_ref':ref(READY/'permission-receipts.json')},
        'matched_controls':'Remove demand conditioning but preserve supplier-delivery observation, protection mapping/fraction, formation schedule, common risk and actual fees.',
        'observations':'609 exposed development sessions. Source has one monthly release;ETF count never multiplies independent release events. Original20-session intervention count retained.',
        'active_risk_assumptions':'Common forecast risk does not guarantee common realized risk; gold need not protect against supply stress.',
        'effect_threshold':.01,'power_method':'Original nonoverlapping20-day blocks,alpha.05/4,1pp annual MDE and80%power; no change based on this candidate.',
        'falsifier':e.falsifier,'stop_condition':'Any original target/native development gate failure stops full candidate returns; no threshold, window, fraction or carrier retuning.'}
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development',
        'window':{'start':'2021-07-01','end':'2023-12-29'},'expected':'Conditional delay may contain information but12-month estimation, gold exposure and actual fees may eliminate any advantage.',
        'falsifier':e.falsifier,'resources':{'seconds':600.,'data_calls':0,'storage_bytes':33554432},
        'memory_application':delta,'experiment':e.to_dict(),'candidate':providers['information'],'controls':{'raw_delivery':providers['raw_delivery']},
        'data_refs':[ref(VINTAGES/'artifact_bundle.json'),ref(READY/'legacy-return-library.parquet'),
            ref(ROOT/'docs/adaptive-etf-supplier-delivery-development.md'),ref(ROOT/'tools/aer_development_evaluation.py'),
            ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'selection_card':selection,'diagnostic_code_ref':ref(__file__)}
    OUT.mkdir();write_json(OUT/'design.json',{'plan':plan,'providers':providers,'mandate':m})
    ledger.plan(plan)
    result,bundle,development,review=evaluate(ledger,ROOT,OUT,m,providers,plan,'raw_delivery')
    write_json(ROOT/'reports/aer-supplier-delivery-development.json',{'result':result,'evidence_ref':bundle,
        'development_metrics':development,'handoff':ledger.handoff(compact=True)})
    print(json.dumps({'result':result,'development_metrics':development,'review':review},ensure_ascii=False))


if __name__=='__main__':main()
