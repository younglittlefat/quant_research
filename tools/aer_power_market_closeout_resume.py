"""Resume after audit reflect updated next_action; never repeat completed mutations."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_market_preflight import ROOT, TRIAL, PARENT, ref, git
from aer_power_market_review import SOURCE, PREP, AUDIT, POST, REPORT, PROJECT, HISTORY, KEY

RECOVERY = ROOT/'artifacts/aer-power-market-closeout-recovery-v1'
ADDITIONS = ['tools/aer_power_market_closeout_resume.py', 'reports/aer-power-market-closeout-recovery.md']


def resume():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY/'lane-before.json'); current = l.status(); h = l.handoff(compact=True)
    assert h['lease'] is None and not h['pending_trials'] and h['next_round'] == 212 and h['new_trials'] == 148
    assert git('rev-parse', 'HEAD') == PARENT and not RECOVERY.exists() and not (ROOT/REPORT).exists()
    body = read_json(AUDIT/'readback.json'); source = read_json(ROOT/'reports/aer-power-market-preflight.json')
    central_body, revision = s.get('history_review', KEY)
    audit_ref = central_body['review_bundle']; history_ref = central_body['history_ref']
    assert audit_ref['sha256'] == file_hash(AUDIT/'artifact_bundle.json') and history_ref['sha256'] == file_hash(HISTORY/'artifact_bundle.json')
    precheck = ref(ROOT/'artifacts/aer-power-market-closeout-precheck-v1/artifact_bundle.json')
    s.resolve(precheck['sha256'])
    assert central_body == {**body['history_application'], 'history_ref': history_ref, 'review_bundle': audit_ref, 'category': 'administrative_history_review'}
    a = deepcopy(before['state']); b = deepcopy(current['state'])
    reflection = b['trials'][TRIAL]['reflection']
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection
    expected = deepcopy(a['trials'][TRIAL]['reflection'])
    expected.update(trial_id=TRIAL, pending=False, learning_refs=[source['evidence_ref'], history_ref, audit_ref], next_action=body['next_action'])
    assert reflection == expected and b['next_action'] == body['next_action']
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None)
    assert a == b, 'Unexpected state changes beyond appended reflection and synchronized next_action'
    for bundle in (audit_ref, history_ref):
        for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
            path = Path(bundle['path']).parent/Path(name)
            assert file_hash(path) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
            if name.startswith('project/'): assert file_hash(ROOT/name[len('project/'):]) == item['sha256']
    RECOVERY.mkdir(); write_json(RECOVERY/'lane-after-failed-audit.json', current)
    write_json(RECOVERY/'failure-and-recovery.json', {'failure_terminal': '217b25', 'error': 'AssertionError at aer_power_market_review.py line77',
        'actual_state_diff': ['trial148.reflection', 'trial148.reflections appended once', 'next_action synchronized by reflect'],
        'old_audit_ref': audit_ref, 'history_ref': history_ref, 'source_ref': source['evidence_ref'],
        'central_history_review_revision': revision, 'old_budget_and_results_unchanged': True, 'pre_mutation_ref_precheck_failure': precheck,
        'completed_mutations_not_repeated': ['seed', 'reflect', 'revise', 'plan', 'claim', 'prepare', 'finish'],
        'remaining': 'Administrative decide, report publication, commit and fresh-process post check only.'})
    for name in ADDITIONS:
        raw = (ROOT/name).read_bytes(); content = raw.decode('utf-8-sig')
        assert '\ufffd' not in content and '\x00' not in content
        if name.endswith('.py'): ast.parse(content)
        path = RECOVERY/'project'/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    recovery = s.freeze_tree(RECOVERY)
    l.decide({'mode': 'broad_search', 'reason': body['history_application']['finding'], 'next_action': body['next_action'],
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [audit_ref, history_ref, recovery]})
    after = l.status(); a = deepcopy(current['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'): x.pop(k, None)
    assert a == b
    report = {'source_ref': source['evidence_ref'], 'review_ref': audit_ref, 'history_ref': history_ref,
        'recovery_ref': recovery, 'history_review_key': KEY, 'history_review_revision': revision, 'central_body': central_body,
        'readback': body, 'ledger_sha256': after['sha256'], 'prior_budgets_exposures_and_results_unchanged': True,
        'audit_failure': 'Original audit omitted authorized next_action synchronization from its comparison; one exact recovery, no repeated completed mutation.'}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': audit_ref, 'history_ref': history_ref, 'recovery_ref': recovery,
        'ledger_sha256': after['sha256'], 'verified_references': body['verified_references']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
    assert git('rev-parse', 'HEAD^') == PARENT and not POST.exists()
    assert s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()
    assert set(changed) == set(PROJECT+[REPORT]+ADDITIONS)
    for bundle in (report['review_ref'], report['recovery_ref']):
        for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
            if name.startswith('project/'): assert file_hash(ROOT/name[len('project/'):]) == item['sha256']
    POST.mkdir(); obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'post-commit.json', {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'project_hashes_match': True, 'git_clean': True, 'report_ref': obj,
        'recovery_ref': report['recovery_ref'], 'changed_files': changed})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'git_head': git('rev-parse', 'HEAD'), 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'resume': resume, 'post': post}[sys.argv[1]]()
