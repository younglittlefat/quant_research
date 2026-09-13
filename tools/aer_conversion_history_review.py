"""Publish exact conversion-history/population review without a new strategy trial."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import csv
import io
import json
import subprocess
from aer_conversion_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT
from aer_conversion_history_application import NEXT, TERMS
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT = ROOT/'artifacts/aer-conversion-history-review-v1'
POST = ROOT/'artifacts/aer-conversion-history-post-v1'
KEY = 'adaptive_etf_rotation/conversion-mechanism-history-v62'
REPORT = 'reports/aer-conversion-history-review.json'
PROJECT = ['tools/aer_conversion_history.py', 'tools/aer_conversion_history_application.py',
           'tools/aer_conversion_history_review.py', 'reports/aer-conversion-history-review.md',
           'docs/agent-handoff.md', 'docs/development-plan.md']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY/'lane-before.json'); assert before['sha256'] == BEFORE and l.status() == before and git('rev-parse', 'HEAD') == PARENT
    assert not OUT.exists(); OUT.mkdir(); verified = {}; references = []
    def check(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes(); verified[obj['sha256']] = path.stat().st_size
        references.append(obj['sha256'])
    def bundle(ref, path):
        members = read_json(s.resolve(ref['sha256']))['files']
        for n, obj in members.items(): check(path/n, obj)
        return len(members)
    history_ref = {'path': str(HISTORY/'artifact_bundle.json'), 'sha256': file_hash(HISTORY/'artifact_bundle.json')}
    members = bundle(history_ref, HISTORY); bundle(read_json(HISTORY/'preparation-ref.json'), PREP)
    app = read_json(HISTORY/'history-application.json'); assert app['ledger_sha256_before'] == BEFORE and app['next_action'] == NEXT
    assert file_hash(ROOT/'tools/aer_conversion_history.py') == read_json(PREP/'plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_conversion_history_application.py') == file_hash(HISTORY/'application-code.py')
    assert not app['A214_selected'] and not app['candidate_designed'] and app['new_plans'] == app['new_attempts'] == app['new_provider_requests'] == app['new_accounts'] == 0
    search = read_json(HISTORY/'search-summary.json')['queries']; exact = read_json(HISTORY/'exact-review.json')
    assert len(search) == 10 and len(exact['documents']) == 2 and exact['raw_verified'] == 1 and len(exact['continuous']) == 12
    for row in search:
        assert not row['truncated'] and row['external_scan']['searched_documents'] == 233 and len(row['external_scan']['skipped_documents']) == 10
    for path in HISTORY.glob('*-search.json'):
        result = read_json(path)['result']; assert result['continuous']['ledger_sha256'] == BEFORE
        for match in result['continuous']['matches']: assert before['state']['trials'][match['trial_id']]['plan_hash'] == match['plan_hash']
    for row in exact['documents']:
        data = read_json(HISTORY/f"exact-{row['index']:03}-metadata.json")
        with s.connection() as connection, connection.cursor() as cursor:
            cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (row['run_id'], row['logical_name']))
            stored = cursor.fetchone(); connection.rollback()
        assert stored and stored[3] == row['sha256'] and stored[2] == data['object_uri']
        assert (json.loads(stored[0]) if stored[0] else stored[1]) == data['body']
        if row['raw_verified']: check(HISTORY/f"exact-{row['index']:03}-original.bin", row)
        else: assert row['raw_gap'] and row['body_available']
    cards = list(csv.DictReader(io.StringIO((HISTORY/'exact-000-original.bin').read_text(encoding='utf-8-sig'))))
    r08 = next(r for r in cards if r['item_id'] == 'R08'); old = read_json(HISTORY/'old-economic-definitions.json')
    assert r08 == old['R08'] and r08['budget_action'] == 'watch_data' and float(r08['estimated_power']) == .0018
    assert float(r08['training_matched_analytic_validation_gap_pp']) < 0 and float(r08['training_matched_analytic_static_validation_gap_pp']) < 0
    assert read_json(HISTORY/'manual-format-inspection-failure.json')['error_type'] == 'JSONDecodeError'
    provenance = read_json(HISTORY/'source-recall-proofs.json'); manifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in provenance['source_refs'].items()}
    for p in provenance['references']:
        assert manifests[p['source']][p['member']] == p['ref']; check(HISTORY/p['destination'], p['ref'])
    a203 = read_json(HISTORY/'source-recall/A203/result.json')
    assert a203['status'] == 'insufficient_effective_sample' and a203['candidate_full_return'] is None and len(a203['gates']) == 4
    assert all(not g['passed'] and not g['checks']['development_power'] and not g['checks']['development_mde'] for g in a203['gates'].values())
    semantics = read_json(HISTORY/'source-population-review.json'); assert len(semantics['originals']) == 67 and semantics['marker_checks'] == 402
    for original in semantics['originals']:
        check(Path(original['original_ref']['path']), original['original_ref'])
        assert all(term in original['definition'] and original['definition_markers'][term] for term in TERMS)
    qualification = read_json(HISTORY/'source-recall/source155/input-qualification.json')
    assert semantics['source155_qualification_unchanged'] == qualification and qualification['source_ready_for_development']
    assert qualification['page_clock_usable_days'] == 1222 and qualification['captured_version_usable_days'] == 0 and not qualification['strict_historical_PIT_qualified']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        p = OUT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {**app, 'category': 'administrative_history_review', 'git_parent': PARENT, 'history_ref': history_ref,
        'history_members': members, 'readback_references': len(references), 'readback_unique_objects': len(verified), 'readback_bytes': sum(verified.values())}
    write_json(OUT/'review.json', body); review_ref = s.freeze_tree(OUT); bundle(review_ref, OUT); body['review_bundle'] = review_ref
    assert l.status() == before
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': body['finding'], 'next_action': NEXT,
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [review_ref, history_ref]})
    after = l.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b
    h = l.handoff(compact=True); assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and h['new_trials'] == 155
    report = {'schema': 1, 'central_body': body, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
        'prior_trials_budgets_exposures_confirmations_unchanged': True, 'budget_remaining': h['budget_remaining']}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'history_ref': history_ref, 'review_ref': review_ref, 'ledger_sha256': after['sha256'],
        'readback_references': body['readback_references'], 'readback_unique_objects': body['readback_unique_objects'], 'budget_remaining': h['budget_remaining']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT); body = report['central_body']
    assert s.get('history_review', KEY) == (body, report['history_review_revision'])
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines(); assert set(changed) == set(PROJECT+[REPORT])
    m = read_json(s.resolve(body['review_bundle']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == m['project/'+name]['sha256']
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    h = l.handoff(compact=True); assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and not h['deployment_allowed']
    assert not POST.exists(); POST.mkdir()
    proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed,
        'ledger_sha256': report['ledger_sha256'], 'report_object': obj, 'handoff': h, 'project_hashes_match': True, 'git_clean': True}
    write_json(POST/'post-commit.json', proof); bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'git_head': proof['git_head'], 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['audit', 'post'])
    {'audit': audit, 'post': post}[parser.parse_args().action]()
