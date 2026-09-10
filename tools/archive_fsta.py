"""Archive/restore the fifth lane without rewriting earlier releases."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import zipfile
from archive_artifacts import verify
from quant_research.adapters.storage import read_json,write_json,file_hash

ROOT=Path(__file__).resolve().parents[1]
PATH=Path('D:/bt_shared_data/quant_research/fsta-round02/evidence.zip')
REPORT=ROOT/'reports/fsta-round02'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--restore-to',type=Path);p.add_argument('--verify-only',action='store_true');a=p.parse_args()
    if a.restore_to or a.verify_only:
        receipt=read_json(REPORT/'archive_manifest.json');digest,index=verify(PATH,receipt['archive_sha256'])
    else:
        if PATH.exists():raise FileExistsError('Never overwrite a completed archive')
        roots=['artifacts/snapshots-fsta-v1','artifacts/snapshots-fsta-v2','artifacts/snapshots-fsta-v3','artifacts/snapshots-fsta-v4',
               'artifacts/legacy/fifth-lane','artifacts/fsta-preparation','artifacts/runs/fsta-round02',
               'artifacts/review/fsta-round02','src/quant_research','tools','tests','examples','docs','reports']
        files={f for r in roots for f in (ROOT/r).rglob('*') if f.is_file() and '__pycache__' not in f.parts
               and not f.name.endswith(('.writing','.pyc','.bin'))
               and not (f.parent==REPORT and f.name in ['archive_manifest.json','archive_restore_manifest.json','cleanup_receipt.json'])}
        files.update(ROOT/f for f in ['dist/quant_research-0.3.0-py3-none-any.whl','requirements-replay.txt','pyproject.toml','README.md','AGENTS.md','LICENSE.md'])
        index={'schema':'quant_research.archive.v1','release':'fsta-round02','effective_run':'fsta-round02','files':{}}
        PATH.parent.mkdir(parents=True,exist_ok=True);temporary=PATH.with_suffix('.zip.writing')
        with zipfile.ZipFile(temporary,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as archive:
            for f in sorted(files):
                name=f.relative_to(ROOT).as_posix();index['files'][name]={'sha256':file_hash(f),'bytes':f.stat().st_size};archive.write(f,name)
            archive.writestr('ARCHIVE_CONTENTS.json',json.dumps(index,ensure_ascii=False,sort_keys=True))
        digest,checked=verify(temporary);assert checked==index
        if PATH.exists():raise FileExistsError('Archive destination appeared')
        temporary.rename(PATH)
        receipt={'archive_path':str(PATH),'archive_sha256':digest,'archive_bytes':PATH.stat().st_size,'file_count':len(index['files']),
                 'verified_every_member':True,'created_at':datetime.now(timezone.utc),'effective_run':'fsta-round02',
                 'scope':'Self-contained FSTA inputs, execution source, accounts, review and wheel; earlier four-lane accounts require their unchanged archives. Same D drive, not off-machine backup.'}
        write_json(REPORT/'archive_manifest.json',receipt)
    if a.restore_to:
        target=a.restore_to.resolve()
        if target.exists() and any(target.iterdir()):raise ValueError('Restore target must be absent or empty')
        target.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(PATH) as archive:archive.extractall(target)
        for name,ref in index['files'].items():assert file_hash(target/name)==ref['sha256']
        write_json(REPORT/'archive_restore_manifest.json',{'status':'passed','archive_sha256':digest,'restored_directory':str(target),
                   'actual_extraction_and_every_file_hash':True,'verified_files':len(index['files'])})
    print(json.dumps({'status':'passed','files':len(index['files']),'archive_sha256':digest,'bytes':PATH.stat().st_size},indent=2))


if __name__=='__main__':main()
