from pathlib import Path
import os
import numpy as np
import pandas as pd
import pytest
from quant_research.adapters.storage import ContentCache, collection_reuse, content_cache
from quant_research.adapters.storage import RunStore, Snapshot, write_json, file_hash
from quant_research.adapters.market_inputs import load_fire_market
from quant_research_signal_runtime.release import _import_closure


def test_scope_bound_eviction_and_cleanup():
    with collection_reuse(components=('account',)) as scope:
        with collection_reuse() as nested:
            assert nested is scope
        cache = ContentCache(10)
        cache.put('a', 'a', 6); cache.put('b', 'b', 6)
        assert cache.get('a') is None and cache.bytes == 6
        cache.put('large', 'large', 11)
        assert len(cache.entries) == 1
    assert content_cache('account') is None
    assert not scope['account'].entries


def test_closure_rechecks_bytes_inventory_and_returns_copy(tmp_path):
    src=tmp_path/'src';src.mkdir()
    main=src/'main.py';a=src/'a.py';b=src/'b.py'
    main.write_text('import a\n');a.write_text('pass\n');b.write_text('pass\n')
    with collection_reuse():
        first=_import_closure(tmp_path,{main});first.clear()
        assert _import_closure(tmp_path,{main}) == {main,a}
        stat=main.stat();main.write_text('import b\n');os.utime(main,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        assert _import_closure(tmp_path,{main}) == {main,b}
        b.unlink()
        assert _import_closure(tmp_path,{main}) == {main}


def test_account_alias_copy_and_corruption_with_restored_stat(tmp_path):
    store=RunStore(tmp_path)
    identity={'NI':'fixture'}
    store.save_account('one',{'daily':pd.DataFrame({'nav':[1.,2.], 'nested':[[1,2],[3,4]]})},identity,{'status':'passed'})
    with collection_reuse():
        a, _=store.load_account('one',identity,required=True,reuse_decoded=True)
        a['daily'].loc[0,'nav']=99
        a['daily'].iloc[0]['nested'][0]=99
        b, _=store.load_account('one',identity,required=True,reuse_decoded=True)
        assert b['daily'].nav.tolist() == [1.,2.]
        assert b['daily'].iloc[0]['nested'][0] == 1
        path=tmp_path/'accounts/one/daily.parquet';stat=path.stat();raw=path.read_bytes()
        path.write_bytes(raw[:-1]+bytes([raw[-1]^1]));os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        with pytest.raises(Exception,match='corrupted'):
            store.load_account('one',identity,required=True,reuse_decoded=True)


def test_fire_arrays_immutable_metadata_isolated_and_content_changes(tmp_path):
    write_json(tmp_path/'market.json',{'calendar':['2020-01-02'],'codes':['A'],'stocks':[], 'actions':[], 'action_issues':[], 'suspensions':[], 'delisted':{},'pauses':{}})
    np.savez_compressed(tmp_path/'quotes.npz',close=np.array([[1.]]))
    write_json(tmp_path/'manifest.json',{'entries':{name:{'file':name,'sha256':file_hash(tmp_path/name)} for name in ('market.json','quotes.npz')}})
    snapshot=Snapshot(tmp_path)
    with collection_reuse():
        a=load_fire_market(snapshot);b=load_fire_market(snapshot)
        assert np.shares_memory(a.arrays['close'],b.arrays['close'])
        with pytest.raises(ValueError): a.arrays['close'].setflags(write=True)
        a.codes.append('B');a.actions.append({'x':1});a.arrays.clear()
        assert b.codes == ['A'] and b.actions == []
        np.savez_compressed(tmp_path/'quotes.npz',close=np.array([[2.]]))
        assert load_fire_market(snapshot).arrays['close'][0,0] == 2
        with pytest.raises(Exception,match='hash mismatch'): Snapshot(tmp_path)


def test_market_cache_preserves_utf8_only_reader(tmp_path):
    from types import SimpleNamespace
    # json.loads(bytes) would silently accept UTF-16, unlike the original reader.
    (tmp_path/'market.json').write_bytes('{"calendar": []}'.encode('utf-16'))
    np.savez_compressed(tmp_path/'quotes.npz', close=np.zeros((0, 0)))
    snapshot = SimpleNamespace(root=tmp_path, identity='utf16-fixture')
    with pytest.raises(UnicodeDecodeError):
        load_fire_market(snapshot)
    with collection_reuse(), pytest.raises(UnicodeDecodeError):
        load_fire_market(snapshot)


def test_account_cache_preserves_decoder_object_dtype(tmp_path, monkeypatch):
    store=RunStore(tmp_path)
    identity={'NI':'object-dtype-fixture'}
    store.save_account('one',{'daily':pd.DataFrame({'value':[1,2]})},identity,{'status':'passed'})
    decoded=pd.DataFrame({'value':pd.Series([1,2],dtype=object)})
    monkeypatch.setattr(pd,'read_parquet',lambda *args,**kwargs:decoded.copy(deep=True))
    with collection_reuse():
        for _ in range(2):
            actual,_=store.load_account('one',identity,required=True,reuse_decoded=True)
            pd.testing.assert_frame_equal(actual['daily'],decoded,check_exact=True)


def test_account_reuse_is_opt_in_and_bound_to_ni_and_manifest(tmp_path):
    store=RunStore(tmp_path);frame=pd.DataFrame({'nav':[1.,2.]})
    cases=[('one',{'NI':1},{'status':'passed'}),
           ('two',{'NI':2},{'status':'passed'}),
           ('three',{'NI':1},{'status':'passed','source':'different'})]
    for name,identity,audit in cases:store.save_account(name,{'daily':frame},identity,audit)
    with collection_reuse() as scope:
        store.load_account('one',{'NI':1},required=True)
        assert scope['account'].entries == {}  # unique callers keep original decode path
        for name,identity,audit in cases:
            actual,manifest=store.load_account(name,identity,required=True,reuse_decoded=True)
            pd.testing.assert_frame_equal(actual['daily'],frame,check_exact=True)
            assert manifest['audit']==audit
        assert scope['account'].hits==0 and scope['account'].misses==3
        store.load_account('one',{'NI':1},required=True,reuse_decoded=True)
        assert scope['account'].hits==1
