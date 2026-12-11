"""Preserve the additional FSTA calendar fixture artifacts without deleting files."""
from pathlib import Path
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.session import reference
R=Path('D:/git/quant-research').resolve();A=R/'artifacts/all-lane-research-20260926'
D=Path('D:/quant-research-cleanup/20260926/all-lane-research/fsta-fix-temporaries').resolve()
O=R/'reports/all-lane-research-20260926/receipts/fsta-fix-temporary-preservation.json'
assert not D.exists() and not O.exists()
rows=[]; absent=[]
for name in ['fsta-compile-cache','fsta-calendar-before','fsta-calendar-after','fsta-calendar-before.txt','fsta-calendar-after.txt']:
    source=(A/name).resolve();target=(D/name).resolve()
    assert source.parent==A.resolve() and target.parent==D and not target.exists()
    if not source.exists():
        assert name=='fsta-calendar-before', 'Only the initial test without tmp fixtures may omit its basetemp'
        absent.append(str(source));continue
    members=list(source.rglob('*')) if source.is_dir() else [source]
    files={str(p.relative_to(source) if source.is_dir() else Path(p.name)):file_hash(p) for p in members if p.is_file()}
    rows.append({'source':str(source),'destination':str(target),'directory':source.is_dir(),'file_sha256':files})
D.mkdir(parents=True)
for row in rows:
    source=Path(row['source']);target=Path(row['destination']);shutil.move(str(source),str(target));assert not source.exists()
    assert all(file_hash(target/name if row['directory'] else target)==sha for name,sha in row['file_sha256'].items())
write_json(O,{'status':'preserved','files_deleted':0,'rows':rows,'absent_initial_fixture_directory':absent,'correction':'Original preservation script stopped before any move because the first reproduction used no tmp fixtures and pytest did not create its requested basetemp. Both scripts retained.'})
store=CentralStore();refs=[reference(O),reference(Path(__file__))];store.archive_evidence(refs,R);store.resolve_many(r['sha256'] for r in refs)
print('Additional FSTA fixture files preserved:',sum(len(r['file_sha256']) for r in rows))
