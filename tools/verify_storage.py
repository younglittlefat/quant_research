"""Live central readback, isolated catalog restore and historical NAS replay."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import zipfile

from quant_research.adapters.central import CentralStore, check, encoded
from quant_research.adapters.central_learning import CentralLearningJournal
from quant_research.adapters.learning import LearningJournal
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'reports/storage-v1'


def main(out):
    store=CentralStore();out.mkdir(parents=True,exist_ok=False)
    memory,revision=store.get('memory','published')
    original=read_json(ROOT/'src/quant_research/data/research_memory.json')
    check(memory==original,'published research changed during migration')
    store.seed('memory','published',original)
    check(store.get('memory','published')[1]==revision,'idempotent import changed revision')
    old=LearningJournal(ROOT/'reports/optimization-v1/learning',evidence_root=ROOT)
    journal=CentralLearningJournal('optimization-v1',evidence_root=ROOT)
    journal.import_events(old.events());journal.import_events(old.events())
    check(journal.events()==old.events(),'prediction history changed')
    cold=CentralLearningJournal('optimization-v1',evidence_root=out/'empty')
    check(cold.status()==old.status(),'cold learning query differs')
    searches={}
    for lane in ['adaptive_etf_rotation','bank_fire_cashflow','trend_following','equity_market_neutral','financial_sector_tactical_allocation']:
        result=store.legacy_search(lane=lane,limit=2)
        check(result['matches'],'legacy lane not discoverable')
        first=result['matches'][0];ref=first['evidence'][0]
        document=store.legacy_document(first['run_id'],ref['logical_name'])
        searches[lane]={'matches':len(result['matches']),'registered_runs':result['registered_runs'],'read_document':document['logical_name']}
    snapshot=store.export();backup=Path('D:/bt_shared_data/quant_research/storage-v1');backup.mkdir(parents=True,exist_ok=True)
    snapshot_path=backup/('catalog-'+snapshot['sha256']+'.json');write_json(snapshot_path,snapshot)
    snapshot_object=store.stage_object(snapshot_path) # Not self-registered: snapshot has an explicit cutoff.
    prefix='qr_test_restore_'+uuid.uuid4().hex[:10]+'_';restored=CentralStore(prefix=prefix)
    restored.initialize()
    try:
        restored.restore(read_json(store.object_path(snapshot_object['sha256'])))
        check(restored.export()['tables']==snapshot['tables'],'catalog restore differs')
        check(restored.get('memory','published')==(memory,revision),'restored memory differs')
        restored_journal=CentralLearningJournal('optimization-v1',store=restored,evidence_root=out/'empty')
        check(restored_journal.status()==cold.status(),'restored predictions differ')
        restore_counts={k:len(v) for k,v in snapshot['tables'].items()}
    finally:
        with restored.connection() as con,con.cursor() as c:
            for name in ['event','stream','source','object','head','record']:c.execute(f'DROP TABLE {prefix}{name}')
    # Restore a complete scientific release from NAS, then use its original wheel.
    receipt=read_json(ROOT/'reports/fsta-round02/archive_manifest.json')
    archive=store.resolve(receipt['archive_sha256']);target=out/'fsta-restored'
    target.mkdir()
    with zipfile.ZipFile(archive) as z:
        index=json.loads(z.read('ARCHIVE_CONTENTS.json'))
        for name in index['files']:
            path=(target/name).resolve();check(path.is_relative_to(target.resolve()),'unsafe historical archive member')
        z.extractall(target)
    for name,item in index['files'].items():
        check(file_hash(target/name)==item['sha256'],'restored historical member differs')
    replay=REPORT/'historical_replay.json'
    command=[sys.executable,'-B','-S',str(target/'tools/verify_fsta_package.py'),'--evidence-root',str(target),
             '--dependencies',str(ROOT/'.venv/Lib/site-packages'),'--output',str(replay)]
    result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8')
    (out/'historical_replay.log').write_text(result.stdout+result.stderr,encoding='utf-8')
    check(result.returncode==0,'restored historical replay failed; inspect scoped log')
    # Keep exact rollback maps and diagnostics outside temporary artifacts.
    for name in ['plan.json','plan-v2.json','migration.json','copy_receipts.jsonl']:
        source=ROOT/'artifacts/storage-v1'/name
        if source.exists():shutil.copyfile(source,backup/name)
    result={'status':'passed','memory_decisions':len(memory['decisions']),'unchanged_memory_revision':revision,
        'prediction_claims':len(cold.status()),'prediction_events':len(journal.events()),'learning_statuses':[r['status'] for r in cold.status()],
        'legacy_searches':searches,'catalog_restored_tables':restore_counts,'catalog_snapshot':snapshot_object,
        'local_catalog_backup':str(snapshot_path),'historical_archive_sha256':receipt['archive_sha256'],
        'restored_historical_files':len(index['files']),'historical_replay_report':str(replay),
        'source_workspace_needed_for_evidence':False,'limits':['Same host Python dependencies; NAS evidence and isolated MySQL namespace restored.',
            'Existing missing/changed legacy references remain explicit gaps; no whole-database disaster recovery claim.']}
    write_json(REPORT/'verification.json',result);print(encoded(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args();main(args.out.resolve())
