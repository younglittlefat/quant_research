"""Resume A211 before-plan metadata rejection without revising budget twice."""
from copy import deepcopy
from pathlib import Path
import json, shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref
from aer_announced_cash_development import ROOT, OUT, PREP, HISTORY, TRIAL, DIRECTION, CAP, WINDOW, PARENT, CODE, git

FAILURE = ROOT/'artifacts/aer-announced-cash-startup-failure-v1'
RECOVERY = ROOT/'artifacts/aer-announced-cash-recovery-v1'


def main():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=l.status(); state=before['state']; h=l.handoff(compact=True)
    assert before == read_json(FAILURE/'lane-after.json') and h['lease'] is None and not h['pending_trials']
    assert TRIAL not in state['trials'] and state['mode']=='focused' and state['directions'][DIRECTION]['status']=='active'
    assert git('rev-parse','HEAD') == PARENT and not RECOVERY.exists()
    original=read_json(PREP/'lane-before.json')['state']; mandate=l.mandate(state)
    assert mandate == read_json(PREP/'mandate.json')
    for k in ['used','trials','exposures','rounds','confirmations']: assert state[k]==original[k]
    assert state['versions'][:-1]==original['versions']
    expected=deepcopy(l.mandate(original)); expected['budget']['trials']+=1; expected['budget']['attempts']+=1
    expected['plan_allocation']['research']+=1; expected['requirements_ref']=mandate['requirements_ref']; assert expected==mandate
    pf=read_json(PREP/'preflight.json')
    for n,r in pf['code_refs'].items(): assert file_hash(ROOT/n)==r['sha256']
    for n,sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n)==sha
    checked=[]
    for directory in [PREP,HISTORY,FAILURE]:
        bundle=ref(directory/'artifact_bundle.json'); m=read_json(s.resolve(bundle['sha256']))['files']
        for n,r in m.items(): assert (directory/n).read_bytes()==s.resolve(r['sha256']).read_bytes()
        checked.append({'bundle':bundle,'members':len(m)})
    for r in read_json(PREP/'input-proofs.json')['references']: assert file_hash(OUT/r['destination'])==r['ref']['sha256']
    prep=ref(PREP/'artifact_bundle.json')
    application=read_json(HISTORY/'history-application.json'); memory=application['memory_application']+' '+' '.join(application['limits'])
    e = Experiment(item_id='A211-01',lane=mandate['lane'],round_number=211,mechanism=DIRECTION,
        hypothesis='Higher currently announced ETF cash relative to formation price may attract pre-record cash-income clientele demand beyond equalweight ownership of the same announced ETFs.',
        falsifier='Insufficient activity or original power versus Base/equal-announced control, no after-cost increment or worse risk; arbitrage, early pricing and crossasset differences may dominate.',
        formula='Each23:59Shanghai,eligible retainedschedule ifknownandnextsession<=record andnextsession<ex. Y=sum qualifiedcash/currentrawclose perETF. Information p=Y/sumY; equal-announced p=1/N. Raw=.8Base+.2BaseGross*p; each independentlyCov63downscale<=BaseRisk,longonly,gross<=Base. Noeligibleorinvalidrisk/observations=>bothBase; sourceuniterrorsreject. T+1firstprint,dailyrecompute,no retuning.',
        formula_key='a211_announced_cash_magnitude_pre_record_v1',sources=('retained_fund_div_implementation_schedules','qualified_share_unit_cash_price','fund_daily','official_trade_cal'),
        timing='Ownconditionalannouncement andsharebasis<=23:59Shanghai, nextknownsession<=record andstrictlybeforeex; no realcredit/firstvintage claim.',
        universe='All44prior-qualifiedactualETFcarriers; dynamicsource-eligiblebasket with every possible developmentrecipient predeclared required.',
        comparison='ActualdailyBase andsame-announcementequalweightcontrol;cashmagnitude deleted only; independentBaseexantecaps, samecapital andnormal/cost-onlyT+1.',
        historical_delta=memory,holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection = {'history_ref':pf['history_ref'],'preparation_ref':prep,'data_ready_before_design':pf['sources'],
        'data_scope':pf['source_scope'],'history_application':memory,'required_instruments':pf['required_instruments'],
        'required_codes_rule':pf['required_codes_rule'],'single_eligible_is_equal_control':True,
        'full_input_scope_preserved':'44carriers/1222sessions/53768carrier-days;565marketmembers restored beforeactualprepare.',
        'matched_control':'Sameeligiblecode/timebasket,equalallocationdeletesrelativecashamount;realizedrisk,cash,beta,feesnot assumedmatched.',
        'power':'Original20dayblocks,alpha.05/4,1ppannualMDE,80%,12interventions/42activedays;609previouslyexposeddays.',
        'stop':'Anynecessarygatefailure => nofullreturns, no adjacentparameter/scope/capital/frequency retune.'}
    plan = {'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development','window':WINDOW,
        'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':CAP},'expected':e.hypothesis,'falsifier':e.falsifier,
        'experiment':e.to_dict(),'candidate':pf['providers']['information'],'controls':{'equal_announced':pf['providers']['equal_announced']},
        'memory_application':memory,'required_instruments':pf['required_instruments'],'selection_card':selection,
        'data_refs':[*pf['sources'].values(),pf['source144_audit_ref'],pf['history_ref'],prep,mandate['requirements_ref'],
            ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'diagnostic_code_ref':ref(__file__)}
    selection.update(history_refs=[pf['history_ref']], mechanism_difference=e.formula,
        data_availability={'source144':pf['sources']['source144'],'market131':pf['sources']['market131'],'scope':pf['source_scope']},
        matched_controls=selection['matched_control'],
        observations='609 already exposed development sessions; announcement clusters and overlapping schedules are dependent. Full source scope remains44carriers/1222sessions.',
        active_risk_assumptions='Each role independently uses trailing63session observed return covariance capped at Base forecast variance; long-only and no excess gross. This does not certify realized risk, daily independence, opening liquidity or future power.',
        effect_threshold=.01,power_method=selection['power'],falsifier=e.falsifier,stop_condition=selection['stop'])
    validate_selection(selection,ROOT)
    RECOVERY.mkdir(); shutil.copyfile(__file__,RECOVERY/Path(__file__).name)
    write_json(RECOVERY/'corrected-plan.json',plan)
    write_json(RECOVERY/'preflight.json',{'before_sha256':before['sha256'],'verified_bundles':checked,'failure_ref':ref(FAILURE/'artifact_bundle.json'),
        'repeated_budget_revision':False,'formula_parameters_sources_controls_windows_thresholds_changed':False,
        'correction':'Supply existing required selection-card field names and explicit observations/risk assumptions from the frozen contract. No new market request, source or target calculation.',
        'corrected_selection_validated':True,'provider_ref':pf['code_refs']['tools/aer_announced_cash_provider.py']})
    recovery=s.freeze_tree(RECOVERY); plan['data_refs'].append(recovery)
    assert l.status()==before
    l.plan(plan)
    for source,name in [(PREP,'preparation'),(HISTORY,'history'),(FAILURE,'startup-failure'),(RECOVERY,'recovery')]: shutil.copytree(source,OUT/'provenance'/name)
    write_json(OUT/'design.json',{'plan':plan,'providers':pf['providers'],'mandate':mandate})
    write_json(OUT/'selection.json',selection); write_json(OUT/'experiment.json',e.to_dict())
    result,bundle,development,review=evaluate(l,ROOT,OUT,mandate,pf['providers'],plan,'equal_announced')
    summary={'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,
        'preparation_ref':prep,'history_ref':pf['history_ref'],'startup_failure_ref':ref(FAILURE/'artifact_bundle.json'),
        'recovery_ref':recovery,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-announced-cash-development.json'; write_json(p,summary)
    obj=s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==summary
    print(json.dumps({'result':result,'evidence_ref':bundle},ensure_ascii=False),flush=True)


if __name__=='__main__': main()
