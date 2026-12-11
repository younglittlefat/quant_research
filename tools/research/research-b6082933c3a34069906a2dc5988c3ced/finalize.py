"""Archive this AER round through the existing NAS/session closeout interfaces."""
from pathlib import Path
import json, shutil, sys
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-b6082933c3a34069906a2dc5988c3ced'
ART = ROOT/'artifacts/research-sessions'/RUN
REPORT = ROOT/'reports'/RUN
CODE = ROOT/'tools/research'/RUN
CONCLUSION = ('Completed five distinct economically implemented descriptive AER candidate comparisons on the same 609-session, 50000 CNY development cohort; '
              'all five backtested candidates received complete economic reviews. No candidate qualifies to replace '
              'the deployed daily Base or become a certified research Base; original activity, power, provenance '
              'and prospective confirmation requirements remain unchanged.')

def readback():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    rows = []; ids = set()
    with session.session_scope(ledger) as timer, timer.stage('acceptance_archive_readback'):
        for d in read_json(ART/'frozen-designs.json')['definitions']:
            folder = ART/'candidates'/d['item_id']
            receipt = read_json(folder/'evaluation-receipt.json')
            destination = ART/'independent-readback'/d['item_id']
            bundle = receipt['bundle']
            if not destination.exists():
                ledger.store.restore_tree(bundle['sha256'], destination)
            members = read_json(ledger.store.resolve(bundle['sha256']))['files']
            assert all(file_hash(destination/name) == item['sha256'] for name,item in members.items())
            accounts = read_json(destination/'accounts.json')
            restored_store = RunStore(destination/'run')
            checked = []
            for key, account in accounts.items():
                tables, manifest = restored_store.load_account(account['account_id'], required=True)
                assert manifest['audit'] == account['audit']
                equity = tables['daily_equity']
                assert len(equity) == 609
                ids.add(account['account_id'])
                checked.append({'role':key, 'account_id':account['account_id'],
                                'manifest_sha256':file_hash(destination/'run/accounts'/account['account_id']/'manifest.json'),
                                'tables':len(tables), 'sessions':len(equity)})
            assert len(checked) == 9
            rows.append({'item_id':d['item_id'], 'trial_id':d['trial_id'], 'bundle':bundle,
                         'readback_path':str(destination), 'files_verified':len(members), 'accounts':checked})
        progress = session.task_progress(ledger)
        assert progress['ready'] and progress['N'] == 5 and progress['M'] == progress['R'] == 5
        write_json(REPORT/'acceptance-progress.json', progress)
        write_json(REPORT/'receipts/account-readback.json', {'run_id':RUN, 'comparisons':rows,
                 'role_paths':sum(len(row['accounts']) for row in rows), 'unique_account_ids':len(ids),
                 'mode':'NAS content bundles restored into a separate directory; all member SHAs and native table manifests reread, no replay or path rewrite.'})
    print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'unique_account_ids':len(ids)}))

def support():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    target = ART/'support-archive'
    assert not target.exists(), 'support archive is frozen once'
    paths = list(CODE.glob('*.py')) + [p for p in (ART/'history').rglob('*') if p.is_file()]
    paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl','support-archive.json')]
    for folder in sorted((ART/'candidates').iterdir()):
        paths += [p for p in folder.iterdir() if p.is_file()]
    paths += [p for p in REPORT.rglob('*') if p.is_file()]
    paths += list((ART/'representative').glob('*.*')) + list((ART/'representative/delivery').glob('*.json'))
    mapping = []
    with session.session_scope(ledger) as timer, timer.stage('support_archive_readback'):
        for source in paths:
            name = source.relative_to(ROOT)
            destination = target/name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            mapping.append({'original_path':str(source), 'bundle_member':name.as_posix(),'sha256':file_hash(source)})
        write_json(target/'path-map.json', mapping)
        bundle = ledger.store.freeze_tree(target)
        restored = ledger.store.restore_tree(bundle['sha256'], ART/'independent-readback/support')
        members = read_json(ledger.store.resolve(bundle['sha256']))['files']
        assert all(file_hash(ART/'independent-readback/support'/name) == item['sha256'] for name,item in members.items())
        dependencies = {}
        def visit(value):
            if isinstance(value, dict):
                if set(('path','sha256')) <= value.keys():
                    path=Path(value['path'])
                    if path.is_file():
                        assert file_hash(path) == value['sha256']
                        dependencies[(str(path),value['sha256'])] = value
                for nested in value.values(): visit(nested)
            elif isinstance(value,list):
                for nested in value: visit(nested)
        for folder in sorted((ART/'candidates').iterdir()):
            visit(read_json(folder/'registered-plan.json'))
            visit(read_json(folder/'providers-final.json'))
        objects=[ledger.store.stage_object(Path(ref['path']),ref['sha256']) for ref in dependencies.values()]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(ref['sha256'] for ref in dependencies.values())
        write_json(REPORT/'receipts/support-archive.json', {'bundle':bundle, 'readback':restored, 'files':len(mapping),
            'frozen_dependencies_verified':list(dependencies.values())})
    print(json.dumps({'bundle':bundle,'files':len(mapping)}))

def close():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    refs = [session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [session.reference(p) for p in CODE.glob('*.py')]
    refs += [session.reference(ART/'frozen-designs.json')]
    metadata = {p.relative_to(ROOT).as_posix(): {'status':'historical','purpose':'Generated in AER221: '+p.name,'retention_reason':'Frozen plan, economic evidence or round report generated in this task. Original first review retained with correction linked; no inherited public documentation change.'} for p in REPORT.rglob('*.md')}
    receipt = session.close_session(ledger, evidence_refs=refs, conclusion=CONCLUSION, document_metadata=metadata)
    write_json(REPORT/'receipts/closeout.json', receipt)
    print(json.dumps({key:receipt.get(key) for key in ('run_id','task_status','publication_revision','archive','final_timing')}, ensure_ascii=False))

if __name__ == '__main__':
    {'readback':readback,'support':support,'close':close}[sys.argv[1]]()
