"""Independently read back AER235 native books and support evidence, then close."""
from pathlib import Path
import json
import shutil
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
LANE = 'adaptive_etf_rotation'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
FULL = ('AER235-01', 'AER235-02-R2', 'AER235-03', 'AER235-04', 'AER235-05')
PARTIAL = 'AER235-02'

sys.path.insert(0, str(ROOT / 'tools'))
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session


def code_files():
    return tuple(sorted(p for p in CODE.iterdir() if p.is_file() and not p.name.startswith('_tmp')))


def members(ledger, bundle, destination):
    originals = read_json(ledger.store.resolve(bundle['sha256']))['files']
    if not destination.exists():
        ledger.store.restore_tree(bundle['sha256'], destination)
    assert all(file_hash(destination / name) == info['sha256'] for name, info in originals.items())
    return originals


def readback():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    rows, unique_ids = [], set()
    with session.session_scope(ledger) as timer, timer.stage('account_nas_readback'):
        for item in FULL:
            folder = ART / 'candidates' / item
            bundle = read_json(folder / 'evaluation-receipt.json')['bundle']
            dest = ART / 'independent-readback' / item
            restored = members(ledger, bundle, dest)
            accounts = read_json(dest / 'accounts.json')
            store = RunStore(dest / 'run')
            checked = []
            for role, account in sorted(accounts.items()):
                tables, manifest = store.load_account(account['account_id'], account['identity'], required=True)
                assert manifest['audit'] == account['audit'] and len(tables['daily_equity']) == 609
                unique_ids.add(account['account_id'])
                checked.append({'role': role, 'account_id': account['account_id'],
                                'manifest_sha256': file_hash(dest / 'run/accounts' / account['account_id'] / 'manifest.json'),
                                'tables': len(tables), 'sessions': 609})
            assert len(checked) == 9, item
            rows.append({'item_id': item, 'bundle': bundle, 'readback_path': str(dest),
                         'files_verified': len(restored), 'accounts': checked,
                         'status': 'full_descriptive_attempt'})
        original = ART / 'candidates' / PARTIAL / 'evaluation'
        partial_bundle = ledger.store.freeze_tree(original)
        dest = ART / 'independent-readback' / (PARTIAL + '-original-partial')
        restored = members(ledger, partial_bundle, dest)
        expected = read_json(REPORT / 'candidates' / PARTIAL / 'partial-native-summary.json')['rows']
        store = RunStore(dest / 'run')
        checked = []
        for row in expected:
            tables, _ = store.load_account(row['account_id'], required=True)
            assert len(tables['daily_equity']) == 609
            manifest_path = dest / 'run/accounts' / row['account_id'] / 'manifest.json'
            assert file_hash(manifest_path) == row['manifest_ref']['sha256']
            unique_ids.add(row['account_id'])
            checked.append({'role': row['role'], 'account_id': row['account_id'],
                            'manifest_sha256': file_hash(manifest_path), 'sessions': 609})
        assert len(checked) == 4
        partial_row = {'item_id': PARTIAL, 'bundle': partial_bundle, 'readback_path': str(dest),
                       'files_verified': len(restored), 'accounts': checked,
                       'status': 'blocked_partial_original; not a completed comparison'}
        progress = session.task_progress(ledger)
        assert (progress['N'], progress['M'], progress['R'], progress['ready']) == (5, 5, 5, True)
        write_json(REPORT / 'acceptance-progress.json', progress)
        write_json(REPORT / 'receipts/account-readback.json', {'run_id': RUN,
            'full_comparisons': rows, 'partial_original': partial_row,
            'full_role_paths': sum(len(x['accounts']) for x in rows),
            'partial_role_paths': len(checked), 'unique_account_ids': len(unique_ids),
            'method': 'Five nine-role bundles and one four-account failed original restored from NAS to distinct directories; every member SHA and 609-session native account reloaded; R1 zero-account trial has no account bundle. Readback is not a new backtest.'})
    print(json.dumps({'N': progress['N'], 'M': progress['M'], 'R': progress['R'],
                      'full_role_paths': 45, 'partial_role_paths': 4,
                      'unique_ids': len(unique_ids)}, ensure_ascii=False))


def support():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    target = ART / 'support-archive-v3'
    assert not target.exists()
    paths = list(code_files()) + [p for p in REPORT.rglob('*') if p.is_file()]
    paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json', 'timing.jsonl')
              and not p.name.startswith('search-')]
    paths += [p for p in (ART / 'history-originals').rglob('*') if p.is_file()]
    paths += [p for p in (ART / 'representative').rglob('*') if p.is_file()]
    for folder in sorted((ART / 'candidates').iterdir()):
        paths += [p for p in folder.iterdir() if p.is_file()]
    paths = list(dict.fromkeys(paths))
    mapping = []
    with session.session_scope(ledger) as timer, timer.stage('support_nas_readback'):
        for source in paths:
            name = source.relative_to(ROOT)
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            mapping.append({'original_path': str(source), 'bundle_member': name.as_posix(),
                            'sha256': file_hash(source)})
        search_refs = [session.reference(p) for p in sorted(ART.glob('search-*.json'))]
        ledger.store.register_objects([ledger.store.stage_object(Path(r['path']), r['sha256']) for r in search_refs])
        ledger.store.resolve_many(r['sha256'] for r in search_refs)
        write_json(target / 'path-map.json', mapping)
        bundle = ledger.store.freeze_tree(target)
        restored = ledger.store.restore_tree(bundle['sha256'], ART / 'independent-readback/support-v3')
        originals = read_json(ledger.store.resolve(bundle['sha256']))['files']
        assert all(file_hash(ART / 'independent-readback/support-v3' / name) == info['sha256']
                   for name, info in originals.items())
        dependencies = {}
        def visit(value):
            if isinstance(value, dict):
                if isinstance(value.get('path'), str) and isinstance(value.get('sha256'), str):
                    p = Path(value['path'])
                    if p.is_file():
                        assert file_hash(p) == value['sha256']
                        dependencies[(str(p), value['sha256'])] = value
                for child in value.values():
                    visit(child)
            elif isinstance(value, list):
                for child in value:
                    visit(child)
        visit(read_json(ART / 'source-check.json'))
        for item in ('AER235-01', 'AER235-02', 'AER235-02-R1', 'AER235-02-R2',
                     'AER235-03', 'AER235-04', 'AER235-05'):
            folder = ART / 'candidates' / item
            visit(read_json(folder / 'registered-plan.json'))
            visit(read_json(folder / 'providers-final.json'))
        objects = [ledger.store.stage_object(Path(ref['path']), ref['sha256'])
                   for ref in dependencies.values()]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(ref['sha256'] for ref in dependencies.values())
        write_json(REPORT / 'receipts/support-archive.json', {'bundle': bundle, 'readback': restored,
            'files': len(mapping), 'history_search_objects': search_refs,
            'frozen_dependencies_verified': list(dependencies.values()),
            'scope': 'All local code, frozen/repair plans, source/history, representative artifacts, human reviews and receipts. Native complete and partial accounts separately NAS archived and read back.'})
    print(json.dumps({'bundle_sha256': bundle['sha256'], 'files': len(mapping),
                      'dependencies': len(dependencies)}, ensure_ascii=False))


def close():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    refs = [session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [session.reference(p) for p in code_files()]
    refs += [session.reference(p) for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    metadata = {p.relative_to(ROOT).as_posix(): {
        'status': 'historical', 'purpose': 'AER235 frozen plan, correction, result or economic review: ' + p.name,
        'retention_reason': 'Preserve exposed-window evidence, original failures, account books and scientific limitations without production or contract change.'}
        for p in REPORT.rglob('*.md')}
    conclusion = ('AER235 completed five distinct comparison mechanisms on exposed 609-session/50000-CNY cohort '
        'with five full nine-role books and economic reviews. The original duration trial yielded four native accounts '
        'and a reviewed implementation failure; REPAIR1 produced zero accounts due missing output directory, and R2 '
        'completed the same mechanism after a participation declaration correction. No qualified replacement, certified '
        'research Base or production change. Effect, independent power, PIT first-vintage, exact opening capacity and '
        'future confirmation gates remain. All five full bundles (45 role paths), four original partial accounts, '
        'and support evidence independently restored and SHA verified from NAS.')
    receipt = session.close_session(ledger, evidence_refs=refs, conclusion=conclusion,
                                    document_metadata=metadata)
    write_json(REPORT / 'receipts/closeout.json', receipt)
    print({key: receipt.get(key) for key in ('run_id', 'task_status', 'publication_revision',
                                            'archive', 'final_timing')})


if __name__ == '__main__':
    {'readback': readback, 'support': support, 'close': close}[sys.argv[1]]()
