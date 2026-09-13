"""One A211 study after source144 readiness and fresh exact history54 recall."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, shutil, subprocess, time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref
from aer_announced_cash_provider import required_codes, ROLES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-announced-cash-development-v1'
PREP = ROOT/'artifacts/aer-announced-cash-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v54'
TEST = ROOT/'artifacts/aer-announced-cash-test-v1'
BEFORE = 'd1acad922a66d17b9833bd0d70e5d220f6543dc319b5e85e4857150c9d1a8665'
PARENT = '18e7b0d47b361217068a3741a7e36e2d968952aa'
TRIAL = 'AER-ANNOUNCED-CASH-DEVELOPMENT-145'
DIRECTION = 'announced-etf-cash-magnitude-pre-record-demand'
CAP = 512*1024**2
CODE = ['tools/aer_cash_demand_history.py', 'tools/aer_announced_cash_provider.py', 'tools/aer_announced_cash_development.py',
    'tests/test_aer_announced_cash.py', 'docs/adaptive-etf-announced-cash-development.md',
    'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']
WINDOW = {'start':'2021-07-01','end':'2023-12-29'}


def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status()
    h = l.handoff(compact=True)
    assert before == read_json(HISTORY/'lane-before.json') and before['sha256'] == BEFORE
    assert h['lease'] is None and not h['pending_trials'] and h['next_round'] == 211 and git('rev-parse','HEAD') == PARENT
    assert h['budget_remaining']['seconds'] >= 1200 and h['budget_remaining']['storage_bytes'] >= CAP
    assert not OUT.exists() and not PREP.exists(); OUT.mkdir(); PREP.mkdir()
    started = time.perf_counter(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    app = read_json(HISTORY/'history-application.json'); proofs = []
    history_ref = ref(HISTORY/'artifact_bundle.json')
    for n,r in read_json(s.resolve(history_ref['sha256']))['files'].items(): assert (HISTORY/n).read_bytes() == s.resolve(r['sha256']).read_bytes()
    sources = {'market131': app['market131_ref'], 'source144': app['source144_ready_ref']}; manifests = {}
    for label,bundle in sources.items(): manifests[label] = read_json(s.resolve(bundle['sha256']))['files']
    names144 = ['review.json','input-qualification.json','active-share-unit-input.parquet',
        'source143/inputs/source142/retained-schedules.json','source143/inputs/source142/daily-schedule-input.parquet']
    selections = {'market131':{n:r for n,r in manifests['market131'].items() if n.startswith('market127/')},
                  'source144':{n:manifests['source144'][n] for n in names144}}
    assert len(selections['market131']) == 565
    for label,chosen in selections.items():
        for name,item in chosen.items():
            path = OUT/'inputs'/label/name; path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(s.resolve(item['sha256']).read_bytes()); assert file_hash(path) == item['sha256']
            proofs.append({'source':label,'member':name,'ref':item,'destination':str(path.relative_to(OUT))})
    market = read_json(s.resolve(manifests['market131']['market-validation.json']['sha256']))
    write_json(PREP/'market131-validation.json', market)
    q = read_json(OUT/'inputs/source144/input-qualification.json')
    assert q['source_ready_for_development'] and q['active_schedule_rows'] == 437 and q['actual_carrier_days'] == 53768
    assert not q['immutable_first_vintage_certified'] and not q['event_history_complete']
    assert market['source_preflight']['execution_inputs_ready'] and market['snapshot_identity'] == '07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb'
    assert market['shared_market_files_verified_and_copied'] == 565 and market['base_target_cells_equal'] == 53768
    assert all(p['status'] == 'verified' and p['points'] <= 8000 for p in market['permission_receipts'])
    source_root = str(ROOT/'artifacts/aer-energy-output-daily-v1/market127')
    destination_root = str(OUT/'inputs/market131/market127')
    def relocate(value):
        if isinstance(value,dict): return {k:relocate(v) for k,v in value.items()}
        if isinstance(value,list): return [relocate(v) for v in value]
        if isinstance(value,str) and value.startswith(source_root): return destination_root+value[len(source_root):]
        return value
    config = relocate(market['actual_relocated_config'])
    assert config['snapshot_root'].startswith(destination_root)
    active = pd.read_parquet(OUT/'inputs/source144/active-share-unit-input.parquet')
    active.formation_date = pd.to_datetime(active.formation_date)
    schedule_ref = ref(OUT/'inputs/source144/source143/inputs/source142/retained-schedules.json')
    schedules = {r['schedule_id']:r for r in read_json(schedule_ref['path'])['schedules']}
    rows = read_json(config['calendar_ref']['path'])['rows']
    calendar = pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in rows if r['is_open']}))
    dates = calendar[(calendar >= WINDOW['start']) & (calendar <= WINDOW['end'])]; assert len(dates) == 609
    required = required_codes(active,schedules,calendar,dates); assert required
    test = read_json(TEST/'test-receipt.json'); assert test['returncode'] == 0
    for name,sha in test['code_hashes'].items(): assert file_hash(ROOT/name) == sha
    providers = {'deployed':deepcopy(l.mandate(before['state'])['benchmarks']['deployed'])}
    providers['deployed']['config'] = config
    for role in ROLES:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT/'tools/aer_announced_cash_provider.py'), strategy_id='A211/announced-cash-demand/'+role,
                 dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(OUT/'inputs/market131/market127/return-library44.parquet'),
            observed_ref=ref(OUT/'inputs/market131/market127/observed-components44.parquet'),
            cash_input_ref=ref(OUT/'inputs/source144/active-share-unit-input.parquet'), schedules_ref=schedule_ref)
        providers[role] = p
    for name in CODE:
        path = PREP/'code'/name; path.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,path)
    shutil.copytree(TEST,PREP/'test-evidence')
    write_json(PREP/'input-proofs.json',{'sources':sources,'selections':selections,'references':proofs,
        'market565_copied':True,'preparation_seconds':time.perf_counter()-started,'new_accounts':0,'candidate_targets_generated':False})
    write_json(PREP/'preflight.json',{'history_ref':history_ref,'sources':sources,'source144_audit_ref':app['source144_audit_ref'],
        'source_scope':q,'market_snapshot_identity':market['snapshot_identity'],'providers':providers,
        'required_instruments':{role:required for role in ROLES},'required_codes_rule':'All source/calendar-eligible development recipients before target or risk calculation; no post-target deletion.',
        'code_refs':{name:ref(ROOT/name) for name in CODE},'git_parent':PARENT,
        'tracked_source_hashes':{name:file_hash(ROOT/name) for name in git('ls-files','src').splitlines()},
        'original_base_provider':l.mandate(before['state'])['benchmarks']['deployed'],
        'config_relocation':{'source_root':source_root,'destination_root':destination_root},'old_snapshot_members_changed':False})
    assert l.status() == before
    print(json.dumps({'market_members':565,'required_instruments':required,'new_targets':False,'central_unchanged':True}),flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before = l.status(); state = before['state']; old = deepcopy(l.mandate(state)); h = l.handoff(compact=True)
    assert before == read_json(PREP/'lane-before.json') and before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials']
    assert git('rev-parse','HEAD') == PARENT and h['next_round'] == 211
    assert state['used']['trials'] == old['budget']['trials'] == 144 and state['used']['attempts'] == old['budget']['attempts'] == 143
    assert old['plan_allocation'] == {'engineering':124,'research':20}
    pf = read_json(PREP/'preflight.json')
    for name,r in pf['code_refs'].items(): assert file_hash(ROOT/name) == r['sha256']
    assert all(file_hash(ROOT/n) == sha for n,sha in pf['tracked_source_hashes'].items())
    for row in read_json(PREP/'input-proofs.json')['references']: assert file_hash(OUT/row['destination']) == row['ref']['sha256']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['research'] += 1; mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-announced-cash-development.md')
    write_json(PREP/'mandate.json',mandate); prep = s.freeze_tree(PREP)
    application = read_json(HISTORY/'history-application.json'); memory = application['memory_application']+' '+' '.join(application['limits'])
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source144completed exactcash/price input before history54 andone preregisteredpre-record demand hypothesis. Addone researchplan/attempt; otherceilings,oldconsumption,failures,exposure,rounds,confirmationsandscientificgates unchanged.'})
    changed = l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']: assert changed[key] == state[key]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'ETF已公告现金比例与登记前现金收入需求',
        'difference':memory,'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'No sufficient activity and power versus Base and same-announcement equalweight control; no after-cost increment or worse risk.',
        'priority_reason':'All44marketinputs and437conditionalshare-unit fields arequalified beforethisone cash-magnitude demandhypothesis. No wealth creation from cash distribution.',
        'memory_query':'dividend capture','memory_application':memory,'history_refs':[pf['history_ref'],*pf['sources'].values()]})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Single announced cash-magnitude demand hypothesis with same-event magnitude-deleted control.',
        'next_action':'Frozen target, necessary recipient feasibility/participation and original four development gates; no threshold tuning.'})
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
    l.plan(plan); shutil.copytree(PREP,OUT/'provenance/preparation'); shutil.copytree(HISTORY,OUT/'provenance/history')
    write_json(OUT/'design.json',{'plan':plan,'providers':pf['providers'],'mandate':mandate})
    write_json(OUT/'selection.json',selection); write_json(OUT/'experiment.json',e.to_dict())
    result,bundle,development,review = evaluate(l,ROOT,OUT,mandate,pf['providers'],plan,'equal_announced')
    summary = {'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,
        'preparation_ref':prep,'history_ref':pf['history_ref'],'handoff':l.handoff(compact=True)}
    p = ROOT/'reports/aer-announced-cash-development.json'; write_json(p,summary)
    obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == summary
    print(json.dumps({'result':result,'evidence_ref':bundle},ensure_ascii=False),flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['prepare','run']); {'prepare':prepare,'run':run}[p.parse_args().action]()
