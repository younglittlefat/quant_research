"""Preserve this parent task's known temporary files on D:; never delete them."""
from pathlib import Path
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.session import reference

ROOT=Path('D:/git/quant-research').resolve()
RUN='all-lane-research-20260926'
DEST=Path('D:/quant-research-cleanup/20260926/all-lane-research/parent-temporaries').resolve()
OUT=ROOT/'reports'/RUN/'receipts/parent-temporary-preservation.json'
assert not OUT.exists() and not DEST.exists()
sources=[ROOT/'artifacts'/RUN/'compile-cache', ROOT/'artifacts'/RUN/'calendar-repair-pytest',
         ROOT/'artifacts'/RUN/'calendar-repair-pytest.txt', ROOT/'tools/research'/RUN/'__pycache__']
rows=[]
for source in sources:
    assert source.resolve().is_relative_to(ROOT) and source.exists(),source
    target=DEST/source.relative_to(ROOT)
    assert target.resolve().is_relative_to(DEST) and not target.exists()
    files=list(source.rglob('*')) if source.is_dir() else [source]
    members={str(p.relative_to(source) if source.is_dir() else Path(p.name)):file_hash(p)
             for p in files if p.is_file()}
    assert members,source
    rows.append({'source':str(source),'destination':str(target),'is_directory':source.is_dir(),
                 'file_sha256':members})
for row in rows:
    source=Path(row['source']);target=Path(row['destination']);target.parent.mkdir(parents=True,exist_ok=True)
    shutil.move(str(source),str(target))
    assert not source.exists()
    for name,digest in row['file_sha256'].items():
        assert file_hash(target/name if row['is_directory'] else target)==digest
write_json(OUT,{'status':'preserved','files_deleted':0,'rows':rows,
               'note':'Only this run parent caches, fixture test directory and archived log moved. Active/final parent clock, research session projections, shared data and R3 dependency stay in main.'})
store=CentralStore();store.archive_evidence([reference(OUT),reference(Path(__file__))],ROOT)
store.resolve_many([reference(OUT)['sha256'],reference(Path(__file__))['sha256']])
print('Parent temporary files preserved:',sum(len(r['file_sha256']) for r in rows))
