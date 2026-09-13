"""Publish history55 exact mechanism/source boundaries without a new trial."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT/'artifacts/aer-history-v55'
OUT = ROOT/'artifacts/aer-energy-history-review-v1'
POST = ROOT/'artifacts/aer-energy-history-post-v1'
BEFORE = '8d88f92abfa16f6d65478e95b3d91bd39eee30e5027f3f4f41d40b938d0446de'
PARENT = 'ebdfb436bd74bbe6cf8dd49e74d03365ee9fa157'
KEY = 'adaptive_etf_rotation/energy-mechanism-history-v55'
REPORT = 'reports/aer-energy-history-review.json'
PROJECT = ['tools/aer_energy_demand_history.py', 'tools/aer_energy_history_review.py',
           'reports/aer-energy-history-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Before any A212 formula, freeze an engineering-only required-input scope and bounded source plan '
        'for the five missing June2023 monthly power-generation subtype growth observations and their actual '
        'publication clocks. Reuse all verified source130/131 originals. Seek primary monthly figures; '
        'do not substitute half-year growth, total generation, inferred water inflow, coal burn, zero or stale values. '
        'Any later publication must keep its later availability. Complete actual 44-carrier/1222-day dependency '
        'qualification before economic design. Hydro/thermal substitution is only a source/history possibility, '
        'not a selected or globally novel A212. Do not repeat PMI-demand, operating-leverage proxy substitutions '
        'or A200/A211 adjacent parameters. Use the same ledger for any bounded source allocation; preserve all '
        'failed budgets, exposed history, normal/cost development gates, full execution/risk/power/source rules '
        'and max2 confirmations of at least252 unoccurred trading days. No qualified replacement yet.')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def main():
    s = CentralStore()
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    if '--post-commit' in sys.argv:
        report = read_json(ROOT/REPORT)
        body, revision = s.get('history_review', KEY)
        assert (body, revision) == (report['central_body'], report['history_review_revision'])
        assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
        assert git('rev-parse', 'HEAD^') == PARENT
        changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()
        assert set(changed) == set(PROJECT+[REPORT])
        m = read_json(s.resolve(body['review_bundle']['sha256']))
        for name, ref in m['files'].items():
            if name.startswith('project/'):
                assert file_hash(ROOT/name[len('project/'):]) == ref['sha256']
        obj = s.stage_object(ROOT/REPORT)
        obj['sources'] = ['quant-research:'+REPORT]
        s.register_objects([obj])
        assert read_json(s.resolve(obj['sha256'])) == report
        assert not POST.exists()
        POST.mkdir()
        proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT,
                 'changed_files': changed, 'ledger_sha256': report['ledger_sha256'],
                 'report_object': obj, 'project_hashes_match': True, 'git_clean': True}
        write_json(POST/'post-commit.json', proof)
        ref = s.freeze_tree(POST)
        assert read_json(s.resolve(read_json(s.resolve(ref['sha256']))['files']['post-commit.json']['sha256'])) == proof
        print(json.dumps({'post_commit': proof['git_head'], 'proof_ref': ref,
                          'ledger_sha256': report['ledger_sha256']}, ensure_ascii=False))
        return

    before = read_json(HISTORY/'lane-before.json')
    assert before['sha256'] == BEFORE and l.status() == before
    handoff = l.handoff(compact=True)
    assert handoff['next_round'] == 212 and not handoff['pending_trials'] and handoff['lease'] is None
    assert git('rev-parse', 'HEAD') == PARENT and not git('diff', '--', 'src', 'tests', 'tools/aer_development_evaluation.py')
    assert not OUT.exists() and not (HISTORY/'artifact_bundle.json').exists()
    OUT.mkdir()
    write_json(OUT/'lane-before.json', before)
    verified = {}

    def verify_bundle(ref, local):
        m = read_json(s.resolve(ref['sha256']))
        for name, obj in m['files'].items():
            path = local/Path(name)
            assert file_hash(path) == obj['sha256'] and path.stat().st_size == obj['byte_size']
            if obj['sha256'] not in verified:
                assert s.resolve(obj['sha256']).stat().st_size == obj['byte_size']
                verified[obj['sha256']] = obj['byte_size']
        return len(m['files'])

    stages = []
    docs = []
    for folder in (HISTORY, HISTORY/'cost-aliases', HISTORY/'power-aliases'):
        assert read_json(folder/'lane-before.json') == before
        searches = read_json(folder/'search-summary.json')['queries']
        review = read_json(folder/'exact-review.json')
        assert not any(x['truncated'] for x in searches)
        prep = read_json(folder/'preparation-ref.json')
        prep_members = verify_bundle(prep, Path(prep['path']).parent)
        docs.extend(review['documents'])
        for row in review['documents']:
            if row['raw_verified']:
                path = folder/f"exact-{row['index']:03}-original.bin"
                assert file_hash(path) == row['sha256']
                assert s.resolve(row['sha256']).read_bytes() == path.read_bytes()
        stages.append({'name': folder.name, 'queries': [{k: x[k] for k in
                      ('query', 'legacy_matches', 'continuous_matches', 'truncated')} for x in searches],
                       'external_missing_documents_per_query': sorted({len(x['external_scan']['skipped_documents']) for x in searches}),
                       'exact_documents': len(review['documents']), 'raw_verified': review['raw_verified'],
                       'continuous_trials': len(review['continuous']), 'preparation_ref': prep,
                       'preparation_members': prep_members})
    assert sum(len(x['queries']) for x in stages) == 16 and len(docs) == 20
    assert sum(x['raw_verified'] for x in docs) == 2
    supplemental = read_json(HISTORY/'supplemental-readback.json')
    for ref in supplemental['references']:
        path = HISTORY/'supplemental-originals'/ref['sha256']
        assert file_hash(path) == ref['sha256']
        assert s.resolve(ref['sha256']).read_bytes() == path.read_bytes()

    # Reopen the precise old pending statement; never rewrite its historical status.
    old_ref = '9ea12c46c0238d08410e777544c1c13eceb2819fba29a0f91cfb29bdeebcef43'
    old_manifest = read_json(s.resolve(old_ref))
    old_rows = []
    for name in ('I194-H02-exact-row.json', 'I194-R14-exact-row.json'):
        ref = old_manifest['files'][name]
        raw = s.resolve(ref['sha256']).read_bytes()
        assert len(raw) == ref['byte_size']
        (HISTORY/name).write_bytes(raw)
        old_rows.append({'name': name, 'ref': ref, 'body': json.loads(raw)})
    write_json(HISTORY/'prior-preparation-status.json', {'history46_ref': old_ref, 'rows': old_rows})

    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256': BEFORE,
        'queries': 16, 'search_stages': stages,
        'exact_documents': len(docs), 'unique_exact_hashes': len({x['sha256'] for x in docs}),
        'search_original_documents': 2, 'supplemental_unique_objects': supplemental['unique_objects'],
        'finding': 'Headline PMI and prior operating-leverage definitions cannot become independent energy hypotheses merely by replacing their inputs. I167-A02 had zero interventions; I158-B04 failed its frozen old gates. H02 original pending status is superseded for PMI component source readiness by42/45; A200 separately stopped at4/2 target interventions. Hydro/thermal aliases have no bounded lexical hits, but335/340 monthly power-type fields leave five June2023 gaps: its original text reports half-year growth.',
        'limits': ['16 lexical searches are untruncated but each external scan retains10 missing documents; no global semantic novelty claim.',
                   '20 exact document references include aliases and missing raw objects; MySQL text is not an unregistered original file.',
                   'Three old exact CSV rows retain their own Base/capital/sample/cost identity, not current candidate results.',
                   'Source131 core readiness is retained; power subtypes, inflow, pure coal burn and current-production/source-vintage certification are not implied.',
                   'Read-only trial44 finding-key error and I194-R14 versus actual R14 CSV identity error are preserved; corrected inspection did not alter old evidence or budgets.'],
        'new_plans': 0, 'new_attempts': 0, 'new_accounts': 0, 'new_provider_requests': 0,
        'A212_selected': False, 'candidate_full_return': None, 'deployment_qualified': False,
        'temporary_cleanup': 'No temporary test directory created; source/history/failure artifacts are formal retained evidence.',
        'next_action': NEXT}
    write_json(HISTORY/'history-application.json', application)
    history_ref = s.freeze_tree(HISTORY)
    history_members = verify_bundle(history_ref, HISTORY)
    assert l.status() == before
    for name in PROJECT:
        raw = (ROOT/name).read_bytes()
        text = raw.decode('utf-8-sig')
        assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):
            ast.parse(text)
        target = OUT/'project'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {**application, 'category': 'administrative_history_review', 'git_parent': PARENT,
            'history_ref': history_ref, 'history_members': history_members,
            'history_readback_unique_objects': len(verified), 'history_readback_bytes': sum(verified.values())}
    write_json(OUT/'review.json', body)
    bundle = s.freeze_tree(OUT)
    verify_bundle(bundle, OUT)
    body['review_bundle'] = bundle
    revision = s.seed('history_review', KEY, body)
    assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': body['finding'], 'next_action': NEXT,
              'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision},
              'evidence_refs': [bundle, history_ref]})
    after = l.status()
    a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'):
        a.pop(key, None)
        b.pop(key, None)
    assert a == b, 'Administrative history review changed research state'
    final = l.handoff(compact=True)
    assert final['next_round'] == 212 and not final['pending_trials'] and final['lease'] is None
    report = {'schema': 1, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
              'central_body': body, 'prior_trials_budgets_exposures_confirmations_unchanged': True,
              'next_round': final['next_round'], 'pending_trials': final['pending_trials'],
              'budget_remaining': final['budget_remaining']}
    write_json(ROOT/REPORT, report)
    obj = s.stage_object(ROOT/REPORT)
    obj['sources'] = ['quant-research:'+REPORT]
    s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': bundle, 'history_ref': history_ref,
                      'ledger_sha256': after['sha256'], 'history_members': history_members,
                      'budget_remaining': final['budget_remaining'], 'new_accounts': 0}, ensure_ascii=False))


if __name__ == '__main__':
    main()
