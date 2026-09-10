"""Seal this storage migration's source, wheel, rollback maps and catalog cutoff."""
import hashlib
from importlib.metadata import version
from pathlib import Path
import platform
import subprocess
import uuid
import zipfile

from quant_research.adapters.central import CentralStore, check, encoded
from quant_research.adapters.storage import file_hash, write_json


def main():
    root=Path(__file__).resolve().parents[1];backup=Path('D:/bt_shared_data/quant_research/storage-v1')
    archive=backup/'release-0.6.0.zip';check(not archive.exists(),'release archive already exists')
    store=CentralStore();snapshot=store.export()
    catalog=backup/('final-catalog-'+snapshot['sha256']+'.json');write_json(catalog,snapshot)
    catalog_object=store.stage_object(catalog)
    restored=CentralStore(prefix='qr_test_seal_'+uuid.uuid4().hex[:10]+'_');restored.initialize()
    try:
        restored.restore(snapshot);check(restored.export()['tables']==snapshot['tables'],'final catalog restore differs')
    finally:
        with restored.connection() as con,con.cursor() as c:
            for name in ['event','stream','source','object','head','record']:c.execute(f'DROP TABLE {restored.prefix}{name}')
    paths=subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=root,capture_output=True,check=True).stdout.decode('utf-8').split('\0')
    members={name:root/name for name in paths if name and (root/name).is_file() and not name.startswith('reports/storage-v1/release')}
    wheel=root/'dist/quant_research-0.6.0-py3-none-any.whl';members['dist/'+wheel.name]=wheel
    for name in ['plan.json','plan-v2.json','migration.json','copy_receipts.jsonl','remaining-gaps.json','initial-gaps.json']:
        members['migration/'+name]=backup/name
    members['catalog/'+catalog.name]=catalog
    identities={name:{'sha256':file_hash(path),'bytes':path.stat().st_size} for name,path in members.items()}
    environment={'python':platform.python_version(),'system':platform.system(),
        'packages':{name:version(name) for name in ['numpy','pandas','pyarrow','scipy','PyMySQL','pytest']}}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for name,path in members.items():z.write(path,name)
        z.writestr('ARCHIVE_CONTENTS.json',encoded({'schema':1,'files':identities,'environment':environment,
            'cutoff':'Before archive catalog registration and before Git commit; immutable member identities are authoritative.'}))
    with zipfile.ZipFile(archive) as z:
        for name,item in identities.items():check(hashlib.sha256(z.read(name)).hexdigest()==item['sha256'],'release archive member differs')
    obj=store.stage_object(archive);store.register_objects([obj])
    with store.connection() as con,con.cursor() as c:
        c.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME LIKE 'qr\\_test\\_%'")
        test_tables=[row[0] for row in c.fetchall()]
    check(not test_tables,'test tables remain; inspect exact owners before cleanup')
    result={'status':'sealed','version':'0.6.0','archive':obj,'local_archive':str(archive),'member_count':len(identities),
        'all_member_hashes_verified':True,'wheel_sha256':file_hash(wheel),'catalog_snapshot':catalog_object,
        'catalog_restored_tables':{k:len(v) for k,v in snapshot['tables'].items()},'catalog_restore':'all rows equal in isolated tables',
        'temporary_mysql_tables_remaining':test_tables,'environment':environment,
        'source_baseline':subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,check=True).stdout.strip(),
        'limits':['Pre-commit source archive; use committed release receipt for its identity.','Same-host dependency and isolated MySQL restore; not whole-database disaster recovery.']}
    write_json(root/'reports/storage-v1/release.json',result);print(encoded(result),flush=True)


if __name__=='__main__':main()
