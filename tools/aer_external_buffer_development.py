"""A214 single external-bank-balance-sheet development after Source158/H64."""
from copy import deepcopy
from pathlib import Path
import json, shutil, subprocess, sys, time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref
from aer_external_buffer_provider import EQUITY, BOND, ROLES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-external-buffer-development-v1'
PREP = ROOT/'artifacts/aer-external-buffer-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v64'
FRESH = ROOT/'artifacts/aer-external-buffer-history-v1'
TEST = ROOT/'artifacts/aer-external-buffer-test-v1'
BEFORE = '42c4e682f574797ed35466ae16cacae63b7f76fe11958700cfa7200f434eed93'
PARENT = '98255e2eac93bb2030d3d81581e66cba86c547ab'
TRIAL = 'AER-EXTERNAL-BUFFER-DEVELOPMENT-159'
DIRECTION = 'external-bank-deposit-asset-funding-buffer'
CAP = 320*1024**2
SECONDS = 900
WINDOW = {'start': '2021-07-01', 'end': '2023-12-29'}
CODE = ['tools/aer_external_buffer_provider.py', 'tools/aer_external_buffer_development.py', 'tests/test_aer_external_buffer.py',
    'docs/adaptive-etf-external-buffer-development.md', 'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def test():
    assert not TEST.exists(); TEST.mkdir()
    cmd = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_aer_external_buffer.py']
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    (TEST/'stdout.txt').write_bytes(p.stdout); (TEST/'stderr.txt').write_bytes(p.stderr)
    write_json(TEST/'test-receipt.json', {'command': cmd, 'returncode': p.returncode, 'code_hashes': {n: file_hash(ROOT/n) for n in CODE},
        'synthetic_only': True, 'temporary_directory_created': False})
    print(p.stdout.decode('utf-8-sig'), flush=True); assert p.returncode == 0


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True); history_review = read_json(ROOT/'reports/aer-external-portfolio-review.json')
    assert before['sha256'] == BEFORE == history_review['ledger_sha256'] and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes']+256*1024**2 >= CAP
    receipt = read_json(TEST/'test-receipt.json'); assert receipt['returncode'] == 0
    for name, sha in receipt['code_hashes'].items(): assert file_hash(ROOT/name) == sha
    app = read_json(HISTORY/'history-application.json'); assert app['mechanism_ready_for_frozen_design'] and app['latest_IIP_original_values'] == 42 and app['latest_IIP_daily_values'] == 2444
    assert s.get('history_review', 'adaptive_etf_rotation/external-portfolio-and-funding-history-v64') == (history_review['central_body'], history_review['history_review_revision'])
    assert read_json(FRESH/'lane-before.json') == before
    for i in range(2):
        search = read_json(FRESH/f'{i}-search.json'); assert search['continuous']['ledger_sha256'] == BEFORE and not search['legacy']['results_truncated']
        assert len(search['legacy']['external_scan']['skipped_documents']) == 10
        for hit in search['continuous']['matches']: assert before['state']['trials'][hit['trial_id']]['plan_hash'] == hit['plan_hash']
    history = ref(HISTORY/'artifact_bundle.json'); fresh = ref(FRESH/'artifact_bundle.json')
    for folder, obj in [(HISTORY, history), (FRESH, fresh)]:
        for name, item in read_json(s.resolve(obj['sha256']))['files'].items():
            assert file_hash(folder/name) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    source = before['state']['trials']['AER-EXTERNAL-INPUT-SOURCE-158']['outcome']['evidence_refs'][0]; members = read_json(s.resolve(source['sha256']))['files']
    market = read_json(s.resolve(members['market-validation.json']['sha256'])); qualification = read_json(s.resolve(members['input-qualification.json']['sha256']))
    assert qualification['actual_provider_prepare_completed'] and qualification['source_ready_for_development'] and not qualification['strict_historical_PIT_qualified']
    assert qualification['market_members_copied'] == 565 and qualification['actual_formation_dates'] == 1222 and qualification['base_target_cells_equal'] == 53768
    assert {'iip_r18', 'iip_r45'} <= set(qualification['qualified_semantic_fields']) and qualification['captured_version_usable_days'] == 0
    assert len(market['permission_receipts']) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    source_review = read_json(ROOT/'reports/aer-external-input-review.json')
    assert source_review['source_ref'] == source and source_review['readback']['original_USD_values_equal'] == 1890
    carrier_ref = {'sha256': 'c6fc585e634347053173b37f71bc75aea5ca839a3b8203602363d1aed391dcfa'}
    prior_carrier = read_json(s.resolve(carrier_ref['sha256'])); carriers = prior_carrier['carrier_selection']
    assert carriers['bank']['ts_code'] == EQUITY and carriers['bond']['ts_code'] == BOND
    assert min(carriers['all_prequalified_banks'], key=lambda r: (r['list_date'], r['ts_code'])) == carriers['bank']
    selected = {n: r for n, r in members.items() if n.startswith('inputs/market150/')}; assert len(selected) == 565
    selected.update({n: members[n] for n in ['original-quarter-input.parquet', 'daily-page-publication-input.parquet', 'daily-captured-version-input.parquet', 'source-validation.json']})
    OUT.mkdir(); PREP.mkdir(); started = time.perf_counter(); proofs = []
    for name, item in selected.items():
        p = OUT/'source158'/name; p.parent.mkdir(parents=True, exist_ok=True); raw = s.resolve(item['sha256']).read_bytes()
        assert len(raw) == item['byte_size']; p.write_bytes(raw); assert file_hash(p) == item['sha256']
        proofs.append({'member': name, 'ref': item, 'destination': p.relative_to(OUT).as_posix()})
    oldroot = str(Path(market['actual_relocated_config']['snapshot_root']).parent); newroot = str(OUT/'source158/inputs/market150')
    def relocate(v):
        if isinstance(v, dict): return {k: relocate(x) for k, x in v.items()}
        if isinstance(v, list): return [relocate(x) for x in v]
        if isinstance(v, str) and v.startswith(oldroot): return newroot+v[len(oldroot):]
        return v
    config = relocate(market['actual_relocated_config']); assert config['snapshot_root'] == str(Path(newroot)/'snapshot44')
    providers = {'deployed': deepcopy(l.mandate(before['state'])['benchmarks']['deployed'])}; providers['deployed']['config'] = config
    for role in ROLES:
        p = deepcopy(providers['deployed']); p.update(entrypoint=ref(ROOT/'tools/aer_external_buffer_provider.py'),
            strategy_id='A214/external-bank-buffer/'+role, dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(Path(newroot)/'return-library44.parquet'), observed_ref=ref(Path(newroot)/'observed-components44.parquet'),
            external_quarter_ref=ref(OUT/'source158/original-quarter-input.parquet'))
        providers[role] = p
    write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    write_json(PREP/'input-proofs.json', {'source_ref': source, 'selection': selected, 'references': proofs, 'market565_copied': True,
        'preparation_seconds': time.perf_counter()-started, 'new_candidate_targets': False})
    carrier_path = PREP/'prior-carrier-preflight.json'; carrier_path.write_bytes(s.resolve(carrier_ref['sha256']).read_bytes())
    for name in CODE:
        p = PREP/'code'/name; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, p)
    shutil.copytree(TEST, PREP/'test-evidence')
    write_json(PREP/'preflight.json', {'source158_ref': source, 'source158_review_ref': source_review['review_ref'],
        'source158_post_ref': ref(ROOT/'artifacts/aer-external-input-post-v1/artifact_bundle.json'),
        'history_ref': history, 'history64_review_ref': history_review['central_body']['review_bundle'], 'fresh_history_ref': fresh,
        'source_qualification': qualification, 'actual_market_validation': market, 'original_base_provider': l.mandate(before['state'])['benchmarks']['deployed'],
        'providers': providers, 'required_instruments': {r: [EQUITY, BOND] for r in ROLES}, 'carrier_selection': carriers,
        'prior_carrier_ref': ref(carrier_path), 'config_relocation': {'source_root': oldroot, 'destination_root': newroot},
        'code_refs': {n: ref(ROOT/n) for n in CODE}, 'tracked_source_hashes': {n: file_hash(ROOT/n) for n in git('ls-files', 'src').splitlines()},
        'git_parent': PARENT, 'data_ready_before_design': True, 'new_targets': False})
    assert l.status() == before
    print(json.dumps({'copied_members': len(selected), 'market_members': 565, 'central_unchanged': True, 'new_targets': False}), flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before == read_json(PREP/'lane-before.json') and before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert git('rev-parse', 'HEAD') == PARENT and state['used']['trials'] == old['budget']['trials'] == 158 and state['used']['attempts'] == old['budget']['attempts'] == 157
    assert old['plan_allocation'] == {'engineering': 135, 'research': 23}
    pf = read_json(PREP/'preflight.json')
    for n, r in pf['code_refs'].items(): assert file_hash(ROOT/n) == r['sha256']
    for n, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n) == sha
    for row in read_json(PREP/'input-proofs.json')['references']: assert file_hash(OUT/row['destination']) == row['ref']['sha256']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['storage_bytes'] += 256*1024**2
    mandate['plan_allocation']['research'] += 1; mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-external-buffer-development.md')
    write_json(PREP/'mandate.json', mandate); prep = s.freeze_tree(PREP)
    app = read_json(HISTORY/'history-application.json'); memory = app['memory_application']+' '+' '.join(app['limits'])+' Two fresh field/bank-liquidity searches preserve H17 source context and10 external gaps; no new exact economic counterexample appears in that bounded scope.'
    e = Experiment(item_id='A214-01', lane=mandate['lane'], round_number=214, mechanism=DIRECTION,
        hypothesis='Larger external deposit-type assets relative to overseas short-funding liabilities may indicate financial-institution external balance-sheet resilience relevant to domestic bank cashflow expectations, improving bank-equity/governmentbond allocation beyond fixed bank exposure. Bank-specific liquidity, maturity/currency matching and run probabilities are not measured.',
        falsifier='Any original activity,requiredcapital/participation,power or later risk/aftercost gate fails. Assets may be encumbered or low-yield precautionary balances; institution/currency/maturity mismatches, funding access, policy, credit quality and prior pricing may dominate.',
        formula='At23:59Shanghai choose latest commonSource158quarter with both ownpageclocks<=cutoff and eachpublicationage<=120days. A=IIP18depositassets,L=IIP45depositliabilities,nonnegative originalUSDstocks;informationp=A/(A+L),p.5ifboth0;fixed_bankp.5. Raw=.8Base+.2BaseGross*(p512700+(1-p)511260). Eachrole independentlyCov63downscales<=BaseRisk,gross<=Base,longonly. Missingcommonquarter/stalerisk/requiredobservations=>Base; invalidsource rejects. Dailyrecompute,T+1firstprint. No lag,difference,threshold or ratio retuning.',
        formula_key='a214_external_deposit_asset_liability_buffer_v1',
        sources=('retained_SAFE_original_IIP_deposit_asset_liability_stocks', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Source158retained ownpagepublicationmaxsame20:00;latestcommonBOP/IIPquarter,bothages<=120days,formation23:59,T+1firstprint. Captured-versionhistoryhaszeroavailability;firstvintageunproven.',
        universe='All44actualqualifiedETFcarriers preserved;20%Basegrossbasket512700.SHbank399986 and511260.SH10yeargovernmentbond,bothrequired. Reusepriorfrozenearliestlistedqualifiedbankrule,no return-selection.',
        comparison='ActualdailyBase andfixed_bankp.5 deleting externaldepositbalanceinformation;identicalcapital,cost,clock,sourceavailability andindependentBaseexanteriskcaps. Realizedbeta,cash,durationandfeesnotassumedmatched.',
        historical_delta=memory, holding_sessions=1, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [pf['history_ref'], pf['history64_review_ref'], pf['fresh_history_ref']], 'history_application': memory, 'preparation_ref': prep,
        'mechanism_difference': e.hypothesis+' Externalasset/shortfundingstockbuffer,distinct primitive fromnorthboundpositiveflow,RMBgeography,USpaymentreserves,domesticborrowermixorinterbankprice-spreadpercentile;oldfailuresremain.',
        'data_availability': {'actual_ready_before_design': pf['source158_ref'], 'scope': pf['source_qualification'], 'full_market_members': 565, 'source158_audit': pf['source158_review_ref']},
        'matched_controls': e.comparison, 'observations': '609alreadyexposeddevelopment sessions;latestquarterstocksrepeatdaily and21fullhistoryreports are notextra independent daily observations.',
        'active_risk_assumptions': 'Eachrole independentlyuses63session covariance,downsizesonlytoBaseforecastvariance/gross. No realizedrisk,openingdepth,sourcevintageor futurepowercertification.',
        'required_instruments': pf['required_instruments'], 'effect_threshold': .01,
        'power_method': 'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': e.falsifier, 'stop_condition': 'Anyoriginalgatefails=>no fullreturns andno sign,denominator,carrier,control,ratio,capital,frequency,agecap,lookbackorwindowretune.'}
    validate_selection(selection, ROOT); assert selection['effect_threshold'] == mandate['criteria']['min_annual_return_gap']
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development', 'window': WINDOW,
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP}, 'expected': e.hypothesis, 'falsifier': e.falsifier,
        'experiment': e.to_dict(), 'candidate': pf['providers']['information'], 'controls': {'fixed_bank': pf['providers']['fixed_bank']},
        'memory_application': memory, 'required_instruments': pf['required_instruments'], 'selection_card': selection,
        'data_refs': [pf['source158_ref'], pf['source158_review_ref'], pf['source158_post_ref'], pf['history_ref'], pf['history64_review_ref'], pf['fresh_history_ref'], prep,
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')], 'diagnostic_code_ref': ref(__file__)}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source158fullactualinputs andH64exactnorthbound/H04/A203/A206/A213review supportone bounded externalbankbalance-sheetbufferstudy. Addone researchplan/attempt and256MiB;time,requests,oldcosts/results/exposure/confirmations/science unchanged.'})
    changed = l.status()['state']
    for k in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[k] == state[k]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '金融机构境外存款资产与海外短融资负债的缓冲及银行权益',
        'difference': selection['mechanism_difference']+' '+memory,
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': e.falsifier, 'priority_reason': e.hypothesis,
        'memory_query': '货币和存款', 'memory_application': memory, 'history_refs': [pf['history_ref'], pf['source158_ref'], pf['fresh_history_ref']]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': e.hypothesis,
        'next_action': 'Execute frozenA214activity,requiredcapital/participation andfourdevelopmentgates;no retuning.'})
    l.plan(plan); shutil.copytree(PREP, OUT/'provenance/preparation'); shutil.copytree(HISTORY, OUT/'provenance/history')
    write_json(OUT/'design.json', {'plan': plan, 'providers': pf['providers'], 'mandate': mandate})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', e.to_dict())
    result, bundle, development, review = evaluate(l, ROOT, OUT, mandate, pf['providers'], plan, 'fixed_bank')
    report = {'result': result, 'development_metrics': development, 'development_review': review, 'evidence_ref': bundle,
        'preparation_ref': prep, 'history_ref': pf['history_ref'], 'fresh_history_ref': pf['fresh_history_ref'], 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-external-buffer-development.json'; write_json(p, report)
    obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'result': result, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__': {'test': test, 'prepare': prepare, 'run': run}[sys.argv[1]]()
