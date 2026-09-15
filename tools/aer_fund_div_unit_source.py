"""Source143: retain cash/share-unit and clock boundaries before economic design."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, shutil, subprocess, sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT/'artifacts/aer-fund-div-unit-preparation-v1'
OUT = ROOT/'artifacts/aer-fund-div-unit-v1'
TRIAL = 'AER-FUND-DIV-UNIT-143'
DIRECTION = 'fund-dividend-formation-share-unit-coherence'
BEFORE = '26a1eb926e6f91b633bcf380b059333c0c9147550af330318bdb38f47d75fd7e'
PARENT = '57ea9fda3516d50c911b353ce7e02b0a4fdeb339'
SECONDS = 1200; CAP = 96*1024**2
CODE = [Path(__file__), ROOT/'tools/aer_fund_div_units.py', ROOT/'docs/adaptive-etf-fund-div-unit-source.md']
PDF_PYTHON = 'C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
PDFTOPPM = 'C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe'

def ref(path): return {'path': str(path), 'sha256': file_hash(path)}
def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials']
    assert h['next_round'] == 211 and git('rev-parse', 'HEAD') == PARENT and not PREP.exists() and not OUT.exists()
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    searches = []
    for i, query in enumerate(['159922', 'post_split_dividend_basis']):
        command = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane',
                   'adaptive_etf_rotation', '--query', query, '--limit', '50']
        process = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=120)
        (PREP/f'history-{i}.json').write_bytes(process.stdout); (PREP/f'history-{i}-stderr.txt').write_bytes(process.stderr)
        assert process.returncode == 0
        result = json.loads(process.stdout.decode('utf-8-sig')); assert result['continuous']['ledger_sha256'] == BEFORE
        searches.append({'query': query, 'command': command, 'returncode': process.returncode,
            'legacy_matches': len(result['legacy']['matches']), 'truncated': result['legacy']['results_truncated']})
        print(json.dumps(searches[-1], ensure_ascii=False), flush=True)
    write_json(PREP/'history-process.json', searches)
    state = before['state']; sources = {}; selection = {}
    trial_ids = {131: 'AER-ENERGY-OUTPUT-DAILY-131', 141: 'AER-FUND-DIV-PRICE-141', 142: 'AER-FUND-DIV-SCHEDULE-142'}
    for number, trial_id in trial_ids.items():
        source_ref = state['trials'][trial_id]['outcome']['evidence_refs'][0]
        manifest = read_json(s.resolve(source_ref['sha256']))['files']; sources[str(number)] = source_ref
        if number == 131:
            names = ['market-validation.json', 'market127/snapshot44/base_quotes.parquet',
                'market127/snapshot44/etf_quotes.parquet', 'market127/snapshot44/post_split_dividend_basis.json',
                'market127/snapshot44/proofs/9b7a9c3b87511b0f_159922_split_cash_pre_20241129.pdf',
                'market127/snapshot44/proofs/0b5f00a40b69f750_159922_split_cash_ex_20241202.html']
        elif number == 141: names = ['source-coherence.json', 'valuation-boundary-review.json']
        else: names = ['input-qualification.json', 'retained-schedules.json', 'active-schedule-fields.parquet', 'daily-schedule-input.parquet']
        for name in names: selection[f'source{number}/{name}'] = {'source': str(number), 'member': name, 'ref': manifest[name]}
    history = read_json(ROOT/'reports/aer-development-scenario-review.json')['central_body']['history_ref']
    s.resolve(history['sha256'])
    write_json(PREP/'discovery.json', {'sources': sources, 'selection': selection, 'history53_ref': history,
        'previous_goal_turn': 'Progress:13 shared evaluator plans/66 account identities verified, three central reflection corrections, explicit execution scenario receipts and7fixturetests committed andpost-accepted. No repeated impasse.'})
    assert l.status() == before


def start():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before == read_json(PREP/'lane-before.json') and h['lease'] is None and not h['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists()
    assert state['used']['trials'] == old['budget']['trials'] == 142
    assert state['used']['attempts'] == old['budget']['attempts'] == 141
    assert old['plan_allocation'] == {'engineering': 122, 'research': 20}
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(CODE[2])
    write_json(PREP/'mandate.json', mandate)
    pf = {**read_json(PREP/'discovery.json'), 'git_parent': PARENT,
        'code_refs': {p.name: ref(p) for p in CODE}, 'evaluator_ref': ref(ROOT/'tools/aer_development_evaluation.py'),
        'tracked_source_hashes': {name: file_hash(ROOT/name) for name in git('ls-files', 'src').splitlines()},
        'pdf_runtime': {'python': PDF_PYTHON, 'python_sha256': file_hash(PDF_PYTHON),
                        'pdftoppm': PDFTOPPM, 'pdftoppm_sha256': file_hash(PDFTOPPM)}}
    write_json(PREP/'preflight.json', pf)
    for path in CODE: shutil.copyfile(path, PREP/path.name)
    prep = s.freeze_tree(PREP)
    memory = 'Preserve142conditionalretainedschedule scope and141cash/share/price identity. Source132cashpershare semantics do not make record/ex andformation shares identical. 159922concurrent split usespostsplitcash withlaterknownbasis; inspectoriginals before derivingcash/price. I84/I112unitfixandblackout areoldmechanisms; I89/I128/I158history53 remainsdistinct. No candidate selected.'
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP},
        'expected': 'Check every retained active schedule for consistent cash and current formation share units and conditional source clocks before any cash/price input is admitted.',
        'falsifier': 'A formation requires a share factor or cash amount whose source is unavailable by the original cutoff, or has inconsistent or untraceable units; the derived input stays unqualified.',
        'diagnostic_question': 'Do source142cash fields andactual raw formation prices share a known unit across all437active reads and62schedules, and what does thealreadyarchived159922notice establish?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [*pf['sources'].values(), pf['history53_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'code_refs': pf['code_refs'], 'network_calls': 0, 'new_accounts': 0,
            'candidate_designed': False, 'actual_carriers': 44, 'formation_dates': 1222,
            'schedule_fields_scope': 'Original142conditionalretainedimplementation schedule, no real event census or immutablefirstvintage claim.',
            'units': 'Cash isCNYpereventshare; rawclose isCNYperformation-dayshare. Known compatiblebasis required toderiveany cash/currentprice measure.',
            'clock': 'Day-onlysource availability=following00:00Asia/Shanghai; cutoff=formation23:59. Do notretrofilllate source facts.',
            'exact_originals': ['9b7a9c3b87511b0f40f5e9616c4ff30c541d06c18045bd19948f48082dac7d1a',
                                '0b5f00a40b69f7509aee7d44cfc923d311997d458c021f4f6d76634a91157c2d'],
            'max_tushare_points': 8000, 'full_primary_pdf_visual_review': True}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Concrete159922pre/postsplitcashbasis issue inexisting source142; addonebounded zero-network engineeringplan/attempt. Allotherceilings,oldconsumption,failures,exposure,confirmation andscientificrules preserved.'})
    changed = l.status()['state']
    for key in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '实施公告现金与形成日份额单位的来源一致性',
        'difference': 'Source unit/clock qualification of a derived field, not a new economic definition.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': '159922', 'memory_application': memory, 'history_refs': plan['data_refs'],
        'reopening': {'reason': memory, 'evidence_refs': [pf['sources']['141'], pf['sources']['142']]}})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'],
        'next_action': 'Read exact NAS originals, renderallPDFpages, comparecashbasisagainstdeclaredshareactions for everyretained activeformation andrecord unresolved clocks without candidate returns.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-fund-div-unit', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP, OUT/'provenance')
    print(json.dumps({'trial': TRIAL, 'selected_members': len(pf['selection']), 'network_calls': 0}), flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not (OUT/'inputs').exists()
    for path in CODE: assert file_hash(path) == pf['code_refs'][path.name]['sha256']
    for name, item in pf['selection'].items():
        target = OUT/'inputs'/name; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(s.resolve(item['ref']['sha256']).read_bytes()); assert file_hash(target) == item['ref']['sha256']
    p = subprocess.run([sys.executable, '-B', str(CODE[1]), str(OUT)], cwd=ROOT, capture_output=True)
    (OUT/'checker-stdout.txt').write_bytes(p.stdout); (OUT/'checker-stderr.txt').write_bytes(p.stderr)
    write_json(OUT/'checker-process.json', {'returncode': p.returncode}); assert p.returncode == 0
    print(p.stdout.decode('utf-8-sig'), flush=True)


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read_json(OUT/'review.json'); execution = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not review['candidate_designed']
    assert read_json(OUT/'primary-visual-review.json')['all_pages_reviewed']
    for path in CODE: assert file_hash(path) == pf['code_refs'][path.name]['sha256']
    assert all(file_hash(ROOT/name) == sha for name, sha in pf['tracked_source_hashes'].items())
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    l.heartbeat(execution['token'], lease_seconds=3600); bundle = s.freeze_tree(OUT)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
             'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'status': 'inconclusive',
        'reason': review['explanation'], 'failure_boundary': review['failure_boundary'],
        'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'),
              'usage': usage, 'handoff': l.handoff(compact=True)}
    path = ROOT/'reports/aer-fund-div-unit.json'; write_json(path, result); obj = s.stage_object(path); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == result
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': result['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['prepare', 'start', 'run', 'finish'])
    {'prepare': prepare, 'start': start, 'run': run, 'finish': finish}[p.parse_args().action]()
