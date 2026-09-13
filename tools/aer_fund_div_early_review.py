"""NAS readback and append-only acceptance of the original source144 notice."""
from copy import deepcopy
from pathlib import Path
import json, subprocess, sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_early_source import ROOT, OUT as SOURCE, PREP, TRIAL, CODE, CAP, SECONDS, PARENT, ref, git
from aer_fund_div_query_review import project

OUT = ROOT/'artifacts/aer-fund-div-early-review-v1'
REPORT = 'reports/aer-fund-div-early-review.json'
PROJECT = ['tools/aer_fund_div_early_source.py', 'tools/aer_fund_div_early_review.py',
    'docs/adaptive-etf-fund-div-early-source.md', 'reports/aer-fund-div-early.json',
    'reports/aer-fund-div-early-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    if '--post-commit' in sys.argv:
        r = read_json(ROOT/REPORT)
        assert l.status()['sha256'] == r['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
        assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
        m = read_json(s.resolve(r['review_ref']['sha256']))['files']
        for name in PROJECT: assert file_hash(ROOT/name) == m['project/'+name]['sha256']
        dest = ROOT/'artifacts/aer-fund-div-early-post-v1'; assert not dest.exists(); dest.mkdir()
        checks = project(dest/'project', PROJECT+[REPORT])
        write_json(dest/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT,
            'ledger_sha256': r['ledger_sha256'], 'project_checks': checks, 'git_clean': True})
        bundle = s.freeze_tree(dest)
        for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
            assert (dest/name).read_bytes() == s.resolve(item['sha256']).read_bytes()
        print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD')}), flush=True); return
    before = l.status(); state = before['state']; result = read_json(ROOT/'reports/aer-fund-div-early.json')
    old = read_json(PREP/'lane-before.json')['state']; pf = read_json(PREP/'preflight.json')
    assert before['sha256'] == result['handoff']['ledger_sha256'] and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists(); OUT.mkdir(); objects = {}; references = []
    def raw(item):
        path = s.resolve(item['sha256'])
        if 'byte_size' in item: assert path.stat().st_size == item['byte_size']
        objects[item['sha256']] = path.stat().st_size; references.append(item); return path.read_bytes()
    manifests = {}
    for folder, bundle in [(SOURCE, result['evidence_ref']), (PREP, result['preparation_ref'])]:
        manifest = json.loads(raw(bundle))['files']; manifests[folder.name] = manifest
        for name, item in manifest.items(): assert (folder/name).read_bytes() == raw(item)
    old_source = json.loads(raw(pf['source143_ref']))['files']; raw(pf['source143_review_ref'])
    for name, item in pf['selection'].items():
        assert item == old_source[name] and (SOURCE/'source143'/name).read_bytes() == raw(item)
    for path in CODE: assert file_hash(path) == pf['code_refs'][path.name]['sha256']
    assert all(file_hash(ROOT/name) == sha for name, sha in pf['tracked_source_hashes'].items())
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == result['result'] == read_json(SOURCE/'review.json')
    assert result['result']['source_ready_for_development'] and not result['result']['candidate_designed']
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    for key in ['rounds', 'confirmations']: assert state[key] == old[key]
    assert state['versions'][:-1] == old['versions']
    mandate = deepcopy(l.mandate(old)); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 5
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state) == mandate
    delta = {key: state['used'][key]-old['used'][key] for key in old['used']}
    for key, value in {'trials': 1, 'attempts': 1, **result['usage']}.items(): assert abs(delta[key]-value) < 1e-6
    assert result['usage']['data_calls'] == 2 and result['usage']['seconds'] <= SECONDS
    assert result['usage']['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    calls = read_json(SOURCE/'network-calls.json')['calls']
    assert len(calls) == 2 and [c['kind'] for c in calls] == ['search', 'GET'] and all(c.get('finished_at') for c in calls)
    assert calls[0]['query'] == pf['queries'][0] and calls[1]['status'] == 200
    assert calls[1]['url'] in (SOURCE/'web-search-00.json').read_text(encoding='utf-8')
    assert read_json(SOURCE/'raw/000/receipt.json') == calls[1]
    failed = (SOURCE/'adjudicate-before-column-fix.py').read_text(encoding='utf-8')
    fixed = (SOURCE/'adjudicate_early.py').read_text(encoding='utf-8')
    old_lines = failed.splitlines(); new_lines = fixed.splitlines(); assert len(old_lines) == len(new_lines)
    diffs = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
    assert len(diffs) == 2 and diffs[0][1] == diffs[0][0].replace('daily.historical_actual_visibility.any()', 'daily.historical_actual_visibility_certified.any()')
    assert all("'explanation':" in line for line in diffs[1])
    failure = read_json(SOURCE/'column-check-failure.json')
    assert file_hash(SOURCE/'adjudicate-before-column-fix.py') == failure['code_sha256']
    assert failure['returncode'] == 1 and 'historical_actual_visibility_certified' in failure['actual_columns']
    recheck = OUT/'recheck'; recheck.mkdir()
    sm = manifests[SOURCE.name]
    members = ['adjudicate_early.py', 'plan.json', 'network-calls.json', 'raw/000/response.body',
        'raw/000/headers.txt', 'raw/000/receipt.json', 'original-review/pdf-text.json', 'original-review/process.json']
    members += [n for n in sm if n.startswith('source143/') or (n.startswith('original-review/page-') and n.endswith('.png'))]
    for name in members:
        path = recheck/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw(sm[name]))
    process = subprocess.run([sys.executable, '-B', str(recheck/'adjudicate_early.py')], cwd=ROOT, capture_output=True)
    (OUT/'recheck-stdout.txt').write_bytes(process.stdout); (OUT/'recheck-stderr.txt').write_bytes(process.stderr)
    write_json(OUT/'recheck-process.json', {'command': [sys.executable, '-B', str(recheck/'adjudicate_early.py')], 'returncode': process.returncode})
    assert process.returncode == 0
    for name in ['primary-visual-review.json', 'input-qualification.json', 'review.json', 'filled-rows.json']:
        assert read_json(SOURCE/name) == read_json(recheck/name)
    pd.testing.assert_frame_equal(pd.read_parquet(SOURCE/'active-share-unit-input.parquet'),
                                  pd.read_parquet(recheck/'active-share-unit-input.parquet'), check_exact=True)
    q = read_json(recheck/'input-qualification.json'); visual = read_json(recheck/'primary-visual-review.json')
    assert q['unresolved_unit_clock_rows'] == 0 and q['unit_clock_clear_rows'] == 437 and q['source_ready_for_development']
    assert visual['pages'] == 5 and len(visual['labeled_checks']) == 20 and visual['all_pages_reviewed']
    assert visual['date_evidence']['signed_date'] == '2024-11-16' and visual['date_evidence']['conditional_available_at'] == '2024-11-17T00:00:00+08:00'
    assert not q['immutable_first_vintage_certified'] and not q['event_history_complete'] and not q['deployment_allowed']
    proof = {'NAS_references_verified': len(references), 'unique_NAS_objects_verified': len(objects),
        'selected_source143_members_verified': len(pf['selection']), 'old_trials_preserved': len(old['trials']),
        'budget_delta': delta, 'usage': result['usage'], 'input_qualification': q,
        'original_PDF_pages_reviewed': 5, 'primary_labeled_checks': 20, 'network_calls': 2,
        'adjudication_replay_equal': True, 'column_name_failure_preserved': True,
        'new_accounts': 0, 'candidate_full_return': None,
        'scope': 'NAS byte and ledger readback; replay only new source adjudication. Recorded primary-agent page inspection is retained, not replaced by the automated replay.'}
    write_json(OUT/'readback.json', proof); write_json(OUT/'NAS-objects.json', {'objects': objects, 'references': references})
    write_json(OUT/'lane-before-audit.json', before); write_json(OUT/'project-checks.json', project(OUT/'project', PROJECT))
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    assert l.status() == before; bundle = s.freeze_tree(OUT)
    for name, item in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes() == s.resolve(item['sha256']).read_bytes()
    reflection = deepcopy(trial['reflection']); reflection.update(trial_id=TRIAL,
        learning_refs=[bundle], independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection); after = l.status()
    a = deepcopy(state); b = deepcopy(after['state'])
    for key in ['next_action', 'next_reason']: a.pop(key, None); b.pop(key, None)
    for x in [a['trials'][TRIAL], b['trials'][TRIAL]]: x.pop('reflection', None); x.pop('reflections', None)
    assert a == b
    final = {'review_ref': bundle, 'source_ref': result['evidence_ref'], 'ledger_sha256': after['sha256'],
             'readback': proof, 'handoff': l.handoff(compact=True)}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256'], 'NAS_references_verified': len(references)}), flush=True)


if __name__ == '__main__': main()
