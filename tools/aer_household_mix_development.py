"""A213 single preregistered borrower-sector study after Source150/history58."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import subprocess
import sys
import time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref
from aer_household_mix_provider import EQUITY, BOND, ROLES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-household-mix-development-v1'
PREP = ROOT/'artifacts/aer-household-mix-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v58'
TEST = ROOT/'artifacts/aer-household-mix-test-v1'
BEFORE = '3d10a5abef18c04d47fca75916c06310fcfa3b1d8d398a9847eda69da97ae562'
PARENT = 'd4cb7365a177275bbd716fece6fe57cddffbc9b6'
TRIAL = 'AER-HOUSEHOLD-MIX-DEVELOPMENT-151'
DIRECTION = 'household-enterprise-borrower-mix-bank-equity'
CAP = 320*1024**2
SECONDS = 1200
WINDOW = {'start': '2021-07-01', 'end': '2023-12-29'}
CODE = ['tools/aer_household_mix_provider.py', 'tools/aer_household_mix_development.py', 'tests/test_aer_household_mix.py',
    'docs/adaptive-etf-household-mix-development.md', 'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def test():
    assert not TEST.exists(); TEST.mkdir()
    cmd = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_aer_household_mix.py']
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    (TEST/'stdout.txt').write_bytes(p.stdout); (TEST/'stderr.txt').write_bytes(p.stderr)
    write_json(TEST/'test-receipt.json', {'command': cmd, 'returncode': p.returncode,
        'code_hashes': {n: file_hash(ROOT/n) for n in CODE}, 'synthetic_only': True, 'temporary_directory_created': False})
    print(p.stdout.decode('utf-8-sig'), flush=True); assert p.returncode == 0


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True); review = read_json(ROOT/'reports/aer-credit-tail-review.json')
    assert before['sha256'] == BEFORE == review['ledger_sha256'] and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 213
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes']+256*1024**2 >= CAP
    receipt = read_json(TEST/'test-receipt.json'); assert receipt['returncode'] == 0
    for name, sha in receipt['code_hashes'].items(): assert file_hash(ROOT/name) == sha
    app = read_json(HISTORY/'history-application.json'); assert app['source150_ref'] == review['source_ref'] and app['actual_input_qualified_before_design']
    history = ref(HISTORY/'artifact_bundle.json')
    for name, item in read_json(s.resolve(history['sha256']))['files'].items():
        assert file_hash(HISTORY/Path(name)) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    source = review['source_ref']; members = read_json(s.resolve(source['sha256']))['files']
    market = read_json(s.resolve(members['market-validation.json']['sha256']))
    qualification = read_json(s.resolve(members['input-qualification.json']['sha256']))
    assert qualification['actual_provider_prepare_completed'] and qualification['source_ready_for_development']
    assert qualification['market_members_copied'] == 565 and qualification['actual_formation_dates'] == 1222 and qualification['base_target_cells_equal'] == 53768
    assert len(market['permission_receipts']) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    assert app['carrier_selection']['bank']['ts_code'] == EQUITY and app['carrier_selection']['bond']['ts_code'] == BOND
    selected = {n: r for n, r in members.items() if n.startswith('inputs/market148/')}; assert len(selected) == 565
    selected.update({n: members[n] for n in ['release_based_monthly_changes.parquet', 'daily-common-loan-input.parquet',
        'monthly-source-lineage.json', 'field-validation.json']})
    OUT.mkdir(); PREP.mkdir(); started = time.perf_counter(); proofs = []
    for name, item in selected.items():
        path = OUT/'source150'/name; path.parent.mkdir(parents=True, exist_ok=True)
        raw = s.resolve(item['sha256']).read_bytes(); assert len(raw) == item['byte_size']; path.write_bytes(raw)
        assert file_hash(path) == item['sha256']; proofs.append({'member': name, 'ref': item, 'destination': path.relative_to(OUT).as_posix()})
    oldroot = str(ROOT/'artifacts/aer-credit-tail-source-v1/inputs/market148'); newroot = str(OUT/'source150/inputs/market148')
    def relocate(v):
        if isinstance(v, dict): return {k: relocate(x) for k, x in v.items()}
        if isinstance(v, list): return [relocate(x) for x in v]
        if isinstance(v, str) and v.startswith(oldroot): return newroot+v[len(oldroot):]
        return v
    config = relocate(market['actual_relocated_config']); assert config['snapshot_root'].startswith(newroot)
    providers = {'deployed': deepcopy(l.mandate(before['state'])['benchmarks']['deployed'])}; providers['deployed']['config'] = config
    for role in ROLES:
        p = deepcopy(providers['deployed']); p.update(entrypoint=ref(ROOT/'tools/aer_household_mix_provider.py'),
            strategy_id='A213/household-enterprise-bank/'+role, dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(Path(newroot)/'return-library44.parquet'),
            observed_ref=ref(Path(newroot)/'observed-components44.parquet'), loan_monthly_ref=ref(OUT/'source150/release_based_monthly_changes.parquet'))
        providers[role] = p
    write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    write_json(PREP/'input-proofs.json', {'source_ref': source, 'selection': selected, 'references': proofs,
        'market565_copied': True, 'preparation_seconds': time.perf_counter()-started, 'new_candidate_targets': False})
    for name in CODE:
        path = PREP/'code'/name; path.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, path)
    shutil.copytree(TEST, PREP/'test-evidence')
    write_json(PREP/'preflight.json', {'source150_ref': source, 'source150_review_ref': review['review_ref'],
        'source150_post_ref': ref(ROOT/'artifacts/aer-credit-tail-post-v1/artifact_bundle.json'), 'history57_ref': review['history_ref'],
        'history_ref': history, 'source_qualification': qualification, 'actual_market_validation': market,
        'original_base_provider': l.mandate(before['state'])['benchmarks']['deployed'], 'providers': providers,
        'required_instruments': {r: [EQUITY, BOND] for r in ROLES}, 'carrier_selection': app['carrier_selection'],
        'config_relocation': {'source_root': oldroot, 'destination_root': newroot}, 'code_refs': {n: ref(ROOT/n) for n in CODE},
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in git('ls-files', 'src').splitlines()},
        'git_parent': PARENT, 'data_ready_before_design': True, 'new_targets': False})
    assert l.status() == before
    print(json.dumps({'copied_members': len(selected), 'market_members': 565, 'central_unchanged': True, 'new_targets': False}), flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before == read_json(PREP/'lane-before.json') and before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials']
    assert h['next_round'] == 213 and git('rev-parse', 'HEAD') == PARENT
    assert state['used']['trials'] == old['budget']['trials'] == 150 and state['used']['attempts'] == old['budget']['attempts'] == 149
    assert old['plan_allocation'] == {'engineering': 128, 'research': 22}
    pf = read_json(PREP/'preflight.json')
    for n, r in pf['code_refs'].items(): assert file_hash(ROOT/n) == r['sha256']
    for n, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n) == sha
    for row in read_json(PREP/'input-proofs.json')['references']: assert file_hash(OUT/row['destination']) == row['ref']['sha256']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['storage_bytes'] += 256*1024**2
    mandate['plan_allocation']['research'] += 1; mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-household-mix-development.md')
    write_json(PREP/'mandate.json', mandate); prep = s.freeze_tree(PREP)
    app = read_json(HISTORY/'history-application.json'); memory = app['memory_application']+' '+' '.join(app['limits'])
    e = Experiment(item_id='A213-01', lane=mandate['lane'], round_number=213, mechanism=DIRECTION,
        hypothesis='Stronger net household financing relative to enterprise financing may reveal borrower-sector composition and commercial loan demand relevant to domestic bank cashflow expectations, improving bank-equity/governmentbond allocation beyond fixed bank exposure. Pricing, quality and causal demand are not measured.',
        falsifier='Original activity,capital,participation,power or fullrisk/aftercost gates fail. Loan supply, policy-directed enterprise credit, seasonality, repayments, housing losses, deposit costs and prior pricing may dominate the presumed household mix benefit.',
        formula='LatestSource150monthlychangesH=household_total,C=corporate_total by23:59Shanghai. q=(H-C)/(absH+absC),q0ifboth0;informationp=(1+q)/2;fixed_bankp.5. Raw=.8Base+.2BaseGross*(p512700+(1-p)511260). Eachrole independentlyCov63downscales<=BaseRisk,gross<=Base,longonly. Missingreport/risk/requiredobservations=>bothBase; invalidsource rejects. Dailyrecompute,T+1firstprint. No lag/window/seasonality/threshold tuning.',
        formula_key='a213_signed_household_enterprise_financing_balance_v1',
        sources=('retained_PBOC_common_loan_release_changes', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Latest retained own-publication common-loan record<=23:59Shanghai; source150sixfieldscope,38YTDdifferences maycontain revisions;noimmutablefirstvintage. T+1firstprint.',
        universe='All44actualqualifiedETFcarriers preserved;20%Basegrossbasket512700.SHbank399986 and511260.SH10yeargovernmentbond, bothrequired. Bankearliestlistedamongpriorqualifiedbankcarriers, no return-selection.',
        comparison='ActualdailyBase and fixed_bank p.5 deleting borrower composition; identicalinputs,capital,cost,clock and independent Baseexanteriskcaps. Realized beta,cash,feesandduration notassumedmatched.',
        historical_delta=memory, holding_sessions=1, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [pf['history_ref'], pf['history57_ref']], 'history_application': memory, 'preparation_ref': prep,
        'mechanism_difference': e.hypothesis+' Borrower-sector lendercashflow question, not corporate maturity/investment, foreigncurrency geography, USreserve orHKcurrencyboard mechanisms.',
        'data_availability': {'actual_ready_before_design': pf['source150_ref'], 'scope': pf['source_qualification'],
            'full_market_members': 565, 'source150_audit': pf['source150_review_ref']},
        'matched_controls': e.comparison, 'observations': '609alreadyexposeddevelopment sessions;monthlyreports anddaily reuse aredependent, notextra independent observations.',
        'active_risk_assumptions': 'Eachrole independentlyuses63session covariance,downsizes only to Baseforecastvariance/gross. No realizedrisk,openingdepth,sourcevintage orfuturepower certification.',
        'required_instruments': pf['required_instruments'], 'effect_threshold': .01,
        'power_method': 'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': e.falsifier, 'stop_condition': 'Anyoriginalgatefails=>no fullreturns and no sign/denominator/carrier/control/ratio/capital/frequency/window retune.'}
    validate_selection(selection, ROOT); assert selection['effect_threshold'] == mandate['criteria']['min_annual_return_gap']
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development', 'window': WINDOW,
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP}, 'expected': e.hypothesis, 'falsifier': e.falsifier,
        'experiment': e.to_dict(), 'candidate': pf['providers']['information'], 'controls': {'fixed_bank': pf['providers']['fixed_bank']},
        'memory_application': memory, 'required_instruments': pf['required_instruments'], 'selection_card': selection,
        'data_refs': [pf['source150_ref'], pf['source150_review_ref'], pf['source150_post_ref'], pf['history_ref'], pf['history57_ref'], prep,
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'diagnostic_code_ref': ref(__file__)}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'ActualSource150completeinputs andhistory58exactlenderrecall supportone distinct borrower-sector bankallocation hypothesis. Addone researchplan/attempt and256MiB;time,requests,oldcosts/results/exposure/confirmations/science unchanged.'})
    changed = l.status()['state']
    for k in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[k] == state[k]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '住户与企事业新增融资构成及国内银行权益配置', 'difference': selection['mechanism_difference']+' '+memory,
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': e.falsifier, 'priority_reason': e.hypothesis,
        'memory_query': '银行', 'memory_application': memory, 'history_refs': [pf['history_ref'], pf['source150_ref']]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': e.hypothesis,
        'next_action': 'Execute frozenA213activity,requiredcapital/participation andfourdevelopment gates;no retuning.'})
    l.plan(plan); shutil.copytree(PREP, OUT/'provenance/preparation'); shutil.copytree(HISTORY, OUT/'provenance/history')
    write_json(OUT/'design.json', {'plan': plan, 'providers': pf['providers'], 'mandate': mandate})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', e.to_dict())
    result, bundle, development, review = evaluate(l, ROOT, OUT, mandate, pf['providers'], plan, 'fixed_bank')
    report = {'result': result, 'development_metrics': development, 'development_review': review, 'evidence_ref': bundle,
        'preparation_ref': prep, 'history_ref': pf['history_ref'], 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-household-mix-development.json'; write_json(p, report)
    obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'result': result, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__': {'test': test, 'prepare': prepare, 'run': run}[sys.argv[1]]()
