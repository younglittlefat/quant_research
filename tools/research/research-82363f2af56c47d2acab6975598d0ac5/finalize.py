"""AER245 native readback, support preservation and central closeout."""
from pathlib import Path
import json
import shutil
import sys
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT=Path.cwd().resolve();RUN='research-82363f2af56c47d2acab6975598d0ac5'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
ITEMS=tuple('AER245-%02d'%i for i in range(1,6))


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
            accounts=read_json(destination/'accounts.json');assert len(accounts)==9
            store=RunStore(destination/'run');checked=[]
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
        progress=session.task_progress(ledger)
        assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,5,5,True)
        write_json(REPORT/'acceptance-progress.json',progress)
        matrix=read_json(REPORT/'receipts/economic-matrix.json')
        assert matrix['formal_role_paths']==45 and matrix['formal_unique_account_ids']==len(identities)
        write_json(REPORT/'receipts/account-readback.json',{
            'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':45,
            'formal_unique_account_ids':len(identities),
            'scope':'Five nine-role bundles independently restored; every member SHA, native manifest and 609-session equity ledger read back. No partial account attempts.'})
    print(json.dumps({'N':5,'M':5,'R':5,'role_paths':45,'unique_ids':len(identities)},ensure_ascii=False))


def support():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    destination=ART/'support-archive';assert not destination.exists()
    paths=list(code_files())+[p for p in REPORT.rglob('*') if p.is_file()]
    paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    for sub in ('restored-originals','representative','qa-pre-v2','qa-pre-analysis','qa-final'):
        parent=ART/sub
        if parent.exists():paths += [p for p in parent.rglob('*') if p.is_file()]
    for item in ITEMS:
        paths += [p for p in (ART/'candidates'/item).iterdir() if p.is_file()]
    paths=list(dict.fromkeys(paths));mapping=[]
    with session.session_scope(ledger) as timer,timer.stage('support_nas_readback'):
        for source in paths:
            rel=source.relative_to(ROOT);target=destination/rel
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
        for name in ('source-audit.json','history-readback.json'):
            collect(read_json(ART/name))
        for item in ITEMS:
            folder=ART/'candidates'/item
            collect(read_json(folder/'registered-plan.json'))
            collect(read_json(folder/'providers-final.json'))
        objects=[ledger.store.stage_object(Path(v['path']),v['sha256']) for v in dependencies.values()]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(v['sha256'] for v in dependencies.values())
        write_json(REPORT/'receipts/support-archive.json',{
            'bundle':bundle,'readback':restored,'files':len(mapping),
            'frozen_dependencies_verified':list(dependencies.values()),
            'scope':'Code, plans, source/history/target probes, QA, readable reports and prior exact originals archived and independently restored. Five native account bundles and prior read-only strong references separately verified by SHA.'})
    print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(dependencies)},ensure_ascii=False))


def close():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    refs=[session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [session.reference(p) for p in code_files()]
    refs += [session.reference(p) for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
    refs += [session.reference(ART/'candidates'/item/'evaluation-receipt.json') for item in ITEMS]
    refs=list({(r['path'],r['sha256']):r for r in refs}.values())
    metadata={p.relative_to(ROOT).as_posix():{
        'status':'historical','purpose':'AER245 exposed-window plan, native comparison or economic review: '+p.name,
        'retention_reason':'Preserve frozen candidates, source, exact history, native accounts, reviews and implementation evidence without changing production or scientific gates.'}
        for p in REPORT.rglob('*.md')}
    matrix=read_json(REPORT/'receipts/economic-matrix.json')
    assert matrix['formal_comparisons']==5 and matrix['formal_role_paths']==45
    conclusion=('AER245 tenth and final requested round completed with five different same-cohort three-scenario '
        'native comparisons, 45 role paths, all backtested candidates with six-field economic reviews, '
        'N=5 M=5 R=5 ready=true. AER245-01 retained the real long-bond Base core around exact AER243-02 '
        'financial price-volume parent and improved all three parent returns but T+2 still lagged Base; '
        'cash and bond contribution dominate causal uncertainty. AER245-02 market-down-day sector tail '
        'budget did not improve exact AER243-05 parent in normal/cost and did not beat Base. '
        'AER245-03 tested overnight downside gap equity budget against fixed 5/95; '
        'AER245-04 tested cross-style daily dispersion against fixed 5/95; '
        'AER245-05 tested equity worst-quartile bond hedge versus exact AER243-07 covariance parent. '
        'Final per-scenario returns/risk, event, fills, cash, fees, attribution and decision are in the '
        'five native reviews and economic matrix. No deployment-qualified replacement. The 609 sessions '
        'are fully exposed, first-publication PIT, exact opening depth and prospective confirmation unproven. '
        'All native bundles and support evidence have NAS SHA readback; no further round is opened.')
    receipt=session.close_session(ledger,evidence_refs=refs,conclusion=conclusion,document_metadata=metadata)
    write_json(REPORT/'receipts/closeout.json',receipt)
    print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))

if __name__=='__main__':
    {'readback':readback,'support':support,'close':close}[sys.argv[1]]()
