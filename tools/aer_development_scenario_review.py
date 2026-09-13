"""Read historical development scenario identities; never replay old economics."""
from copy import deepcopy
from pathlib import Path
import argparse, csv, io, json, shutil, subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import canonical_hash
from aer_dividend_demand_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT
from aer_fund_div_query_review import project, git

OUT = ROOT/'artifacts/aer-development-scenario-review-v1'
REPORT = 'reports/aer-development-scenario-review.json'
KEY = 'adaptive_etf_rotation/dividend-demand-and-development-scenarios-v53'
CORRECTED = ['AER-CLAIMS-DEVELOPMENT-94', 'AER-ENERGY-BALANCE-DEVELOPMENT-111',
             'AER-SEMICONDUCTOR-BILLINGS-DEVELOPMENT-115']
PROJECT = ['tools/aer_dividend_demand_history.py', 'tools/aer_development_scenario_review.py',
    'tools/aer_development_evaluation.py', 'tests/test_aer_development_gate.py',
    'tests/test_aer_required_sleeve.py', 'reports/aer-development-scenario-review.md',
    'docs/adaptive-etf-claims-development.md', 'docs/adaptive-etf-energy-balance-development.md',
    'docs/adaptive-etf-semiconductor-billings-development.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('History53 reopened I89/I128 constituent dividend-yield valuation and I158 corporate reinvestment; these do not establish the same ETF implementation-announcement demand definition. '
    'Together with52 retain I84/I112 clean-return andblackout failures, relational/raw gaps and conditional142schedule scope. '
    'Before A211 design, keep the economic distinction explicit and check that any derived announced cash/price measure has consistent share units across any intervening split;142raw field qualification alone does not certify a newly derived measure. '
    'The fixed development evaluator still uses ordinary delay for normal and cost-only contrasts, now explicitly recorded in each result. '
    'A208/A209/A210 old T+2 prose is a documented deviation from actual T+1 accounts; no old returns were overwritten. '
    'All13 shared-evaluator development plans remain stopped by normal gates, target inactivity orA202unimplemented control; do not rerun merely to relabel cost-only evidence. '
    'Future development contracts must state actual requested scenarios; full cost,delay,source,capacity,risk andfuture confirmation requirements remain independently necessary. No newtrial143 orA211selected.')


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before == read_json(HISTORY/'lane-before.json')
    assert before['sha256'] == BEFORE and not OUT.exists() and git('rev-parse', 'HEAD') == PARENT
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == '3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    write_json(OUT/'read-plan.json', {'scope': 'Exact shared-evaluator development plans, original NAS evaluator bytes, accounts.json and account manifests; original A202 implementation correction; bounded dividend-history definitions. No old replay, new formula, return calculation or budget change.',
        'max_selected_bytes': 40*1024**2, 'git_parent': PARENT, 'ledger_sha256': BEFORE})
    proofs = []; consumed = 0; evaluator_refs = {}; rows = []
    def read(ref, destination):
        nonlocal consumed
        source = s.resolve(ref['sha256']); raw = source.read_bytes(); consumed += len(raw)
        assert consumed <= 40*1024**2
        if 'byte_size' in ref: assert len(raw) == ref['byte_size']
        path = OUT/destination; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        assert file_hash(path) == ref['sha256']
        proofs.append({'ref': ref, 'file': destination, 'bytes': len(raw)})
        return raw
    for trial_id, trial in before['state']['trials'].items():
        refs = [r for r in trial.get('data_refs', []) if Path(r.get('path', '')).name == 'aer_development_evaluation.py']
        if trial.get('stage') != 'development' or not refs: continue
        assert len(refs) == 1 and trial['status'] == 'completed'
        evaluator = refs[0]
        if evaluator['sha256'] not in evaluator_refs:
            code = read(evaluator, 'original-evaluators/'+evaluator['sha256']+'.py').decode('utf-8-sig')
            assert "for variant in ['normal', 'cost']" in code and "variants(mandate['execution'])[variant]" in code
            evaluator_refs[evaluator['sha256']] = evaluator
        source_ref = trial['outcome']['evidence_refs'][0]
        manifest = json.loads(read(source_ref, 'sources/'+trial_id+'/artifact_bundle.json'))['files']
        accounts = json.loads(read(manifest['accounts.json'], 'sources/'+trial_id+'/accounts.json'))
        finding = trial['outcome']['finding']
        assert len(accounts) == finding['development_accounts'] and not finding['full_candidate_replay_allowed']
        native = []
        for role, account in accounts.items():
            member = 'run/accounts/'+account['account_id']+'/manifest.json'
            data = json.loads(read(manifest[member], 'sources/'+trial_id+'/'+member))
            identity = data['identity']; assert identity == account['identity']
            assert canonical_hash(identity) == account['account_id'] and manifest[member]['sha256'] == account['manifest_sha256']
            variant = role.rsplit(':', 1)[1]
            assert identity['delay'] == 1 and identity['cost'] == (1. if variant == 'normal' else 4.)
            native.append({'role': role, 'account_id': account['account_id'], 'cost': identity['cost'],
                'delay': identity['delay'], 'snapshot_identity': identity['sources']['etf'],
                'historical_execution_code_sha256': identity['computation_files']['continuity/execution.py']})
        normal = {k: v['passed'] for k, v in finding.get('gates', {}).items() if k.endswith(':normal')}
        correction = trial.get('reflection', {}).get('eligibility_correction')
        if accounts and all(normal.values()):
            assert trial_id == 'AER-FISCAL-MATURITY-DEVELOPMENT-51'
            assert correction['status'] == 'blocked_qualification'
        elif not accounts: assert finding['stop_stage'] == 'target_activity'
        rows.append({'trial_id': trial_id, 'item_id': trial['experiment']['item_id'], 'evaluator_ref': evaluator,
            'source_ref': source_ref, 'accounts': native, 'normal_gates': normal,
            'target_stop': finding.get('stop_stage') == 'target_activity', 'existing_correction': correction,
            'original_result_status': finding['status'], 'full_replay_remains_unqualified': True})
    assert len(rows) == 13 and sum(len(r['accounts']) for r in rows) == 66 and len(evaluator_refs) == 4
    execution_refs = {x['historical_execution_code_sha256'] for row in rows for x in row['accounts']}
    for sha in sorted(execution_refs):
        code = read({'sha256': sha}, 'original-execution/'+sha+'.py').decode('utf-8-sig')
        assert "'cost': (execution['stress_cost_multiple'], execution['delay_sessions'])" in code
        assert "'delay': (execution['cost_multiple'], execution['stress_delay_sessions'])" in code
    correction_ref = read_json(ROOT/'reports/aer-fiscal-maturity-review.json')['evidence_ref']
    cm = json.loads(read(correction_ref, 'a202-correction/artifact_bundle.json'))['files']
    correction = json.loads(read(cm['financial-readback.json'], 'a202-correction/financial-readback.json'))
    assert correction['qualification_correction']['status'] == 'blocked_qualification'
    assert not correction['required_sleeve_participation']['fixed_duration:normal']['passed']
    assert not correction['required_sleeve_participation']['fixed_duration:cost']['passed']
    write_json(OUT/'historical-scenarios.json', {'plans': rows, 'original_evaluator_versions': list(evaluator_refs.values()),
        'original_execution_versions': sorted(execution_refs), 'native_accounts_verified': 66,
        'normal_gate_stopped_plans': sum(bool(r['normal_gates']) and not all(r['normal_gates'].values()) for r in rows),
        'target_stopped_plans': sum(r['target_stop'] for r in rows), 'existing_required_control_blocked_plans': 1,
        'old_returns_recomputed': False, 'new_native_accounts': 0, 'scientific_thresholds_changed': False,
        'scope': '13 completed plans declaring shared evaluator. Other source checks and custom development drivers are outside this exact impact claim.'})
    write_json(OUT/'NAS-readback.json', {'references': proofs, 'selected_bytes': consumed})
    complete_history()
    assert l.status() == before
    print(json.dumps({'plans': len(rows), 'native_account_manifests': 66, 'evaluator_versions': 4,
        'historical_execution_versions': len(execution_refs), 'selected_bytes': consumed, 'central_unchanged': True}), flush=True)


def complete_history():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status() == read_json(OUT/'lane-before.json')
    exact = read_json(HISTORY/'exact-review.json'); assert exact['exact_documents'] == 23 and exact['raw_verified'] == 4
    def body(index): return read_json(HISTORY/f'exact-{index:03}-metadata.json')['body']
    i128 = body(0)['contracts']; i89 = body(12)['contracts']; i158 = body(14)['items']
    cards89 = list(csv.DictReader(io.StringIO((HISTORY/'exact-011-original.bin').read_text(encoding='utf-8-sig'))))
    selected89 = [r for r in cards89 if r['item_id'] == 'I89-B04']; assert len(selected89) == 1
    cards158 = list(csv.DictReader(io.StringIO((HISTORY/'exact-016-original.bin').read_text(encoding='utf-8-sig'))))
    idkey = 'item_id' if 'item_id' in cards158[0] else 'method_id'
    selected158 = [r for r in cards158 if r[idkey] in ['I158-A02', 'I158-C05']]; assert len(selected158) == 2
    application = {'I128': [r for r in i128 if r['item_id'] in ['I128-B01', 'I128-B04', 'I128-C02']],
        'I89': [r for r in i89 if r['item_id'] == 'I89-B04'],
        'I158': [r for r in i158 if r['item_id'] in ['I158-A02', 'I158-C05']],
        'original_mechanism_card_rows': selected89+selected158,
        'memory_application': 'I89/I128 use constituent equity dividend yield/ERP/valuation and regime overlays; I158 reinvestment is corporate capital expenditure/R&D conversion, not reinvestment of paid ETF cash. Preserve their exact definitions and old failures. I84/I112 clean-return andblackout definitions fromhistory52 remain excluded. Bounded aliases do not establish a prior retained ETF implementation-announcement demand formula, but do not prove global novelty.',
        'limits': ['23 exact relational documents,4 original byte objects verified;19 originals not registered.',
            'Ten queries not truncated; external original gaps remain as recorded by storage search.',
            'I128 outcome comparison not reopened beyond its returned summary; no new numerical conclusion.',
            'Current raw scheduled cash fields do not independently certify a derived historical cash/price measure across share splits.',
            'No A211 economic formula, targets, returns, investor-credit claim or first-vintage certification.']}
    write_json(HISTORY/'history-application.json', application)
    assert l.status() == read_json(OUT/'lane-before.json')


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before == read_json(OUT/'lane-before.json') and before['sha256'] == BEFORE
    assert before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not (OUT/'artifact_bundle.json').exists()
    history_ref = s.freeze_tree(HISTORY)
    for folder, ref in [(HISTORY, history_ref), (PREP, read_json(HISTORY/'preparation-ref.json'))]:
        for name, item in read_json(s.resolve(ref['sha256']))['files'].items():
            assert (folder/name).read_bytes() == s.resolve(item['sha256']).read_bytes()
    tests = read_json(OUT/'tests.json'); assert tests['returncode'] == 0
    assert all(file_hash(ROOT/name) == sha for name, sha in tests['code_hashes'].items())
    write_json(OUT/'project-checks.json', project(OUT/'project', PROJECT))
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {'category': 'administrative_history_and_execution_scope_review', 'prior_ledger_sha256': BEFORE,
        'git_parent': PARENT, 'history_ref': history_ref, 'history_queries': 10, 'exact_documents': 23,
        'original_documents_verified': 4, 'historical_scenarios': read_json(OUT/'historical-scenarios.json'),
        'evaluator_change': 'Add explicit planned and completed scenario receipts only; normal/cost-only tuples and scientific gates unchanged.',
        'append_only_scenario_corrections': CORRECTED,
        'tests_ref': {'path': str(OUT/'tests.json'), 'sha256': file_hash(OUT/'tests.json')},
        'new_trials': 0, 'new_attempts': 0, 'new_market_requests': 0, 'new_economic_accounts': 0,
        'candidate_full_return': None, 'A211_selected': False, 'next_action': NEXT}
    write_json(OUT/'review.json', body); bundle = s.freeze_tree(OUT)
    for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
        assert (OUT/name).read_bytes() == s.resolve(item['sha256']).read_bytes()
    body['review_ref'] = bundle; revision = s.seed('history_review', KEY, body)
    assert s.get('history_review', KEY) == (body, revision)
    for trial_id in CORRECTED:
        trial = before['state']['trials'][trial_id]
        reflection = deepcopy(trial['reflection'])
        reflection['trial_id'] = trial_id
        reflection['execution_scenario_correction'] = {
            'normal': {'cost_multiple': 1., 'delay_sessions': 1},
            'cost': {'cost_multiple': 4., 'delay_sessions': 1},
            'T_plus_2_executed_in_this_development': False,
            'old_requirement_prose_deviation': 'PressureT+2waswritten, but original frozen account identities and code show cost-onlyT+1.',
            'old_outcome_preserved': True, 'normal_gates_still_failed': True, 'evidence_ref': bundle}
        reflection['explanation'] += ' Execution scope correction: original cost accounts usedT+1, not theT+2written in this study description; no combined cost/delay evidence is supplied. Original normal-gate failures remain.'
        reflection['failure_boundary'] += ' Pressure-cost results cannot be cited as aT+2development test; later delay and all qualification requirements remain unmet.'
        reflection['memory_application'] += ' Exact frozen scenario readback is recorded in history53; retain this distinction when recalling old stress findings.'
        reflection['learning_refs'] = [*reflection.get('learning_refs', []), bundle]
        l.reflect(reflection)
    l.decide({'mode': 'broad_search', 'reason': 'Exact historical scenario identities show cost-only T+1, correcting three T+2 descriptions; dividend demand aliases and old definition boundaries are now reopened.',
        'next_action': NEXT, 'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision},
        'evidence_refs': [bundle, history_ref]})
    after = l.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None); b.pop(key, None)
    for trial_id in CORRECTED:
        old = a['trials'][trial_id]; new = b['trials'][trial_id]
        assert new['reflections'][:-1] == old.get('reflections', [])
        assert new['reflection']['execution_scenario_correction']['old_outcome_preserved']
        for field in ['reflection', 'reflections']: old.pop(field, None); new.pop(field, None)
    assert a == b
    final = {'central_body': body, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
             'prior_plans_outcomes_budgets_exposures_versions_confirmations_unchanged': True,
             'only_three_trial_reflections_appended': CORRECTED, 'handoff': l.handoff(compact=True)}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'history_ref': history_ref, 'ledger_sha256': after['sha256'], 'revision': revision}), flush=True)


def post_commit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); r = read_json(ROOT/REPORT)
    assert s.get('history_review', KEY) == (r['central_body'], r['history_review_revision'])
    assert l.status()['sha256'] == r['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    manifest = read_json(s.resolve(r['central_body']['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    dest = ROOT/'artifacts/aer-development-scenario-post-v1'; assert not dest.exists(); dest.mkdir()
    checks = project(dest/'project', PROJECT+[REPORT])
    write_json(dest/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT,
        'ledger_sha256': r['ledger_sha256'], 'project_checks': checks, 'git_clean': True})
    ref = s.freeze_tree(dest)
    for name, item in read_json(s.resolve(ref['sha256']))['files'].items():
        assert (dest/name).read_bytes() == s.resolve(item['sha256']).read_bytes()
    print(json.dumps({'post_ref': ref, 'git_head': git('rev-parse', 'HEAD')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['collect', 'complete-history', 'publish', 'post-commit'])
    {'collect': collect, 'complete-history': complete_history, 'publish': publish, 'post-commit': post_commit}[parser.parse_args().action]()
