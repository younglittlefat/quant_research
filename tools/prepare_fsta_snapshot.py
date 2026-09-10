"""Freeze only the admitted 8000-point sources in the new research snapshot."""
from pathlib import Path
import shutil
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash

ROOT=Path(__file__).resolve().parents[1]


def main():
    source=Snapshot(ROOT/'artifacts/snapshots-fsta-v1/fsta')
    supplements=ROOT/'artifacts/fsta-preparation/supplements'
    extra=read_json(supplements/'manifest.json')
    dest=ROOT/'artifacts/snapshots-fsta-v2/fsta'
    if (dest/'manifest.json').exists():
        Snapshot(dest)
        print('Verified existing frozen FSTA snapshot')
        return
    dest.mkdir(parents=True,exist_ok=True)
    entries={}
    for name,ref in source.manifest['entries'].items():
        if name=='state':
            frame=source.table('state')[['trade_date','market_amount','amount20','amount252','broad_ret20']]
            target=dest/'state.parquet';frame.to_parquet(target,index=False)
            entries[name]={'file':target.name,'sha256':file_hash(target),'rows':len(frame),'columns':list(frame),
                           'parent_snapshot':source.identity,'note':'Excluded separately entitled CGB and unused legacy stress/rating fields.'}
        else:
            shutil.copy2(source.root/ref['file'],dest/ref['file']);entries[name]=ref
    for name,ref in extra['entries'].items():
        path=supplements/ref['file']
        if file_hash(path)!=ref['sha256']:raise ValueError('Changed supplement: '+name)
        shutil.copy2(path,dest/ref['file']);entries[name]=ref
    if 'shibor' not in entries:raise ValueError('Missing approved short-rate source')
    write_json(dest/'manifest.json',{'schema':'quant_snapshot.v1','domain':'fsta','entries':entries,
               'parent_snapshot':source.identity,'source_files':source.manifest['source_files'],
               'limitations':source.manifest['limitations'],'rejected_source':'yc_cb requires separate permissions; never used in new candidate signals',
               'source_admission':{'daily_basic':{'points':2000,'url':'https://tushare.pro/document/2?doc_id=32'},
                                   'fina_indicator':{'points':2000,'url':'https://tushare.pro/document/2?doc_id=79'},
                                   'shibor':{'url':'https://tushare.pro/document/2?doc_id=149'},
                                   'provider_calls':0}})
    snapshot=Snapshot(dest)
    print('Frozen',snapshot.identity,'entries',len(entries))


if __name__=='__main__':main()
