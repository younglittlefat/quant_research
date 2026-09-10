"""Freeze and restore 0.4 engineering evidence without touching prior archives."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import zipfile
from archive_artifacts import verify
from quant_research.adapters.storage import file_hash,read_json,write_json

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'reports/optimization-v1'
ARCHIVE=Path('D:/bt_shared_data/quant_research/optimization-v1/evidence.zip')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--restore-to',type=Path);parser.add_argument('--verify-only',action='store_true');args=parser.parse_args()
    if args.restore_to or args.verify_only:
        digest,index=verify(ARCHIVE,read_json(REPORT/'archive_manifest.json')['archive_sha256'])
    else:
        if ARCHIVE.exists():raise FileExistsError('Never overwrite an archive')
        roots=['src','tools','tests','examples','docs','reports','artifacts/snapshots-v3','artifacts/snapshots-fsta-v4']
        roots += ['artifacts/optimization-v1/'+name for name in ['before-1','before-2','after-1','after-2','warm']]
        files=set()
        for folder in roots:
            files.update(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts
                and not p.name.endswith(('.pyc','.writing')) and '.egg-info' not in str(p)
                and not (p.parent==REPORT and p.name in ['archive_manifest.json','archive_restore_manifest.json','restore_verification.json','cleanup_receipt.json']))
        cases=[('initial-v2','adaptive_etf_rotation','A196-12'),('initial-v2','trend_following','T42-05'),
               ('initial-v2','bank_fire_cashflow','F40-04'),('initial-v2','equity_market_neutral','E53-04'),
               ('fsta-round02','financial_sector_tactical_allocation','FSTA02-06')]
        for run,lane,item in cases:
            path=ROOT/'artifacts/runs'/run/lane/'items'/item/'result.json';files.add(path)
            roles=read_json(path)['accounts']
            if run=='initial-v2':roles={'candidate':roles['candidate']}
            for ref in roles.values():
                files.update(p for p in (ROOT/'artifacts/runs'/run/'_accounts/accounts'/ref['account_id']).rglob('*') if p.is_file())
        files.update(ROOT/name for name in ['dist/quant_research-0.3.0-py3-none-any.whl','dist/quant_research-0.4.0-py3-none-any.whl',
            'requirements-replay.txt','pyproject.toml','README.md','AGENTS.md','LICENSE.md'])
        index={'schema':'quant_research.archive.v1','release':'optimization-v1','files':{}}
        ARCHIVE.parent.mkdir(parents=True,exist_ok=True);temporary=ARCHIVE.with_suffix('.zip.writing')
        with zipfile.ZipFile(temporary,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as archive:
            for path in sorted(files):
                name=path.relative_to(ROOT).as_posix();index['files'][name]={'sha256':file_hash(path),'bytes':path.stat().st_size};archive.write(path,name)
            archive.writestr('ARCHIVE_CONTENTS.json',json.dumps(index,ensure_ascii=False,sort_keys=True))
        digest,checked=verify(temporary);assert checked==index
        if ARCHIVE.exists():raise FileExistsError('Archive destination appeared')
        temporary.rename(ARCHIVE)
        write_json(REPORT/'archive_manifest.json',{'archive_path':str(ARCHIVE),'archive_sha256':digest,
            'archive_bytes':ARCHIVE.stat().st_size,'file_count':len(files),'verified_every_member':True,'created_at':datetime.now(timezone.utc),
            'scope':'Self-contained five-lane selected regressions and all five 14-role benchmark passes, two wheels, sources and learning journal. Full prior research windows remain in prior immutable archives. Dependencies use local pinned runtime. Final restore/cleanup receipts are outside this archive in Git.'})
    if args.restore_to:
        target=args.restore_to.resolve()
        if target.exists() and any(target.iterdir()):raise ValueError('Restore directory must be absent or empty')
        target.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(ARCHIVE) as archive:archive.extractall(target)
        for name,ref in index['files'].items():
            if file_hash(target/name)!=ref['sha256']:raise ValueError('Restored file changed: '+name)
        write_json(REPORT/'archive_restore_manifest.json',{'status':'passed','archive_sha256':digest,
            'restored_directory':str(target),'verified_files':len(index['files']),'actual_extraction_and_every_file_hash':True})
    print(json.dumps({'files':len(index['files']),'sha256':digest,'bytes':ARCHIVE.stat().st_size}),flush=True)


if __name__=='__main__':main()
