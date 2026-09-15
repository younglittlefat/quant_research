"""One preregistered A212 study after source148 and exact history56."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref
from aer_hydro_thermal_provider import EQUITY, BOND, ROLES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-hydro-thermal-development-v1'
PREP = ROOT/'artifacts/aer-hydro-thermal-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v56'
TEST = ROOT/'artifacts/aer-hydro-thermal-test-v1'
BEFORE = 'a7dd3f185fa9c64ba990009109866ad11fea97699d7dd763bfefecea11cb7f03'
PARENT = '43709e7b20a035a2b89fb4c6be2cba649f4cd481'
TRIAL = 'AER-HYDRO-THERMAL-DEVELOPMENT-149'
DIRECTION = 'hydro-contraction-thermal-expansion-coal-demand'
CAP = 320*1024**2
SECONDS = 1200
WINDOW = {'start': '2021-07-01', 'end': '2023-12-29'}
CODE = ['tools/aer_hydro_thermal_development.py', 'tools/aer_hydro_thermal_provider.py', 'tests/test_aer_hydro_thermal.py',
    'docs/adaptive-etf-hydro-thermal-development.md', 'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    review = read_json(ROOT/'reports/aer-power-market-review.json')
    assert before['sha256'] == BEFORE == review['ledger_sha256'] and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 212
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    test = read_json(TEST/'test-receipt.json'); assert test['returncode'] == 0
    for name, sha in test['code_hashes'].items(): assert file_hash(ROOT/name) == sha
    app = read_json(HISTORY/'history-application.json'); assert app['actual_preparation_ref'] == review['source_ref'] and not app['candidate_designed']
    for name, item in read_json(s.resolve(review['history_ref']['sha256']))['files'].items():
        assert file_hash(HISTORY/Path(name)) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    source = review['source_ref']; m = read_json(s.resolve(source['sha256']))['files']
    market = read_json(s.resolve(m['market-validation.json']['sha256']))
    qualification = read_json(s.resolve(m['input-qualification.json']['sha256']))
    assert qualification['actual_provider_prepare_completed'] and qualification['source_ready_for_development']
    assert qualification['market_members_copied'] == 565 and qualification['actual_formation_dates'] == 1222
    assert qualification['base_target_cells_equal'] == 53768 and not qualification['deployment_allowed']
    assert market['original_base_provider'] == l.mandate(before['state'])['benchmarks']['deployed']
    assert len(market['permission_receipts']) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    prefix = 'inputs/market131/market127/'
    selected = {n: r for n, r in m.items() if n.startswith(prefix)}; assert len(selected) == 565
    selected.update({n: m[n] for n in ['inputs/source147/monthly-power-input.json', 'inputs/source147/daily-power-input.parquet', 'inputs/source147/daily-power-prefixes.json']})
    OUT.mkdir(); PREP.mkdir(); started = time.perf_counter(); proofs = []
    for name, item in selected.items():
        path = OUT/'source148'/name; path.parent.mkdir(parents=True, exist_ok=True)
        raw = s.resolve(item['sha256']).read_bytes(); assert len(raw) == item['byte_size']; path.write_bytes(raw)
        assert file_hash(path) == item['sha256']
        proofs.append({'member': name, 'ref': item, 'destination': path.relative_to(OUT).as_posix()})
    oldroot = str(ROOT/'artifacts/aer-power-market-preflight-v1/inputs/market131/market127')
    newroot = str(OUT/'source148/inputs/market131/market127')
    def relocate(v):
        if isinstance(v, dict): return {k: relocate(x) for k, x in v.items()}
        if isinstance(v, list): return [relocate(x) for x in v]
        if isinstance(v, str) and v.startswith(oldroot): return newroot+v[len(oldroot):]
        return v
    config = relocate(market['actual_relocated_config']); assert config['snapshot_root'].startswith(newroot)
    providers = {'deployed': deepcopy(l.mandate(before['state'])['benchmarks']['deployed'])}
    providers['deployed']['config'] = config
    for role in ROLES:
        p = deepcopy(providers['deployed']); p.update(entrypoint=ref(ROOT/'tools/aer_hydro_thermal_provider.py'),
            strategy_id='A212/hydro-thermal-coal-demand/'+role, dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(Path(newroot)/'return-library44.parquet'),
            observed_ref=ref(Path(newroot)/'observed-components44.parquet'), power_monthly_ref=ref(OUT/'source148/inputs/source147/monthly-power-input.json'))
        providers[role] = p
    write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    write_json(PREP/'input-proofs.json', {'source_ref': source, 'selection': selected, 'references': proofs,
        'market565_copied': True, 'preparation_seconds': time.perf_counter()-started, 'new_candidate_targets': False})
    for name in CODE:
        path = PREP/'code'/name; path.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, path)
    shutil.copytree(TEST, PREP/'test-evidence')
    write_json(PREP/'preflight.json', {'source148_ref': source, 'source148_review_ref': review['review_ref'],
        'source148_recovery_ref': review['recovery_ref'], 'source148_post_ref': ref(ROOT/'artifacts/aer-power-market-post-v1/artifact_bundle.json'),
        'history_ref': review['history_ref'], 'source_qualification': qualification,
        'actual_market_validation': market, 'providers': providers, 'required_instruments': {r: [EQUITY, BOND] for r in ROLES},
        'config_relocation': {'source_root': oldroot, 'destination_root': newroot},
        'code_refs': {n: ref(ROOT/n) for n in CODE}, 'tracked_source_hashes': {n: file_hash(ROOT/n) for n in git('ls-files', 'src').splitlines()},
        'git_parent': PARENT, 'data_ready_before_design': True, 'new_targets': False})
    assert l.status() == before
    print(json.dumps({'copied_members': len(selected), 'market_members': 565, 'central_unchanged': True, 'new_targets': False}), flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before == read_json(PREP/'lane-before.json') and before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials']
    assert h['next_round'] == 212 and git('rev-parse', 'HEAD') == PARENT
    assert state['used']['trials'] == old['budget']['trials'] == 148 and state['used']['attempts'] == old['budget']['attempts'] == 147
    assert old['plan_allocation'] == {'engineering': 127, 'research': 21}
    pf = read_json(PREP/'preflight.json')
    for n, r in pf['code_refs'].items(): assert file_hash(ROOT/n) == r['sha256']
    for n, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n) == sha
    for row in read_json(PREP/'input-proofs.json')['references']: assert file_hash(OUT/row['destination']) == row['ref']['sha256']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['research'] += 1; mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-hydro-thermal-development.md')
    write_json(PREP/'mandate.json', mandate); prep = s.freeze_tree(PREP)
    app = read_json(HISTORY/'history-application.json'); memory = app['memory_application']+' '+' '.join(app['limits'])
    e = Experiment(item_id='A212-01', lane=mandate['lane'], round_number=212, mechanism=DIRECTION,
        hypothesis='Observed hydro contraction alongside thermal expansion may contain incremental fuel-demand pressure information for coal-sector cashflow expectations beyond thermal growth alone; physical substitution and weather causality are not identified.',
        falsifier='Insufficient original activity or power versus Base/thermal-only control, no after-cost increment or worse risk. Total demand, gas generation, geography, imports/stocks, long contracts, policy, early pricing or valuations may dominate.',
        formula='Latest retained own-publication monthly/JanFebcombined report by23:59Shanghai: T=thermalofficialcomparableYoY,H=hydroYoY. information p=1ifT>0andH<0else0;thermal_only p=1ifT>0else0. Raw=.8Base+.2BaseGross*(p515220+(1-p)511260). Each independentlyCov63downscale<=BaseRisk,gross<=Base,longonly. Missingreport/risk/requiredobservations=>bothBase; invalidsource rejects. Dailyrecompute,T+1firstprint,no retuning.',
        formula_key='a212_hydro_contraction_thermal_expansion_v1',
        sources=('retained_NBS_power_type_official_comparable_growth', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Retained own-publication clocks at23:59Shanghai;latest report persists untilnext. Conditional current originals,425conservative version gaps retained;T+1firstprint,notfirstvintage orproduction certification.',
        universe='All44actualqualifiedETFcarriers preserved; predefined20%Basegrossbasket515220.SHcoal-sector equities and511260.SH10yeargovernmentbondETF, bothrequired.',
        comparison='ActualdailyBase andthermal_only control deletinghydrocondition; identicalinputs,capital,cost,clock and independentBaseexanterisk caps. Realized beta,cash,feesandduration notassumedmatched.',
        historical_delta=memory, holding_sessions=1, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [pf['history_ref']], 'history_application': memory, 'preparation_ref': prep,
        'mechanism_difference': e.hypothesis+' Hydro-deleted thermal control; no USdrought-soymeal, liquidityskip, PMI or operating-leverage proxy repeat.',
        'data_availability': {'actual_ready_before_design': pf['source148_ref'], 'scope': pf['source_qualification'],
            'full_market_members': 565, 'source148_audit': pf['source148_review_ref']},
        'matched_controls': e.comparison, 'observations': '609 already exposed development sessions; monthly/JanFebcombined releases and daily target persistence are dependent, not extra independent observations.',
        'active_risk_assumptions': 'Eachrole independently uses63observed-session covariance and downsizes only to Base forecastvariance and gross. No claim of realized risk match, openingdepth, independence or future power.',
        'required_instruments': pf['required_instruments'], 'effect_threshold': .01,
        'power_method': 'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': e.falsifier, 'stop_condition': 'Anyoriginalgatefails=>no fullreturns and no sign/threshold/report/season/ratio/capital/carrier/frequency retune.'}
    validate_selection(selection, ROOT)
    assert selection['effect_threshold'] == mandate['criteria']['min_annual_return_gap']
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development', 'window': WINDOW,
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP}, 'expected': e.hypothesis, 'falsifier': e.falsifier,
        'experiment': e.to_dict(), 'candidate': pf['providers']['information'], 'controls': {'thermal_only': pf['providers']['thermal_only']},
        'memory_application': memory, 'required_instruments': pf['required_instruments'], 'selection_card': selection,
        'data_refs': [pf['source148_ref'], pf['source148_review_ref'], pf['source148_recovery_ref'], pf['source148_post_ref'],
            pf['history_ref'], prep, mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'),
            ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')], 'diagnostic_code_ref': ref(__file__)}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source148 fullactualmarket/power preparation and history56 exactdrought/liquidity review completed beforeone distinct power-composition hypothesis. Addone researchplan/attempt; all otherceilings,priorcosts/results/exposure/confirmations/science unchanged.'})
    changed = l.status()['state']
    for k in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[k] == state[k]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '水电收缩与火电扩张下的潜在燃料需求替代', 'difference': selection['mechanism_difference']+' '+memory,
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': e.falsifier, 'priority_reason': e.hypothesis,
        'memory_query': 'hydro thermal', 'memory_application': memory, 'history_refs': [pf['history_ref'], pf['source148_ref']]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': e.hypothesis,
              'next_action': 'Execute frozenA212target,requiredcapital/participation andfourdevelopment gates;no retuning.'})
    l.plan(plan)
    shutil.copytree(PREP, OUT/'provenance/preparation'); shutil.copytree(HISTORY, OUT/'provenance/history')
    write_json(OUT/'design.json', {'plan': plan, 'providers': pf['providers'], 'mandate': mandate})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', e.to_dict())
    result, bundle, development, review = evaluate(l, ROOT, OUT, mandate, pf['providers'], plan, 'thermal_only')
    report = {'result': result, 'development_metrics': development, 'development_review': review, 'evidence_ref': bundle,
        'preparation_ref': prep, 'history_ref': pf['history_ref'], 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-hydro-thermal-development.json'; write_json(p, report)
    obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'result': result, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['prepare', 'run']); {'prepare': prepare, 'run': run}[p.parse_args().action]()
