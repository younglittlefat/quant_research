"""AER236 independent native readback, support archive and public task closeout."""
from pathlib import Path
import json
import shutil
import sys
ROOT=Path.cwd().resolve();RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
ITEMS=tuple('AER236-%02d'%i for i in range(1,6))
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
        extras=read_json(ART/'strong-controls'/'nas-readback.json')
        assert set(extras)=={'AER236-01','AER236-02'}
        for item in extras:
            native=read_json(ART/'strong-controls'/item/'native-evaluation'/'result.json')
            assert native['accounts_computed']==3 and native['original_accounts_reused']==6
            for key,row in native['static_account_refs'].items():
                assert key.startswith('matched:')
                identities.add(row['account_id'])
        progress=session.task_progress(ledger)
        assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,5,5,True)
        write_json(REPORT/'acceptance-progress.json',progress)
        write_json(REPORT/'receipts'/'account-readback.json',{
            'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':45,
            'formal_unique_account_ids':len({x['account_id'] for r in rows for x in r['accounts']}),
            'supplementary_static_new_account_ids':6,
            'supplementary_original_account_role_references':12,
            'all_unique_account_ids':len(identities),
            'supplementary_readback_ref':session.reference(ART/'strong-controls'/'nas-readback.json'),
            'scope':'Five formal nine-role native bundles and two three-account static appendices restored to independent paths; every formal member SHA and 609-session account manifest/audit rechecked. The 12 appendix candidate/Base role references point to original formal accounts.'})
    print(json.dumps({'N':5,'M':5,'R':5,'formal_role_paths':45,
        'supplement_new':6,'unique_ids':len(identities)},ensure_ascii=False))


def support():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    destination=ART/'support-archive'
    assert not destination.exists()
    paths=list(code_files())+[p for p in REPORT.rglob('*') if p.is_file()]
    paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    for sub in ('representative','qa'):
        parent=ART/sub
        if parent.exists():paths += [p for p in parent.rglob('*') if p.is_file()]
    for item in ITEMS:
        paths += [p for p in (ART/'candidates'/item).iterdir() if p.is_file()]
    strong=ART/'strong-controls'
    paths += [p for p in strong.rglob('*') if p.is_file() and
              'native-evaluation' not in p.parts and 'run' not in p.parts and
              p.name!='artifact_bundle.json']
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
        collect(read_json(ART/'source-check.json'))
        for item in ITEMS:
            folder=ART/'candidates'/item
            collect(read_json(folder/'registered-plan.json'))
            collect(read_json(folder/'providers-final.json'))
        collect(read_json(strong/'freeze'/'inventory.json'))
        objects=[ledger.store.stage_object(Path(r['path']),r['sha256']) for r in dependencies.values()]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(r['sha256'] for r in dependencies.values())
        write_json(REPORT/'receipts'/'support-archive.json',{
            'bundle':bundle,'readback':restored,'files':len(mapping),
            'frozen_dependencies_verified':list(dependencies.values()),
            'scope':'Code, readable reports, source/history/target and static-reference freeze receipts archived and independently restored. Five formal native account bundles and two supplementary native bundles are separately archived/read back.'})
    print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),
        'dependencies':len(dependencies)},ensure_ascii=False))


def close():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    refs=[session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [session.reference(p) for p in code_files()]
    refs += [session.reference(p) for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    refs += [session.reference(ART/'strong-controls'/name) for name in ('freeze-bundle-ref.json','nas-readback.json')]
    refs += [session.reference(ART/'strong-controls'/item/'bundle-ref.json') for item in ('AER236-01','AER236-02')]
    refs += [session.reference(ART/'candidates'/item/'evaluation-receipt.json') for item in ITEMS]
    refs=list({(r['path'],r['sha256']):r for r in refs}.values())
    metadata={p.relative_to(ROOT).as_posix():{
        'status':'historical','purpose':'AER236 exposed-window plan, native comparison or economic review: '+p.name,
        'retention_reason':'Preserve candidate, fixed-reference, rejected-plan and implementation evidence without production or mandate change.'}
        for p in REPORT.rglob('*.md')}
    conclusion=('AER236 completed five distinct 609-session/50000-CNY exposed-window development comparisons '
        'with five formal nine-role native books and six-field economic reviews; N=M=R=5, no deployment-qualified replacement. '
        'Two post-outcome fixed five-year-bond/gold static references added six new native accounts and re-used twelve original candidate/Base role paths, without candidate credit or changed formal controls. '
        'A duplicate supplementary plan was rejected before registration or accounts; a zero-account recovery diagnostic converged its direction inconclusive. '
        'Historical first-vintage PIT, exact opening capacity, planning power and prospective confirmation remain unproven. '
        'All formal and static native bundles plus source/support evidence were independently restored and SHA verified from NAS.')
    receipt=session.close_session(ledger,evidence_refs=refs,conclusion=conclusion,
                                  document_metadata=metadata)
    write_json(REPORT/'receipts'/'closeout.json',receipt)
    print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},
                     ensure_ascii=False))

if __name__=='__main__':
    {'readback':readback,'support':support,'close':close}[sys.argv[1]]()