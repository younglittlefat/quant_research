"""Copy preserved indexes without hiding corrupted or undeclared data fields."""
import importlib.util
import json
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import pytest
from quant_research.core.experiment import EvidenceError, canonical_hash

from quant_research.adapters import storage


def saved(tmp_path,frame):
    identity={'engine':'index-copy-fixture'};aid=canonical_hash(identity)
    store=storage.RunStore(tmp_path/'source')
    store.save_account(aid,{'frozen_targets':frame},identity,{'status':'passed'})
    return store,aid,identity


@pytest.mark.parametrize('index',[
    pd.Index([0,1,3]),pd.RangeIndex(3,name='original_row'),
    pd.DatetimeIndex(['2024-01-02','2024-01-03','2024-01-04']),
    pd.MultiIndex.from_tuples([('A',0),('A',2),('B',1)],names=['source','row']),
    pd.Index([0,1,2],dtype='uint64'),pd.RangeIndex(4,10,2),
])
def test_copy_retains_index_without_decoding(tmp_path,monkeypatch,index):
    frame=pd.DataFrame({'weight':[.1,.2,.3]},index=index)
    source,aid,identity=saved(tmp_path,frame)
    dest=storage.RunStore(tmp_path/'dest')
    with monkeypatch.context() as patch:
        patch.setattr(pd,'read_parquet',lambda *a,**k:pytest.fail('copy must not decode tables'))
        dest.copy_account_from(source,aid,identity)
        dest.verify_account_files(aid,identity)
    loaded,manifest=dest.load_account(aid,identity,required=True)
    pd.testing.assert_frame_equal(loaded['frozen_targets'],frame,check_exact=True)
    assert manifest==storage.read_json(source.root/'accounts'/aid/'manifest.json')
    assert storage.file_hash(dest.root/'accounts'/aid/'frozen_targets.parquet')==storage.file_hash(source.root/'accounts'/aid/'frozen_targets.parquet')


@pytest.mark.parametrize('frame',[
    pd.DataFrame({'cash':[100.,90.]}),pd.DataFrame({'cash':pd.Series(dtype='float64')}),
    pd.DataFrame({'__index_level_0__':[2.,3.]}),
    pd.DataFrame({'__index_level_0__':[2.,3.]},index=pd.Index([0,3],name='original_row')),
])
def test_default_and_index_named_data_columns_are_preserved(tmp_path,frame):
    source,aid,identity=saved(tmp_path,frame)
    dest=storage.RunStore(tmp_path/'dest');dest.copy_account_from(source,aid,identity)
    loaded,_=dest.load_account(aid,identity,required=True)
    pd.testing.assert_frame_equal(loaded['frozen_targets'],frame,check_exact=True)
    if isinstance(frame.index,pd.RangeIndex):
        old=tmp_path/'legacy.parquet';frame.to_parquet(old,index=False)
        assert storage.file_hash(old)==storage.file_hash(source.root/'accounts'/aid/'frozen_targets.parquet')


@pytest.mark.parametrize('case',[
    'bad_json','index_not_list','missing_index','duplicate_index','unknown_kind',
    'range_length','duplicate_field','missing_field','data_as_index','logical_name',
])
def test_invalid_footer_rejected_even_with_actual_new_file_hash(tmp_path,case):
    source,aid,identity=saved(tmp_path,pd.DataFrame({'weight':[.1,.2]},index=pd.Index([0,3],name='row')))
    folder=source.root/'accounts'/aid;file=folder/'frozen_targets.parquet'
    table=pq.read_table(file);meta=dict(table.schema.metadata);pm=json.loads(meta[b'pandas'])
    if case=='bad_json':meta[b'pandas']=b'{'
    else:
        if case=='index_not_list':pm['index_columns']='row'
        elif case=='missing_index':pm['index_columns']=['missing']
        elif case=='duplicate_index':pm['index_columns']=['row','row']
        elif case=='unknown_kind':pm['index_columns']=[{'kind':'other'}]
        elif case=='range_length':pm['index_columns']=[{'kind':'range','name':None,'start':0,'stop':3,'step':1}]
        elif case=='duplicate_field':pm['columns'][1]=pm['columns'][0]
        elif case=='missing_field':pm['columns']=pm['columns'][:-1]
        elif case=='data_as_index':pm['index_columns']=['weight']
        elif case=='logical_name':pm['columns'][0]['name']='different'
        meta[b'pandas']=json.dumps(pm).encode()
    pq.write_table(table.replace_schema_metadata(meta),file)
    manifest=storage.read_json(folder/'manifest.json')
    manifest['tables']['frozen_targets']['sha256']=storage.file_hash(file)
    storage.write_json(folder/'manifest.json',manifest)
    with pytest.raises(EvidenceError):
        storage.RunStore(tmp_path/'dest').copy_account_from(source,aid,identity)


@pytest.mark.parametrize('change',['rows','columns','order','bytes'])
def test_original_row_column_order_and_byte_checks_remain(tmp_path,change):
    source,aid,identity=saved(tmp_path,pd.DataFrame({'weight':[.1,.2],'cash':[9.,8.]}))
    folder=source.root/'accounts'/aid;manifest=storage.read_json(folder/'manifest.json')
    entry=manifest['tables']['frozen_targets']
    if change=='rows':entry['rows']=99
    elif change=='columns':entry['columns']=['weight','different']
    elif change=='order':entry['columns']=list(reversed(entry['columns']))
    else:
        file=folder/'frozen_targets.parquet';file.write_bytes(file.read_bytes()+b'changed')
    storage.write_json(folder/'manifest.json',manifest)
    with pytest.raises(EvidenceError):
        storage.RunStore(tmp_path/'dest').copy_account_from(source,aid,identity)


@pytest.mark.parametrize('case',['range_missing_name','index_field_missing_name'])
def test_required_index_names_rejected_before_copy(tmp_path,case):
    frame=pd.DataFrame({'weight':[.1,.2]})
    if case=='index_field_missing_name':
        frame.index=pd.Index([0,3],name='row')
    source,aid,identity=saved(tmp_path,frame)
    folder=source.root/'accounts'/aid;file=folder/'frozen_targets.parquet'
    table=pq.read_table(file);meta=dict(table.schema.metadata);pm=json.loads(meta[b'pandas'])
    if case=='range_missing_name':
        # With no physical index column this isolates the missing range name.
        assert table.column_names==['weight']
        pm['index_columns']=[{'kind':'range','start':0,'stop':2,'step':1}]
    else:
        assert pm['index_columns']==['row']
        del next(z for z in pm['columns'] if z['field_name']=='row')['name']
    meta[b'pandas']=json.dumps(pm).encode()
    pq.write_table(table.replace_schema_metadata(meta),file)
    manifest=storage.read_json(folder/'manifest.json')
    manifest['tables']['frozen_targets']['sha256']=storage.file_hash(file)
    storage.write_json(folder/'manifest.json',manifest)
    with pytest.raises(EvidenceError):
        storage.RunStore(tmp_path/'dest').copy_account_from(source,aid,identity)
