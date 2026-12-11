"""AER243 independent native readback, support archive and public task closeout."""
from pathlib import Path
import json
import shutil
import sys
ROOT=Path.cwd().resolve();RUN='research-d3d9395c5cd140eb8cfba68941b49a0e'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
ITEMS=('AER243-01','AER243-02','AER243-03','AER243-04-R1','AER243-05','AER243-07')
PARTIAL='AER243-04'
PRESCREEN='AER243-06'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session


def code_files():
    return tuple(sorted(p for p in CODE.iterdir() if p.is_file() and p.suffix in ('.py','.json')))


def readback():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    rows=[];identities=set()
    with session.session_scope(ledger) as timer,timer.stage('account_nas_readback'):
        for item in ITEMS:
            folder=ART/'candidates'/item
            bundle=read_json(folder/'evaluation-receipt.json')['bundle']
            destination=ART/'independent-readback'/item
            restored=ledger.store.restore_tree(bundle['sha256'],destination)
            members=read_json(ledger.store.resolve(bundle['sha256']))['files']
            assert all(file_hash(destination/name)==detail['sha256'] for name,detail in members.items())
            accounts=read_json(destination/'accounts.json')
            assert len(accounts)==9
            store=RunStore(destination/'run')
            checked=[]
            for role,account in sorted(accounts.items()):
                tables,manifest=store.load_account(account['account_id'],account['identity'],required=True)
                assert len(tables['daily_equity'])==609 and manifest['audit']==account['audit']
                manifest_path=destination/'run/accounts'/account['account_id']/'manifest.json'
                assert file_hash(manifest_path)==account['manifest_sha256']
                identities.add(account['account_id'])
                checked.append({'role':role,'account_id':account['account_id'],
                    'manifest_sha256':file_hash(manifest_path),'sessions':609})
            rows.append({'item_id':item,'bundle':bundle,'restore':restored,
                'files_verified':len(members),'accounts':checked})
        # Original 04 stopped on matched:normal participation after seven native books.
        # Its immutable account files are archived as a separate partial bundle.
        partial_source=ART/'candidates'/PARTIAL/'evaluation'
        partial_summary=read_json(REPORT/'candidates'/PARTIAL/'partial-native-summary.json')
        assert partial_summary['partial_native_paths']==7 and len(partial_summary['rows'])==7
        for entry in partial_summary['rows']:
            assert file_hash(Path(entry['manifest_ref']['path']))==entry['manifest_ref']['sha256']
        partial_bundle=ledger.store.freeze_tree(partial_source)
        partial_destination=ART/'independent-readback'/'AER243-04-original-partial'
        partial_restore=ledger.store.restore_tree(partial_bundle['sha256'],partial_destination)
        partial_members=read_json(ledger.store.resolve(partial_bundle['sha256']))['files']
        assert all(file_hash(partial_destination/name)==row['sha256'] for name,row in partial_members.items())
        partial_store=RunStore(partial_destination/'run')
        partial_ids=set();partial_checked=[]
        for entry in partial_summary['rows']:
            account_id=entry['account_id']
            tables,manifest=partial_store.load_account(account_id,required=True)
            assert len(tables['daily_equity'])==609
            path=partial_destination/'run/accounts'/account_id/'manifest.json'
            assert file_hash(path)==entry['manifest_ref']['sha256']
            partial_ids.add(account_id)
            partial_checked.append({'role':entry['role'],'account_id':account_id,
                                    'manifest_sha256':file_hash(path),'sessions':609})
        prescreen=read_json(ART/'candidates'/PRESCREEN/'prescreen-failure.json')
        assert prescreen['native_accounts']==0 and not prescreen['registered']
        progress=session.task_progress(ledger)
        assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,6,6,True)
        write_json(REPORT/'acceptance-progress.json',progress)
        write_json(REPORT/'receipts'/'account-readback.json',{
            'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':54,
            'formal_unique_account_ids':len(identities),
            'original_04_partial':{'bundle':partial_bundle,'restore':partial_restore,
                 'files_verified':len(partial_members),'accounts':partial_checked},
            'original_04_partial_paths':7,
            'prescreen_06':prescreen,
            'all_native_unique_account_ids':len(identities|partial_ids),
            'scope':'Six complete nine-role bundles and original 04 seven-path partial independently restored; every file SHA, account manifest and 609-session equity rechecked. 06 failed pre-account lot screening.'})
    print(json.dumps({'N':5,'M':6,'R':6,'formal_role_paths':54,
        'partial_paths':7,'formal_unique_ids':len(identities),
        'all_native_unique_ids':len(identities|partial_ids)},ensure_ascii=False))


def support():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    destination=ART/'support-archive'
    assert not destination.exists()
    paths=list(code_files())+[p for p in REPORT.rglob('*') if p.is_file()]
    paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    for sub in ('representative','qa','qa-pre'):
        parent=ART/sub
        if parent.exists():paths += [p for p in parent.rglob('*') if p.is_file()]
    for item in (*ITEMS,PARTIAL,PRESCREEN):
        paths += [p for p in (ART/'candidates'/item).iterdir() if p.is_file()]
    paths=list(dict.fromkeys(paths))
    mapping=[]
    with session.session_scope(ledger) as timer,timer.stage('support_nas_readback'):
        for source in paths:
            rel=source.relative_to(ROOT)
            target=destination/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
            mapping.append({'path':str(source),'bundle_member':rel.as_posix(),'sha256':file_hash(source)})
        write_json(destination/'path-map.json',mapping)
        bundle=ledger.store.freeze_tree(destination)
        restored=ledger.store.restore_tree(bundle['sha256'],ART/'independent-readback'/'support')
        members=read_json(ledger.store.resolve(bundle['sha256']))['files']
        assert all(file_hash(Path(restored['path'])/name)==row['sha256'] for name,row in members.items())
        dependencies={}
        def collect(value):
            if isinstance(value,dict):
                if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
                    path=Path(value['path'])
                    if path.is_file():
                        assert file_hash(path)==value['sha256']
                        dependencies[(str(path),value['sha256'])]=value
                for child in value.values():collect(child)
            elif isinstance(value,list):
                for child in value:collect(child)
        collect(read_json(ART/'source-audit.json'))
        for item in (*ITEMS,PARTIAL):
            folder=ART/'candidates'/item
            collect(read_json(folder/'registered-plan.json'))
            collect(read_json(folder/'providers-final.json'))
        collect(read_json(ART/'candidates'/PRESCREEN/'probe-plan.json'))
        collect(read_json(ART/'candidates'/PRESCREEN/'providers.json'))

        objects=[ledger.store.stage_object(Path(r['path']),r['sha256']) for r in dependencies.values()]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(r['sha256'] for r in dependencies.values())
        write_json(REPORT/'receipts'/'support-archive.json',{
            'bundle':bundle,'readback':restored,'files':len(mapping),
            'frozen_dependencies_verified':list(dependencies.values()),
            'scope':'Code, readable reports, source/history/target and QA receipts archived and independently restored. Six complete native bundles and the original 04 seven-path partial bundle are separately archived and read back; 06 is zero-account prescreen.'})
    print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),
        'dependencies':len(dependencies)},ensure_ascii=False))


def close():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    refs=[session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [session.reference(p) for p in code_files()]
    refs += [session.reference(p) for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    refs += [session.reference(ART/'candidates'/item/'evaluation-receipt.json') for item in ITEMS]
    refs += [session.reference(ART/'candidates'/PARTIAL/'evaluation/artifact_bundle.json'),
             session.reference(ART/'candidates'/PRESCREEN/'prescreen-failure.json')]
    refs=list({(r['path'],r['sha256']):r for r in refs}.values())
    metadata={p.relative_to(ROOT).as_posix():{
        'status':'historical','purpose':'AER243 exposed-window plan, native comparison or economic review: '+p.name,
        'retention_reason':'Preserve frozen candidates, source, native accounts, reviews and implementation evidence without production or mandate change.'}
        for p in REPORT.rglob('*.md')}
    conclusion=('AER243 closed with five distinct economically reviewed complete comparisons under the unchanged contract: '
        'N=5, M=6, R=6, ready=true. Six complete nine-role native bundles were read back from NAS because original 04 '
        'failed required matched participation after seven native accounts; its seven originals were preserved, economically '
        'reviewed, signed-fill-corrected and separately archived, while linked 04-R1 repair produced the complete comparison '
        'without reclassifying the failed original. 01 retained the actual Base long-bond core around the exact AER242-02 style parent; '
        '02 added price nonconfirmation to exact AER242-03 attention parent; 03 tested gap/intraday style repricing; '
        '04-R1 tested equity-shock debt duration against matched fixed half bonds and AER228-04 near-neighbor history was corrected; '
        '05 tested consumer/health downside budgeting. 06 fixed raw 50/50 equity/debt failed pre-account 100-lot screening '
        'and remained unregistered with zero accounts; 07 separately froze a feasible raw 10/90 parameter variant of the fixed-equity '
        'relative equity-bond covariance tenor question, tested against fixed five-year bonds. All complete candidates have six-field '
        'reviews; no deployment-qualified replacement. Actual Base has independent native paths in every scenario. '
        'First-vintage PIT, exact opening capacity and prospective confirmation are unproven. Source, historical originals, '
        'six complete bundles, original seven-path partial, zero-account prescreen and support files have NAS SHA readback.')
    receipt=session.close_session(ledger,evidence_refs=refs,conclusion=conclusion,
                                  document_metadata=metadata)
    write_json(REPORT/'receipts'/'closeout.json',receipt)
    print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},
                     ensure_ascii=False))

if __name__=='__main__':
    {'readback':readback,'support':support,'close':close}[sys.argv[1]]()