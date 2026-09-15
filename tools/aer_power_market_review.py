"""Read back source148 and history56, preserve all outcomes, publish and post-check."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_market_preflight import ROOT, OUT as SOURCE, PREP, TRIAL, PARENT, ref, git
from aer_hydro_thermal_history import OUT as HISTORY, PREP as HISTORY_PREP

AUDIT = ROOT/'artifacts/aer-power-market-review-v1'
POST = ROOT/'artifacts/aer-power-market-post-v1'
REPORT = 'reports/aer-power-market-review.json'
KEY = 'adaptive_etf_rotation/hydro-thermal-history-v56'
PROJECT = ['tools/aer_power_market_preflight.py', 'tools/aer_hydro_thermal_history.py', 'tools/aer_hydro_thermal_history_application.py', 'tools/aer_power_market_review.py',
    'docs/adaptive-etf-power-market-preflight.md', 'reports/aer-power-market-review.md', 'reports/aer-power-market-preflight.json',
    'docs/agent-handoff.md', 'docs/development-plan.md']


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before == read_json(HISTORY/'lane-before.json') and h['new_trials'] == 148
    assert h['next_round'] == 212 and h['lease'] is None and not h['pending_trials']
    assert not AUDIT.exists() and not (HISTORY/'artifact_bundle.json').exists() and git('rev-parse', 'HEAD') == PARENT
    report = read_json(ROOT/'reports/aer-power-market-preflight.json')
    assert report['result'] == before['state']['trials'][TRIAL]['outcome']['finding']
    assert report['result']['actual_provider_prepare_completed'] and report['result']['market_members_copied'] == 565
    application = read_json(HISTORY/'history-application.json'); next_action = application['next_action']
    assert application['actual_preparation_ref'] == report['evidence_ref'] and not application['candidate_designed']
    history_ref = s.freeze_tree(HISTORY)
    AUDIT.mkdir(); verified = {}; references = 0
    bundles = [report['evidence_ref'], report['preparation_ref'], history_ref, ref(HISTORY_PREP/'artifact_bundle.json')]
    for reference in bundles:
        manifest = read_json(s.resolve(reference['sha256']))
        for name, item in manifest['files'].items():
            path = Path(reference['path']).parent/Path(name)
            assert file_hash(path) == item['sha256'] and path.stat().st_size == item['byte_size']
            if item['sha256'] not in verified:
                assert s.resolve(item['sha256']).stat().st_size == item['byte_size']
                verified[item['sha256']] = item['byte_size']
            references += 1
    proof = read_json(SOURCE/'input-proofs.json')['references']
    assert len(proof) == 820 and sum(r['source'] == 'market131' and r['member'].startswith('market127/') for r in proof) == 565
    for row in proof: assert file_hash(SOURCE/row['destination']) == row['ref']['sha256']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); content = raw.decode('utf-8-sig')
        assert '\ufffd' not in content and '\x00' not in content
        if name.endswith('.py'): ast.parse(content)
        path = AUDIT/'project'/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'], 'history_ref': history_ref,
        'verified_references': references, 'unique_NAS_objects': len(verified), 'verified_unique_bytes': sum(verified.values()),
        'source_copied_members': 820, 'market_copied_members': 565, 'base_target_cells_equal': 53768,
        'observed_mask_cells_equal': 53768, 'actual_provider_dates': 1222, 'power_value_checks': 12220,
        'prefix_keys_equal': 14664, 'conservative_latest_missing_days': 425,
        'history_application': application, 'network_calls': 0, 'new_candidate_accounts': 0,
        'git_parent': PARENT, 'ledger_before_audit': before['sha256'], 'budget_remaining': h['budget_remaining'],
        'no_temporary_test_directory_created': True, 'next_action': next_action}
    write_json(AUDIT/'readback.json', body); bundle = s.freeze_tree(AUDIT)
    for item in read_json(s.resolve(bundle['sha256']))['files'].values(): s.resolve(item['sha256'])
    central_body = {**application, 'history_ref': history_ref, 'review_bundle': bundle, 'category': 'administrative_history_review'}
    revision = s.seed('history_review', KEY, central_body)
    assert s.get('history_review', KEY) == (central_body, revision)
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, learning_refs=[report['evidence_ref'], history_ref, bundle], next_action=next_action)
    l.reflect(reflection)
    reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None)
    assert a == b
    l.decide({'mode': 'broad_search', 'reason': application['finding'], 'next_action': next_action,
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle, history_ref]})
    after = l.status(); a = deepcopy(reflected['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'): x.pop(k, None)
    assert a == b
    final = {'source_ref': report['evidence_ref'], 'review_ref': bundle, 'history_ref': history_ref,
        'history_review_key': KEY, 'history_review_revision': revision, 'central_body': central_body,
        'readback': body, 'ledger_sha256': after['sha256'], 'prior_budgets_exposures_and_results_unchanged': True}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'history_ref': history_ref, 'ledger_sha256': after['sha256'], 'verified_references': references}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
    assert git('rev-parse', 'HEAD^') == PARENT
    assert s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    for name, item in read_json(s.resolve(report['review_ref']['sha256']))['files'].items():
        if name.startswith('project/'): assert file_hash(ROOT/name[len('project/'):]) == item['sha256']
    assert not POST.exists(); POST.mkdir()
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'post-commit.json', {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'project_hashes_match': True, 'git_clean': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'git_head': git('rev-parse', 'HEAD'), 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    {'audit': audit, 'post': post}[sys.argv[1]]()
