"""Verify immutable FIRE68 archives and linked corrections without replay."""
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261001-b-10')
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'
REPORT = CHILD / 'reports' / RUN
OUT = CHILD / 'artifacts/research-sessions' / RUN
PR = ROOT / 'reports/fire-ten-rounds-20261001-b/receipts/round-10'
target = PR / 'closeout-evidence-check.json'
assert not target.exists()
store = CentralStore()
initial = read_json(REPORT / 'receipts/archive.json')
supplement = read_json(REPORT / 'receipts/post-closeout-supplement.json')
final = read_json(REPORT / 'receipts/final-artifacts.json')
checks = [(name, source, initial['bundles'][name], initial['readbacks'][name])
          for name, source in [('artifacts', OUT), ('reports', REPORT), ('code', CHILD / 'tools/research' / RUN)]]
checks.append(('reports_supplement', REPORT, supplement['reports_supplement_bundle'], supplement['reports_supplement_readback']))
checks.extend((name + '_final', source, final['bundles'][name], final['readbacks'][name])
              for name, source in [('code', CHILD / 'tools/research' / RUN), ('logs', OUT / 'command-logs'), ('reports', REPORT)])
counts, raw, changed = {}, {}, []
for name, source, bundle, readback in checks:
    manifest = read_json(store.resolve(bundle['sha256']))
    counts[name] = len(manifest['files'])
    assert counts[name] == readback['files']
    restored = Path(readback['path'])
    store.resolve_many(entry['sha256'] for entry in manifest['files'].values())
    for rel, entry in manifest['files'].items():
        assert file_hash(restored / rel) == entry['sha256']
        assert file_hash(store.resolve(entry['sha256'])) == entry['sha256']
        if file_hash(source / rel) != entry['sha256']:
            changed.append({'tree': name, 'path': rel, 'snapshot_sha256': entry['sha256'],
                            'final_sha256': file_hash(source / rel)})
        if name == 'logs_final' or (name == 'artifacts' and Path(rel).parts[0] == 'command-logs'):
            original = CHILD / 'artifacts/fire68-session' / Path(rel).name
            assert file_hash(original) == entry['sha256']
            raw[(str(original), entry['sha256'])] = reference(original)
assert not changed, changed
logs = []
for name in ['finalize-archive-v1.log', 'post-closeout-supplement-v1.log',
             'post-closeout-supplement-v2.log', 'final-artifacts-v1.log']:
    source = CHILD / 'artifacts/fire68-session' / name
    destination = ROOT / 'artifacts/fire-ten-rounds-20261001-b' / ('round10-' + name)
    assert not destination.exists()
    ref = reference(source)
    store.archive_evidence([ref], ROOT)
    shutil.copyfile(store.resolve(ref['sha256']), destination)
    assert file_hash(destination) == ref['sha256']
    logs.append(reference(destination))
assert file_hash(CHILD / 'artifacts/fire68-session/finalize-archive-v1.log') == supplement['archive_command_log_object']['sha256']
assert file_hash(REPORT / 'README.md') == supplement['original_readme_ref']['sha256']
assert file_hash(REPORT / 'README.before-addendum-v2.md') == supplement['original_readme_ref']['sha256']
assert reference(REPORT / 'README.addendum-v2.md') == supplement['addendum_ref']
for suffix, payload in [('post-closeout-readme-correction', supplement), ('final-artifacts', final)]:
    expected = dict(payload)
    revision = expected.pop('mysql_revision')
    assert store.get('operational_review', 'bank_fire_cashflow/' + RUN + '/' + suffix) == (expected, revision)

def collect(obj):
    if isinstance(obj, dict):
        if 'path' in obj and 'sha256' in obj:
            yield {'path': obj['path'], 'sha256': obj['sha256']}
        else:
            for value in obj.values():
                yield from collect(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from collect(value)

frozen = []
for name in ['initial-direction-check.json', 'v1-direction-check.json', 'v2-direction-check.json',
             'final-direction-check.json', 'formal-input-check.json', 'frozen-plan-check.json', 'representative-check.json']:
    frozen.extend(collect(read_json(PR / name)['source_refs']))
frozen = list({(r['path'], r['sha256']): r for r in frozen}.values())
for ref in frozen:
    assert file_hash(Path(ref['path'])) == ref['sha256'], ref
store.resolve_many(r['sha256'] for r in frozen)
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
accepted = read_json(PR / 'bank_fire_cashflow-acceptance.json')
assert body['status'] == 'completed' and revision == accepted['session_revision']
close = read_json(store.resolve(body['closeout_ref']['sha256']))
timing = next(row for row in close['final_timing']['overview'] if row['run_id'] == RUN)
assert timing['task_clock_valid'] and close['final_timing']['incomplete'] == []
assert any(doc['path'].endswith('/README.md') and doc['sha256'] == file_hash(REPORT / 'README.md') for doc in close['documents'])
refs = [reference(REPORT / name) for name in ['README.md', 'README.before-addendum-v2.md', 'README.addendum-v2.md',
    'receipts/archive.json', 'receipts/post-closeout-supplement.json', 'receipts/final-artifacts.json', 'receipts/closeout.json',
    'candidates/FIRE68-01/review-addendum-v2.md']]
refs += [reference(REPORT / 'candidates' / ('FIRE68-%02d' % i) / 'review.md') for i in range(1, 6)]
refs += [reference(ROOT / 'artifacts/fire-ten-rounds-20261001-b' / name) for name in
         ['accept-round10.stdout-stderr.txt', 'round10-clock-read.log', 'round10-summary-correction.log']]
refs += logs + [reference(Path(__file__))]
store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
write_json(target, {'run_id': RUN, 'session_revision': revision, 'independent_bundle_file_counts': counts,
    'bundle_files_verified': sum(counts.values()), 'bundle_source_differences': changed,
    'raw_command_files_verified': list(raw.values()), 'complete_archive_logs_separately_restored': logs,
    'frozen_refs_unchanged': frozen, 'refs': refs, 'timing': timing,
    'incomplete_timing_records': close['final_timing']['incomplete'], 'parent_account_replays': 0,
    'other_limits': 'Source-only withdrawals and pre-target revisions preserved. Source helper argument/index errors, source invalid-factor classification, one-hour evidence guard, finalize missing-summary import, supplement path-equality assertion, and original README Base-role wording retained with their corrections. Some early read-only commands were not independently captured. Uncovered task time remains unknown. Failed-spans zero is not zero actual failures. No independent power evaluation or first-vintage PIT certification.',
    'scope': 'All five human reviews, 01 warmup v2 and README Base-role correction read. Current-check verifies 130 native role books and current v2 full/new-rule summaries. This checks original three bundles, supplemental and final trees, all source/restored/NAS hashes, ended command snapshots, separate final logs, frozen pre-return source/code/plan/target references and the original closed task clock.'})
store.archive_evidence([reference(target)], ROOT)
assert file_hash(store.resolve(reference(target)['sha256'])) == reference(target)['sha256']
print({'bundle_counts': counts, 'total_paths_verified': sum(counts.values()), 'raw_command_files': len(raw),
       'frozen_refs': len(frozen), 'timing': timing, 'receipt': reference(target)}, flush=True)
