"""Move verified expendable extraction and readback copies into the R89 cleanup directory."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research_backtest_service.daily import daily_release


def release(root):
    root=root.resolve(strict=True)
    task='research-e8b8482bc16e41d2b8b3aeb6c739cd0b'
    if root != (Path.cwd()/'artifacts/research-sessions'/task).resolve(strict=True):
        raise ValueError('unexpected task scratch directory')
    dest=Path('D:/cleanup').resolve(strict=True)/('quant-research-'+task)
    dest.mkdir(exist_ok=True)
    store=CentralStore()
    moves=[]
    copies={'cash-row-readback':'cash-row-evidence','phase2b-cash-readback':'phase2b-cash-supplement',
            'phase2b-sse-readback':'phase2b-opening-sources','readback-split-rights':'split-rights',
            'phase2b-sz-notices':'sz-notice-bundle.zip'}
    for name,master in copies.items():
        src=root/name
        target=dest/name
        if src.resolve().parent != root or target.resolve().parent != dest or src.exists()==target.exists():
            raise ValueError('ambiguous cleanup location: '+name)
        current=src if src.exists() else target
        files={f.relative_to(current).as_posix():file_hash(f) for f in current.rglob('*') if f.is_file()}
        if master.endswith('.zip'):
            digest=file_hash(root/master)
            with ZipFile(store.resolve(digest)) as packet:
                expected={i.filename:hashlib.sha256(packet.read(i)).hexdigest() for i in packet.infolist() if not i.is_dir()}
        else:
            digest=file_hash(root/master/'artifact_bundle.json')
            manifest=json.loads(store.resolve(digest).read_bytes())
            expected={k:v['sha256'] for k,v in manifest['files'].items()}
            for obj,path in store.resolve_many(expected.values()).items():
                if file_hash(path)!=obj:
                    raise ValueError('research archive object changed')
        if files!=expected:
            raise ValueError('extracted bytes differ from the NAS copy: '+name)
        moves.append(dict(source=str(src),destination=str(target),archive_sha256=digest,files=len(files),
                          bytes=sum(f.stat().st_size for f in current.rglob('*') if f.is_file())))
        if src.exists():
            src.rename(target)
    write_json(Path('reports')/task/'cleanup-map.json', dict(moves=moves))
    print(sum(v['files'] for v in moves),'files',sum(v['bytes'] for v in moves),'bytes')


def release_service(root):
    root=root.resolve(strict=True)
    task='research-e8b8482bc16e41d2b8b3aeb6c739cd0b'
    if root != (Path.cwd()/'artifacts/research-sessions'/task).resolve(strict=True):
        raise ValueError('unexpected R89 task directory')
    dest=(Path('D:/cleanup').resolve(strict=True)/('quant-research-'+task)).resolve(strict=True)
    settings=json.loads((daily_release()/'installation.json').read_bytes())
    store=CentralStore(prefix=settings['store_prefix'],archive_root=settings['archive_root'])
    map_path=Path('reports')/task/'service-cleanup.json'
    records=json.loads(map_path.read_bytes())['studies'] if map_path.exists() else []
    completed={entry['source']:entry for entry in records}
    receipts=[*root.glob('phase2b-service/*/account-checks.json'),*root.glob('phase2b-companions/*/*/service/account-checks.json')]
    for receipt in sorted(receipts):
        folder=receipt.parent/'formation'
        spec=json.loads((folder/'admitted-spec.json').read_bytes())
        previous=completed.get(str(folder))
        if previous and previous['admission_sha256']==spec['admission_sha256'] and all(
                not (folder/name).exists() and (Path(previous['destination'])/name).is_file() for name in previous['objects']):
            continue
        admission=json.loads(store.resolve(spec['admission_sha256']).read_bytes())
        if admission['task_id']!=task or admission['trial_id']!=spec['trial_id']:
            raise ValueError('admission differs from funded study')
        objects={'formation.json':admission['formation_ref']}
        for account in admission['accounts']:
            name=account['role']+'-'+account['scenario']
            objects[name+'-input.json']=account['input_ref']
            objects[name+'-orders.json']=account['orders_ref']
        target=(dest/folder.relative_to(root)).resolve()
        if not target.is_relative_to(dest) or not folder.resolve().is_relative_to(root):
            raise ValueError('unexpected service cleanup directory')
        target.mkdir(exist_ok=True,parents=True)
        store.resolve_many([ref['sha256'] for ref in objects.values()],io_workers=4)
        for name,ref in objects.items():
            src=(folder/name).resolve()
            copy=(target/name).resolve()
            if src.parent!=folder or copy.parent!=target or src.exists()==copy.exists():
                raise ValueError('ambiguous service object: '+name)
            local=src if src.exists() else copy
            if local.stat().st_size!=ref['bytes'] or file_hash(local)!=ref['sha256']:
                raise ValueError('local archive staging bytes differ: '+name)
            if src.exists():
                src.rename(copy)
        records.append(dict(source=str(folder),destination=str(target),trial_id=spec['trial_id'],
                            admission_sha256=spec['admission_sha256'],objects=objects))
        write_json(map_path,dict(studies=records))
    print(len(records),'studies',sum(sum(x['bytes'] for x in m['objects'].values()) for m in records),'bytes')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('--service',action='store_true')
    args=cli.parse_args()
    (release_service if args.service else release)(args.root)
